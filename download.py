"""Step 1a: download daily prices from Yahoo Finance, one CSV file per stock."""
import json
import time
import urllib.request

import pandas as pd

from settings import DATA, FIRST_REAL_DAY, START, STOCKS

NEW_YORK = "America/New_York"


def fetch(ticker):
    start = int(pd.Timestamp(START, tz=NEW_YORK).timestamp())
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
        f"?period1={start}&period2={int(time.time())}&interval=1d"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["chart"]["result"][0]


def to_table(ticker, result):
    dates = pd.to_datetime(result["timestamp"], unit="s", utc=True)
    table = pd.DataFrame(result["indicators"]["quote"][0])
    table["adj_close"] = result["indicators"]["adjclose"][0]["adjclose"]
    table.insert(0, "date", dates.tz_convert(NEW_YORK).strftime("%Y-%m-%d"))
    table = table[["date", "open", "high", "low", "close", "adj_close", "volume"]]

    # Today's price is still moving, so keep finished days only.
    today = pd.Timestamp.now(tz=NEW_YORK).strftime("%Y-%m-%d")
    first = FIRST_REAL_DAY.get(ticker, START)
    return table[(table["date"] >= first) & (table["date"] < today)]


def main():
    DATA.mkdir(exist_ok=True)
    for ticker in STOCKS:
        table = to_table(ticker, fetch(ticker))
        table.to_csv(DATA / f"{ticker}.csv", index=False)
        print(f"{ticker:5} {len(table):5} days, {table['date'].iloc[0]} to "
              f"{table['date'].iloc[-1]}, last close ${table['close'].iloc[-1]:,.2f}")
        time.sleep(1)  # be polite to a free service


if __name__ == "__main__":
    main()
