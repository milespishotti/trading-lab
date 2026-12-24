"""Step 2a: pretend to follow the 200-day average rule and compare it with buy and hold."""
import pandas as pd

from settings import AVERAGE_DAYS, COST, CRASH, DATA, STOCKS


def load(ticker):
    return pd.read_csv(DATA / f"{ticker}.csv", index_col="date", parse_dates=True)


def rule(table, days=AVERAGE_DAYS):
    """True on each day the rule owns the stock, False on each day it sits in cash.

    The rule can only see a closing price after the market has closed, so
    shift(1) makes today's decision depend on yesterday's close, not today's.
    The first days are dropped because they have no average yet.
    """
    above = table["close"] > table["close"].rolling(days).mean()
    return above.shift(1).iloc[days:].astype(bool)


def simulate(table, holding, cost=COST):
    """What $100 becomes. Every trade happens at the day's opening price."""
    # Scale the open the way adj_close is scaled, so dividends count as earnings.
    close = table["adj_close"]
    open_ = table["open"] * close / table["close"]
    overnight = (open_ / close.shift(1)).loc[holding.index]
    daytime = (close / open_).loc[holding.index]

    held_before = holding.shift(1, fill_value=False)  # everyone starts in cash
    growth = (overnight.where(held_before, 1)      # overnight, you own what you had yesterday
              * daytime.where(holding, 1)          # after the open, you own what the rule says
              * (1 - cost * (holding != held_before)))
    return 100 * growth.cumprod()


def run(ticker):
    """The rule and buy and hold, over exactly the same days."""
    table = load(ticker)
    holding = rule(table)
    always = pd.Series(True, index=holding.index)
    return simulate(table, holding), simulate(table, always), holding


def worst_drop(value):
    """The biggest fall from a high point to a later low point."""
    return (value / value.cummax() - 1).min()


def crashes(value, size):
    """Each fall of at least `size`: the high, the low, and the day the high was regained."""
    drop = value / value.cummax() - 1
    for _, spell in drop.groupby((drop == 0).cumsum()):
        if spell.min() <= -size:
            later = value.index[value.index > spell.index[-1]]
            yield spell.index[0], spell.idxmin(), later[0] if len(later) else None


def main():
    print(f"What $100 became. Rule: own it while it closes above its {AVERAGE_DAYS}-day average.")
    print(f"Each buy or sell costs {COST:.1%}. Cash earns nothing.\n")
    print(f"{'':6}{'from':12}{'RULE':>8}{'HOLD':>8}   {'worst drop':^17}{'trades':>9}{'time owned':>12}")
    print(f"{'':34}   {'rule':>8}{'hold':>8}")
    for ticker in STOCKS:
        followed, held, holding = run(ticker)
        trades = (holding != holding.shift(1, fill_value=False)).sum()
        print(f"{ticker:6}{held.index[0]:%Y-%m-%d}  {followed.iloc[-1]:>8,.0f}{held.iloc[-1]:>8,.0f}   "
              f"{worst_drop(followed):>8.0%}{worst_drop(held):>8.0%}{trades:>9}{holding.mean():>12.0%}")

    for ticker, size in CRASH.items():
        followed, held, _ = run(ticker)
        print(f"\n{ticker} crashes (falls of {size:.0%} or more)")
        print(f"{'':28}{'high to low':^17}{'high to recovery':^20}")
        print(f"{'high':12}{'low':12}{'':4}{'rule':>8}{'hold':>8}{'rule':>10}{'hold':>8}   recovered")
        for high, low, back in crashes(held, size):
            def change(value, end):
                return value[end] / value[high] - 1
            after = (f"{change(followed, back):>+10.0%}{change(held, back):>+8.0%}   {back:%Y-%m-%d}"
                     if back is not None else f"{'':18}   not yet")
            print(f"{high:%Y-%m-%d}  {low:%Y-%m-%d}  {'':4}"
                  f"{change(followed, low):>+8.0%}{change(held, low):>+8.0%}{after}")


if __name__ == "__main__":
    main()
