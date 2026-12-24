"""Blind re-test of 'buy SPY after three lower closes, sell five trading days later'.
Written only from the rule in words and the price file."""
from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CSV = Path(__file__).resolve().parents[2] / "data" / "long" / "SPY.csv"
HOLD, FIRST, COST, N_RANDOM, SEED = 5, 4, 0.001, 10_000, 20261224
lines = []


def say(s=""):
    print(s)
    lines.append(s)


def find_trades(close):
    """(buy day, sell day) pairs; sell day None = still open at the end."""
    n, trades, t = len(close), [], 3
    while t + 1 < n:                       # t = a close at which we own nothing
        if close[t] < close[t-1] < close[t-2] < close[t-3]:
            b = t + 1
            if b + HOLD > n - 1:
                trades.append((b, None))
                break
            trades.append((b, b + HOLD))
            t = b + HOLD                   # sold at this open, so look at this close
        else:
            t += 1
    return trades


def equity(trades, tr_open, tr_close, cost):
    """Day-by-day value of $100 at each close, from day FIRST on."""
    out, cash, shares = [], 100.0, 0.0
    buys = {b for b, _ in trades}
    sells = {s for _, s in trades}
    for d in range(FIRST, len(tr_close)):
        if d in sells:
            cash, shares = shares * tr_open[d] * (1 - cost), 0.0
        if d in buys:
            cash, shares = 0.0, cash * (1 - cost) / tr_open[d]
        out.append(cash + shares * tr_close[d])
    return np.array(out)


def worst_drop(eq):
    path = np.r_[100.0, eq]
    return (path / np.maximum.accumulate(path) - 1).min()


def random_buys(rng, k, first, last, gap):
    """k buy days in first..last at least `gap` apart; every such set equally likely."""
    m = last - first + 1 - (k - 1) * (gap - 1)
    return first + np.sort(rng.choice(m, k, replace=False)) + np.arange(k) * (gap - 1)


def self_test():
    # Hand example. Signal at close 3 -> buy open 4 at 100, sell open 9 at 110.
    # A dividend on day 6 makes earlier adjusted prices 0.8 of quoted ones.
    # Trade 1 = 110/(100*0.8) = 1.375. Closes 7,8,9 fall -> buy open 10 at 50,
    # still open, last close 60: 1.2. $100 -> 165; with three costs 165*0.999^3.
    # Worst drop at closes: 1.375 falls to 1.375*45/50, i.e. -10%.
    c = np.array([100, 99, 98, 97, 96, 95, 94, 93, 92, 91, 45, 55, 60.])
    o = np.array([100, 100, 100, 100, 100, 95, 94, 93, 92, 110, 50, 50, 58.])
    f = np.where(np.arange(13) < 6, .8, 1.)
    tr = find_trades(c)
    assert tr == [(4, 9), (10, None)]
    g, n = equity(tr, o*f, c*f, 0), equity(tr, o*f, c*f, COST)
    assert np.isclose(g[-1], 165) and np.isclose(n[-1], 165 * .999**3)
    assert np.isclose(worst_drop(g), -.10)
    assert find_trades(np.array([5, 4, 4, 3, 2, 2, 1.])) == []      # equal is not lower
    # Sampler: 2 trades, gap 3, days 0..5 -> 6 possible sets, equally often
    rng = np.random.default_rng(1)
    seen = pd.Series([tuple(random_buys(rng, 2, 0, 5, 3)) for _ in range(12000)]).value_counts()
    want = {p for p in combinations(range(6), 2) if p[1] - p[0] >= 3}
    assert set(seen.index) == want and seen.min() > 1800 and seen.max() < 2200


def main():
    self_test()
    say("Hand-worked example and sampler checks: passed")
    d = pd.read_csv(CSV, parse_dates=["date"])
    n = len(d)
    close = d.close.to_numpy()
    factor = (d.adj_close / d.close).to_numpy()
    o, c = d.open.to_numpy() * factor, d.adj_close.to_numpy()
    years = (d.date.iloc[-1] - d.date[FIRST]).days / 365.25
    trades = find_trades(close)
    k = len(trades)

    # Scrambling prices after a cut-off must not move trades bought by then.
    rng = np.random.default_rng(7)
    for cut in rng.integers(100, n - 10, 200):
        x = close.copy()
        x[cut:] = rng.uniform(10, 900, n - cut)
        assert [b for b, _ in find_trades(x) if b <= cut] == [b for b, _ in trades if b <= cut]
    say("Changing future closes at 200 random cut-offs moved no earlier purchase")
    say(f"Measured {d.date[FIRST].date()} open to {d.date.iloc[-1].date()} close: "
        f"{n - FIRST} trading days, {years:.2f} years")
    say(f"Trades: {k}; still open at the end: {sum(s is None for _, s in trades)}; "
        f"first bought {d.date[trades[0][0]].date()}, last bought {d.date[trades[-1][0]].date()}")

    last = n - 1 - HOLD
    five = o[HOLD:] / o[:-HOLD]                       # five[b]: gross result of buying at open b
    pools = {g: np.array([five[random_buys(r, k, FIRST, last, g)].prod() for _ in range(N_RANDOM)]) * 100
             for g, r in ((5, np.random.default_rng(SEED)), (6, np.random.default_rng(SEED + 1)))}
    for name, cost in (("BEFORE COSTS", 0.0), ("AFTER COSTS", COST)):
        rule = equity(trades, o, c, cost)
        hold = equity([(FIRST, None)], o, c, cost)
        say(f"\n{name}")
        for label, e in (("rule", rule), ("hold", hold)):
            say(f"  {label}: $100 -> ${e[-1]:.2f}; yearly {(e[-1]/100)**(1/years)-1:.2%}; "
                f"worst drop {worst_drop(e):.2%}")
        for g, p in pools.items():
            p = p * (1 - cost) ** (2 * k)
            say(f"  random, buys at least {g} days apart{' (MAIN)' if g == 5 else ' (alternative)'}: "
                f"middle ${np.median(p):.2f}; 5th-95th percentile ${np.percentile(p, 5):.2f}"
                f" to ${np.percentile(p, 95):.2f}; rule beat {(rule[-1] > p).mean():.2%}")

    done = np.array([five[b] - 1 for b, s in trades if s is not None])
    every = five[FIRST:] - 1
    gains = np.array([(o[s] if s else c[-1]) / o[b] - 1 for b, s in trades])
    say(f"\nAverage gain per trade before costs: {gains.mean():.4%} (all {k}); "
        f"completed only {done.mean():.4%} ({len(done)})")
    say(f"Average gain over any five trading days: {every.mean():.4%} ({len(every)} windows)")
    say(f"Trades that gained: {(gains > 0).mean():.2%}; any five days: {(every > 0).mean():.2%}")
    say(f"Standard error of the average trade: {gains.std(ddof=1)/np.sqrt(k):.4%}")
    owned = sum((s if s else n) - b for b, s in trades)
    say(f"Share of trading days owning SPY at the close: {owned/(n-FIRST):.2%} ({owned} of {n-FIRST})")
    (HERE / "blind_results.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
