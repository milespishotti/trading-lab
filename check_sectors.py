"""Step 4c: try to catch the sector test cheating or doing its sums wrong."""
import sys

import numpy as np
import pandas as pd

from sectors import decide, load, run, simulate
from settings import BENCHMARK, COST, LOOKBACK_MONTHS, SECTOR_DATA, SECTORS, TOP

problems = 0


def report(ok, message):
    global problems
    problems += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {message}")


def worked_example():
    """Two made-up funds, owning the one that rose most over the past month."""
    print("Made-up prices, worked out by hand")
    days = pd.to_datetime(["2023-01-31", "2023-02-01", "2023-02-28", "2023-03-01",
                           "2023-03-31", "2023-04-03", "2023-04-04"])
    opens = pd.DataFrame({"A": [10, 10, 12, 10, 11, 20, 50.0], "B": [10, 10, 11, 11, 20, 24, 26.0]}, index=days)
    closes = pd.DataFrame({"A": [10, 11, 12, 15, 10, 40, 99.0], "B": [10, 10, 11, 12, 22, 25, 30.0]}, index=days)
    picks = decide(closes, top=1, months=1)
    # February: A rose 20% and B rose 10%, so own A from March 1. March: A fell and B
    # doubled, so own B from April 3. April is not over, so it is not ranked.
    report(picks.index.equals(pd.to_datetime(["2023-03-01", "2023-04-03"])), "trades on the first day of each month")
    report(picks["A"].tolist() == [1, 0] and picks["B"].tolist() == [0, 1], "picks the fund that rose most")
    # With a 10% cost: $100 buys $90 of A at $10, which is 9 shares. They open at $20 on
    # April 3, worth $180. Selling costs $18 and buying B costs $18, leaving $144, or 6
    # shares at $24. B ends at $30, so 6 x $30 = $180.
    value = simulate(picks, opens, closes, cost=0.10)
    report(np.isclose(value.iloc[-1], 180), f"$100 becomes $180 after costs (got ${value.iloc[-1]:.2f})")


    # Now own both funds equally, so nothing is swapped, only trimmed. $100 buys $45 of
    # each. A doubles to $90 while B stays at $45, so $22.50 of A is sold and $22.50 of
    # B is bought to make them equal. That costs $4.50, and $135 less $4.50 is $130.50.
    days = days[[0, 1, 3]]
    prices = pd.DataFrame({"A": [10, 10, 20.0], "B": [10, 10, 10.0]}, index=days)
    both = pd.DataFrame(0.5, index=days[1:], columns=["A", "B"])
    value = simulate(both, prices, prices, cost=0.10)
    report(np.isclose(value.iloc[-1], 130.50), f"trimming costs money too: $130.50 (got ${value.iloc[-1]:.2f})")


def right_prices(opens, closes):
    """Compare what the test uses with the downloaded files, dividends included."""
    same = True
    for ticker in [BENCHMARK, *SECTORS]:
        table = pd.read_csv(SECTOR_DATA / f"{ticker}.csv", index_col="date", parse_dates=True)
        own = closes[ticker].dropna()
        same = same and np.allclose(own, table["adj_close"])
        same = same and np.allclose(opens[ticker].dropna() / own, table["open"] / table["close"])
    report(same, "prices match the downloaded files, with dividends counted for every fund")


def right_picks(closes, picks):
    """Work out every decision a second way, by looking up two dates on the calendar."""
    same = True
    for day in picks.index:
        this_month = day.replace(day=1)
        year_ago = this_month - pd.DateOffset(months=LOOKBACK_MONTHS)
        now = closes[closes.index < this_month].tail(1)
        then = closes[closes.index < year_ago].tail(1)
        if then.empty:  # decided before there was a year of prices to look back on
            same = False
            continue
        best = (now.iloc[0] / then.iloc[0]).nlargest(TOP).index
        same = same and set(best) == set(picks.columns[picks.loc[day] > 0])
    report(same, f"all {len(picks)} decisions match a second way of working them out")


def real_prices():
    print("Real prices")
    opens, closes = load()
    funds = list(SECTORS)
    picks = decide(closes[funds])
    value = simulate(picks, opens, closes)
    right_prices(opens, closes)
    right_picks(closes[funds], picks)

    # Make up a different future for each fund, starting on a trading day or in the middle
    # of a month. Anything decided or earned before that day must stay the same. The
    # decision for the first fake day counts too: it was made the evening before.
    random = np.random.default_rng(1)
    starts = [closes.index.get_loc(day) for day in picks.index[np.linspace(1, len(picks) - 1, 20).astype(int)]]
    same = True
    for start in [*starts, *(s - 10 for s in starts), len(closes) - 1]:
        first_fake = closes.index[start]
        change = random.uniform(0.1, 10, len(closes.columns))
        fake_opens, fake_closes = opens.copy(), closes.copy()
        fake_opens.iloc[start:] *= change
        fake_closes.iloc[start:] *= change
        fake_picks = decide(fake_closes[funds])
        fake_value = simulate(fake_picks, fake_opens, fake_closes)
        same = same and fake_picks[:first_fake].equals(picks[:first_fake])
        same = same and np.allclose(fake_value[fake_value.index < first_fake], value[value.index < first_fake])
    report(same, "changing future prices does not change past decisions")

    report(((picks > 0).sum(axis=1) == TOP).all() and np.allclose(picks.sum(axis=1), 1),
           f"always owns exactly {TOP} funds, with all the money")
    months = picks.index.to_period("M")
    report(len(months) == len(pd.period_range(months[0], months[-1], freq="M")), "decides once every month, none skipped")

    values, _ = run()
    first = picks.index[0]
    report(np.isclose(values["SPY"].iloc[-1],
                      100 * (1 - COST) * closes[BENCHMARK].iloc[-1] / opens[BENCHMARK][first]),
           "holding SPY equals last price divided by first price, less one cost")
    equal = pd.DataFrame(1 / len(funds), index=picks.index, columns=funds)
    report(np.allclose(values["Rule"], value) and np.allclose(values["All ten"], simulate(equal, opens, closes)),
           "the reported results use these same picks, prices and costs")
    report(all(v.index.equals(values["Rule"].index) for v in values.values()), "all three cover the same days")
    report(simulate(picks, opens, closes, cost=0).iloc[-1] > value.iloc[-1], "trading costs lower the result")


if __name__ == "__main__":
    worked_example()
    real_prices()
    print()
    print(f"{problems} checks FAILED." if problems else "All checks passed.")
    sys.exit(bool(problems))
