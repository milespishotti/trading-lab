"""Step 6c: try to catch the buy the dip test cheating or doing its sums wrong."""
import contextlib
import io
import re
import sys

import numpy as np
import pandas as pd

import dip
from dip import find_trades, load, run, simulate
from settings import BENCHMARK, COST, DIP_DATA, DOWN_DAYS, HOLD_DAYS, RANDOM_TRIES

problems = 0


def report(ok, message):
    global problems
    problems += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {message}")


def worked_example():
    """Two lower closes in a row, then hold for two days."""
    print("Made-up prices, worked out by hand")
    days = pd.bdate_range("2024-01-01", periods=11)
    #                day   0   1   2   3   4   5   6   7   8   9  10
    quoted = pd.Series([10, 9, 8, 7, 6, 6, 5, 4, 9, 9, 8.0], index=days)
    opens = pd.Series([10, 10, 9, 10, 8, 20, 6, 5, 5, 10, 9.0], index=days)
    prices = pd.DataFrame({"open": opens, "close": quoted, "quoted": quoted})
    trades = find_trades(quoted, down_days=2, hold_days=2)
    # Days 1 and 2 are lower, so buy on day 3 and sell on day 5. Day 4 is lower too, but
    # it already owns the stock. Day 5 closes level, which is not lower. Days 6 and 7 are
    # lower, so buy on day 8 and sell on day 10.
    report(trades == [(3, 5), (8, 10)], "buys and sells on the right days")
    # With a 10% cost: $100 buys $90 at $10, which is 9 shares. They sell at $20 for $180,
    # less $18, leaving $162. That buys $145.80 at $5, or 29.16 shares. They sell at $9 for
    # $262.44, less $26.244, leaving $236.196.
    value = simulate(trades, prices, first=3, cost=0.10)
    report(np.isclose(value.iloc[-1], 236.196), f"$100 becomes $236.20 after costs (got ${value.iloc[-1]:.2f})")
    # Prices that fall every day. It sells at the open of day 5 and is allowed to buy
    # again at the open of day 6, but no sooner.
    falling = pd.Series(np.arange(20, 9, -1.0), index=days)
    report(find_trades(falling, down_days=2, hold_days=2) == [(3, 5), (6, 8), (9, 11)],
           "never owns two at once, and waits for the close of the day it sold")


def second_way(quoted):
    """Work out every trade again by walking through the days one at a time."""
    closes, trades, sell_day = quoted.tolist(), [], None
    for day in range(DOWN_DAYS, len(closes) - 1):
        if sell_day is not None and day < sell_day:
            continue
        if all(closes[day - i] < closes[day - i - 1] for i in range(DOWN_DAYS)):
            sell_day = day + 1 + HOLD_DAYS
            trades.append((day + 1, sell_day))
    return trades


def daily_value(trades, table, first, cost):
    """What $100 is worth at every close, worked out one trade at a time."""
    scale = table["adj_close"] / table["close"]
    opens, closes = (table["open"] * scale).to_numpy(), table["adj_close"].to_numpy()
    value, cash = np.full(len(table), np.nan), 100.0
    value[first] = cash
    for buy, sell in trades:
        shares = cash * (1 - cost) / opens[buy]
        value[buy:sell] = shares * closes[buy:sell]
        if sell < len(table):
            cash = value[sell] = shares * opens[sell] * (1 - cost)
    return pd.Series(value, index=table.index).ffill().iloc[first:]


def daily_drop(value):
    return (value / value.cummax() - 1).min()


def random_again(count, table, first, cost):
    """Every random version worked out again, with the same dice."""
    random = np.random.default_rng(1)
    opens = (table["open"] * table["adj_close"] / table["close"]).to_numpy()
    spare = len(table) - first - count * HOLD_DAYS
    buys = np.array([np.sort(random.choice(spare, count, replace=False)) for _ in range(RANDOM_TRIES)])
    buys += first + np.arange(count) * HOLD_DAYS
    fair = (np.diff(buys, axis=1) > HOLD_DAYS).all() and buys.min() >= first and buys.max() + HOLD_DAYS < len(table)
    each = opens[buys + HOLD_DAYS] / opens[buys] * (1 - cost) ** 2
    return 100 * each.prod(axis=1), fair


def printed_page(table, trades, first):
    """Read what dip.py prints and compare it with the numbers worked out here."""
    page = io.StringIO()
    with contextlib.redirect_stdout(page):
        dip.main()
    page = page.getvalue()
    expected = []
    for cost in (COST, 0):
        rule, spy = (daily_value(t, table, first, cost) for t in (trades, [(first, len(table))]))
        luck, _ = random_again(len(trades), table, first, cost)
        for value in (rule, spy):
            expected.append((f"{value.iloc[-1]:,.2f}", f"{daily_drop(value):.1%}"))
        expected.append(f"{np.median(luck):,.2f}")
    found = []
    for name, dollars, drop in re.findall(r"^  (Rule|SPY|Middle random version) +([\d,.]+)(?: +\S+ +(\S+))?$", page, re.M):
        found.append(dollars if name.startswith("Middle") else (dollars, drop))
    report(found == expected, "the printed table is right, worst drops included")

    beaten = (luck < rule.iloc[-1]).mean()
    opens = table["open"] * table["adj_close"] / table["close"]
    gains = [opens.iloc[s] / opens.iloc[b] - 1 for b, s in trades if s < len(table)]
    usual = (opens.shift(-HOLD_DAYS) / opens - 1).iloc[first:].mean()
    report(f"beat {beaten:.1%} of" in page and f"per trade before costs: {np.mean(gains):.3%}." in page
           and f"any {HOLD_DAYS} trading days: {usual:.3%}." in page,
           "the printed share beaten and average gains are right")


def real_prices():
    print("Real prices")
    report((DOWN_DAYS, HOLD_DAYS, COST) == (3, 5, 0.001), "settings.py matches the rule in RULES.md")
    prices = load()
    table = pd.read_csv(DIP_DATA / f"{BENCHMARK}.csv", index_col="date", parse_dates=True)
    report(np.allclose(prices["close"], table["adj_close"]) and np.allclose(prices["quoted"], table["close"])
           and np.allclose(prices["open"] / prices["close"], table["open"] / table["close"]),
           "prices match the downloaded file, with dividends counted")

    values, trades, luck = run()
    rule, spy, first = values["Rule"], values["SPY"], DOWN_DAYS + 1
    report(trades == second_way(table["close"]), f"all {len(trades)} trades match a second way of finding them")

    # Make up a different future from many starting days. Trades already decided, and
    # money already made, must stay the same. The buy on the first fake day counts too:
    # it was decided the evening before.
    random = np.random.default_rng(1)
    same = True
    for start in [*random.integers(first + 1, len(prices), 100), *(b for b, _ in trades[1::20]), len(prices) - 1]:
        fake = prices.copy()
        fake.iloc[start:] *= random.uniform(0.1, 10, (len(prices) - start, 1))
        fake_trades = find_trades(fake["quoted"])
        same = same and [t for t in fake_trades if t[0] <= start] == [t for t in trades if t[0] <= start]
        fake_value = simulate(fake_trades, fake, first)
        same = same and np.allclose(fake_value.iloc[:start - first], rule.iloc[:start - first])
    report(same, "changing future prices does not change past decisions")

    report(np.isclose(spy.iloc[-1], 100 * (1 - COST) * prices["close"].iloc[-1] / prices["open"].iloc[first]),
           "holding SPY equals last price divided by first price, less one cost")
    report(rule.index.equals(spy.index) and rule.index[0] == prices.index[first], "both cover the same days")

    # Work out both runs again without using dip.py, every day and every random version.
    free, free_trades, free_luck = run(cost=0)
    whole = [(first, len(prices))]
    report(all(np.allclose(got, daily_value(t, table, first, cost)) for got, t, cost in (
        (rule, trades, COST), (spy, whole, COST), (free["Rule"], trades, 0), (free["SPY"], whole, 0)))
        and free_trades == trades, "every day's value matches a second way of adding it up, with and without costs")
    report(free["Rule"].iloc[-1] > rule.iloc[-1], "trading costs lower the result")
    again, fair = random_again(len(trades), table, first, COST)
    free_again, _ = random_again(len(trades), table, first, 0)
    report(fair, "random versions never overlap and stay inside the dates")
    report(len(luck) == len(again) and np.allclose(luck, again) and np.allclose(free_luck, free_again),
           f"all {len(again):,} random versions match a second way, with the same prices, costs and number of trades")
    opens = prices["open"].iloc[first:]
    usual = np.log(opens.shift(-HOLD_DAYS) / opens).mean()
    expected = 100 * np.exp(len(trades) * usual) * (1 - COST) ** (2 * len(trades))
    report(abs(np.median(luck) / expected - 1) < 0.05,
           f"the middle random version is what average days would give (${np.median(luck):.0f}, expected ${expected:.0f})")
    printed_page(table, trades, first)


if __name__ == "__main__":
    worked_example()
    real_prices()
    print()
    print(f"{problems} checks FAILED." if problems else "All checks passed.")
    sys.exit(bool(problems))
