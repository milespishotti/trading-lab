"""Download daily prices for the S&P 100 of January 2010. Takes about two minutes.

This is separate from download.py because it fetches about 90 files that only step 7 needs.
"""
import time

import pandas as pd

from download import fetch, to_table
from settings import BENCHMARK, JUMP_DATA, JUMP_LIST, JUMP_START

# Yahoo counts Xerox's Conduent spin-off twice, once as a split and once as a dividend, which
# would add about 15% to anyone who owned it that day. This takes the dividend back out.
COUNTED_TWICE = {"XRX": "2017-01-03"}


def fix_double_count(table, day):
    scale = table["adj_close"] / table["close"]
    before = table["date"] < day
    table.loc[before, "adj_close"] *= scale[~before].iloc[0] / scale[before].iloc[-1]


def main():
    JUMP_DATA.mkdir(parents=True, exist_ok=True)
    listed = pd.read_csv(JUMP_LIST, keep_default_na=False)
    found = listed[listed["prices"] == "yes"]
    wanted = [(BENCHMARK, "", ""), *found[["yahoo", "from", "until"]].itertuples(index=False, name=None)]
    for number, (ticker, start, until) in enumerate(wanted, 1):
        table = to_table(ticker, fetch(ticker, JUMP_START), JUMP_START)
        table = table[(table["date"] >= start) & (table["date"] <= (until or "9999"))]
        if ticker in COUNTED_TWICE:
            fix_double_count(table, COUNTED_TWICE[ticker])
        table.to_csv(JUMP_DATA / f"{ticker}.csv", index=False)
        print(f"{number:3} of {len(wanted)}  {ticker:5} {len(table):5} days, {table['date'].iloc[0]} to "
              f"{table['date'].iloc[-1]}")
        time.sleep(1)  # be polite to a free service

    missing = listed.loc[listed["prices"] == "no", "ticker"]
    print(f"\n{found['ticker'].nunique()} of {listed['ticker'].nunique()} companies have prices.")
    print(f"No free prices for {len(missing)}: {', '.join(missing)}. {JUMP_LIST.name} says why.")


if __name__ == "__main__":
    main()
