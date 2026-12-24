"""Download daily prices from Yahoo Finance, one CSV file per stock or fund."""
import json
import time
import urllib.request

import pandas as pd

from settings import (BENCHMARK, DATA, DIP_DATA, DIP_START, FIRST_REAL_DAY, SECTOR_DATA, SECTOR_START,
                      SECTORS, START, STOCKS)

NEW_YORK = "America/New_York"


def fetch(ticker, start):
    start = int(pd.Timestamp(start, tz=NEW_YORK).timestamp())
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
        f"?period1={start}&period2={int(time.time())}&interval=1d"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["chart"]["result"][0]


def to_table(ticker, result, start, before=None):
    dates = pd.to_datetime(result["timestamp"], unit="s", utc=True)
    table = pd.DataFrame(result["indicators"]["quote"][0])
    table["adj_close"] = result["indicators"]["adjclose"][0]["adjclose"]
    table.insert(0, "date", dates.tz_convert(NEW_YORK).strftime("%Y-%m-%d"))
    table = table[["date", "open", "high", "low", "close", "adj_close", "volume"]]

    # Today's price is still moving, so keep finished days only. trade.py runs after the
    # market has closed, so it passes its own `before` to keep today as well.
    before = before or pd.Timestamp.now(tz=NEW_YORK).strftime("%Y-%m-%d")
    first = FIRST_REAL_DAY.get(ticker, start)
    return table[(table["date"] >= first) & (table["date"] < before)]


def save_all(tickers, start, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for ticker in tickers:
        table = to_table(ticker, fetch(ticker, start), start)
        table.to_csv(folder / f"{ticker}.csv", index=False)
        print(f"{ticker:5} {len(table):5} days, {table['date'].iloc[0]} to "
              f"{table['date'].iloc[-1]}, last close ${table['close'].iloc[-1]:,.2f}")
        time.sleep(1)  # be polite to a free service


def main():
    save_all(STOCKS, START, DATA)
    print("\nSector funds")
    save_all([BENCHMARK, *SECTORS], SECTOR_START, SECTOR_DATA)
    print("\nSPY since it began")
    save_all([BENCHMARK], DIP_START, DIP_DATA)


if __name__ == "__main__":
    main()
