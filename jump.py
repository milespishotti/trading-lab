"""Step 7a: pretend to follow the "big jump" rule. RULES.md has it in plain English."""
import numpy as np
import pandas as pd

from backtest import worst_drop
from sectors import per_year
from settings import (BENCHMARK, COST, DATA, JUMP, JUMP_DATA, JUMP_FIRST_BUY, JUMP_HOLD_DAYS, JUMP_LIST,
                      PLACES, RANDOM_TRIES, STOCKS)


def load(folder=JUMP_DATA, tickers=None):
    """Opening and closing prices with dividends counted: one row per day, one column per stock."""
    tickers = tickers or sorted(path.stem for path in folder.glob("*.csv"))
    opens, closes = {}, {}
    for ticker in tickers:
        table = pd.read_csv(folder / f"{ticker}.csv", index_col="date", parse_dates=True)
        opens[ticker] = table["open"] * table["adj_close"] / table["close"]
        closes[ticker] = table["adj_close"]
    days = closes[BENCHMARK].index  # SPY trades every market day
    return pd.DataFrame(opens).reindex(days), pd.DataFrame(closes).reindex(days)


def find_jumps(closes, jump=JUMP):
    """How far each stock beat SPY by each day, kept only where that was a big enough jump."""
    change = closes / closes.shift(1) - 1
    beat = change.drop(columns=BENCHMARK).sub(change[BENCHMARK], axis=0)
    return beat.where(beat >= jump)


def last_days(closes):
    """The row number of the last day each stock traded."""
    traded = closes.notna().to_numpy()
    return dict(zip(closes.columns, len(closes) - 1 - traded[::-1].argmax(axis=0)))


def follow(opens, closes, first, jump=JUMP, hold_days=JUMP_HOLD_DAYS, places=PLACES, cost=COST):
    """Walk through the days one at a time. Returns the daily value of $100, and every trade."""
    names = closes.columns
    jumps = find_jumps(closes, jump).reindex(columns=names).to_numpy()
    open_, close = opens.to_numpy(), closes.to_numpy()
    final = [last_days(closes)[name] for name in names]
    cash, owned, value, trades = 100.0, {}, [], []  # owned: stock number -> (shares, sell day, trade)

    for day in range(first, len(closes)):
        # The day before's jumps, biggest first, leaving out anything owned at that close.
        wanted = [s for s in np.argsort(-jumps[day - 1], kind="stable")
                  if jumps[day - 1, s] > 0 and s not in owned and np.isfinite(open_[day, s])]

        for stock in [s for s, (_, sell_day, _) in owned.items() if sell_day == day]:
            shares, _, trade = owned.pop(stock)
            cash += shares * open_[day, stock] * (1 - cost)
            trade.update(sell=day, gain=open_[day, stock] / open_[trade["buy"], stock] - 1)

        for stock in wanted[:places - len(owned)]:
            worth = cash + sum(shares * open_[day, s] for s, (shares, _, _) in owned.items())
            spend = min(worth / places, cash)
            cash -= spend
            trade = {"stock": names[stock], "buy": day, "sell": None, "gain": None}
            trades.append(trade)
            owned[stock] = (spend * (1 - cost) / open_[day, stock], day + hold_days, trade)

        value.append(cash + sum(shares * close[day, s] for s, (shares, _, _) in owned.items()))

        # Bought out or gone: sold at its last closing price. Not on the final day of the test.
        for stock in [s for s in owned if final[s] == day and day < len(closes) - 1]:
            shares, _, trade = owned.pop(stock)
            cash += shares * close[day, stock] * (1 - cost)
            trade.update(sell=day, gain=close[day, stock] / open_[trade["buy"], stock] - 1)

    return pd.Series(value, index=closes.index[first:]), pd.DataFrame(trades)


def hold(opens, closes, first, cost=COST):
    """Buy SPY at the first open and never sell."""
    return 100 * (1 - cost) * closes[BENCHMARK].iloc[first:] / opens[BENCHMARK].iloc[first]


def random_versions(buys, opens, closes, hold_days=JUMP_HOLD_DAYS, places=PLACES, cost=COST,
                    tries=RANDOM_TRIES, seed=1):
    """What $100 becomes when each purchase is a random stock from the list, on the same days.

    All the random versions are worked out side by side, one row for each.
    """
    random = np.random.default_rng(seed)
    stocks = closes.columns.drop(BENCHMARK)
    open_, close = opens[stocks].to_numpy(), closes[stocks].to_numpy()
    final = np.array([last_days(closes[stocks])[name] for name in stocks])
    end, rows = len(closes) - 1, np.arange(tries)
    cash, owned = np.full(tries, 100.0), []  # owned: [stock numbers, shares, sell day]
    buys = np.asarray(buys)

    def worth_at_open(day):
        # A stock that has stopped trading was already turned into cash, so its shares are 0.
        return cash + sum(shares * np.nan_to_num(open_[day, stock]) for stock, shares, _ in owned)

    for day in range(buys.min(), end + 1):
        for lot in [lot for lot in owned if lot[2] == day]:
            cash += lot[1] * np.nan_to_num(open_[day, lot[0]]) * (1 - cost)
            owned.remove(lot)
        for _ in range((buys == day).sum()):
            allowed = np.tile(np.isfinite(open_[day]), (tries, 1))
            for stock, shares, _ in owned:
                allowed[rows[shares > 0], stock[shares > 0]] = False
            pick = np.where(allowed, random.random(allowed.shape), -1).argmax(axis=1)
            spend = np.minimum(worth_at_open(day) / places, cash)
            cash = cash - spend
            owned.append([pick, spend * (1 - cost) / open_[day, pick], day + hold_days])
        if day < end:
            for lot in owned:
                gone = (final[lot[0]] == day) & (lot[1] > 0)
                if gone.any():
                    cash[gone] += lot[1][gone] * close[day, lot[0][gone]] * (1 - cost)
                    lot[1] = np.where(gone, 0, lot[1])
    return cash + sum(shares * np.nan_to_num(close[end, stock]) for stock, shares, _ in owned)


def first_buy(closes):
    return closes.index.get_loc(pd.Timestamp(JUMP_FIRST_BUY))


def main():
    opens, closes = load()
    first = first_buy(closes)
    print(f"Buy a stock that beat {BENCHMARK} by {JUMP:.0%} in a day, sell {JUMP_HOLD_DAYS} trading days later.")
    listed = pd.read_csv(JUMP_LIST)
    print(f"{listed.loc[listed['prices'] == 'yes', 'ticker'].nunique()} of the {listed['ticker'].nunique()} companies "
          f"on the list have prices. {closes.index[first]:%Y-%m-%d} to {closes.index[-1]:%Y-%m-%d}.\n")

    for title, cost in ((f"After costs of {COST:.1%} per buy or sell", COST), ("Before costs", 0)):
        rule, trades = follow(opens, closes, first, cost=cost)
        spy = hold(opens, closes, first, cost)
        luck = random_versions(trades["buy"], opens, closes, cost=cost)
        print(title)
        print(f"  {'':22}{'$100 became':>12}{'per year':>10}{'worst drop':>12}")
        for name, value in (("Rule", rule), ("SPY", spy)):
            print(f"  {name:22}{value.iloc[-1]:>12,.2f}{per_year(value):>10.1%}{worst_drop(value):>12.1%}")
        print(f"  {'Middle random version':22}{np.median(luck):>12,.2f}")
        low, high = np.percentile(luck, [5, 95])
        print(f"  9 in 10 random versions ended between ${low:,.2f} and ${high:,.2f}")
        print(f"  The rule beat {(luck < rule.iloc[-1]).mean():.1%} of {len(luck):,} random versions\n")
    print("The bar set in advance was 98.75%, after costs.\n")

    jumps = find_jumps(closes).iloc[first - 1:-1].notna().sum().sum()
    done = trades.dropna(subset="gain")
    lengths = trades["sell"].fillna(len(closes)) - trades["buy"]
    after = opens.shift(-JUMP_HOLD_DAYS).iloc[first:] / opens.iloc[first:] - 1
    print(f"{jumps} jumps, {len(trades)} trades. On an average day it owned {lengths.sum() / len(rule):.1f} "
          f"of {PLACES} places.")
    print(f"Average gain per finished trade before costs: {done['gain'].mean():.2%}. "
          f"Made money: {(done['gain'] > 0).mean():.0%}.")
    print(f"Average over any {JUMP_HOLD_DAYS} trading days: "
          f"{np.nanmean(after.drop(columns=BENCHMARK).to_numpy()):.2%} for stocks on the list, "
          f"{after[BENCHMARK].mean():.2%} for {BENCHMARK}.")

    print("\nTrades by year of purchase, average gain before costs")
    years = closes.index[done["buy"].astype(int)].year
    for year, gains in done["gain"].groupby(years):
        print(f"  {year}  {len(gains):>3} trades  {gains.mean():>+7.1%}")

    print("\nBest and worst trades before costs")
    ranked = done.astype({"gain": float}).sort_values("gain", ascending=False)
    for _, trade in pd.concat([ranked.head(3), ranked.tail(3)]).iterrows():
        print(f"  {trade['stock']:6} bought {closes.index[trade['buy']]:%Y-%m-%d}  {trade['gain']:+.1%}")

    opens, closes = load(DATA, list(STOCKS))
    rule, trades = follow(opens, closes, 2)
    spy = hold(opens, closes, 2)
    print(f"\nSide note that does not count: our own {len(STOCKS) - 1} stocks since {rule.index[0]:%Y-%m-%d}")
    print(f"  Rule ${rule.iloc[-1]:,.0f}, SPY ${spy.iloc[-1]:,.0f}, {len(trades)} trades.")


if __name__ == "__main__":
    main()
