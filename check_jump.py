"""Step 7c: try to catch the big jump test cheating or doing its sums wrong."""
import contextlib
import io
import re
import sys

import numpy as np
import pandas as pd

import jump
from jump import first_buy, follow, hold, load, random_versions
from settings import (BENCHMARK, COST, JUMP, JUMP_DATA, JUMP_FIRST_BUY, JUMP_HOLD_DAYS, JUMP_LIST, PLACES,
                      RANDOM_TRIES)

problems = 0


def report(ok, message):
    global problems
    problems += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {message}")


def table(rows):
    """One row per stock is easier to read, so turn it on its side."""
    return pd.DataFrame(rows, index=pd.bdate_range("2024-01-01", periods=len(rows["SPY"])), dtype=float)


def worked_example():
    """Two places, hold for two days, and a 10% cost, so each step fits on paper."""
    print("Made-up prices, worked out by hand")
    gone = np.nan
    #                day 0    1    2    3    4    5    6
    closes = table({"SPY": [100, 110, 110, 110, 110, 110, 110],
                    "AAA": [10, 11.5, 12, 14, 14, 14, 14],
                    "BBB": [10, 12, 12, 12, 12, 12, 12],
                    "CCC": [10, 13, 10, 5, gone, gone, gone]})
    opens = table({"SPY": [100] * 7,
                   "AAA": [10, 10, 10, 10, 15, 20, 30],
                   "BBB": [10, 10, 10, 10, 20, 10, 10],
                   "CCC": [10, 10, 20, 10, gone, gone, gone]})
    # Day 1: SPY rises 10%. AAA rises 15%, which beats it by only 5 points: no jump.
    # BBB beats it by 10 points and CCC by 20. Both are bought on day 2, CCC first.
    # Day 2: the account is $100, so CCC gets $50, which is $45 after cost, or 2.25 shares
    # at $20. The account is now worth $50 + $45 = $95, so BBB gets $47.50, which is $42.75
    # after cost, or 4.275 shares at $10. Cash left: $2.50.
    # Day 3: CCC stops trading. Its last close is $5, so it sells for $11.25, less 10%, which
    # is $10.125. Cash: $12.625. AAA rises 16.7% that day, so it is bought on day 4.
    # Day 4: BBB sells at $20 for $85.50, less 10%, which is $76.95. Cash: $89.575. AAA gets
    # half, $44.7875, which is $40.30875 after cost, or 2.68725 shares at $15.
    # Day 6: AAA sells at $30 for $80.6175, less 10%, which is $72.55575. Cash: $117.34325.
    value, trades = follow(opens, closes, 2, jump=0.08, hold_days=2, places=2, cost=0.10)
    found = [(t.stock, t.buy, t.sell) for t in trades.itertuples()]
    report(found == [("CCC", 2, 3), ("BBB", 2, 4), ("AAA", 4, 6)], "buys and sells the right stocks on the right days")
    report(np.isclose(value.iloc[-1], 117.34325), f"$100 becomes $117.34 after costs (got ${value.iloc[-1]:.2f})")
    report(np.isclose(value.iloc[0], 50 - 47.5 + 2.25 * 10 + 4.275 * 12), "the first day's value is right")

    # AAA jumps every day from day 1, so it is bought on day 2 and sold on day 4. The jump
    # on day 4 is the first one after the sale, so it is bought again on day 5.
    closes = table({"SPY": [100] * 8, "AAA": [10 * 1.2 ** n for n in range(8)]})
    _, trades = follow(closes, closes, 1, hold_days=2)
    report(list(trades["buy"]) == [2, 5], "ignores new jumps in a stock it already owns")


def second_way(opens, closes, first):
    """Find every trade again, one day at a time, without using jump.py."""
    busy, trades = {}, []  # busy: stock -> the day it sells, and whether that is at the close
    names = [name for name in closes if name != BENCHMARK]
    close, open_ = {n: closes[n].tolist() for n in closes}, {n: opens[n].tolist() for n in closes}
    last = {n: max(i for i, price in enumerate(close[n]) if price == price) for n in names}
    for day in range(first, len(closes)):
        market = close[BENCHMARK][day - 1] / close[BENCHMARK][day - 2]
        owned_last_night = {n for n, sell in busy.items() if sell >= day}
        jumped = []
        for n in names:
            beat = close[n][day - 1] / close[n][day - 2] - market
            if beat >= JUMP and n not in owned_last_night and open_[n][day] == open_[n][day]:
                jumped.append((-beat, n))
        still_owned = sum(sell > day or (sell == day and last[n] == day != trade_end[n])
                          for n, sell in busy.items())
        for _, n in sorted(jumped)[:PLACES - still_owned]:
            planned = day + JUMP_HOLD_DAYS
            early = last[n] < planned and last[n] < len(closes) - 1
            busy[n] = last[n] if early else planned
            trade_end[n] = planned
            trades.append((n, day, busy[n], early))
    return trades


trade_end = {}


def account(trades, opens, closes, first, cost):
    """The value of $100 every day for a given list of trades, added up from scratch."""
    open_, close = opens.to_dict("list"), closes.to_dict("list")
    cash, shares, values = 100.0, {}, []
    for day in range(first, len(closes)):
        for i, (n, _, sell, early) in enumerate(trades):
            if sell == day and not early and i in shares:
                cash += shares.pop(i) * open_[n][day] * (1 - cost)
        for i, (n, buy, _, _) in enumerate(trades):
            if buy == day:
                worth = cash + sum(count * open_[trades[j][0]][day] for j, count in shares.items())
                spend = min(worth / PLACES, cash)
                cash -= spend
                shares[i] = spend * (1 - cost) / open_[n][day]
        values.append(cash + sum(count * close[trades[j][0]][day] for j, count in shares.items()))
        for i, (n, _, sell, early) in enumerate(trades):
            if sell == day and early and i in shares:
                cash += shares.pop(i) * close[n][day] * (1 - cost)
    return pd.Series(values, index=closes.index[first:])


def random_again(trades, opens, closes, first, tries):
    """Random versions made a slower way, with different dice."""
    random = np.random.default_rng(2)
    names = [n for n in closes if n != BENCHMARK]
    has_open = {n: opens[n].notna().tolist() for n in names}
    last = {n: closes[n].notna().to_numpy().nonzero()[0].max() for n in names}
    results = []
    for _ in range(tries):
        picked = []
        for _, buy, _, _ in trades:
            taken = {n for n, _, sell, early in picked if sell > buy or (sell == buy and early)}
            n = random.choice([n for n in names if has_open[n][buy] and n not in taken])
            early = last[n] < buy + JUMP_HOLD_DAYS and last[n] < len(closes) - 1
            picked.append((n, buy, last[n] if early else buy + JUMP_HOLD_DAYS, early))
        results.append(final_value(picked, opens, closes))
    return np.array(results)


def final_value(trades, opens, closes):
    """Like account(), but only visits days when something is bought or sold, to save time."""
    open_, close = opens.to_numpy(), closes.to_numpy()
    column = {n: i for i, n in enumerate(closes)}
    events = []  # (day, order within the day, trade number)
    for i, (_, buy, sell, early) in enumerate(trades):
        events.append((buy, 1, i))
        if sell < len(closes):
            events.append((sell, 2 if early else 0, i))
    cash, shares = 100.0, {}
    for day, what, i in sorted(events):
        stock = column[trades[i][0]]
        if what == 1:
            worth = cash + sum(count * open_[day, column[trades[j][0]]] for j, count in shares.items())
            spend = min(worth / PLACES, cash)
            cash -= spend
            shares[i] = spend * (1 - COST) / open_[day, stock]
        else:
            cash += shares.pop(i) * (close if what else open_)[day, stock] * (1 - COST)
    return cash + sum(count * close[-1, column[trades[j][0]]] for j, count in shares.items())


def raw_prices():
    """Read the downloaded files again, without using jump.py."""
    opens, closes = {}, {}
    for path in sorted(JUMP_DATA.glob("*.csv")):
        file = pd.read_csv(path, index_col="date", parse_dates=True)
        opens[path.stem] = file["adj_close"] / file["close"] * file["open"]
        closes[path.stem] = file["adj_close"]
    days = closes[BENCHMARK].index
    return pd.DataFrame(opens).reindex(days), pd.DataFrame(closes).reindex(days)


def real_prices():
    print("Real prices")
    report((JUMP, JUMP_HOLD_DAYS, PLACES, COST, JUMP_FIRST_BUY) == (0.08, 42, 10, 0.001, "2010-01-05"),
           "settings.py matches the rule in RULES.md")
    opens, closes = load()
    raw_opens, raw_closes = raw_prices()
    report(np.allclose(opens, raw_opens, equal_nan=True) and np.allclose(closes, raw_closes, equal_nan=True),
           "prices match the downloaded files, with dividends counted")
    listed = pd.read_csv(JUMP_LIST)
    found = set(listed.loc[listed["prices"] == "yes", "yahoo"])
    report(found | {BENCHMARK} == set(closes), f"all {len(found)} price histories in the list are used, and no others")
    traded = closes.notna()
    holes = sum(not traded[n].loc[traded[n].idxmax():traded[n][::-1].idxmax()].all() for n in closes)
    report(holes == 0 and (opens.notna() == traded).all().all(), "no missing days or opening prices")

    first = first_buy(closes)
    rule, trades = follow(opens, closes, first)
    again = second_way(raw_opens, raw_closes, first)
    end = len(closes)
    report([(t.stock, t.buy, end if pd.isna(t.sell) else t.sell) for t in trades.itertuples()]
           == [(n, buy, min(sell, end)) for n, buy, sell, _ in again],
           f"all {len(trades)} trades match a second way of finding them")
    free, _ = follow(opens, closes, first, cost=0)
    report(np.allclose(rule, account(again, raw_opens, raw_closes, first, COST))
           and np.allclose(free, account(again, raw_opens, raw_closes, first, 0)),
           "every day's value matches a second way of adding it up, with and without costs")
    report(free.iloc[-1] > rule.iloc[-1], "trading costs lower the result")
    spy = hold(opens, closes, first)
    report(np.isclose(spy.iloc[-1], 99.9 * raw_closes[BENCHMARK].iloc[-1] / raw_opens[BENCHMARK].iloc[first])
           and spy.index.equals(rule.index) and spy.index[0] == pd.Timestamp(JUMP_FIRST_BUY),
           "holding SPY equals last price divided by first price, less one cost, over the same days")

    # Make up a different future from many days. What was already bought must stay the same,
    # including the buys on the first fake day, which were decided the evening before.
    random = np.random.default_rng(1)
    same = True
    for start in [*random.integers(first + 1, end, 40), *trades["buy"].iloc[1::20], end - 1]:
        fake = random.uniform(0.5, 2, (end - start, closes.shape[1]))
        fake_opens, fake_closes = opens.copy(), closes.copy()
        fake_opens.iloc[start:] *= fake
        fake_closes.iloc[start:] *= fake
        value, fake_trades = follow(fake_opens, fake_closes, first)
        before, after = (t.loc[t["buy"] <= start, ["stock", "buy"]].to_numpy().tolist() for t in (trades, fake_trades))
        same = same and before == after
        same = same and np.allclose(value.iloc[:start - first], rule.iloc[:start - first])
    report(same, "changing future prices does not change past decisions")

    luck = random_versions(trades["buy"], opens, closes)
    slow = random_again(again, raw_opens, raw_closes, first, 1500)
    close_enough = np.abs(np.percentile(luck, [25, 50, 75]) / np.percentile(slow, [25, 50, 75]) - 1).max()
    report(len(luck) == RANDOM_TRIES and close_enough < 0.06,
           f"random versions match 1,500 made a slower way, with different dice (within {close_enough:.1%})")
    # If every stock is the same stock, picking at random must give the same answer every time.
    clones = [pd.DataFrame({n: prices[BENCHMARK] for n in prices}) for prices in (opens, closes)]
    twin = [(n, buy, buy + JUMP_HOLD_DAYS, False) for n, buy, _, _ in again]
    report(np.allclose(random_versions(trades["buy"], *clones), final_value(twin, *clones)),
           "when every stock is identical, every random version gives the same right answer")
    printed_page(rule, free, spy, trades, luck, opens, closes, first)


def printed_page(rule, free, spy, trades, luck, opens, closes, first):
    """Read what jump.py prints and compare it with the numbers worked out here."""
    page = io.StringIO()
    with contextlib.redirect_stdout(page):
        jump.main()
    page = page.getvalue()

    def drop(value):
        return f"{(value / value.cummax() - 1).min():.1%}"

    free_luck = random_versions(trades["buy"], opens, closes, cost=0)
    expected = []
    for value, held, lucky in ((rule, spy, luck), (free, spy / (1 - COST), free_luck)):
        expected += [(f"{value.iloc[-1]:,.2f}", drop(value)), (f"{held.iloc[-1]:,.2f}", drop(held)),
                     (f"{np.median(lucky):,.2f}", "")]
    found = re.findall(r"^  (?:Rule|SPY|Middle random version) +([\d,.]+)(?: +\S+ +(\S+))?$", page, re.M)
    shares = re.findall(r"The rule beat (\S+) of", page)
    report(found == expected and shares == [f"{(lucky < value.iloc[-1]).mean():.1%}" for value, lucky in
                                            ((rule, luck), (free, free_luck))],
           "the printed table is right, worst drops and share beaten included")
    gains = [opens[t.stock].iloc[int(t.sell)] / opens[t.stock].iloc[t.buy] - 1
             if t.sell == t.buy + JUMP_HOLD_DAYS else closes[t.stock].iloc[int(t.sell)] / opens[t.stock].iloc[t.buy] - 1
             for t in trades.itertuples() if not pd.isna(t.sell)]
    report(f"per finished trade before costs: {np.mean(gains):.2%}." in page, "the printed average gain is right")


if __name__ == "__main__":
    worked_example()
    real_prices()
    print()
    print(f"{problems} checks FAILED." if problems else "All checks passed.")
    sys.exit(bool(problems))
