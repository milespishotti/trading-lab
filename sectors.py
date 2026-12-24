"""Step 4a: pretend to follow the "ride the strongest" rule. RULES.md has it in plain English."""
import numpy as np
import pandas as pd

from backtest import crashes, worst_drop
from settings import BENCHMARK, COST, LOOKBACK_MONTHS, SECTOR_DATA, SECTORS, TOP

BIG_CRASH = 0.20  # how far SPY has to fall from its high to be listed as a crash


def load():
    """Opening and closing prices, one column per fund, scaled so dividends count as earnings."""
    opens, closes = {}, {}
    for ticker in [BENCHMARK, *SECTORS]:
        table = pd.read_csv(SECTOR_DATA / f"{ticker}.csv", index_col="date", parse_dates=True)
        closes[ticker] = table["adj_close"]
        opens[ticker] = table["open"] * table["adj_close"] / table["close"]
    return pd.DataFrame(opens), pd.DataFrame(closes)


def decide(closes, top=TOP, months=LOOKBACK_MONTHS):
    """The share of the money each fund should get, one row per trading day that starts a month.

    The ranking uses the last close of the month before, so it is known before the
    trade is made. A month that is still going on has no last close yet, so it is
    never ranked.
    """
    month = closes.index.to_period("M")
    new_month = month[1:] != month[:-1]
    last_days, first_days = closes.index[:-1][new_month], closes.index[1:][new_month]

    month_ends = closes.loc[last_days]
    rise = (month_ends / month_ends.shift(months) - 1).set_axis(first_days)
    rise = rise.dropna()  # wait until every fund has enough history
    return (rise.rank(axis=1, ascending=False, method="first") <= top) / top


def simulate(shares, opens, closes, cost=COST):
    """What $100 becomes. On each day listed in `shares`, trade at the open to match that row."""
    days = closes.index[closes.index >= shares.index[0]]
    funds = shares.columns
    overnight = (opens[funds] / closes[funds].shift(1)).loc[days].to_numpy()
    daytime = (closes[funds] / opens[funds]).loc[days].to_numpy()
    trades = dict(zip(days.get_indexer(shares.index), shares.to_numpy()))

    cash, owned, value = 100.0, np.zeros(len(funds)), []
    for i in range(len(days)):
        if i > 0:
            owned = owned * overnight[i]
        if i in trades:
            total = cash + owned.sum()
            traded = np.abs(trades[i] * total - owned).sum()  # dollars sold plus dollars bought
            cash, owned = 0.0, trades[i] * (total - cost * traded)
        owned = owned * daytime[i]
        value.append(owned.sum())
    return pd.Series(value, index=days)


def run(funds=tuple(SECTORS), top=TOP, months=LOOKBACK_MONTHS, cost=COST):
    """The rule, SPY, and all the funds held equally, over exactly the same days."""
    opens, closes = load()
    funds = list(funds)
    picks = decide(closes[funds], top, months)
    equal = pd.DataFrame(1 / len(funds), index=picks.index, columns=funds)
    hold = pd.DataFrame(1.0, index=picks.index[:1], columns=[BENCHMARK])  # one purchase, then nothing
    return {
        "Rule": simulate(picks, opens, closes, cost),
        "SPY": simulate(hold, opens, closes, cost),
        "All ten": simulate(equal, opens, closes, cost),
    }, picks


def per_year(value):
    """The steady yearly growth that would turn $100 into the final amount."""
    years = (value.index[-1] - value.index[0]).days / 365.25
    return (value.iloc[-1] / 100) ** (1 / years) - 1


def main():
    values, picks = run()
    rule, spy = values["Rule"], values["SPY"]
    print(f"Each month, own the {TOP} of {len(SECTORS)} sector funds that rose most over {LOOKBACK_MONTHS} months.")
    print(f"{rule.index[0]:%Y-%m-%d} to {rule.index[-1]:%Y-%m-%d}. Each buy or sell costs {COST:.1%}.\n")
    print(f"{'':10}{'$100 became':>12}{'per year':>10}{'worst drop':>12}")
    for name, value in values.items():
        print(f"{name:10}{value.iloc[-1]:>12,.0f}{per_year(value):>10.1%}{worst_drop(value):>12.1%}")

    print(f"\nSPY falls of {BIG_CRASH:.0%} or more, and what each did between the same two days")
    print(f"{'high':12}{'low':12}" + "".join(f"{name:>10}" for name in values))
    for high, low, _ in crashes(spy, BIG_CRASH):
        print(f"{high:%Y-%m-%d}  {low:%Y-%m-%d}  "
              + "".join(f"{value[low] / value[high] - 1:>10.0%}" for value in values.values()))

    print("\nYear by year")
    print(f"{'':6}" + "".join(f"{name:>10}" for name in values))
    ends = pd.DataFrame(values).groupby(rule.index.year).last()
    yearly = ends / ends.shift(1).fillna(100) - 1
    for year, row in yearly.iterrows():
        print(f"{year:<6}" + "".join(f"{change:>10.0%}" for change in row))
    print(f"The rule beat SPY in {(yearly['Rule'] > yearly['SPY']).sum()} of {len(yearly)} years.")

    owned = picks > 0
    swaps = (owned & ~owned.shift(1, fill_value=False)).iloc[1:].sum().sum()
    print(f"\n{len(picks)} monthly decisions, {swaps} times a new fund was swapped in.")
    print("How often each fund was owned:")
    for ticker, often in owned.mean().sort_values(ascending=False).items():
        print(f"  {ticker}  {often:>4.0%}  {SECTORS[ticker]}")
    print(f"Owned now: {', '.join(owned.columns[owned.iloc[-1]])}")


if __name__ == "__main__":
    main()
