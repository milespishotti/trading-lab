"""Attack on the step 2 claims. Prints every number that report.md uses.

Run from the project folder:  python skeptic/step2/attack_test.py
Needs pandas and numpy. Takes under a minute. Changes no project file: broken
copies of the code live in a temporary folder that is deleted at the end.
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(ROOT), str(HERE)]

import numpy as np
import pandas as pd

import backtest as bt
import blind_test as blind

NAMES = ["SPY", "LMT", "NOC", "RTX", "RKLB", "NVDA", "MSFT", "PLTR"]
T = {n: bt.load(n) for n in NAMES}
H = {n: bt.rule(T[n]) for n in NAMES}
COST = 0.001


def title(text):
    print("\n" + "=" * 78 + "\n" + text + "\n" + "=" * 78)


def pair(name, holding, cost=COST):
    """Final dollars and worst drops for the rule and for holding, same days."""
    always = pd.Series(True, index=holding.index)
    r, h = bt.simulate(T[name], holding, cost), bt.simulate(T[name], always, cost)
    return r.iloc[-1], h.iloc[-1], bt.worst_drop(r), bt.worst_drop(h)


def table_check():
    title("1. README TABLE AGAINST THE BLIND SCRIPT")
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    number = lambda s: float(re.sub(r"[*$,%\s]", "", s))
    bad, gap, dropgap = 0, 0, 0
    print("%-5s %17s %17s %17s %13s" % ("", "rule $ (R / B)", "hold $ (R / B)",
                                       "drops % (R / B)", "trades (R/B)"))
    for name in NAMES:
        row = re.search(r"^\| %s \| (.*?) \|\s*$" % name, text, re.M).group(1).split("|")
        start, (rule, hold, rd, hd, trades) = row[0].strip(), map(number, row[1:])
        b = blind.run(pd.read_csv(ROOT / "data" / (name + ".csv")))
        theirs = pair(name, H[name])
        gap = max(gap, abs(theirs[0] / b["rule"] - 1), abs(theirs[1] / b["hold"] - 1))
        dropgap = max(dropgap, abs(theirs[2] - b["rule_drop"]), abs(theirs[3] - b["hold_drop"]))
        month = pd.Timestamp(b["start"]).strftime("%b %Y")
        miss = [rule != round(b["rule"]), hold != round(b["hold"]), rd != round(100 * b["rule_drop"]),
                hd != round(100 * b["hold_drop"]), trades != len(b["trades"]), start != month]
        bad += sum(miss)
        print("%-5s %7.0f /%8.2f %7.0f /%8.2f %3.0f %3.0f /%4.0f %3.0f %6d / %d" % (
            name, rule, b["rule"], hold, b["hold"], rd, hd,
            round(100 * b["rule_drop"]), round(100 * b["hold_drop"]), trades, len(b["trades"])))
    print("R = README, B = blind. Cells that do not match after rounding: %d of 48" % bad)
    print("Largest gap, backtest.py against blind, unrounded: money %.1e, worst drop %.1e"
          % (gap, dropgap))


def settings():
    title("2. OTHER SETTINGS (rule dollars as a % of buy-and-hold dollars; over 100 = rule won)")
    head = "%-24s" + "%7s" * 8 + "  %s"
    print(head % ("", *NAMES, "rule lost on"))

    def line(label, results):
        ratios = [r[0] / r[1] for r in results]
        print(("%-24s" + "%7.0f" * 8 + "  %d of 8; smaller worst drop on %d") % (
            label, *[100 * x for x in ratios], sum(x < 1 for x in ratios),
            sum(r[2] > r[3] for r in results)))

    print("Trading cost, 200-day average")
    for cost in (0, .0005, .001, .002, .005):
        line("  cost %.2f%%" % (100 * cost), [pair(n, H[n], cost) for n in NAMES])
    print("Length of average, each test starting as soon as its own average exists")
    for days in (20, 50, 100, 150, 180, 190, 200, 210, 220, 250, 300):
        line("  %d days" % days, [pair(n, bt.rule(T[n], days)) for n in NAMES])
    print("Length of average, all starting on the 200-day test's start date")
    for days in (20, 50, 100, 150, 180, 190, 200):
        line("  %d days" % days, [pair(n, bt.rule(T[n], days).loc[H[n].index[0]:]) for n in NAMES])
    print("Average worked out from dividend-adjusted closes")
    res = []
    for n in NAMES:
        t = T[n].copy()
        t["close"] = t["adj_close"]
        res.append(pair(n, bt.rule(t)))
    line("  200 days", res)

    print("\nDollar results for NVDA and PLTR by average length (own start): rule / hold")
    for days in (50, 100, 150, 200, 250, 300):
        a, b = pair("NVDA", bt.rule(T["NVDA"], days)), pair("PLTR", bt.rule(T["PLTR"], days))
        print("  %3d days   NVDA %7.0f / %7.0f    PLTR %6.0f / %6.0f" % (days, *a[:2], *b[:2]))

    print("\nAll average lengths from 50 to 300 in steps of 5 (51 lengths, own start)")
    for n in NAMES:
        rs = [(d, pair(n, bt.rule(T[n], d))) for d in range(50, 301, 5)]
        wins = [d for d, r in rs if r[0] > r[1]]
        print("  %-5s rule won at %2d of 51; smaller worst drop at %2d of 51; won at: %s" % (
            n, len(wins), sum(r[2] > r[3] for _, r in rs), ", ".join(map(str, wins)) or "none"))


def dates():
    title("3. OTHER START AND END DATES (200-day average, 0.1% cost)")
    print("Every start and end 21 trading days apart, at least 252 trading days long")
    for n in NAMES:
        idx = H[n].index
        won = total = to_end = end_won = from_start = start_won = 0
        for s in range(0, len(idx) - 251, 21):
            for e in [*range(s + 251, len(idx) - 1, 21), len(idx) - 1]:
                x = pair_fast(n, s, e)
                won += x > 1
                total += 1
                if e == len(idx) - 1:
                    to_end += 1
                    end_won += x > 1
                if s == 0:
                    from_start += 1
                    start_won += x > 1
        print("  %-5s rule won %4d of %4d windows (%2.0f%%); other starts, same end: %3d of %3d;"
              " same start, other ends: %3d of %3d" % (
                  n, won, total, 100 * won / total, end_won, to_end, start_won, from_start))
    print("\nEnding every test early")
    for day in ("2025-12-31", "2026-10-06", "2026-12-23"):
        vals = [pair(n, H[n].loc[:day]) for n in NAMES]
        print("  end %s: rule lost on %d of 8; NVDA %.0f / %.0f; PLTR %.0f / %.0f; SPY %.0f / %.0f"
              % (day, sum(v[0] < v[1] for v in vals), *vals[5][:2], *vals[7][:2], *vals[0][:2]))
    for n in ("NVDA", "PLTR"):
        r, h, _ = bt.run(n)
        ahead = r > h
        flips = ahead.index[ahead != ahead.shift(1)]
        print("  %s: rule ahead on %.0f%% of days; last change of leader %s; ahead on 2026-10-06: %s"
              % (n, 100 * ahead.mean(), flips[-1].date(), bool(ahead.loc["2026-10-06"])))


PARTS = {}


def pair_fast(name, s, e):
    """Rule / hold ratio for a window, both starting in cash at the open of row s."""
    if name not in PARTS:
        t, h = T[name], H[name]
        close = t["adj_close"]
        open_ = t["open"] * close / t["close"]
        over = np.log((open_ / close.shift(1)).loc[h.index]).to_numpy()
        day = np.log((close / open_).loc[h.index]).to_numpy()
        PARTS[name] = over, day, h.to_numpy()
    over, day, h = PARTS[name]
    return np.exp(gain(over[s:e + 1], day[s:e + 1], h[s:e + 1])[0]
                  - gain(over[s:e + 1], day[s:e + 1], np.ones(e + 1 - s, bool))[0])


def gain(over, day, h, cost=COST):
    before = np.r_[False, h[:-1]]
    steps = over * before + day * h + np.log(1 - cost) * (h != before)
    return steps.sum(), steps


def luck():
    title("4. LUCK: THE SAME BUY-AND-SELL PATTERN SLID TO OTHER DATES")
    print("Every slide of 21+ days is tried; days pushed off the end wrap to the start.")
    print("'better' = share of slides that ended with at least as much money as the real rule.")
    print("'win' = share of slides that beat buy and hold.")
    print("'gentler' = share of slides whose worst drop was no bigger than the real rule's.")
    wins8 = {}
    for n in NAMES:
        pair_fast(n, 0, 1)
        over, day, h = PARTS[n]
        real, steps = gain(over, day, h)
        hold, hsteps = gain(over, day, np.ones(len(h), bool))

        def drop(s):
            v = np.cumsum(s)
            return np.exp((v - np.maximum.accumulate(v)).min()) - 1
        real_drop, hold_drop = drop(steps), drop(hsteps)
        got = [gain(over, day, np.roll(h, k)) for k in range(21, len(h) - 20)]
        end = np.array([g[0] for g in got])
        drops = np.array([drop(g[1]) for g in got])
        wins8[n] = (end > hold).mean()
        assert abs(100 * np.exp(real) - pair(n, H[n])[0]) < 1e-6
        print("  %-5s %4d slides: better %3.0f%%, win %3.0f%%, typical slide $%6.0f (rule $%6.0f),"
              " gentler %3.0f%%, any smaller drop than holding %3.0f%%" % (
                  n, len(end), 100 * (end >= real).mean(), 100 * wins8[n],
                  100 * np.exp(np.median(end)), 100 * np.exp(real),
                  100 * (drops >= real_drop).mean(), 100 * (drops > hold_drop).mean()))
    print("  Average number of wins out of 8 for a skill-free slide: %.1f (real rule: 2)"
          % sum(wins8.values()))
    none = np.prod([1 - p for p in wins8.values()])
    one = sum(p / (1 - p) for p in wins8.values()) * none
    print("  Chance of 2 or more wins for skill-free slides, if stocks were independent: %.0f%%"
          % (100 * (1 - none - one)))

    print("\nA simpler rival: always keep a fixed share in the stock, the rest in cash,")
    print("rebalanced daily, no cost, no interest. Share = how often the rule owned the stock.")
    for n in NAMES:
        over, day, h = PARTS[n]
        w = h.mean()
        v = np.cumprod(1 + w * (np.exp(over + day) - 1))
        r = pair(n, H[n])
        print("  %-5s share %2.0f%%: rival $%6.0f, worst drop %3.0f%%;  rule $%6.0f, worst drop %3.0f%%"
              % (n, 100 * w, 100 * v[-1], 100 * bt.worst_drop(pd.Series(v)), r[0], 100 * r[2]))
    over, day, h = PARTS["SPY"]
    target = pair("SPY", H["SPY"])[2]
    for w in np.arange(1, 0, -.01):
        v = pd.Series(np.cumprod(1 + w * (np.exp(over + day) - 1)))
        if bt.worst_drop(v) >= target:
            break
    print("  SPY rival with the rule's own worst drop: %.0f%% in SPY gives $%.0f, worst drop %.1f%%"
          % (100 * w, 100 * v.iloc[-1], 100 * bt.worst_drop(v)))


def crashes():
    title("5. CRASHES")
    for n, size in (("SPY", .10), ("NVDA", .30)):
        r, h, _ = bt.run(n)
        print("%s falls of %d%% or more: high to low, then high to full recovery" % (n, 100 * size))
        for hi, lo, back in bt.crashes(h, size):
            f = lambda v, d: 100 * (v[d] / v[hi] - 1)
            tail = ("by %s: rule %+6.1f%%, hold %+5.1f%%" % (back.date(), f(r, back), f(h, back))
                    if back is not None else "not recovered yet")
            print("  %s to %s: rule %+6.1f%%, hold %+6.1f%%; %s"
                  % (hi.date(), lo.date(), f(r, lo), f(h, lo), tail))
    print("All eight stocks, falls of 20% or more")
    soft = total = behind = recovered = 0
    for n in NAMES:
        r, h, _ = bt.run(n)
        for hi, lo, back in bt.crashes(h, .20):
            total += 1
            soft += r[lo] / r[hi] > h[lo] / h[hi] + .01
            if back is not None:
                recovered += 1
                behind += r[back] / r[hi] < h[back] / h[hi] - .01
    print("  rule fell less (by over 1 point) in %d of %d; of %d that recovered, rule was behind"
          " (by over 1 point) at recovery in %d" % (soft, total, recovered, behind))
    print("SPY trades around the 2020 crash (opening prices, dividend-adjusted)")
    show_trades("SPY", "2020-02-19", "2020-08-10")
    print("What each SPY trip to cash did from the 2020 high to the recovery (rule against hold)")
    near = [x for x in trades("SPY") if pd.Timestamp("2020-02-19") <= x[0] <= pd.Timestamp("2020-08-10")]
    total = (1 - COST) ** len(near)
    for (d1, _, p1), (d2, _, p2) in zip(near[::2], near[1::2]):
        total *= p1 / p2
        days = T["SPY"].index.get_loc(d2) - T["SPY"].index.get_loc(d1)
        print("  sold %s, back %s (%d trading days): %+.1f%%" % (d1.date(), d2.date(), days, 100 * (p1 / p2 - 1)))
    print("  %d trades at 0.1%%: %+.1f%%. All together: %+.1f%%"
          % (len(near), 100 * ((1 - COST) ** len(near) - 1), 100 * (total - 1)))
    print("NVDA trades from 2026-10-06 on")
    show_trades("NVDA", "2026-10-06", "2026-12-23")
    close = T["NVDA"]["adj_close"]
    top, low = close["2026-10-06"], close["2026-12-15"]
    print("  NVDA adjusted close: %.2f on 2026-10-06, %.2f on 2026-12-15, a fall of %.1f%%"
          % (top, low, 100 * (1 - low / top)))
    sells = [(d, p) for d, side, p in trades("NVDA") if side == "sell" and d >= pd.Timestamp("2026-10-06")]
    d, p = sells[-1]
    print("  last sale %s at %.2f, after %.0f%% of that fall (in dollars per share)"
          % (d.date(), p, 100 * (top - p) / (top - low)))


def trades(name):
    t, h = T[name], H[name]
    open_ = t["open"] * t["adj_close"] / t["close"]
    change = h != h.shift(1, fill_value=False)
    return [(d, "buy" if h[d] else "sell", open_[d]) for d in h.index[change]]


def show_trades(name, a, b):
    for d, side, p in trades(name):
        if pd.Timestamp(a) <= d <= pd.Timestamp(b):
            print("  %s %-4s at %8.2f" % (d.date(), side, p))


def whipsaw():
    title("6. WHERE THE MONEY WENT (is it 'sideways prices'?)")
    print("The rule differs from holding only while in cash. Each trip to cash costs or saves")
    print("money. Multiply every trip together and you get rule / hold exactly.")
    print("Short trip = 10 trading days or fewer in cash.")
    print("%-5s %7s %9s %13s %13s %9s %10s" % ("", "trades", "rule/hold", "short trips",
                                               "long trips", "costs", "rebought"))
    print("%-5s %7s %9s %13s %13s %9s %10s" % ("", "", "", "(n) effect", "(n) effect", "effect", "higher"))
    for n in NAMES:
        t, h = T[n], H[n]
        tr = trades(n)
        pos = {d: i for i, d in enumerate(h.index)}
        first_open = (t["open"] * t["adj_close"] / t["close"])[h.index[0]]
        last = t["adj_close"].iloc[-1]
        spells = [] if tr[0][0] == h.index[0] else [(pos[tr[0][0]], tr[0][2] / first_open, True)]
        for i, (d, side, p) in enumerate(tr):
            if side == "sell":
                if i + 1 < len(tr):
                    spells.append((pos[tr[i + 1][0]] - pos[d], tr[i + 1][2] / p, True))
                else:
                    spells.append((len(h) - pos[d], last / p, False))
        short = [g for k, g, _ in spells if k <= 10]
        long_ = [g for k, g, _ in spells if k > 10]
        costs = (1 - COST) ** (len(tr) - 1)
        s, l = 1 / np.prod(short), 1 / np.prod(long_)
        r = pair(n, h)
        assert abs(s * l * costs / (r[0] / r[1]) - 1) < 1e-9
        done = [g > 1 for _, g, d in spells if d]
        print("%-5s %7d %8.0f%% (%2d) %7.0f%% (%2d) %7.0f%% %8.0f%% %5d of %d" % (
            n, len(tr), 100 * r[0] / r[1], len(short), 100 * s, len(long_), 100 * l,
            100 * costs, sum(done), len(done)))
    print("Below 100% = that part left the rule with less than holding.")
    print("LMT with no trading cost at all: rule $%.0f, hold $%.0f" % pair("LMT", H["LMT"], 0)[:2])

    print("\nCalendar years 2017 to 2026, all stocks together, grouped by how holding did")
    rows = []
    for n in NAMES:
        r, h, hold = bt.run(n)
        yr = lambda v: v.groupby(v.index.year).last().pct_change()
        n_tr = (hold != hold.shift(1, fill_value=False)).groupby(hold.index.year).sum()
        rows.append(pd.DataFrame({"r": yr(r), "h": yr(h), "t": n_tr, "name": n}).dropna())
    d = pd.concat(rows)
    d["rel"] = (1 + d.r) / (1 + d.h) - 1
    for lab, m in (("fell over 10%", d.h < -.1), ("within 10% (sideways)", d.h.abs() <= .1),
                   ("rose 10 to 40%", (d.h > .1) & (d.h <= .4)), ("rose over 40%", d.h > .4)):
        g = d[m]
        print("  %-22s %2d stock-years: rule against hold: middle %+5.1f%%, average %+5.1f%%; behind in %2d; trades a year %.1f"
              % (lab, len(g), 100 * g.rel.median(), 100 * g.rel.mean(), (g.rel < 0).sum(), g.t.mean()))
    print("LMT year by year: hold / rule / trades / rule against hold")
    lmt = d[d.name == "LMT"]
    for y, g in lmt.iterrows():
        print("  %d  %+4.0f%% / %+4.0f%% / %2d / %+4.0f%%" % (y, 100 * g.h, 100 * g.r, g.t, 100 * g.rel))
    flat = lmt[lmt.h.abs() <= .1]
    print("  sideways years (%s) multiply to %.0f%% of holding; the other years to %.0f%%" % (
        ", ".join(map(str, flat.index)), 100 * (1 + flat.rel).prod(),
        100 * (1 + lmt.drop(flat.index).rel).prod()))


def interest():
    title("7. CAVEATS: INTEREST ON CASH, RISING MARKET, FIRST 200 DAYS")
    print("Rule dollars as % of holding if idle cash earned a made-up steady yearly rate")
    for rate in (0, .02, .04):
        out = []
        for n in NAMES:
            pair_fast(n, 0, 1)
            over, day, h = PARTS[n]
            extra = np.log(1 + rate) / 252 * (~h).sum()
            out.append(np.exp(gain(over, day, h)[0] + extra - gain(over, day, np.ones(len(h), bool))[0]))
        print(("  %.0f%%: " + "%s %.0f  " * 8 + "lost on %d of 8") % (
            100 * rate, *[x for n, v in zip(NAMES, out) for x in (n, 100 * v)], sum(v < 1 for v in out)))
    print("Buy and hold ended above $100 on %d of 8; smallest $%.0f, largest $%.0f" % (
        sum(pair(n, H[n])[1] > 100 for n in NAMES), min(pair(n, H[n])[1] for n in NAMES),
        max(pair(n, H[n])[1] for n in NAMES)))
    first = T["SPY"]["close"].rolling(200).mean().first_valid_index()
    print("SPY: day 200 is %s, first 200-day average is on %s, test starts %s" % (
        T["SPY"].index[199].date(), first.date(), H["SPY"].index[0].date()))
    tot = [sum(pair(n, H[n])[i] for n in NAMES) for i in (0, 1)]
    tot7 = [sum(pair(n, H[n])[i] for n in NAMES if n != "NVDA") for i in (0, 1)]
    print("$100 in each of the 8: rule $%.0f, hold $%.0f. Without NVDA: rule $%.0f, hold $%.0f"
          % (*tot, *tot7))


def cheating():
    title("8. CHEATING")
    rng = np.random.default_rng(2026)
    moved = runs = 0
    for n in NAMES:
        t, h = T[n], H[n]
        v = bt.simulate(t, h)
        for cut in np.linspace(201, len(t) - 1, 25).astype(int):
            fake = t.astype(float)
            cols = ["open", "high", "low", "close", "adj_close"]
            fake.iloc[cut:, [fake.columns.get_loc(c) for c in cols]] *= rng.uniform(.2, 5, (len(t) - cut, 5))
            fh = bt.rule(fake)
            before, decided = t.index[200:cut], t.index[200:cut + 1]
            ok = fh[decided].equals(h[decided]) and np.allclose(
                bt.simulate(fake, fh)[before], v[before], rtol=1e-10)
            runs += 1
            moved += not ok
    print("Random fake future prices, 25 cut-off days per stock: past moved in %d of %d runs"
          % (moved, runs))

    print("\nBroken copies of backtest.py, each run through a copy of check_backtest.py")
    shift = "above.shift(1).iloc[days:].astype(bool)"
    avg = 'table["close"].rolling(days).mean()'
    breaks = [
        ("no change (control)", "", ""),
        ("README's: today's close, shift(0)", "above.shift(1)", "above.shift(0)"),
        ("tomorrow's close, shift(-1)", shift, "above.shift(-1, fill_value=False).iloc[days:].astype(bool)"),
        ("average centred on the day", "rolling(days)", "rolling(days, center=True)"),
        ("compares with whole-history average", avg, 'table["close"].mean()'),
        ("knows if today closes above its open", shift,
         '(above.shift(1).iloc[days:].astype(bool) | (table["close"] > table["open"]).iloc[days:])'),
        ("trades at the close it just used", "overnight.where(held_before, 1)", "overnight.where(holding, 1)"),
        ("same, but not on the first day", "overnight.where(held_before, 1)",
         "overnight.where(holding & (holding.index > holding.index[0]), 1)"),
        ("peeks only from 2025 on", shift,
         "above.shift(1).where(above.index < '2025-01-01', above).iloc[days:].astype(bool)"),
        ("opens not dividend-adjusted", 'table["open"] * close / table["close"]', 'table["open"]'),
        ("cost charged on buys only", "(holding != held_before)", "(holding & ~held_before)"),
    ]
    source = (ROOT / "backtest.py").read_text(encoding="utf-8")
    finals = {}
    print("  %-38s %-8s %s" % ("what was broken", "checks", "failed lines"))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copytree(ROOT / "data", tmp / "data")
        for f in ("settings.py", "check_backtest.py"):
            shutil.copy(ROOT / f, tmp / f)
        for label, old, new in breaks:
            assert old in source
            (tmp / "backtest.py").write_text(source.replace(old, new, 1) if old else source, encoding="utf-8")
            p = subprocess.run([sys.executable, "-B", "check_backtest.py"], cwd=tmp,
                               capture_output=True, text=True)
            fails = [x for x in p.stdout.splitlines() if x.strip().startswith("FAIL")]
            kinds = [k for k, w in (("future test", "changing future"), ("hand example", "right days"),
                                    ("hand example sum", "after costs"), ("buy and hold", "buy and hold"),
                                    ("costs", "trading costs")) if any(w in x for x in fails)]
            if p.returncode and not fails:
                kinds = ["crashed: " + p.stderr.strip().splitlines()[-1]]
            print("  %-38s %-8s %s" % (label, "FAIL" if p.returncode else "PASS", ", ".join(kinds) or "-"))
            code = "import backtest as b\nfor n in %r: print(b.run(n)[0].iloc[-1])" % NAMES
            q = subprocess.run([sys.executable, "-B", "-c", code], cwd=tmp, capture_output=True, text=True)
            finals[label] = [float(x) for x in q.stdout.split()]
    print("\nRule dollars from those copies")
    print(("  %-38s" + "%8s" * 8) % ("", *NAMES))
    show = lambda x: "%.0f" % x if x < 1e6 else "%.0e" % x
    for label, *_ in breaks:
        print(("  %-38s" + "%8s" * 8) % (label, *map(show, finals[label])))
    print(("  %-38s" + "%8.0f" * 8) % ("buy and hold (real code)", *[pair(n, H[n])[1] for n in NAMES]))


if __name__ == "__main__":
    print("Attack test. Money figures are what $100 became.")
    table_check()
    settings()
    dates()
    luck()
    crashes()
    whipsaw()
    interest()
    cheating()
