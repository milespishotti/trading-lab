"""Download daily prices for the 17 country funds, for step 8. Takes about half a minute."""
import time

from download import fetch, to_table
from download_jump import fix_double_count
from settings import BENCHMARK, COUNTRIES, COUNTRY_DATA, COUNTRY_START

# Yahoo lists these dividends, but they were not really paid on these days. Most are copies of ones paid
# months earlier. They make the funds look better than they were, so this takes them back out. RULES.md says how we know.
COUNTED_TWICE = {
    "1998-12-22": ["EWO", "EWK", "EWL"],
    "2000-12-20": ["EWO", "EWQ", "EWI", "EWJ", "EWN", "EWP", "EWL", "EWD"],
    "2003-12-16": ["EWA", "EWK", "EWC", "EWQ", "EWH", "EWI", "EWM", "EWW", "EWN", "EWS", "EWD", "EWL", "EWU"],
}


def main():
    COUNTRY_DATA.mkdir(parents=True, exist_ok=True)
    for ticker in [BENCHMARK, *COUNTRIES]:
        table = to_table(ticker, fetch(ticker, COUNTRY_START), COUNTRY_START).reset_index(drop=True)
        table["yahoo_adj_close"] = table["adj_close"]  # kept, to show how much the repair matters
        days = [day for day, tickers in COUNTED_TWICE.items() if ticker in tickers]
        for day in days:
            fix_double_count(table, day)
        table.to_csv(COUNTRY_DATA / f"{ticker}.csv", index=False)
        print(f"{ticker:5} {len(table):5} days, {table['date'].iloc[0]} to {table['date'].iloc[-1]}, "
              f"{len(days)} extra dividends removed")
        time.sleep(1)  # be polite to a free service


if __name__ == "__main__":
    main()
