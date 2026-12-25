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

# The companies on the list that Yahoo has no prices for. sp100_2010.csv says what became of each.
MISSING = {"AVP", "BNI", "COV", "DD", "DELL", "EMC", "HNZ", "MON", "NWSA", "NYX", "RTN", "S", "SLE", "TWX", "WAG"}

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


def random_again(trades, opens, closes, cost):
    """Every random version worked out again, with the same dice: first what each one buys, then the money."""
    random = np.random.default_rng(1)
    names = [n for n in closes if n != BENCHMARK]
    open_, close = opens[names].to_numpy(), closes[names].to_numpy()
    end = len(closes) - 1
    last = np.array([np.isfinite(close[:, i]).nonzero()[0].max() for i in range(len(names))])
    buys = np.array([buy for _, buy, _, _ in trades])
    due = buys + JUMP_HOLD_DAYS
    every = np.arange(RANDOM_TRIES)

    picks, stops = [], []  # one array per purchase: which stock, and the day its money comes back
    for i, buy in enumerate(buys):
        dice = random.random((RANDOM_TRIES, len(names)))
        dice[:, np.isnan(open_[buy])] = -1
        for j in range(i):
            if due[j] > buy:
                held = stops[j] >= buy
                dice[every[held], picks[j][held]] = -1
        picks.append(dice.argmax(axis=1))
        early = (last[picks[i]] < due[i]) & (last[picks[i]] < end)
        stops.append(np.where(early, last[picks[i]], due[i]))
    fair = all((picks[i] != picks[j])[stops[j] >= buys[i]].all()
               for i in range(len(buys)) for j in range(i) if due[j] > buys[i])

    # An early stop is paid at that day's close, so it counts from the next morning.
    cash, shares = np.full(RANDOM_TRIES, 100.0), np.zeros((len(buys), RANDOM_TRIES))
    waiting = np.zeros(len(buys), dtype=bool)
    for i, buy in enumerate(buys):
        for j in np.flatnonzero(waiting):
            early = stops[j] < due[j]
            sold = np.where(early, stops[j] < buy, due[j] <= buy)
            price = np.where(early, close[np.minimum(stops[j], end), picks[j]], open_[min(due[j], end), picks[j]])
            cash = cash + np.where(sold, shares[j] * np.nan_to_num(price) * (1 - cost), 0)
            shares[j] = np.where(sold, 0, shares[j])
            waiting[j] = shares[j].any()
        worth = cash + sum(shares[j] * np.nan_to_num(open_[buy, picks[j]]) for j in np.flatnonzero(waiting))
        spend = np.minimum(worth / PLACES, cash)
        cash = cash - spend
        shares[i] = spend * (1 - cost) / open_[buy, picks[i]]
        waiting[i] = True
    for j in np.flatnonzero(waiting):
        early = stops[j] < due[j]
        if due[j] <= end:
            price = np.where(early, close[np.minimum(stops[j], end), picks[j]], open_[due[j], picks[j]])
            cash = cash + shares[j] * price * (1 - cost)
        else:
            price = close[np.minimum(stops[j], end), picks[j]]
            cash = cash + shares[j] * price * np.where(early, 1 - cost, 1)
    return cash, fair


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
    report((JUMP, JUMP_HOLD_DAYS, PLACES, COST, JUMP_FIRST_BUY, RANDOM_TRIES)
           == (0.08, 42, 10, 0.001, "2010-01-05", 10_000),
           "settings.py matches the rule in RULES.md")
    opens, closes = load()
    raw_opens, raw_closes = raw_prices()
    report(np.allclose(opens, raw_opens, equal_nan=True) and np.allclose(closes, raw_closes, equal_nan=True),
           "prices match the downloaded files, with dividends counted")
    listed = pd.read_csv(JUMP_LIST)
    found = set(listed.loc[listed["prices"] == "yes", "yahoo"])
    report(found | {BENCHMARK} == set(closes), f"all {len(found)} price histories in the list are used, and no others")
    missing = set(listed.loc[listed["prices"] == "no", "ticker"])
    report(missing == MISSING and listed["ticker"].nunique() == 101,
           f"the list has 101 companies, and only the {len(MISSING)} known ones have no prices")
    # Xerox's price was already adjusted for its 2017 spin-off, so the dividend must not count it again.
    xerox = pd.read_csv(JUMP_DATA / "XRX.csv", index_col="date")
    scale = xerox["adj_close"] / xerox["close"]
    report(np.isclose(scale["2016-12-30"], scale["2017-01-03"]), "Xerox's spin-off is counted once")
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
    free_luck = random_versions(trades["buy"], opens, closes, cost=0)
    slow, fair = random_again(again, raw_opens, raw_closes, COST)
    free_slow, _ = random_again(again, raw_opens, raw_closes, 0)
    report(fair, "random versions never own the same stock twice at once")
    report(np.array_equal(luck.shape, slow.shape) and np.allclose(luck, slow) and np.allclose(free_luck, free_slow),
           f"all {len(slow):,} random versions match a second way of adding them up, with and without costs")
    printed_page(rule, free, spy, again, slow, free_slow, raw_opens, raw_closes, first)


def printed_page(rule, free, spy, trades, luck, free_luck, opens, closes, first):
    """Read what jump.py prints and compare every number with one worked out here."""
    page = io.StringIO()
    with contextlib.redirect_stdout(page):
        jump.main()
    page = page.getvalue()
    days, end = closes.index, len(closes)

    def line(name, value):
        drop = (value / value.cummax() - 1).min()
        years = (days[-1] - days[first]).days / 365.25
        return name, f"{value.iloc[-1]:,.2f}", f"{(value.iloc[-1] / 100) ** (1 / years) - 1:.1%}", f"{drop:.1%}"

    expected, shares = [], []
    for value, held, lucky in ((rule, spy, luck), (free, spy / (1 - COST), free_luck)):
        low, high = np.percentile(lucky, [5, 95])
        expected += [line("Rule", value), line("SPY", held), ("Middle random version", f"{np.median(lucky):,.2f}", "", "")]
        shares.append((f"{low:,.2f}", f"{high:,.2f}", f"{(lucky < value.iloc[-1]).mean():.1%}"))
    found = re.findall(r"^  (Rule|SPY|Middle random version) +([\d,.]+)(?: +(\S+) +(\S+))?$", page, re.M)
    report(found == expected, "the printed table is right, yearly gains and worst drops included")
    found = re.findall(r"between \$(\S+) and \$(\S+)\n  The rule beat (\S+) of", page)
    report(found == shares, "the printed range and share beaten are right")

    gains = [(n, buy, (closes if early else opens)[n].iloc[sell] / opens[n].iloc[buy] - 1)
             for n, buy, sell, early in trades if sell < end]
    owned = sum(min(sell, end) - buy for _, buy, sell, _ in trades) / (end - first)
    only = [g for _, _, g in gains]
    usual = {n: [] for n in closes}
    for n in closes:
        prices = opens[n].tolist()
        usual[n] = [prices[d + JUMP_HOLD_DAYS] / prices[d] - 1 for d in range(first, end - JUMP_HOLD_DAYS)]
    stocks = np.concatenate([g for n, g in usual.items() if n != BENCHMARK])
    report(f"{len(trades)} trades. On an average day it owned {owned:.1f} of {PLACES} places." in page
           and f"costs: {np.mean(only):.2%}. Made money: {np.mean(np.array(only) > 0):.0%}." in page
           and f"days: {np.nanmean(stocks):.2%} for stocks on the list, {np.mean(usual[BENCHMARK]):.2%} for" in page,
           "the printed places owned and average gains are right")

    years = {}
    for _, buy, gain in gains:
        years.setdefault(str(days[buy].year), []).append(gain)
    found = re.findall(r"^  (\d{4}) +(\d+) trades +(\S+)$", page, re.M)
    report(found == [(y, str(len(g)), f"{np.mean(g):+.1%}") for y, g in sorted(years.items())],
           "the printed gains by year are right")
    ranked = sorted(gains, key=lambda g: -g[2])
    found = re.findall(r"^  (\S+) +bought (\S+) +(\S+)$", page, re.M)
    report(found == [(n, f"{days[buy]:%Y-%m-%d}", f"{gain:+.1%}") for n, buy, gain in ranked[:3] + ranked[-3:]],
           "the printed best and worst trades are right")


if __name__ == "__main__":
    worked_example()
    real_prices()
    print()
    print(f"{problems} checks FAILED." if problems else "All checks passed.")
    sys.exit(bool(problems))
