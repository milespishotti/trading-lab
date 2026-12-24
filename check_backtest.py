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
    """Seven made-up days with a 2-day average, small enough to do on paper."""
    print("Made-up prices, worked out by hand")
    table = pd.DataFrame({"open": [10, 10, 12, 16, 12, 8, 10.0],
                          "close": [10, 12, 15, 12, 8, 9, 20.0]},
                         index=pd.date_range("2024-01-01", periods=7))
    table["adj_close"] = table["close"]
    holding = rule(table, days=2)
    # Closes are above the 2-day average on days 2 and 3, below it on days 4 and 5, and
    # above it again on day 6. So the rule owns the stock on days 3 and 4, is in cash on
    # days 5 and 6, and owns it again on day 7.
    report(holding.tolist() == [True, True, False, False, True], "owns the stock on the right days")
    # Buy at day 3's open ($12), sell at day 5's open ($12): no gain, minus two 10% costs.
    value = simulate(table, holding, cost=0.10)
    report(np.isclose(value.iloc[3], 100 * 0.9 * 0.9),
           f"$100 becomes $81 after costs (got ${value.iloc[3]:.2f})")
    # Buy again at day 7's open ($10), not at day 6's close ($9), which is already gone by
    # the time the rule has seen it. $81 less 10% is $72.90, and $10 doubles to $20 that day.
    report(np.isclose(value.iloc[4], 72.90 * 2),
           f"buying back at the next open makes it $145.80 after costs (got ${value.iloc[4]:.2f})")


def check(ticker):
    print(f"{ticker} ({STOCKS[ticker]})")
    table = load(ticker)
    holding = rule(table)
    value = simulate(table, holding)

    # Pick 20 days spread over the whole history, ending with the last one. From each,
    # pretend prices soar, then crash. If anything decided before that day changes, the
    # backtest was using prices from the future. The decision for the first fake day
    # counts too: it was made the evening before.
    same = True
    for day in np.linspace(AVERAGE_DAYS + 1, len(table) - 1, 20).astype(int):
        before = table.index[AVERAGE_DAYS:day]
        decided = table.index[AVERAGE_DAYS:day + 1]
        for factor in (100, 0.01):
            fake = table.astype(float)
            fake.iloc[day:] *= factor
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
