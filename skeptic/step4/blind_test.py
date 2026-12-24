"""Blind re-test of "ride the strongest" (own three of ten sector funds).
Written from the rule in words and the price files only.

Run:  python blind_test.py      (needs pandas and numpy)

Choices made where the words were open:
 1. Total return comes from adj_close. The open is adjusted by the same day's
    factor: adj_open = open * adj_close / close. So a dividend goes back into
    the fund that paid it, on the ex-dividend day, with no trading cost.
 2. Costs come out of the money itself, no borrowing: after a rebalance the
    holdings are exactly equal and holdings + costs = money before the trades.
    So $100 first buys 100/1.001 = $99.90 of funds.
 3. Only months that are over give a decision. December 2026 gives none.
 4. A tie in the ranking would go to the alphabetically first fund.
 5. A "swap" is one new fund coming in. The first purchase is not a swap.
 6. Yearly growth uses calendar days / 365.25. Worst drop uses daily closes.
"""
from pathlib import Path
import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[2] / "data" / "sectors"
TEN = ["XLK", "XLE", "XLV", "XLF", "XLI", "XLU", "XLB", "XLP", "XLY", "ITA"]
FIRST_DECISION = "2007-05"
COST = 0.001


def load():
    raw = {}
    for t in ["SPY"] + TEN:
        raw[t] = pd.read_csv(DATA / (t + ".csv"), parse_dates=["date"]).set_index("date")
    days = raw["SPY"].index
    for t, x in raw.items():
        missing = days[days >= x.index[0]].difference(x.index)
        extra = x.index.difference(days)
        assert len(missing) == 0 and len(extra) == 0, t
    return raw


def adjusted(raw):
    close = pd.DataFrame({t: x["adj_close"] for t, x in raw.items()}).sort_index()
    opn = pd.DataFrame({t: x["open"] * x["adj_close"] / x["close"]
                        for t, x in raw.items()}).sort_index()
    return opn, close


def month_ends(index):
    """Last trading day of every finished month (the newest month is dropped)."""
    s = pd.Series(index, index=index.to_period("M"))
    return s.groupby(level=0).last().iloc[:-1]


def pick(close, funds, first, top):
    """{decision day: (chosen funds, gap between last chosen and next)}"""
    ends = month_ends(close.index)
    out = {}
    for m, day in ends.items():
        if m < pd.Period(first, "M"):
            continue
        rise = close.loc[day, funds] / close.loc[ends[m - 12], funds] - 1
        assert rise.notna().all()
        order = sorted(funds, key=lambda t: (-rise[t], t))
        gap = rise[order[top - 1]] - rise[order[top]] if len(order) > top else np.nan
        out[day] = (order[:top], gap)
    return out


def rebalance(now, names, cost):
    """now: {fund: dollars}. Returns equal dollar holdings in names, and the cost."""
    total = sum(now.values())
    lo, hi = 0.0, total
    for _ in range(100):        # find N so that N + cost of trades = total
        n = (lo + hi) / 2
        want = {t: n / len(names) for t in names}
        traded = sum(abs(want.get(t, 0) - now.get(t, 0)) for t in set(want) | set(now) - {"cash"})
        if n + cost * traded > total:
            hi = n
        else:
            lo = n
    return want, cost * traded


def simulate(opn, close, plan, cost=COST, money=100.0):
    """plan: {decision day: funds}. Trades at the NEXT day's open."""
    days = close.index
    orders = {days[days.get_loc(d) + 1]: names for d, names in plan.items()}
    units, vals, paid = {}, {}, 0.0
    cash = money
    for day in days[days >= min(orders)]:
        if day in orders:
            now = {t: u * opn.at[day, t] for t, u in units.items()}
            if cash:
                now["cash"] = cash
                cash = 0.0
            want, c = rebalance(now, orders[day], cost)
            paid += c
            units = {t: w / opn.at[day, t] for t, w in want.items()}
        vals[day] = sum(u * close.at[day, t] for t, u in units.items())
    return pd.Series(vals), paid


def count_swaps(plan):
    p = list(plan.values())
    new = [len(set(b) - set(a)) for a, b in zip(p, p[1:])]
    return sum(new), sum(n > 0 for n in new)


def stats(v, money=100.0):
    dd = v / v.cummax() - 1
    low = dd.idxmin()
    years = (v.index[-1] - v.index[0]).days / 365.25
    return dict(end=v.iloc[-1], growth=(v.iloc[-1] / money) ** (1 / years) - 1,
                drop=dd.min(), high=v.loc[:low].idxmax(), low=low)


def portfolios(opn, close):
    res = {}
    k10 = pick(close, TEN, FIRST_DECISION, 3)
    nine = [t for t in TEN if t != "ITA"]
    k9 = pick(close, nine, FIRST_DECISION, 3)
    plans = {
        "rule_10": {d: p for d, (p, g) in k10.items()},
        "SPY_hold": {next(iter(k10)): ["SPY"]},
        "equal_10": {d: TEN for d in k10},
        "rule_9": {d: p for d, (p, g) in k9.items()},
        "equal_9": {d: nine for d in k9},
    }
    for name, plan in plans.items():
        v, paid = simulate(opn, close, plan)
        res[name] = (v, paid, plan)
    return res, k10, k9


def near(a, b, tol=1e-9):
    assert abs(a - b) < tol, (a, b)


def hand_test():
    """Four made-up funds, pick 2, cost 1%, $101 to start. By hand:
    Everything closes at 100 through 2020. D paid a dividend, so its adjusted
    2020 price is 60.
    End Jan 2021: A 120 (+20%), B 110 (+10%), C 100 (0%), D 90 (90/60 = +50%).
      Pick D and A (without the dividend D would be last).
    Feb 1 open: A 125, D 100. $101 pays $1 cost, buys $50 each: .4 A, .5 D.
      Close A 130, D 100: 52 + 50 = 102.
    Feb 26 close: A 150 (+50%), B 165 (+65%), C 100, D 80 (+33%): 60 + 40 = 100.
      Pick B and A.
    Mar 1 open: A 150, B 165, D 80. Sell $40 of D, sell $10.50 of A, buy $49.50
      of B: $100 traded, $1 cost, $99 left = $49.50 each: .33 A, .3 B.
      Close A 150, B 110: 49.50 + 33 = 82.50.
    Worst drop 82.5/102 - 1 = -19.1176%. Two decisions, one swap. March is not
    over, so it gives no decision.
    """
    idx, rows, opens = [], [], []
    for m in pd.period_range("2020-01", "2020-12", freq="M"):
        for d in (10, 28):
            idx.append(pd.Timestamp(m.year, m.month, d))
            rows.append([100, 100, 100, 60])
            opens.append([100, 100, 100, 60])
    for d, c, o in [("2021-01-29", [120, 110, 100, 90], [1, 1, 1, 1]),
                    ("2021-02-01", [130, 110, 100, 100], [125, 110, 100, 100]),
                    ("2021-02-26", [150, 165, 100, 80], [1, 1, 1, 1]),
                    ("2021-03-01", [150, 110, 100, 80], [150, 165, 100, 80])]:
        idx.append(pd.Timestamp(d)); rows.append(c); opens.append(o)
    f = list("ABCD")
    close = pd.DataFrame(rows, idx, f, dtype=float)
    opn = pd.DataFrame(opens, idx, f, dtype=float)
    k = pick(close, f, "2021-01", 2)
    plan = {d: p for d, (p, g) in k.items()}
    assert list(plan.values()) == [["D", "A"], ["B", "A"]], plan
    v, paid = simulate(opn, close, plan, cost=0.01, money=101.0)
    for got, hand in zip(v, [102, 100, 82.5]):
        near(got, hand)
    assert len(v) == 3
    near(paid, 2)
    near(stats(v)["drop"], 82.5 / 102 - 1)
    assert count_swaps(plan) == (1, 1)
    # Dividend while held: buy at 100, next day it pays $2 and opens/closes at 98.
    # Nothing was gained or lost, so $100 must stay $100.
    d = pd.to_datetime(["2021-01-29", "2021-02-01", "2021-02-02"])
    x = pd.DataFrame(dict(open=[100., 100, 98], close=[100., 100, 98],
                          adj_close=[98., 98, 98]), d)
    o, c = adjusted({"Z": x})
    v, _ = simulate(o, c, {d[0]: ["Z"]}, cost=0.0)
    near(v.iloc[0], 100); near(v.iloc[1], 100)
    print("Hand-worked example: PASS  (102.00, 100.00, 82.50; cost 2.00; drop -19.12%;"
          " 1 swap; dividend case flat)")


def second_method(raw, plan):
    """Same portfolio with real share counts and unadjusted prices. Dividends are
    worked out from the adjustment factor and buy shares at the ex-day close."""
    names = sorted({t for p in plan.values() for t in p})
    days = raw["SPY"].index
    O = pd.DataFrame({t: raw[t]["open"] for t in names})
    C = pd.DataFrame({t: raw[t]["close"] for t in names})
    F = pd.DataFrame({t: raw[t]["adj_close"] for t in names}) / C
    ratio = F.shift() / F
    D = (C.shift() * (1 - ratio)).where(ratio < 1 - 2e-6, 0.0)
    orders = {days[days.get_loc(d) + 1]: p for d, p in plan.items()}
    sh, v = {}, 100.0
    for day in days[days >= min(orders)]:
        div = {t: s * D.at[day, t] for t, s in sh.items()}
        if day in orders:
            now = {t: s * O.at[day, t] + div[t] for t, s in sh.items()} or {"cash": 100.0}
            want, _ = rebalance(now, orders[day], COST)
            sh = {t: w / O.at[day, t] for t, w in want.items()}
        else:
            sh = {t: s + div[t] / C.at[day, t] for t, s in sh.items()}
        v = sum(s * C.at[day, t] for t, s in sh.items())
    return v


def main():
    print("BLIND RE-TEST: ride the strongest (top 3 of 10 sector funds, monthly)")
    print()
    print("CHECKS OF THIS SCRIPT")
    hand_test()
    raw = load()
    opn, close = adjusted(raw)
    res, k10, k9 = portfolios(opn, close)

    # Decisions must not move when everything after them is replaced by nonsense.
    rng = np.random.default_rng(1)
    bad = 0
    for cut in list(k10)[::12]:
        fake = close.copy()
        after = fake.index > cut
        fake.loc[after] = fake.loc[after] * rng.uniform(0.2, 5, fake.loc[after].shape)
        redo = pick(fake, TEN, FIRST_DECISION, 3)
        bad += sum(redo[d][0] != k10[d][0] for d in k10 if d <= cut)
    print("Future prices scrambled after %d different dates: %d earlier decisions changed"
          % (len(list(k10)[::12]), bad))
    print("Second method (real shares, dividends buy shares at ex-day close), ending value:")
    for n, (v, paid, plan) in res.items():
        print("  %-9s %9.2f  vs main method %9.2f" % (n, second_method(raw, plan), v.iloc[-1]))
    for n, k in (("10 funds", k10), ("9 funds", k9)):
        g = sorted((x[1], d) for d, x in k.items())
        print("Closest 3rd/4th place, %s: %.4f points on %s; months under 0.1 point: %d; ties: %d"
              % (n, g[0][0] * 100, g[0][1].date(), sum(a < .001 for a, _ in g), sum(a == 0 for a, _ in g)))
    print()

    v = res["rule_10"][0]
    print("RESULTS")
    print("First decision %s, first purchase %s, last close %s"
          % (next(iter(k10)).date(), v.index[0].date(), v.index[-1].date()))
    print("%-9s %9s %8s %8s  %-10s  %-10s %9s" %
          ("", "$100 ->", "yearly", "drop", "high", "low", "costs $"))
    S = {}
    for n, (v, paid, plan) in res.items():
        s = S[n] = stats(v)
        print("%-9s %9.2f %7.2f%% %7.2f%%  %s  %s %9.2f" %
              (n, s["end"], s["growth"] * 100, s["drop"] * 100, s["high"].date(), s["low"].date(), paid))
    print()
    for n in ("rule_10", "rule_9"):
        plan = res[n][2]
        sw, mo = count_swaps(plan)
        last = list(plan)[-1]
        now = plan[last]
        print("%s: %d monthly decisions (last %s); %d new funds swapped in, over %d months"
              % (n, len(plan), last.date(), sw, mo))
        print("  owned at the end: %s" % ", ".join(now))
    print()
    print("WHO WON")
    for a, b in (("rule_10", "SPY_hold"), ("rule_10", "equal_10"),
                 ("rule_9", "SPY_hold"), ("rule_9", "equal_9"), ("rule_10", "rule_9")):
        x, y = S[a], S[b]
        print("%-8s vs %-9s money: %-9s (%.2f vs %.2f)   smaller worst drop: %s"
              % (a, b, a if x["end"] > y["end"] else b, x["end"], y["end"],
                 a if x["drop"] > y["drop"] else b))
    print()
    print("EVERY DECISION (funds in rank order): date | ten funds | nine funds")
    for d in k10:
        print("%s | %s | %s" % (d.date(), " ".join(k10[d][0]), " ".join(k9[d][0])))


if __name__ == "__main__":
    main()
