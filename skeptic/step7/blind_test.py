"""Blind re-test of the "buy the big jump" rule, written from the words of the rule only.

Run: python blind_test.py      (needs pandas and numpy; writes blind_results.txt beside itself)

Choices made where the words were open:
 - Dividends are reinvested: every price is adj_close, and the open is open * adj_close / close.
 - The buying cost comes out of the stake: a 10 dollar stake buys 9.99 dollars of stock.
 - "10% of the account" = cash + holdings at that morning's opens, after that morning's sales.
   Several purchases on one morning all use that same account value.
 - A stock sold this morning cannot be bought back this morning on last night's jump
   (it was still owned at that close). A random version may pick it.
 - Alcoa: AA is sold at its last close (2016-10-31). HWM starts fresh, with no jump on its first day.
 - Trades (and SPY) still open at the end are valued at the last close with no selling cost.
 - Worst drop uses daily closing values, and counts the starting $100 as the first high.
"""
from pathlib import Path
import time
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "blind_results.txt"
FIRST_SIGNAL = "2010-01-04"
HOLD, PLACES, STAKE, JUMP, COST = 42, 10, 0.10, 0.08, 0.001
TRIES, SEED = 10_000, 20261224
lines = []


def say(text=""):
    print(text)
    lines.append(str(text))


def run_rule(O, C, spy_c, first, hold=HOLD, places=PLACES, stake=STAKE, jump=JUMP, cost=COST):
    """O, C: days x stocks, NaN when not trading. first = row of the first signal."""
    D, S = C.shape
    ret = np.full((D, S), np.nan)
    ret[1:] = C[1:] / C[:-1] - 1
    sret = np.full(D, np.nan)
    sret[1:] = spy_c[1:] / spy_c[:-1] - 1
    excess = ret - sret[:, None]
    last = np.array([np.flatnonzero(~np.isnan(C[:, s]))[-1] for s in range(S)])
    cash, held, trades = 100.0, {}, []
    value = np.full(D, np.nan)
    info = dict(signals=0, already_owned=0, no_room=0, no_cash=0, short_cash=0, no_next_open=0)
    value[first] = cash
    for d in range(first + 1, D):
        # last night's jumps, for stocks not owned at last night's close
        y = d - 1
        jumps = [s for s in range(S) if excess[y, s] >= jump]
        info["signals"] += len(jumps)
        want = [s for s in jumps if s not in held]
        info["already_owned"] += len(jumps) - len(want)
        want.sort(key=lambda s: -excess[y, s])
        for s in [s for s in held if d == held[s]["buy"] + hold]:
            t = held.pop(s)
            t["sell"], t["out"] = d, O[d, s]
            t["how"] = "42 days"
            cash += t["units"] * O[d, s] * (1 - cost)
            trades.append(t)
        account = cash + sum(t["units"] * O[d, s] for s, t in held.items())
        for s in want:
            if np.isnan(O[d, s]):
                info["no_next_open"] += 1
                continue
            if len(held) >= places:
                info["no_room"] += 1
                continue
            pay = min(stake * account, cash)
            if pay <= 1e-9:
                info["no_cash"] += 1
                continue
            info["short_cash"] += pay < stake * account - 1e-9
            cash -= pay
            held[s] = dict(stock=s, buy=d, units=pay * (1 - cost) / O[d, s], into=O[d, s], jump=excess[y, s], pay=pay)
        for s in [s for s in held if last[s] == d and d < D - 1]:
            t = held.pop(s)
            t["sell"], t["out"], t["how"] = d, C[d, s], "prices ended"
            cash += t["units"] * C[d, s] * (1 - cost)
            trades.append(t)
        value[d] = cash + sum(t["units"] * C[d, s] for s, t in held.items())
    for s, t in held.items():
        t["sell"], t["out"], t["how"] = D - 1, C[-1, s], "still open"
        trades.append(t)
    trades.sort(key=lambda t: (t["buy"], -t["jump"]))
    return value, trades, info


def run_random(O, C, buys, tries, seed, hold=HOLD, stake=STAKE, cost=COST):
    """buys: list of buying rows (one entry per purchase). All tries move together.
    Returns final values and the stock picked for each purchase in each try."""
    D, S = C.shape
    rng = np.random.default_rng(seed)
    last = np.array([np.flatnonzero(~np.isnan(C[:, s]))[-1] for s in range(S)])
    rows = np.arange(tries)
    cash = np.full(tries, 100.0)
    owned = np.zeros((tries, S), bool)
    open_ = []                                      # [buy row, picks, units]
    all_picks = []
    count = pd.Series(buys).value_counts().to_dict()
    ends = set(last[last < D - 1].tolist())
    days = sorted(set(count) | {b + hold for b in count if b + hold < D} | ends)
    most = 0
    for d in days:
        for lot in [x for x in open_ if x[0] + hold == d]:
            has = owned[rows, lot[1]] & (lot[2] > 0)
            cash += np.where(has, lot[2] * np.nan_to_num(O[d, lot[1]]), 0) * (1 - cost)
            owned[rows[has], lot[1][has]] = False
        open_ = [x for x in open_ if x[0] + hold != d]
        if d in count:
            account = cash.copy()
            for _, p, u in open_:
                account += u * np.nan_to_num(O[d, p])
            can = ~np.isnan(O[d])[None, :] & ~owned
            keys = np.where(can, rng.random((tries, S)), -1.0)
            for _ in range(count[d]):
                p = keys.argmax(1)
                assert (keys[rows, p] >= 0).all()
                keys[rows, p] = -1.0
                pay = np.minimum(stake * account, cash)
                cash = cash - pay
                open_.append([d, p, pay * (1 - cost) / O[d, p]])
                owned[rows, p] = pay > 0
                all_picks.append(p)
            most = max(most, len(open_))
        if d in ends:                               # sold at the last closing price
            for lot in open_:
                gone = last[lot[1]] == d
                cash += np.where(gone, lot[2] * np.nan_to_num(C[d, lot[1]]), 0) * (1 - cost)
                owned[rows[gone], lot[1][gone]] = False
                lot[2] = np.where(gone, 0.0, lot[2])
    final = cash.copy()
    for _, p, u in open_:
        final += u * np.nan_to_num(C[-1, p])
    return final, np.array(all_picks), most


def slow_random(O, C, buys, picks, hold=HOLD, stake=STAKE, cost=COST):
    """One random version, day by day in plain Python, to check run_random."""
    cash, lots = 100.0, []
    for d in range(len(C)):
        for lot in [x for x in lots if x[0] + hold == d]:
            cash += lot[2] * O[d][lot[1]] * (1 - cost)
            lots.remove(lot)
        today = [k for k, b in enumerate(buys) if b == d]
        if today:
            account = cash + sum(u * O[d][s] for _, s, u in lots)
            for k in today:
                s = picks[k]
                assert s not in [x[1] for x in lots] and O[d][s] == O[d][s]
                pay = min(stake * account, cash)
                cash -= pay
                lots.append((d, s, pay * (1 - cost) / O[d][s]))
        for lot in [x for x in lots if d + 1 < len(C) and np.isnan(C[d + 1:, x[1]]).all()]:
            cash += lot[2] * C[d][lot[1]] * (1 - cost)
            lots.remove(lot)
    return cash + sum(u * C[-1][s] for _, s, u in lots)


def worst_drop(v):
    v = np.r_[100.0, v[~np.isnan(v)]]
    return (v / np.maximum.accumulate(v) - 1).min()


def self_test():
    """Three stocks, 2 places, 50% stakes, 2-day hold, 1% cost. Worked out by hand:
    day 1 close: A +10%, B +20%, X +9% (SPY flat). Two places, so B and A are bought, X is skipped.
    day 2 open : 50 each. B at 10 -> 49.5/10 = 4.95 units. A at 20 -> 49.5/20 = 2.475 units. Cash 0.
    day 3 close: A jumps 25% but is owned, so it is ignored.
    day 4 open : sell B at 12 -> 4.95*12*.99 = 58.806.  sell A at 20 -> 2.475*20*.99 = 49.005.
                 cash 107.811.
    day 4 close: B jumps (12 to 15 = +25%) the day it was sold, so it is bought on day 5.
    day 5 open : stake 53.9055 at 15 -> 53.9055*.99/15 = 3.557763 units.
    day 5 close: X's last price. (X not owned.)  B closes 15.
    day 6      : last day. B closes 18 -> 53.9055 + 3.557763*18 = 117.945234.
    """
    n = np.nan
    #             A   B   X
    C = np.array([[20, 10, 100], [22, 12, 109], [20, 12, 109], [25, 12, 109], [25, 15, 109], [25, 15, 109], [25, 18, n]], float)
    O = np.array([[20, 10, 100], [20, 10, 100], [20, 10, 109], [20, 12, 109], [20, 12, 109], [25, 15, 109], [25, 15, n]], float)
    v, t, i = run_rule(O, C, np.full(7, 100.0), 1, hold=2, places=2, stake=.5, cost=.01)
    assert [(x["stock"], x["buy"], x["sell"]) for x in t] == [(1, 2, 4), (0, 2, 4), (1, 5, 6)], t
    assert abs(v[-1] - 117.945234) < 1e-9, v
    assert abs(v[2] - (4.95 * 12 + 2.475 * 20)) < 1e-9 and i["no_room"] == 1 and i["already_owned"] == 1
    # SPY up 3% on day 1: A is then only 7 points ahead and X 6, so only B is bought.
    v, t, _ = run_rule(O, C, np.r_[100, np.full(6, 103.0)], 1, hold=2, places=2, stake=.5, cost=.01)
    assert [(x["stock"], x["buy"]) for x in t] == [(1, 2), (0, 4), (1, 5)], t
    # Prices ending while owned: X bought day 2 at 109, last close 109 on day 5, hold 9 days.
    v, t, _ = run_rule(O[:, 2:], C[:, 2:], np.full(7, 100.0), 1, hold=9, places=2, stake=.5, cost=.01)
    assert t[0]["how"] == "prices ended" and t[0]["sell"] == 5 and abs(v[-1] - (50 + 50 * .99 * .99)) < 1e-9
    # Random versions: with only X to choose from there is one possible answer, the same one.
    f, _, _ = run_random(O[:, 2:], C[:, 2:], [2], 5, 1, hold=9, stake=.5, cost=.01)
    assert np.allclose(f, 50 + 50 * .99 * .99)
    # With three stocks and one 50% purchase on day 2 held to the end, the three possible answers
    # are A 50+49.5*25/20, B 50+49.5*18/10, X 50+49.5*.99, each about a third of the time.
    f, _, _ = run_random(O, C, [2], 30000, 1, hold=9, stake=.5, cost=.01)
    for x in (50 + 49.5 * 25 / 20, 50 + 49.5 * 1.8, 50 + 49.5 * .99):
        assert abs(np.isclose(f, x).mean() - 1 / 3) < .015


def load():
    lst = pd.read_csv(ROOT / "sp100_2010.csv", encoding="utf-8")
    use = lst[lst.prices == "yes"]
    read = lambda t: pd.read_csv(ROOT / "data" / "sp100" / f"{t}.csv", index_col="date", parse_dates=True)
    spy = read("SPY")
    raw = {}
    for _, r in use.iterrows():
        d = read(r.yahoo)
        if isinstance(r["from"], str):
            d = d[d.index >= r["from"]]
        if isinstance(r["until"], str):
            d = d[d.index <= r["until"]]
        assert d.index.isin(spy.index).all() and d.index.is_unique
        raw[r.yahoo] = d.reindex(spy.index)
    names = list(raw)
    C = np.column_stack([raw[n].adj_close for n in names])
    O = np.column_stack([raw[n].open * raw[n].adj_close / raw[n].close for n in names])
    return lst, spy, raw, names, O, C


def main():
    t0 = time.time()
    self_test()
    say("Made-up examples worked out by hand: all passed")
    lst, spy, raw, names, O, C = load()
    days = spy.index
    first = days.get_loc(pd.Timestamp(FIRST_SIGNAL))
    spy_c = spy.adj_close.to_numpy()
    spy_o = (spy.open * spy.adj_close / spy.close).to_numpy()
    say(f"Companies on the list: {lst.ticker.nunique()}, with prices: {lst[lst.prices == 'yes'].ticker.nunique()} ({len(names)} price files)")
    say(f"First purchase possible {days[first + 1].date()}, last day {days[-1].date()}, {len(days) - first - 1} trading days")
    keep = {}
    for label, cost in (("AFTER COSTS (0.1% each way)", COST), ("BEFORE COSTS", 0.0)):
        v, trades, info = run_rule(O, C, spy_c, first, cost=cost)
        buys = [t["buy"] for t in trades]
        sv = 100 * (1 - cost) / spy_o[first + 1] * spy_c[first + 1:]
        f, picks, most = run_random(O, C, buys, TRIES, SEED, cost=cost)
        for k in range(5):
            assert abs(slow_random(O, C, buys, picks[:, k], cost=cost) / f[k] - 1) < 1e-9
        keep[label] = (v, trades, info, f, sv, most)
        yrs = (days[-1] - days[first + 1]).days / 365.25
        say(f"\n{label}")
        say(f"  Rule: $100 became ${v[-1]:.2f} ({(v[-1] / 100) ** (1 / yrs) - 1:.2%} a year), worst drop {worst_drop(v[first:]):.2%}")
        say(f"  SPY:  $100 became ${sv[-1]:.2f} ({(sv[-1] / 100) ** (1 / yrs) - 1:.2%} a year), worst drop {worst_drop(sv):.2%}")
        say(f"  Trades: {len(trades)}, of which {sum(t['how'] == 'still open' for t in trades)} still open and {sum(t['how'] == 'prices ended' for t in trades)} ended with the prices")
        p5, p50, p95 = np.percentile(f, [5, 50, 95])
        say(f"  {TRIES} random versions: 5th percentile ${p5:.2f}, middle ${p50:.2f}, 95th percentile ${p95:.2f}")
        say(f"  The rule beat {(v[-1] > f).mean():.2%} of random versions")
        say(f"  Random versions that beat SPY: {(f > sv[-1]).mean():.2%}")

    v, trades, info, f, sv, most = keep["AFTER COSTS (0.1% each way)"]
    say("\nHOW THE JUMPS WERE USED (after costs)")
    say(f"  {info}")
    say(f"  Most trades open at once: random {most}")
    nheld = np.zeros(len(days))
    for t in trades:
        nheld[t["buy"]:t["sell"] + (t["how"] != "42 days")] += 1
    say(f"  Average number of stocks owned: {nheld[first + 1:].mean():.2f}; days owning nothing: {(nheld[first + 1:] == 0).mean():.1%}")
    r = np.array([t["out"] / t["into"] - 1 for t in trades])
    say(f"  Per trade before costs: average {r.mean():.2%}, middle {np.median(r):.2%}, share that rose {(r > 0).mean():.1%}")
    row = lambda t: f"    {names[t['stock']]:6}{days[t['buy']].date()} to {days[t['sell']].date()}  jump {t['jump']:+.1%}  result {t['out'] / t['into'] - 1:+.1%}  {t['how']}"
    order = np.argsort(r)
    say("  Five best trades")
    for k in order[::-1][:5]:
        say(row(trades[k]))
    say("  Five worst trades")
    for k in order[:5]:
        say(row(trades[k]))
    say("  Trades still open or ended with the prices")
    for t in trades:
        if t["how"] != "42 days":
            say(row(t))
    say("  Purchases by year: " + ", ".join(f"{y}: {n}" for y, n in pd.Series([days[t['buy']].year for t in trades]).value_counts().sort_index().items()))

    say("\nOTHER FAIR READINGS (after costs)")
    x = names.index("XRX")
    keepcols = [k for k in range(len(names)) if k != x]
    v2, t2, _ = run_rule(O[:, keepcols], C[:, keepcols], spy_c, first)
    say(f"  Leaving Xerox (XRX) out: rule ${v2[-1]:.2f}, {len(t2)} trades")
    for seed in (1, 2):
        g, _, _ = run_random(O, C, [t["buy"] for t in trades], TRIES, seed)
        say(f"  Other random seed {seed}: middle ${np.median(g):.2f}, rule beat {(v[-1] > g).mean():.2%}")

    say("\nPRICE CHECKS")
    ex = pd.DataFrame(C, index=days, columns=names).pct_change(fill_method=None).sub(spy.adj_close.pct_change(), axis=0)
    near = ex.iloc[first:].stack()
    near = near[(near - JUMP).abs() < .0003]
    say("  Jumps within 0.03 points of the 8-point line (rounding could flip them):")
    for (d, n), e in near.items():
        say(f"    {n:6}{d.date()}  {e:.4%}")
    for n in names:
        d = raw[n].dropna()
        z = d.index[d.volume == 0]
        if len(z):
            say(f"  {n}: {len(z)} days with zero volume, {z[0].date()} to {z[-1].date()}")
        gap = days[(days >= d.index[0]) & (days <= d.index[-1])].difference(d.index)
        if len(gap):
            say(f"  {n}: {len(gap)} missing days")
        a = d.adj_close / d.close
        for day, g in a.pct_change()[lambda q: q > .06].items():
            say(f"  {n} {day.date()}: dividend or spin-off adjustment of {1 - 1 / (1 + g):.1%} of the price")
        day_ret = d.adj_close.pct_change()
        for day, g in day_ret[day_ret.abs() > .30].items():
            say(f"  {n} {day.date()}: one-day move {g:+.1%}, close ${d.close[day]:.2f}")
    a, h = raw["AA"].dropna(), raw["HWM"].dropna()
    say(f"  Alcoa: AA last close ${a.close.iloc[-1]:.2f}, HWM first open ${h.open.iloc[0]:.2f}, first close ${h.close.iloc[0]:.2f}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"({time.time() - t0:.0f} seconds)")


if __name__ == "__main__":
    main()
