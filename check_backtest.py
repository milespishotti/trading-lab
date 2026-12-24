"""Step 2c: try to catch the backtest cheating or doing its sums wrong."""
import sys

import numpy as np
import pandas as pd

from backtest import load, rule, simulate
from settings import AVERAGE_DAYS, STOCKS

problems = 0


def report(ok, message):
    global problems
    problems += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {message}")


def worked_example():
    """Six made-up days with a 2-day average, small enough to do on paper."""
    print("Made-up prices, worked out by hand")
    table = pd.DataFrame({"open": [10, 10, 12, 16, 12, 8.0], "close": [10, 12, 15, 12, 8, 9.0]},
                         index=pd.date_range("2024-01-01", periods=6))
    table["adj_close"] = table["close"]
    holding = rule(table, days=2)
    # Closes are above the 2-day average on days 2 and 3 and below it on days 4 and 5,
    # so the rule owns the stock on days 3 and 4 and is in cash on days 5 and 6.
    report(holding.tolist() == [True, True, False, False], "owns the stock on the right days")
    # Buy at day 3's open ($12), sell at day 5's open ($12): no gain, minus two 10% costs.
    value = simulate(table, holding, cost=0.10).iloc[-1]
    report(np.isclose(value, 100 * 0.9 * 0.9), f"$100 becomes $81 after costs (got ${value:.2f})")


def check(ticker):
    print(f"{ticker} ({STOCKS[ticker]})")
    table = load(ticker)
    holding = rule(table)
    value = simulate(table, holding)

    # Pretend prices soar, then crash, from the middle of history onward. If anything
    # decided before that changes, the backtest was using prices from the future.
    # The decision for the first fake day counts too: it was made the evening before.
    middle = len(table) // 2
    before = table.index[AVERAGE_DAYS:middle]
    decided = table.index[AVERAGE_DAYS:middle + 1]
    same = True
    for factor in (100, 0.01):
        fake = table.astype(float)
        fake.iloc[middle:] *= factor
        fake_holding = rule(fake)
        same = same and fake_holding[decided].equals(holding[decided])
        same = same and np.allclose(simulate(fake, fake_holding)[before], value[before])
    report(same, "changing future prices does not change past decisions")

    always = pd.Series(True, index=holding.index)
    adj = table["adj_close"]
    first_open = table["open"].loc[holding.index[0]] * (adj / table["close"]).loc[holding.index[0]]
    report(np.isclose(simulate(table, always, cost=0).iloc[-1], 100 * adj.iloc[-1] / first_open),
           "buy and hold equals last price divided by first price")
    report(simulate(table, holding, cost=0).iloc[-1] > value.iloc[-1], "trading costs lower the result")


if __name__ == "__main__":
    worked_example()
    for name in STOCKS:
        check(name)
    print()
    print(f"{problems} checks FAILED." if problems else "All checks passed.")
    sys.exit(bool(problems))
