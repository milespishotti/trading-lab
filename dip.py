"""Step 6a: pretend to follow the "buy the dip" rule. RULES.md has it in plain English."""
import numpy as np
import pandas as pd

from backtest import worst_drop
from sectors import per_year
from settings import BENCHMARK, COST, DIP_DATA, DOWN_DAYS, HOLD_DAYS, RANDOM_TRIES


def load():
    """SPY's opening and closing prices with dividends counted, and the plain quoted close."""
    table = pd.read_csv(DIP_DATA / f"{BENCHMARK}.csv", index_col="date", parse_dates=True)
    scale = table["adj_close"] / table["close"]
    return pd.DataFrame({"open": table["open"] * scale, "close": table["adj_close"], "quoted": table["close"]})


def find_trades(quoted, down_days=DOWN_DAYS, hold_days=HOLD_DAYS):
    """Every (buy, sell) pair, as row numbers. Both happen at that day's open.

    The last trade may have a sell day that has not happened yet.
    """
    lower = (quoted.diff() < 0).to_numpy()
    trades, today = [], down_days
    while today < len(quoted) - 1:  # a signal on the very last day has no next open yet
        if lower[today - down_days + 1:today + 1].all():
            buy = today + 1
            trades.append((buy, buy + hold_days))
            today = buy + hold_days  # look again at the close of the day it sells
        else:
            today += 1
    return trades


def simulate(trades, prices, first, cost=COST):
    """What $100 becomes, day by day, starting at row `first`."""
    opens, closes = prices["open"].to_numpy(), prices["close"].to_numpy()
    buys, sells = {b for b, _ in trades}, {s for _, s in trades}
    cash, shares, value = 100.0, 0.0, []
    for day in range(first, len(prices)):
        if day in sells:
            cash, shares = shares * opens[day] * (1 - cost), 0.0
        if day in buys:
            cash, shares = 0.0, cash * (1 - cost) / opens[day]
        value.append(cash + shares * closes[day])
    return pd.Series(value, index=prices.index[first:])


def random_trades(count, first, days, random, hold_days=HOLD_DAYS):
    """`count` buy days picked at random, never overlapping, and all sold by the last day.

    Like the rule, it cannot buy again until the day after it sold.
    """
    spare = days - first - count * hold_days  # days left over once every trade has its own
    return first + np.sort(random.choice(spare, count, replace=False)) + np.arange(count) * hold_days


def random_results(count, prices, first, cost=COST, tries=RANDOM_TRIES):
    """What $100 becomes in each random version."""
    random = np.random.default_rng(1)
    opens = prices["open"].to_numpy()
    results = []
    for _ in range(tries):
        buys = random_trades(count, first, len(prices), random)
        results.append(100 * np.prod(opens[buys + HOLD_DAYS] / opens[buys]) * (1 - cost) ** (2 * count))
    return np.array(results)


def run(cost=COST):
    prices = load()
    first = DOWN_DAYS + 1  # the first open that could follow three lower closes
    trades = find_trades(prices["quoted"])
    return {
        "Rule": simulate(trades, prices, first, cost),
        "SPY": simulate([(first, len(prices))], prices, first, cost),  # one purchase, never sold
    }, trades, random_results(len(trades), prices, first, cost)


def trade_gains(trades, prices):
    """How much SPY rose in each finished trade, before costs."""
    opens = prices["open"].to_numpy()
    return pd.Series({prices.index[b]: opens[s] / opens[b] - 1 for b, s in trades if s < len(prices)})


def main():
    prices = load()
    values, trades, luck = run()
    rule = values["Rule"]
    print(f"Buy {BENCHMARK} after {DOWN_DAYS} lower closes in a row, sell {HOLD_DAYS} trading days later.")
    print(f"{rule.index[0]:%Y-%m-%d} to {rule.index[-1]:%Y-%m-%d}.\n")

    for title, cost in ((f"After costs of {COST:.1%} per buy or sell", COST), ("Before costs", 0)):
        values, _, luck = run(cost)
        print(title)
        print(f"  {'':22}{'$100 became':>12}{'per year':>10}{'worst drop':>12}")
        for name, value in values.items():
            print(f"  {name:22}{value.iloc[-1]:>12,.2f}{per_year(value):>10.1%}{worst_drop(value):>12.1%}")
        print(f"  {'Middle random version':22}{np.median(luck):>12,.2f}")
        low, high = np.percentile(luck, [5, 95])
        print(f"  9 in 10 random versions ended between ${low:,.2f} and ${high:,.2f}\n")
        beaten = (luck < values["Rule"].iloc[-1]).mean()
    print(f"The rule beat {beaten:.1%} of {len(luck):,} random versions. The bar set in advance was 98.3%.\n")

    gains = trade_gains(trades, prices)
    opens = prices["open"].iloc[DOWN_DAYS + 1:]
    usual = opens.shift(-HOLD_DAYS) / opens - 1
    owned = sum(min(s, len(prices)) - b for b, s in trades) / len(rule)
    print(f"{len(trades)} trades, {len(trades) / (len(rule) / 252):.0f} a year. It owned SPY {owned:.0%} of the time.")
    print(f"Average gain per trade before costs: {gains.mean():.3%}. Buying and selling costs {2 * COST:.1%}.")
    print(f"Average gain over any {HOLD_DAYS} trading days: {usual.mean():.3%}.")
    print(f"Trades that made money before costs: {(gains > 0).mean():.0%}. Any {HOLD_DAYS} days: "
          f"{(usual.dropna() > 0).mean():.0%}.")

    print("\nAverage gain per trade before costs, by period")
    for start, end in ((1993, 1999), (2000, 2009), (2010, 2019), (2020, 2026)):
        dip, other = (x[(x.index.year >= start) & (x.index.year <= end)] for x in (gains, usual))
        print(f"  {start}-{end}  after a dip {dip.mean():>7.3%}   any {HOLD_DAYS} days {other.mean():>7.3%}"
              f"   {len(dip):>3} trades")

    print("\nBest and worst trades before costs")
    for day, gain in pd.concat([gains.nlargest(3), gains.nsmallest(3)]).items():
        print(f"  bought {day:%Y-%m-%d}  {gain:+.1%}")


if __name__ == "__main__":
    main()
