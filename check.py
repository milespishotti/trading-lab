"""Step 1c: check the downloaded prices, and compare them with a second source (Nasdaq) if it answers."""
import json
import sys
import urllib.request

import pandas as pd

from settings import BENCHMARK, DATA, STOCKS

problems = 0
nasdaq_error = None  # set once Nasdaq fails, so we only wait for it once


def report(ok, message):
    global problems
    problems += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {message}")


def nasdaq_closes(ticker, first, last):
    kind = "etf" if ticker == "SPY" else "stocks"
    url = (f"https://api.nasdaq.com/api/quote/{ticker}/historical?assetclass={kind}"
           f"&fromdate={first}&todate={last}&limit=9999")
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as r:
        rows = json.load(r)["data"]["tradesTable"]["rows"]
    return pd.Series({pd.to_datetime(row["date"], format="%m/%d/%Y"):
                      float(row["close"].replace("$", "").replace(",", "")) for row in rows})


def compare_with_nasdaq(ticker, closes):
    global nasdaq_error
    if nasdaq_error is None:
        try:
            other = nasdaq_closes(ticker, f"{closes.index[0]:%Y-%m-%d}", f"{closes.index[-1]:%Y-%m-%d}")
        except OSError as error:  # no connection, timed out or refused
            nasdaq_error = error
    if nasdaq_error is not None:
        print("  SKIP  could not reach Nasdaq, so NOT compared with a second source")
        return
    both = pd.concat([closes, other], axis=1, join="inner", keys=["yahoo", "nasdaq"])
    gap = (both["yahoo"] / both["nasdaq"] - 1).abs().max()
    report(len(both) >= 80 and gap < 0.005,
           f"matches Nasdaq on {len(both)} recent days (biggest gap {gap:.3%})")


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

    compare_with_nasdaq(ticker, t["close"].tail(90))

    move = t["close"].pct_change()
    print(f"  INFO  biggest one-day move: {move[move.abs().idxmax()]:+.1%} on {move.abs().idxmax():%Y-%m-%d}")


if __name__ == "__main__":
    days = pd.read_csv(DATA / f"{BENCHMARK}.csv", index_col="date", parse_dates=True).index
    for name in STOCKS:
        check(name, days)
    print()
    if nasdaq_error is not None:
        print(f"SKIPPED the Nasdaq comparison ({nasdaq_error}).")
    print(f"{problems} checks FAILED." if problems else "Every check that ran passed.")
    sys.exit(bool(problems))
