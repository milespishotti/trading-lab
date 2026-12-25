"""Blind re-test of "own the 3 country funds that rose most over the past year".
Written from the rule's wording and the price files only. Reads files, prints, writes nothing.
Run from the project folder:  python skeptic/step8/blind_test.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

FUNDS = "EWA EWO EWK EWC EWQ EWG EWH EWI EWJ EWM EWW EWN EWS EWP EWD EWL EWU".split()
DATA = Path(__file__).resolve().parents[2] / "data" / "countries"
COST, TOP, N_RANDOM, SEED = 0.001, 3, 10_000, 8


# ---------- building blocks ----------
def month_ends(dates):
    """Row numbers of each month's last trading day. The last month in the file is
    left out: nothing in the file shows that it is over."""
    m = dates.year * 12 + dates.month
    return np.where(m[1:] != m[:-1])[0]


def decide(dates, close, top=TOP):
    """Returns [(decision row, trade row, chosen columns)]. Uses only closes up to the decision row."""
    ends = month_ends(dates)
    row_of = {(dates[i].year, dates[i].month): i for i in ends}
    out = []
    for i in ends:
        j = row_of.get((dates[i].year - 1, dates[i].month))
        if j is None:
            continue
        rise = close[i] / close[j] - 1
        out.append((i, i + 1, np.argsort(-rise, kind="stable")[:top]))
    return out


def rebalance(h, target, cost):
    """h: dollars per fund before trading (versions x funds). target: weights adding to 1.
    Finds the total T left after costs so that T = sum(h) - cost * sum|T*target - h|."""
    v = h.sum(1, keepdims=True)
    t = v.copy()
    for _ in range(60):
        new = v - cost * np.abs(t * target - h).sum(1, keepdims=True)
        if np.max(np.abs(new - t) / v) < 1e-15:
            t = new
            break
        t = new
    return t * target


def simulate(op, cl, trade_rows, weights, cost, start=100.0, first_h=None):
    """weights(k) -> versions x funds. Returns final value, worst drop, and daily closing values (if 1 version)."""
    h, peak, worst, path = None, None, None, []
    for k, a in enumerate(trade_rows):
        w = weights(k)
        if h is None:
            n = len(w)
            v = np.full((n, 1), start)
            x = v / (1 + cost) * w          # all cash: x + cost*x = 100
            peak, worst = np.zeros(n), np.zeros(n)
        else:
            x = rebalance(h, w, cost)
        b = trade_rows[k + 1] if k + 1 < len(trade_rows) else len(cl)
        vals = x @ (cl[a:b] / op[a]).T       # versions x days
        run = np.maximum(np.maximum.accumulate(vals, axis=1), peak[:, None])
        worst = np.minimum(worst, (vals / run - 1).min(1))
        peak = run[:, -1]
        if n == 1:
            path.append(vals[0])
        if b < len(cl):
            h = x * (op[b] / op[a])
    return vals[:, -1], worst, (np.concatenate(path) if n == 1 else None)


def one_hot(rows, n):
    w = np.zeros((1, n))
    w[0, rows] = 1 / len(rows)
    return w


# ---------- tests ----------
def tests():
    # 1. Money, by hand, cost 25%. Funds A B C. Buy A+B with $100: $80 invested, 40 each.
    #    At next trade A doubled to 80, B is 40. Swap B for C: sell 40 B, sell 35 A, buy 45 C
    #    = $120 traded, $30 cost, $90 left, 45 each.
    #    Closes: day0 80, day1 100 (A at 1.5), day2 90, day3 C -40%: 45+27 = 72.
    #    Worst drop: 100 -> 72 = -28%.
    op = np.array([[1, 1, 1], [1, 1, 1], [2, 1, 1], [2, 1, 1.0]])
    cl = np.array([[1, 1, 1], [1.5, 1, 1], [2, 1, 1], [2, 1, .6]])
    W = [one_hot([0, 1], 3), one_hot([0, 2], 3)]
    f, d, p = simulate(op, cl, [0, 2], lambda k: W[k], 0.25)
    assert np.allclose(p, [80, 100, 90, 72]) and np.isclose(d[0], -.28) and np.isclose(f[0], 72)
    print("  hand example: expected 80 100 90 72, worst drop -28%; got",
          " ".join(f"{q:.0f}" for q in p), f"worst drop {d[0]:.0%}")
    # 2. Dates and ranking, by hand. Jan 2001 ends on the 30th, Jan 2002 on the 31st; Feb 2002 in progress.
    dt = pd.DatetimeIndex(["2001-01-30", "2001-02-01", "2002-01-30", "2002-01-31", "2002-02-01", "2002-02-04"])
    c = np.array([[10, 10, 10], [1, 1, 1], [90, 1, 1], [11, 13, 12], [99, 1, 1], [99, 1, 1.0]])
    r = decide(dt, c, top=2)
    # rises over the year: 10%, 30%, 20% -> own columns 1 and 2, trade on 2002-02-01
    assert len(r) == 1 and r[0][0] == 3 and r[0][1] == 4 and list(r[0][2]) == [1, 2]
    print("  hand calendar: one decision on 2002-01-31, trade 2002-02-01, picks 2nd and 3rd fund: correct")


def load(col):
    d = {t: pd.read_csv(DATA / f"{t}.csv", parse_dates=["date"]).set_index("date") for t in FUNDS + ["SPY"]}
    dates = d["SPY"].index
    assert all(d[t].index.equals(dates) for t in d), "files have different days"
    cl = np.column_stack([d[t][col] for t in d])
    op = np.column_stack([d[t]["open"] * d[t][col] / d[t]["close"] for t in d])   # open put on the same basis
    assert np.isfinite(cl).all() and np.isfinite(op).all() and (cl > 0).all() and (op > 0).all()
    return dates, op, cl


def slow_check(op, cl, dec, cost):
    """Same rule, a second way: units held in a plain loop, solving the after-cost total by bisection."""
    units, cash, vals = {}, 100.0, []
    todo = {b: list(p) for _, b, p in dec}
    for t in range(dec[0][1], len(cl)):
        if t in todo:
            have = {f: u * op[t, f] for f, u in units.items()}
            v = cash + sum(have.values())
            lo, hi = 0.0, v
            for _ in range(100):
                T = (lo + hi) / 2
                want = {f: T / 3 for f in todo[t]}
                traded = sum(abs(want.get(f, 0) - have.get(f, 0)) for f in set(want) | set(have))
                lo, hi = (T, hi) if T + cost * traded < v else (lo, T)
            units, cash = {f: T / 3 / op[t, f] for f in todo[t]}, 0.0
        vals.append(sum(u * cl[t, f] for f, u in units.items()))
    return vals[-1]


# ---------- report ----------
def main():
    print("TESTS ON SMALL EXAMPLES"); tests()
    dates, op, cl = load("adj_close")
    n = len(FUNDS)
    fo, fc = op[:, :n], cl[:, :n]
    dec = decide(dates, fc)
    trade = [b for _, b, _ in dec]
    picks = [p for _, _, p in dec]
    swaps = np.array([0] + [len(set(b) - set(a)) for a, b in zip(picks, picks[1:])])
    first, last = dates[trade[0]], dates[-1]
    years = (last - first).days / 365.25

    # changed future must not move past decisions
    rng = np.random.default_rng(1)
    for cut in (1000, 3000, 6000):
        fake = fc.copy(); fake[cut + 1:] *= rng.uniform(.2, 5, fake[cut + 1:].shape)
        same = [np.array_equal(a[2], b[2]) for a, b in zip(dec, decide(dates, fake)) if a[0] <= cut]
        assert all(same)
    print("  scrambling all prices after a cut date (3 cuts) moved no decision made before it")

    def rule(k): return one_hot(picks[k], n)
    def all17(k): return np.full((1, n), 1 / n)
    res = {}
    for c in (COST, 0.0):
        res["Rule", c] = simulate(fo, fc, trade, rule, c)
        res["All 17", c] = simulate(fo, fc, trade, all17, c)
        res["SPY", c] = simulate(op[:, n:], cl[:, n:], trade[:1], lambda k: np.ones((1, 1)), c)
    s = slow_check(fo, fc, dec, COST)
    assert np.isclose(s, res["Rule", COST][0][0], rtol=1e-9)
    print(f"  rule recomputed a second way (plain loop): ${s:,.2f}, matches")

    print("\nTHE TEST")
    print(f"  first decision {dates[dec[0][0]].date()}, first purchase {first.date()} open, "
          f"last decision {dates[dec[-1][0]].date()}, traded {dates[trade[-1]].date()}, last day {last.date()}")
    print(f"  years {years:.3f}   decisions {len(dec)}   swaps after the first purchase {swaps.sum()} "
          f"(months with 0/1/2/3 swaps, first purchase not counted: "
          f"{'/'.join(str((swaps[1:] == i).sum()) for i in range(4))})")
    print("  owned after first decision:", ", ".join(FUNDS[i] for i in picks[0]))
    print("  owned after last decision :", ", ".join(FUNDS[i] for i in picks[-1]))
    gaps = []
    ends = {(dates[i].year, dates[i].month): i for i in month_ends(dates)}
    for i, _, _ in dec:
        r = np.sort(fc[i] / fc[ends[dates[i].year - 1, dates[i].month]])[::-1]
        gaps.append(r[2] - r[3])
    print(f"  ties for third place: {sum(g < 1e-9 for g in gaps)}; "
          f"months where third beat fourth by under 0.1 point: {sum(g < 1e-3 for g in gaps)}")

    print("\nRESULTS          $100 became   yearly growth   worst drop   (high -> low)")
    d0 = dates[trade[0]:]
    for c in (COST, 0.0):
        print("  with 0.1% cost" if c else "  no costs")
        for nm in ("Rule", "All 17", "SPY"):
            f, w, p = res[nm, c]
            low = np.argmin(p / np.maximum.accumulate(p)); high = np.argmax(p[:low + 1])
            print(f"    {nm:8s}{f[0]:15,.2f}{(f[0] / 100) ** (1 / years) - 1:14.2%}{w[0]:14.2%}   "
                  f"{d0[high].date()} -> {d0[low].date()}")

    du, uo, uc = load("yahoo_adj_close")
    dec_u = decide(du, uc[:, :n])
    print("\nSIDE LINE: unrepaired Yahoo prices, 0.1% cost")
    for nm, wf in (("Rule", lambda k: one_hot(dec_u[k][2], n)), ("All 17", all17)):
        f, w, _ = simulate(uo[:, :n], uc[:, :n], trade, wf, COST)
        print(f"    {nm:8s}{f[0]:15,.2f}{(f[0] / 100) ** (1 / years) - 1:14.2%}{w[0]:14.2%}")
    print(f"    months where the unrepaired prices pick a different trio: "
          f"{sum(set(a[2]) != set(b[2]) for a, b in zip(dec, dec_u))}")

    rf, rd = res["Rule", COST][0][0], res["Rule", COST][1][0]
    print(f"\nRANDOM VERSIONS ({N_RANDOM:,} each, 0.1% cost, same trading days)")
    for seed in (SEED, SEED + 1):
        # (3) three fresh random funds each month
        g = np.random.default_rng([seed, 3])
        def fresh(k):
            pick = np.argpartition(g.random((N_RANDOM, n)), 2, axis=1)[:, :3]
            w = np.zeros((N_RANDOM, n)); np.put_along_axis(w, pick, 1 / 3, 1)
            return w
        # (4) same number of swaps each month as the rule
        g4 = np.random.default_rng([seed, 4]); state = {}
        def matched(k):
            if k == 0:
                own = np.argsort(g4.random((N_RANDOM, n)), axis=1) < 3
            else:
                own, m = state["own"].copy(), swaps[k]
                if m:
                    key = g4.random((N_RANDOM, n))
                    out = np.argsort(np.where(own, key, 9), axis=1)[:, :m]
                    inn = np.argsort(np.where(own, 9, key), axis=1)[:, :m]
                    np.put_along_axis(own, out, False, 1); np.put_along_axis(own, inn, True, 1)
            assert (own.sum(1) == 3).all()
            state["own"] = own
            return own / 3
        for nm, wf in (("(3) all three fresh every month", fresh), ("(4) same number of swaps as rule", matched)):
            f, w, _ = simulate(fo, fc, trade, wf, COST)
            q = np.percentile(f, [5, 50, 95])
            print(f"  {nm}{'' if seed == SEED else '  [repeat, other seed]'}")
            print(f"     rule beats {(f < rf).mean():.2%}   middle ${q[1]:,.2f}   "
                  f"5th to 95th percentile ${q[0]:,.2f} to ${q[2]:,.2f}")
            print(f"     worst drop as small as the rule's or smaller: {(w >= rd).mean():.2%}   "
                  f"middle worst drop {np.median(w):.2%}")


if __name__ == "__main__":
    main()
