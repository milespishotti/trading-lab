"""Attack on the step 4 claims. Prints every number that report.md uses.

Run from the project folder:  python skeptic/step4/attack_test.py
Needs pandas and numpy. Takes about a minute or less. Changes no project file:
broken copies of the code live in a temporary folder that is deleted at the end.
"""
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(ROOT), str(HERE)]

import numpy as np
import pandas as pd

import blind_test as blind
import sectors as sec

FUNDS = blind.TEN
N10 = len(FUNDS)
COST = 0.001
OPENS, CLOSES = sec.load()
RAW = pd.DataFrame({t: pd.read_csv(ROOT / "data" / "sectors" / (t + ".csv"), index_col="date",
                                   parse_dates=True)["close"] for t in FUNDS})
DAYS = CLOSES.index
O, C = OPENS[FUNDS].to_numpy(), CLOSES[FUNDS].to_numpy()
SO, SC = OPENS[["SPY"]].to_numpy(), CLOSES[["SPY"]].to_numpy()
_m = DAYS.to_period("M")
ENDS = np.flatnonzero(_m[1:] != _m[:-1])          # row of the last trading day of each finished month
FIRST = int(np.flatnonzero(DAYS[ENDS] == "2007-05-31")[0])   # first decision


def title(text):
    print("\n" + "=" * 78 + "\n" + text + "\n" + "=" * 78)


# ---------------------------------------------------------------- fast simulator
def sim(w, rows, price, close, cost=COST, path=False):
    """w: (tries, trades, funds) shares of the money. rows: the row traded on.
    price: what is paid on those rows. Returns final money and worst drop per
    try, or with path=True the daily values and the money right after each trade."""
    k = w.shape[0]
    money, peak, drop = np.full(k, 100.0), np.zeros(k), np.zeros(k)
    held = np.zeros((k, w.shape[2]))
    paths, after = [], []
    for i, a in enumerate(rows):
        b = rows[i + 1] if i + 1 < len(rows) else len(close)
        want = w[:, i]
        traded = np.abs(want * money[:, None] - held).sum(1)
        now = want * (money - cost * traded)[:, None]
        values = now @ (close[a:b] / price[a]).T
        highs = np.maximum(np.maximum.accumulate(values, 1), peak[:, None])
        drop = np.minimum(drop, (values / highs - 1).min(1))
        peak = highs[:, -1]
        if path:
            paths.append(values)
            after.append(now.sum(1))
        if b < len(close):
            held = now * (price[b] / price[a])
            money = held.sum(1)
    if path:
        return np.concatenate(paths, 1), np.stack(after, 1)
    return values[:, -1], drop


def top_weights(rise, top):
    order = np.argsort(-rise, axis=1, kind="stable")
    w = np.zeros(rise.shape)
    np.put_along_axis(w, order[:, :top], 1 / top, 1)
    return w


def picks(months=12, top=3, skip=0, offset=0, rank=None, funds=None, first=None):
    """Shares and decision rows. offset = trading days after month end."""
    rank = C if rank is None else rank
    e = ENDS + offset
    e = e[e < len(DAYS) - 1]
    start = max(FIRST if first is None else first, months)
    j = np.arange(start, len(e))
    rise = rank[e[j - skip]] / rank[e[j - months]] - 1
    if funds is not None:
        rise = np.where(funds, rise, -np.inf)
    return top_weights(rise, top), e[j]


def compare(w, rows, price=None, cost=COST, funds=None):
    """(rule $, SPY $, equal $, rule drop, SPY drop, equal drop) on the same days."""
    p, sp = (O, SO) if price is None else price
    eq = np.ones(N10) / N10 if funds is None else funds / funds.sum()
    both = np.stack([w, np.broadcast_to(eq, w.shape)])
    m, d = sim(both, rows, p, C, cost)
    sm, sd = sim(np.ones((1, 1, 1)), rows[:1], sp, SC, cost)
    return m[0], sm[0], m[1], d[0], sd[0], d[1]


BASE_W, BASE_D = picks()
BASE = compare(BASE_W, BASE_D + 1)


def checks_of_this_script():
    title("0. CHECKS OF THIS SCRIPT")
    values, p = sec.run()
    path, _ = sim(BASE_W[None], BASE_D + 1, O, C, path=True)
    print("Fast simulator against sectors.py, largest daily gap: %.1e of the value"
          % np.abs(path[0] / values["Rule"].to_numpy() - 1).max())
    print("Same picks: %s; same SPY: %s; same all-ten: %s" % (
        np.allclose(p[FUNDS].to_numpy(), BASE_W), np.isclose(BASE[1], values["SPY"].iloc[-1]),
        np.isclose(BASE[2], values["All ten"].iloc[-1])))
    nine = [f for f in FUNDS if f != "ITA"]
    v9, _ = sec.run(funds=nine)
    mask = np.array([f != "ITA" for f in FUNDS])
    w, r = picks(funds=mask)
    mine = compare(w, r + 1, funds=mask)
    print("Without ITA, rule and equal agree with sectors.py: %s" % np.allclose(
        [mine[0], mine[2]], [v9["Rule"].iloc[-1], v9["All ten"].iloc[-1]]))


# ---------------------------------------------------------------- 1. the numbers
def readme():
    title("1. README NUMBERS AGAINST THE FROZEN BLIND SCRIPT")
    raw = blind.load()
    opn, close = blind.adjusted(raw)
    res, k10, k9 = blind.portfolios(opn, close)
    R, S, E = (res[n][0] for n in ("rule_10", "SPY_hold", "equal_10"))
    r9, e9 = res["rule_9"][0], res["equal_9"][0]
    values, _ = sec.run()
    print("Largest daily gap, sectors.py against blind: %.1e" % max(
        np.abs(values[a] / b - 1).max() for a, b in (("Rule", R), ("SPY", S), ("All ten", E))))
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    text = text[text.index("## Step 4"):]
    bad = 0

    def cell(label, claim, value, digits):
        nonlocal bad
        ok = abs(round(value, digits) - claim) < 1e-9
        bad += not ok
        print("  %-46s README %8s   blind %9.3f   %s" % (label, claim, value, "match" if ok else "NO MATCH"))

    num = lambda s: float(re.sub(r"[*$,%\s]", "", s))
    for label, v in (("**The rule**", R), ("SPY, buy and hold", S), ("All ten funds equally", E)):
        row = re.search(r"^\| %s \| (.*?) \|\s*$" % re.escape(label), text, re.M).group(1).split("|")
        a = blind.stats(v)
        for name, c, x, dg in zip(("money", "per year %", "worst drop %"), map(num, row),
                                  (a["end"], 100 * a["growth"], 100 * a["drop"]), (0, 1, 0)):
            cell(label.strip("*") + ", " + name, c, x, dg)
    cell("lead over SPY, $", 7, R.iloc[-1] - S.iloc[-1], 0)
    cell("lead over SPY, %", 1, 100 * (R.iloc[-1] / S.iloc[-1] - 1), 0)
    y = lambda v, yr: 100 * (v[:str(yr)].iloc[-1] / v[:str(yr - 1)].iloc[-1] - 1)
    cell("rule in 2022, %", 8, y(R, 2022), 0)
    cell("SPY in 2022, %", -18, y(S, 2022), 0)
    cell("rule without ITA, $", 613, r9.iloc[-1], 0)
    cell("nine funds equally, $", 618, e9.iloc[-1], 0)
    span = (R.index[-1] - R.index[0]).days / 365.25
    cell("new funds swapped in per year", 8, blind.count_swaps(res["rule_10"][2])[0] / span, 0)
    low = pd.Timestamp("2009-03-09")
    # README gives only the month: look for days in September 2021 that fit both figures
    sept = [(d, 100 * R[d] / R[low], 100 * S[d] / S[low]) for d in R["2021-09"].index]
    fit = [x for x in sept if round(x[1]) == 495 and round(x[2]) == 848]
    print("  2009 low to September 2021: $495 and $848 both fit on: %s"
          % (", ".join(str(x[0].date()) for x in fit) or "NO DAY"))
    print("    range over that month: rule %.0f to %.0f, SPY %.0f to %.0f" % (
        min(x[1] for x in sept), max(x[1] for x in sept), min(x[2] for x in sept), max(x[2] for x in sept)))
    print("  Numbers that do not match: %d" % bad)

    print("Statements")
    for n, v in (("rule", R), ("SPY", S), ("all ten", E)):
        a = blind.stats(v)
        print("  worst drop of %-7s %s to %s" % (n, a["high"].date(), a["low"].date()))
    ahead = R > S
    flips = ahead.index[ahead != ahead.shift(1)]
    print("  rule ahead of SPY on %.1f%% of days, behind on %.1f%%" % (100 * ahead.mean(), 100 - 100 * ahead.mean()))
    print("  last changes of leader: " + "; ".join("%s %s" % (d.date(), "ahead" if ahead[d] else "behind")
                                                   for d in flips[-7:]))
    print("  days ahead from 2023-03-01 to 2026-10-11: %d of %d" % (
        ahead["2023-03-01":"2026-10-11"].sum(), len(ahead["2023-03-01":"2026-10-11"])))
    print("  days ahead since 2026-10-12: %d of %d; smallest lead %.1f%%, largest %.1f%%" % (
        ahead["2026-10-12":].sum(), len(ahead["2026-10-12":]),
        *[100 * f((R / S)["2026-10-12":]) - 100 for f in (min, max)]))
    ratio = R / S
    print("  rule / SPY money: high %.2f on %s, low after it %.2f on %s" % (
        ratio.max(), ratio.idxmax().date(), ratio[ratio.idxmax():].min(), ratio[ratio.idxmax():].idxmin().date()))
    e22 = [("XLE" in p) for d, (p, g) in k10.items() if "2021-12-31" <= str(d.date()) <= "2022-11-30"]
    print("  decisions covering 2022 that owned energy: %d of %d" % (sum(e22), len(e22)))
    print("  Every SPY fall of 10% or more, high to low, then to recovery")
    less = n = behind = rec = 0
    for hi, lo, back in sec.crashes(S, .10):
        f = lambda v, d: 100 * (v[d] / v[hi] - 1)
        n += 1
        less += f(R, lo) > f(S, lo)
        tail = "not yet"
        if back is not None:
            rec += 1
            behind += f(R, back) < f(S, back)
            tail = "at recovery %s rule %+.0f%%, SPY %+.0f%%" % (back.date(), f(R, back), f(S, back))
        print("    %s to %s: rule %+6.1f%%, SPY %+6.1f%%, all ten %+6.1f%%; %s" % (
            hi.date(), lo.date(), f(R, lo), f(S, lo), f(E, lo), tail))
    print("  rule fell less in %d of %d; behind SPY at recovery in %d of %d" % (less, n, behind, rec))
    own = lambda v, a, b: 100 * (v[a:b] / v[a:b].cummax() - 1).min()
    for a, b in (("2020-01-01", "2020-12-31"), ("2021-11-01", "2023-06-30")):
        print("  worst drop from own high, %s to %s: rule %.1f%%, SPY %.1f%%" % (a, b, own(R, a, b), own(S, a, b)))
    full = range(2008, 2027)
    up = [yr for yr in full if y(S, yr) > 0]
    down = [yr for yr in full if y(S, yr) <= 0]
    for lab, g in (("SPY up", up), ("SPY down", down)):
        print("  years %s (%d): rule beat SPY in %d; multiplied up, rule/SPY = %.2f" % (
            lab, len(g), sum(y(R, q) > y(S, q) for q in g),
            np.prod([(100 + y(R, q)) / (100 + y(S, q)) for q in g])))
    order = sorted(k10)
    last = order[-1]
    rise = close.loc[last, FUNDS] / close.loc["2025-11-28", FUNDS] - 1
    rk = rise.sort_values(ascending=False)
    print("  Last decision (%s): 3rd %s %.4f%%, 4th %s %.4f%%" % (
        last.date(), rk.index[2], 100 * rk.iloc[2], rk.index[3], 100 * rk.iloc[3]))
    w = BASE_W.copy()
    w[-1] = [1 / 3 if f in (rk.index[0], rk.index[1], rk.index[3]) else 0 for f in FUNDS]
    print("    had the 4th been picked instead: rule $%.2f, SPY $%.2f" % compare(w, BASE_D + 1)[:2])
    return R, S, E


# ---------------------------------------------------------------- 2. cheating
def cheating():
    title("2. CHEATING")
    rng = np.random.default_rng(2026)
    p = sec.decide(CLOSES[FUNDS])
    v = sec.simulate(p, OPENS, CLOSES)
    cuts = np.unique(np.concatenate([rng.integers(BASE_D[0] + 2, len(DAYS), 60), BASE_D[::12] + 1, [len(DAYS) - 1]]))
    moved = cut_moved = 0
    for cut in cuts:
        fo, fc = OPENS.copy(), CLOSES.copy()
        shape = (len(DAYS) - cut, len(fo.columns))
        fo.iloc[cut:] *= rng.uniform(.2, 5, shape)
        fc.iloc[cut:] *= rng.uniform(.2, 5, shape)
        fp = sec.decide(fc[FUNDS])
        fv = sec.simulate(fp, fo, fc)
        d = DAYS[cut]
        moved += not (fp[:d].equals(p[:d]) and np.allclose(fv[fv.index < d], v[v.index < d], rtol=1e-10))
        # what someone standing on the evening before would have computed
        tp = sec.decide(CLOSES[FUNDS].iloc[:cut])
        cut_moved += not tp.equals(p[:DAYS[cut - 1]])
    print("Future opens and closes replaced by random ones after %d dates: past moved in %d" % (len(cuts), moved))
    print("Future simply deleted after the same dates: earlier decisions differed in %d" % cut_moved)

    rise = "(month_ends / month_ends.shift(months) - 1)"
    traded = "np.abs(trades[i] * total - owned).sum()"
    over = "        if i > 0:\n            owned = owned * overnight[i]\n"
    day = "        owned = owned * daytime[i]\n"
    rule_line = '"Rule": simulate(picks, opens, closes, cost)'
    decide_line = "picks = decide(closes[funds], top, months)"
    breaks = [   # label, list of (old, new)
        ("no change (control)", []),
        ("PEEK README's example, a month ahead", [(".set_axis(first_days)", ".shift(-1).set_axis(first_days)")]),
        ("PEEK ranks on trade day's own close", [("month_ends = closes.loc[last_days]", "month_ends = closes.loc[first_days]")]),
        ("PEEK same, but only from 2025 on", [("month_ends = closes.loc[last_days]",
            "month_ends = closes.loc[last_days.where(last_days < pd.Timestamp('2025-01-01'), first_days)]")]),
        ("PEEK run() ranks on tomorrow's close", [(decide_line, "picks = decide(closes[funds].shift(-1), top, months)")]),
        ("PEEK run() ranks a month ahead", [(decide_line, "picks = decide(closes[funds].shift(-21), top, months)")]),
        ("TIME trades at the previous close", [(over, ""), (day, "        owned = owned * (overnight[i] if i in trades else 1)\n" + day),
            ("        if i in trades:", "        if i > 0 and i not in trades:\n            owned = owned * overnight[i]\n        if i in trades:")]),
        ("TIME same, but not on the first day", [(over, ""), (day, "        owned = owned * (overnight[i] if i in trades and i else 1)\n" + day),
            ("        if i in trades:", "        if i > 0 and i not in trades:\n            owned = owned * overnight[i]\n        if i in trades:")]),
        ("TIME ranks an unfinished month", [("    last_days, first_days =", "    new_month[-1] = True\n    last_days, first_days =")]),
        ("TIME 11-month lookback, not 12", [("shift(months)", "shift(months if months < 12 else 11)")]),
        ("COST none on sales", [(traded, "np.maximum(trades[i] * total - owned, 0).sum()")]),
        ("COST none on trims and top-ups", [(traded, "(np.abs(trades[i] * total - owned) * ((owned == 0) | (trades[i] == 0))).sum()")]),
        ("COST none on first purchase", [("cost * traded)", "cost * traded * (i > 0))")]),
        ("COST none from 2010 on", [("cost * traded)", "cost * traded * (days[i].year < 2010))")]),
        ("COST rule trades free inside run()", [(rule_line, '"Rule": simulate(picks, opens, closes, 0)')]),
        ("DATA SPY gets no dividends", [('        opens[ticker] =', '        if ticker == BENCHMARK:\n            closes[ticker] = table["close"]\n        opens[ticker] ='),
            ('table["adj_close"] / table["close"]', 'closes[ticker] / table["close"]')]),
        ("DATA nobody gets dividends", [('closes[ticker] = table["adj_close"]', 'closes[ticker] = table["close"]'),
            ('table["open"] * table["adj_close"] / table["close"]', 'table["open"]')]),
        ("DATA opens not dividend-adjusted", [('table["open"] * table["adj_close"] / table["close"]', 'table["open"]')]),
        ("FAIR all-ten pays ten times the cost", [('simulate(equal, opens, closes, cost)', 'simulate(equal, opens, closes, 10 * cost)')]),
    ]
    source = (ROOT / "sectors.py").read_text(encoding="utf-8")

    def one(item):
        i, (label, changes) = item
        d = tmp / ("copy%d" % i)
        d.mkdir()
        code = source
        for old, new in changes:
            assert old in code, (label, old)
            code = code.replace(old, new, 1)
        for f in ("settings.py", "backtest.py", "check_sectors.py"):
            shutil.copy(ROOT / f, d / f)
        s = (d / "settings.py").read_text(encoding="utf-8")
        s = s.replace('DATA = ROOT / "data"', 'DATA = ROOT.parent / "data"', 1)   # share one copy of the prices
        (d / "settings.py").write_text(s, encoding="utf-8")
        (d / "sectors.py").write_text(code, encoding="utf-8")
        go = lambda *a: subprocess.run([sys.executable, "-B", *a], cwd=d, capture_output=True, text=True)
        return label, go("check_sectors.py"), go("-c", "import sectors\nfor v in sectors.run()[0].values(): print(v.iloc[-1])")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copytree(ROOT / "data" / "sectors", tmp / "data" / "sectors")
        with ThreadPoolExecutor(4) as pool:
            out = list(pool.map(one, enumerate(breaks)))
    print("\nBroken copies of sectors.py, each run through a copy of check_sectors.py")
    print("  %-39s %-7s %7s %6s %7s  %s" % ("what was broken", "checks", "rule $", "SPY $", "ten $", "which check failed"))
    words = (("hand days", "trades on the first"), ("hand picks", "rose most"), ("hand sum", "after costs"),
             ("future", "changing future"), ("three funds", "always owns"), ("every month", "none skipped"),
             ("SPY sum", "holding SPY"), ("same days", "same days"), ("costs", "trading costs"))
    missed = []
    for label, chk, fin in out:
        fails = [x for x in chk.stdout.splitlines() if x.strip().startswith("FAIL")]
        why = ", ".join(k for k, w in words if any(w in x for x in fails))
        if chk.returncode and not fails:
            why = "crashed: " + chk.stderr.strip().splitlines()[-1]
        if not chk.returncode and not label.startswith("no change"):
            missed.append(label)
        money = [float(x) for x in fin.stdout.split()] or [np.nan] * 3
        print("  %-39s %-7s %7.0f %6.0f %7.0f  %s" % (label, "FAIL" if chk.returncode else "PASS", *money, why or "-"))
    print("Missed %d of %d breaks: %s" % (len(missed), len(breaks) - 1, "; ".join(missed)))


# ---------------------------------------------------------------- 3. settings
TALLY = []


def show(label, r, tally=True):
    if tally:
        TALLY.append(r)
    print("  %-34s %6.0f %6.0f %6.0f   %4.0f%% %4.0f%% %4.0f%%   %-4s %s" % (
        label, *r[:3], *[100 * x for x in r[3:]], "yes" if r[0] > r[1] else "no", "yes" if r[0] > r[2] else "no"))


def no_trim(w, rows, cost=COST):
    """Only swap. Money from funds sold is split equally over the new ones."""
    held, cash, vals = np.zeros(N10), 100.0, []
    for i, a in enumerate(rows):
        b = rows[i + 1] if i + 1 < len(rows) else len(C)
        if i:
            held = held * (O[a] / O[rows[i - 1]])
        want = w[i] > 0
        out, new = (held > 0) & ~want, want & (held == 0)
        if new.any():
            money = cash + held[out].sum() * (1 - cost)
            held = np.where(out, 0, held)
            held[new] = money / (1 + cost) / new.sum()
            cash = 0.0
        vals.append((C[a:b] / O[a]) @ held)
    v = np.concatenate(vals)
    return v[-1], (v / np.maximum.accumulate(v) - 1).min()


def settings():
    title("3. OTHER SETTINGS (rule, SPY and equal holding always over the same days)")
    print("  %-34s %6s %6s %6s   %5s %5s %5s   %s" % ("", "rule", "SPY", "equal", "rule", "SPY", "equal", "rule beats"))
    print("  %-34s %6s %6s %6s   %17s   %s" % ("", "$", "$", "$", "worst drop", "SPY  equal"))
    show("THE RULE AS WRITTEN", BASE)
    print("Lookback (own 3)")
    for m in [*range(3, 12), 13, 14, 15, 18, 24]:
        w, d = picks(m)
        show("  %d months" % m, compare(w, d + 1))
    print("How many funds (12 months)")
    for k in (1, 2, 4, 5):
        w, d = picks(top=k)
        show("  top %d" % k, compare(w, d + 1))
    print("Trading cost")
    for c in (0, .0005, .002, .003, .005):
        show("  %.2f%%" % (100 * c), compare(BASE_W, BASE_D + 1, cost=c))
    lo, hi = 0.0, .01
    for _ in range(40):
        mid = (lo + hi) / 2
        r = compare(BASE_W, BASE_D + 1, cost=mid)
        lo, hi = (mid, hi) if r[0] > r[1] else (lo, mid)
    print("    the lead over SPY is gone once each trade costs %.3f%%" % (100 * lo))
    print("Other fair readings")
    w, d = picks(skip=1)
    show("  skip the latest month", compare(w, d + 1))
    w, d = picks(rank=RAW.to_numpy())
    show("  rank without dividends", compare(w, d + 1))
    show("  trade at that day's close", compare(BASE_W, BASE_D + 1, price=(C, SC)))
    m, dd = no_trim(BASE_W, BASE_D + 1)
    show("  never trim, only swap", (m, *BASE[1:3], dd, *BASE[4:]))
    print("Deciding later in the month (trading days after month end)")
    for off in range(1, 19):
        w, d = picks(offset=off)
        show("  %d days later" % off, compare(w, d + 1))
    n = len(TALLY)
    print("Of these %d settings: rule beat SPY in %d, beat equal holding in %d, beat both in %d," % (
        n, sum(r[0] > r[1] for r in TALLY), sum(r[0] > r[2] for r in TALLY), sum(r[0] > max(r[1:3]) for r in TALLY)))
    print("  had a smaller worst drop than SPY in %d, than equal holding in %d" % (
        sum(r[3] > r[4] for r in TALLY), sum(r[3] > r[5] for r in TALLY)))
    late = TALLY[-18:]
    print("  decision-day group only: beat SPY in %d of 18; rule $%.0f to $%.0f" % (
        sum(r[0] > r[1] for r in late), min(r[0] for r in late), max(r[0] for r in late)))

    print("\nGrid: rule $ by lookback (down) and number of funds (across); * = beat SPY ($%.0f)" % BASE[1])
    grid = {}
    print("  months " + "".join("%9s" % ("top %d" % k) for k in range(1, 6)))
    for m in range(3, 13):
        for k in range(1, 6):
            w, d = picks(m, k)
            grid[m, k] = compare(w, d + 1)
        print("  %6d " % m + "".join("%8.0f%s" % (grid[m, k][0], "*" if grid[m, k][0] > grid[m, k][1] else " ")
                                     for k in range(1, 6)))
    g = list(grid.values())
    print("  of %d: beat SPY %d, beat equal %d, smaller worst drop than SPY %d, than equal %d" % (
        len(g), sum(r[0] > r[1] for r in g), sum(r[0] > r[2] for r in g),
        sum(r[3] > r[4] for r in g), sum(r[3] > r[5] for r in g)))
    vals = sorted((r[0] for r in g), reverse=True)
    print("  the rule as written ranks %d of %d; middle setting $%.0f" % (
        1 + sum(v > BASE[0] for v in vals), len(vals), np.median(vals)))


def dates():
    print("\nOTHER START AND END DATES (exact restarts, each paying its own first purchase)")
    path, after = sim(BASE_W[None], BASE_D + 1, O, C, path=True)
    ep, ea = sim(np.full((1, *BASE_W.shape), 1 / N10), BASE_D + 1, O, C, path=True)
    rows = BASE_D + 1
    base = rows[0]
    ends = np.append(rows[1:] - 1, len(C) - 1)

    def worth(p, a, s, e):
        return 100 * (1 - COST) * p[0, e - base] / a[0, s]

    spy = lambda s, e: 100 * (1 - COST) * SC[e, 0] / SO[rows[s], 0]
    last = len(C) - 1
    for lab, pairs in (
            ("every start month, to today, at least 1 year", [(s, last) for s in range(len(rows)) if last - rows[s] >= 251]),
            ("every start month, to today, at least 5 years", [(s, last) for s in range(len(rows)) if last - rows[s] >= 1259]),
            ("same start, every month-end finish after 1 year", [(0, e) for e in ends if e - base >= 251]),
            ("every start and finish, at least 5 years", [(s, e) for s in range(len(rows)) for e in ends if e - rows[s] >= 1259]),
            ("every start and finish, at least 10 years", [(s, e) for s in range(len(rows)) for e in ends if e - rows[s] >= 2519])):
        r = np.array([(worth(path, after, s, e), spy(s, e), worth(ep, ea, s, e)) for s, e in pairs])
        print("  %-48s beat SPY %5d of %5d (%2.0f%%), equal %2.0f%%, middle rule/SPY %.2f" % (
            lab, (r[:, 0] > r[:, 1]).sum(), len(r), 100 * (r[:, 0] > r[:, 1]).mean(),
            100 * (r[:, 0] > r[:, 2]).mean(), np.median(r[:, 0] / r[:, 1])))
    print("  Starts by first purchase, to 2026-12-23: rule / SPY / equal, worst drops")
    for y in range(2007, 2026):
        s = int(np.flatnonzero(DAYS[rows] >= pd.Timestamp(y, 6 if y == 2007 else 1, 1))[0])
        r = compare(BASE_W[s:], rows[s:])
        print("    %s  $%4.0f / $%4.0f / $%4.0f   %4.0f%% / %4.0f%% / %4.0f%%" % (
            DAYS[rows[s]].date(), *r[:3], *[100 * x for x in r[3:]]))


# ---------------------------------------------------------------- 4. leave one out
def leave_out():
    title("4. LEAVING OUT EACH FUND IN TURN (same dates, own the top 3 of the other nine)")
    print("  %-10s %8s %8s %12s %10s %10s" % ("left out", "rule $", "SPY $", "nine equal $", "rule drop", "beats"))
    rows = []
    for f in [None] + FUNDS:
        mask = np.array([x != f for x in FUNDS])
        w, d = picks(funds=mask)
        r = compare(w, d + 1, funds=mask)
        if f:
            rows.append((r[0], f, r))
        beats = " and ".join(n for n, i in (("SPY", 1), ("equal", 2)) if r[0] > r[i]) or "neither"
        print("  %-10s %8.0f %8.0f %12.0f %9.1f%% %10s" % (f or "nothing", *r[:3], 100 * r[3], beats))
    rows.sort()
    print("  From most to least missed: " + ", ".join("%s %+.0f" % (f, m - BASE[0]) for m, f, _ in rows))
    print("  Rule beat SPY in %d of 10, equal holding in %d of 10, smaller worst drop than SPY in %d of 10" % (
        sum(r[0] > r[1] for *_, r in rows), sum(r[0] > r[2] for *_, r in rows), sum(r[3] > r[4] for *_, r in rows)))
    print("  Without ITA at other settings (lookback 3 to 12, top 1 to 5):")
    mask = np.array([x != "ITA" for x in FUNDS])
    g, h = [], []
    for m in range(3, 13):
        for k in range(1, 6):
            w, d = picks(m, k, funds=mask)
            g.append(compare(w, d + 1, funds=mask))
            h.append(compare(*[(a, b + 1) for a, b in [picks(m, k)]][0]))
    print("    beat SPY in %d of 50, nine equal in %d of 50; ITA helped in %d of 50; with ITA beat SPY in %d of 50" % (
        sum(r[0] > r[1] for r in g), sum(r[0] > r[2] for r in g), sum(a[0] > b[0] for a, b in zip(h, g)),
        sum(r[0] > r[1] for r in h)))
    print("  $100 in each fund alone, same dates")
    alone = sorted(((100 * (1 - COST) * C[-1, i] / O[BASE_D[0] + 1, i], f) for i, f in enumerate(FUNDS)), reverse=True)
    print("    " + ", ".join("%s %.0f" % (f, v) for v, f in alone))


# ---------------------------------------------------------------- 5. luck
def luck(R, S, E):
    title("5. LUCK")
    diff = np.log((R / S).to_numpy())
    m = np.diff(np.append(0, diff[np.append((BASE_D[1:] - BASE_D[0] - 1), len(diff) - 1)]))
    sd = m.std(ddof=1) * np.sqrt(len(m))
    print("Month by month the rule and SPY differed by %.1f points (typical size). Over %d months that adds"
          % (100 * m.std(ddof=1), len(m)))
    print("  up to a random swing of about -%.0f%% to +%.0f%% in final money. The actual lead is %+.1f%% (%.2f swings)."
          % (100 - 100 * np.exp(-sd), 100 * np.exp(sd) - 100, 100 * np.exp(m.sum()) - 100, m.sum() / sd))

    rng = np.random.default_rng(4)
    own = BASE_W > 0
    T = len(own)
    swaps = (own[1:] & ~own[:-1]).sum(1)
    k = 20000
    # A: start with three random funds; each month swap as many as the rule did, at random
    now = np.zeros((k, N10), bool)
    np.put_along_axis(now, np.argsort(rng.random((k, N10)), 1)[:, :3], True, 1)
    A = np.zeros((k, T, N10), np.float32)
    A[:, 0] = now / 3
    for t in range(1, T):
        n = swaps[t - 1]
        if n:
            u = rng.random((k, N10))
            leave = np.argsort(np.where(now, u, 9), 1)[:, :n]
            join = np.argsort(np.where(now, 9, u), 1)[:, :n]
            np.put_along_axis(now, leave, False, 1)
            np.put_along_axis(now, join, True, 1)
        A[:, t] = now / 3
    assert np.allclose(A.sum(2), 1) and ((A[:, 1:] > 0) & (A[:, :-1] == 0)).sum((1, 2)).min() == swaps.sum()
    # B: the rule's own picks with the fund names shuffled
    B = np.stack([BASE_W[:, rng.permutation(N10)] for _ in range(5000)])
    # C: the rule's own picks slid to other months, wrapping round
    D = np.stack([np.roll(BASE_W, s, 0) for s in range(1, T)])
    rows = BASE_D + 1
    lo = {"2007-09": ("2007-10-09", "2009-03-09"), "2020": ("2020-02-19", "2020-03-23"), "2022": ("2022-01-03", "2022-10-12")}
    for lab, W in (("A. three random funds, same number of swaps each month", A),
                   ("B. the rule's pattern, fund names shuffled", B),
                   ("C. the rule's picks, slid to other months", D)):
        f, dr = sim(W, rows, O, C)
        print("\n%s (%d tries)" % (lab, len(W)))
        print("  final money: middle $%.0f, 5%% to 95%% $%.0f to $%.0f" % (np.median(f), *np.percentile(f, [5, 95])))
        print("  as much money as the rule: %.1f%%; more than SPY: %.1f%%" % (100 * (f >= BASE[0]).mean(), 100 * (f > BASE[1]).mean()))
        print("  worst drop: middle %.0f%%, 5%% to 95%% %.0f%% to %.0f%%" % (100 * np.median(dr), *100 * np.percentile(dr, [5, 95])))
        print("  worst drop as small as the rule's: %.1f%%; smaller than SPY's: %.1f%%" % (100 * (dr >= BASE[3]).mean(), 100 * (dr > BASE[4]).mean()))
        print("  both as much money and as small a drop: %.1f%%" % (100 * ((f >= BASE[0]) & (dr >= BASE[3])).mean()))
        if W is A:
            path, _ = sim(W[:5000], rows, O, C, path=True)
            pos = lambda d: DAYS.get_loc(pd.Timestamp(d)) - rows[0]
            real, _ = sim(BASE_W[None], rows, O, C, path=True)
            for name, (a, b) in lo.items():
                x = path[:, pos(b)] / path[:, pos(a)] - 1
                me = real[0, pos(b)] / real[0, pos(a)] - 1
                print("    %s crash: rule %.0f%%, middle random %.0f%%; random did as well in %.0f%% (first 5000 tries)"
                      % (name, 100 * me, 100 * np.median(x), 100 * (x >= me).mean()))

    print("\nIs the smaller worst drop one crash? Restart after 2009-03-09 and look again")
    s = int(np.flatnonzero(DAYS[rows] > pd.Timestamp("2009-03-09"))[0])
    r = compare(BASE_W[s:], rows[s:])
    print("  from %s: money rule $%.0f, SPY $%.0f, equal $%.0f; worst drop rule %.1f%%, SPY %.1f%%, equal %.1f%%"
          % (DAYS[rows[s]].date(), *r[:3], *[100 * x for x in r[3:]]))
    f, dr = sim(A[:5000, s:], rows[s:], O, C)
    print("  random funds with a worst drop as small as the rule's: %.0f%%; with as much money: %.0f%%" % (
        100 * (dr >= r[3]).mean(), 100 * (f >= r[0]).mean()))
    print("  2007-09 crash in pieces: rule, SPY, all ten")
    for a, b in (("2007-10-09", "2008-05-20"), ("2008-05-20", "2008-09-30"), ("2008-09-30", "2009-03-09")):
        print("    %s to %s: %+5.1f%%, %+5.1f%%, %+5.1f%%" % (a, b, *[100 * (v[b] / v[a] - 1) for v in (R, S, E)]))
    vol = lambda v: 100 * v.pct_change().std() * np.sqrt(252)
    print("  day-to-day swings, yearly rate: rule %.1f%%, SPY %.1f%%, all ten %.1f%%" % (vol(R), vol(S), vol(E)))


if __name__ == "__main__":
    print("Attack test, step 4. Money figures are what $100 became.")
    checks_of_this_script()
    R, S, E = readme()
    cheating()
    settings()
    dates()
    leave_out()
    luck(R, S, E)
