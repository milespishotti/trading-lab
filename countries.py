"""Step 8a: the "ride the strongest" rule again, on country funds. RULES.md has it in plain English.

The rule itself is imported from sectors.py, so it is exactly the one tested in step 4.
"""
import numpy as np
import pandas as pd

from backtest import crashes, worst_drop
from sectors import BIG_CRASH, decide, per_year, simulate
from settings import (BENCHMARK, COST, COUNTRIES, COUNTRY_DATA, LOOKBACK_MONTHS, RANDOM_TRIES, SECTOR_START,
                      TOP)

BAR = 0.99  # the share of random versions to beat, set in advance in RULES.md


def load(column="adj_close"):
    """Opening and closing prices, one column per fund, scaled so dividends count as earnings."""
    opens, closes = {}, {}
    for ticker in [BENCHMARK, *COUNTRIES]:
        table = pd.read_csv(COUNTRY_DATA / f"{ticker}.csv", index_col="date", parse_dates=True)
        closes[ticker] = table[column]
        opens[ticker] = table["open"] * table[column] / table["close"]
    return pd.DataFrame(opens), pd.DataFrame(closes)


def run(opens, closes, cost=COST):
    """The rule, all 17 funds held equally, and SPY, over exactly the same days."""
    funds = list(COUNTRIES)
    picks = decide(closes[funds])
    equal = pd.DataFrame(1 / len(funds), index=picks.index, columns=funds)
    hold = pd.DataFrame(1.0, index=picks.index[:1], columns=[BENCHMARK])  # one purchase, then nothing
    return {
        "Rule": simulate(picks, opens, closes, cost),
        "All 17": simulate(equal, opens, closes, cost),
        "SPY": simulate(hold, opens, closes, cost),
    }, picks


def count_swaps(picks):
    """How many new funds the rule bought in each month. The first month counts as none."""
    owned = picks > 0
    new = (owned & ~owned.shift(1, fill_value=False)).sum(axis=1)
    new.iloc[0] = 0
    return new.to_numpy()


def random_versions(picks, opens, closes, swaps=None, cost=COST, tries=RANDOM_TRIES, seed=1):
    """Own three random funds, trading on the same days as the rule.

    With no `swaps`, every version picks three new funds each month. With `swaps`, it changes
    only that many, so it trades about as much as the rule. Returns what each version's $100
    became and its worst drop. All versions are worked out side by side, one row for each.
    """
    random = np.random.default_rng(seed)
    funds = picks.columns
    open_, close = opens[funds].to_numpy(), closes[funds].to_numpy()
    starts = closes.index.get_indexer(picks.index)
    ends = [*starts[1:], len(closes)]
    rows = np.arange(tries)[:, None]

    owned = np.zeros((tries, len(funds)), dtype=bool)
    money = np.zeros((tries, len(funds)))
    peak, drop = np.zeros(tries), np.zeros(tries)
    for month, (start, end) in enumerate(zip(starts, ends)):
        dice = random.random(owned.shape)
        if swaps is None or month == 0:
            owned = np.zeros_like(owned)
            owned[rows, dice.argsort(axis=1)[:, :TOP]] = True
        elif swaps[month]:
            out = np.where(owned, dice, 2).argsort(axis=1)[:, :swaps[month]]
            in_ = np.where(owned, 2, dice).argsort(axis=1)[:, :swaps[month]]
            owned[rows, out], owned[rows, in_] = False, True

        total = money.sum(axis=1, keepdims=True) if month else np.full((tries, 1), 100.0)
        target = owned / TOP
        traded = np.abs(target * total - money).sum(axis=1, keepdims=True)
        money = target * (total - cost * traded)

        values = close[start:end] / open_[start] @ money.T  # one row per day, one column per version
        peaks = np.maximum(np.maximum.accumulate(values), peak)
        drop = np.minimum(drop, (values / peaks - 1).min(axis=0))
        peak = peaks[-1]
        if end < len(closes):
            money = money * open_[end] / open_[start]
    return values[-1], drop


def main():
    opens, closes = load()
    values, picks = run(opens, closes)
    free, _ = run(opens, closes, cost=0)
    rule, spy = values["Rule"], values["SPY"]
    swaps = count_swaps(picks)
    print(f"Each month, own the {TOP} of {len(COUNTRIES)} country funds that rose most over {LOOKBACK_MONTHS} months.")
    print(f"{rule.index[0]:%Y-%m-%d} to {rule.index[-1]:%Y-%m-%d}. Each buy or sell costs {COST:.1%}.\n")
    print(f"{'':10}{'$100 became':>12}{'per year':>10}{'worst drop':>12}{'before costs':>14}")
    for name, value in values.items():
        print(f"{name:10}{value.iloc[-1]:>12,.0f}{per_year(value):>10.1%}{worst_drop(value):>12.1%}"
              f"{free[name].iloc[-1]:>14,.0f}")

    print(f"\n{RANDOM_TRIES:,} random versions of each kind, after costs. The bar set in advance was {BAR:.0%}.")
    print(f"{'':28}{'middle':>8}{'9 in 10 ended between':>24}{'rule beat':>11}{'as small a worst drop':>23}")
    for name, count in (("Three new funds a month", None), ("As many swaps as the rule", swaps)):
        money, drop = random_versions(picks, opens, closes, count)
        low, high = np.percentile(money, [5, 95])
        print(f"{name:28}{np.median(money):>8,.0f}{f'{low:,.0f} and {high:,.0f}':>24}"
              f"{(money < rule.iloc[-1]).mean():>11.1%}{(drop >= worst_drop(rule)).mean():>23.1%}")

    split = picks.index[picks.index > pd.Timestamp(SECTOR_START) + pd.DateOffset(months=LOOKBACK_MONTHS)][0]
    print(f"\nGrowth before and after {split:%Y-%m-%d}, when the sector test in step 4 began")
    print(f"{'':10}{'before':>10}{'after':>10}")
    for name, value in values.items():
        middle = value[value.index < split].iloc[-1]
        print(f"{name:10}{middle / 100 - 1:>10.0%}{value.iloc[-1] / middle - 1:>10.0%}")
    ahead = rule > values["All 17"]
    print(f"The rule was ahead of all 17 on {ahead.mean():.0%} of days, and ahead of SPY on {(rule > spy).mean():.0%}.")

    print(f"\nSPY falls of {BIG_CRASH:.0%} or more, and what each did between the same two days")
    print(f"{'high':12}{'low':12}" + "".join(f"{name:>10}" for name in values))
    for high, low, _ in crashes(spy, BIG_CRASH):
        print(f"{high:%Y-%m-%d}  {low:%Y-%m-%d}  "
              + "".join(f"{value[low] / value[high] - 1:>10.0%}" for value in values.values()))

    print("\nYear by year")
    print(f"{'':6}" + "".join(f"{name:>10}" for name in values))
    year_ends = pd.DataFrame(values).groupby(rule.index.year).last()
    yearly = year_ends / year_ends.shift(1).fillna(100) - 1
    for year, row in yearly.iterrows():
        print(f"{year:<6}" + "".join(f"{change:>10.0%}" for change in row))
    print(f"The rule beat all 17 in {(yearly['Rule'] > yearly['All 17']).sum()} of {len(yearly)} years, "
          f"and SPY in {(yearly['Rule'] > yearly['SPY']).sum()}.")

    owned = picks > 0
    print(f"\n{len(picks)} monthly decisions, {swaps.sum()} times a new fund was swapped in.")
    print("How often each fund was owned:")
    for ticker, often in owned.mean().sort_values(ascending=False, kind="stable").items():
        print(f"  {ticker}  {often:>4.0%}  {COUNTRIES[ticker]}")
    print(f"Owned now: {', '.join(COUNTRIES[t] for t in owned.columns[owned.iloc[-1]])}")

    yahoo, _ = run(*load("yahoo_adj_close"))
    print("\nWith Yahoo's extra dividends left in: "
          + ", ".join(f"{name} ${value.iloc[-1]:,.0f}" for name, value in yahoo.items()))


if __name__ == "__main__":
    main()
