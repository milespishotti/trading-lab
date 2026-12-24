"""Step 1c: check the downloaded prices, for signs that something is wrong."""
import sys

import pandas as pd

from settings import BENCHMARK, DATA, STOCKS

problems = 0


def report(ok, message):
    global problems
    problems += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {message}")


def check(ticker, market_days):
    print(f"{ticker} ({STOCKS[ticker]})")
    t = pd.read_csv(DATA / f"{ticker}.csv", index_col="date", parse_dates=True)

    report(not t.isna().any().any(), "no blank values")
    report(t.index.is_monotonic_increasing and t.index.is_unique, "dates in order, none repeated")
    report((t.index.dayofweek < 5).all(), "no weekend days")

    expected = market_days[market_days >= t.index[0]]
    missing = expected.difference(t.index)
    report(len(missing) == 0, f"no missing market days ({len(t)} days, {len(missing)} missing)")

    slack = 0.01  # allow a cent of rounding
    sane = ((t["low"] <= t[["open", "close"]].min(axis=1) + slack)
            & (t["high"] >= t[["open", "close"]].max(axis=1) - slack) & (t["low"] > 0))
    report(sane.all(), "open and close sit between each day's low and high")

    move = t["close"].pct_change()
    print(f"  INFO  biggest one-day move: {move[move.abs().idxmax()]:+.1%} on {move.abs().idxmax():%Y-%m-%d}")


if __name__ == "__main__":
    days = pd.read_csv(DATA / f"{BENCHMARK}.csv", index_col="date", parse_dates=True).index
    for name in STOCKS:
        check(name, days)
    print()
    print(f"{problems} checks FAILED." if problems else "All checks passed.")
    sys.exit(bool(problems))
