"""Attack on the step 8 claims (ride the strongest countries). Prints every number that report.md uses.

Run from the project folder:  python skeptic/step8/attack_test.py
Needs pandas and numpy. Takes about a minute. Changes no project file: broken copies of the code
live in a temporary folder that is deleted at the end.

Add --all for the broken copies and more random versions (several minutes). Add --save to also
write what is printed to attack_results.txt. The saved file was made with --all --save.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(ROOT), str(HERE)]

import numpy as np
import pandas as pd

import blind_test as blind
import countries
import settings
from download_countries import COUNTED_TWICE

ALL = "--all" in sys.argv
MANY = 10_000 if ALL else 2_000      # random versions for each setting
FUNDS = list(settings.COUNTRIES)
N = len(FUNDS)
COST = 0.001
DAYS, OP, CL = blind.load("adj_close")               # 17 funds, then SPY last
ENDS = blind.month_ends(DAYS)
FIRST = pd.Timestamp("1997-04-01")
SPLIT = pd.Timestamp("2007-06-01")
README = (ROOT / "README.md").read_text(encoding="utf-8").split("## Step 8: ride the strongest countries")[1]
LINES = []


def say(text=""):
    print(text, flush=True)
    LINES.append(text)


def title(text):
    say("\n" + "=" * 78 + "\n" + text + "\n" + "=" * 78)


# ------------------------------------------------------------------ my own engine
def decide(cl, top=3, look=12, skip=0, delay=0, first=FIRST, flip=1):
    """(trade rows, picks): at each month's last close rank by the rise from `look` to `skip` months ago."""
    rows, picks = [], []
    for m in range(look, len(ENDS)):
        r = ENDS[m] + 1 + delay
        if DAYS[ENDS[m] + 1] < first or r >= len(cl) or ENDS[m] >= len(cl):
            continue
        rise = cl[ENDS[m - skip]] / cl[ENDS[m - look]]
        rows.append(r)
        picks.append(np.sort(np.argsort(-flip * rise, kind="stable")[:top]))
    return rows, np.array(picks)


def growth(op, cl, rows):
    """Growth of each fund from one trade to the next, and from the last trade to the last close."""
    return np.array([(op[b] if b is not None else cl[-1]) / op[a] for a, b in zip(rows, [*rows[1:], None])])


def play(choose, g, cost=COST, path=False):
    """$100 in many versions side by side. choose(k) gives versions x top fund numbers."""
    money, history = None, []
    for k in range(len(g)):
        pick = np.atleast_2d(choose(k))
        if money is None:
            money = np.zeros((len(pick), g.shape[1]))
        total = money.sum(1, keepdims=True) if k else np.full((len(pick), 1), 100.0)
        want = np.zeros_like(money)
        np.put_along_axis(want, pick, total / pick.shape[1], 1)
        left = total - cost * np.abs(want - money).sum(1, keepdims=True)
        money = want * (left / total) * g[k]
        history.append(money.sum(1)) if path else None
    return np.array(history) if path else money.sum(1)


def one(picks, g, cost=COST, path=False):
    out = play(lambda k: picks[k][None], g, cost, path)
    return out[:, 0] if path else out[0]


def count_swaps(picks):
    return np.array([0] + [len(set(b) - set(a)) for a, b in zip(picks, picks[1:])])


def luck(swaps, g, top, tries, seed, cost=COST, path=False):
    """Random versions. swaps=None: all new funds every month. Else swap as many as the rule did."""
    rng, n, every = np.random.default_rng(seed), g.shape[1], np.arange(tries)
    p = rng.permuted(np.tile(np.arange(n), (tries, 1)), axis=1)    # first `top` places are owned

    def exchange(i, j):
        a = p[every, i].copy()
        p[every, i] = p[every, j]
        p[every, j] = a

    def choose(k):
        if k and swaps is None:
            for i in range(top):
                exchange(i, rng.integers(i, n, tries))
        elif k:
            for i in range(swaps[k]):       # move random owned and unowned funds to the front, then trade places
                exchange(i, rng.integers(i, top, tries))
                exchange(top + i, rng.integers(top + i, n, tries))
                exchange(i, top + i)
        return p[:, :top]
    return play(choose, g, cost, path)


def beaten(mine, others):
    return 100 * (np.asarray(others) < mine - 1e-9).mean()


def trial(op=None, cl=None, top=3, look=12, skip=0, delay=0, cost=COST, first=FIRST, funds=None, tries=None,
          close=None, flip=1, seed=8):
    """One version of the rule against all funds, SPY and random versions that swap as often."""
    op, cl = OP if op is None else op, CL if cl is None else cl
    funds = list(range(N)) if funds is None else funds
    rows, picks = decide(cl[:, funds], top, look, skip, delay, first, flip)
    if close == "same":
        op, rows = cl, [r - 1 for r in rows]
    elif close == "next":
        op = cl
    g, s = growth(op[:, funds], cl[:, funds], rows), growth(op[:, -1:], cl[:, -1:], rows)
    mine = one(picks, g, cost)
    everything = np.tile(np.arange(len(funds)), (len(rows), 1))
    swaps = count_swaps(picks)
    r = luck(swaps, g, top, tries or MANY, seed, cost)
    return dict(rule=mine, all=one(everything, g, cost), spy=100 * (1 - cost) * s.prod(), mid=np.median(r),
                beat=beaten(mine, r), start=DAYS[rows[0]], luck=r, picks=picks, g=g)


HEAD = "  %-34s %6s %7s %7s %9s %8s %6s %8s" % ("", "rule", "all", "SPY", "beat all?", "beat SPY?", "middle", "beaten")


def show(label, t):
    say("  %-34s %6.0f %7.0f %7.0f %9s %8s %6.0f %7.1f%%" % (label, t["rule"], t["all"], t["spy"],
        "yes" if t["rule"] > t["all"] else "no", "yes" if t["rule"] > t["spy"] else "no", t["mid"], t["beat"]))


def tally(name, ts):
    say("  -> %s: %d tried, %d beat all funds, %d beat SPY, %d beat the middle random version, %d clear 99%%. Beaten: %.0f%% to %.0f%%" % (
        name, len(ts), sum(t["rule"] > t["all"] for t in ts), sum(t["rule"] > t["spy"] for t in ts),
        sum(t["beat"] > 50 for t in ts), sum(t["beat"] >= 99 for t in ts), min(t["beat"] for t in ts), max(t["beat"] for t in ts)))


ROWS, PICKS = decide(CL[:, :N])
G = growth(OP[:, :N], CL[:, :N], ROWS)
SWAPS = count_swaps(PICKS)
MONTHS = [DAYS[r] for r in ROWS]
YEARS = (DAYS[-1] - DAYS[ROWS[0]]).days / 365.25
EVERY = np.tile(np.arange(N), (len(ROWS), 1))
RULE, EQUAL = one(PICKS, G), one(EVERY, G)
OPENS, CLOSES = countries.load()
VALUES, THEIRS = countries.run(OPENS, CLOSES)


# ------------------------------------------------------------------ 0 my engine
def own_checks():
    title("0. IS MY OWN CODE RIGHT?")
    g = np.array([[2, 1, 1.0], [1, 1, 3]])
    # By hand, cost 10%. Buy A+B: $90, 45 each. A doubles: 90+45 = 135. Swap B for C: each should be
    # 67.50. Sell 22.50 A and 45 B, buy 67.50 C = 135 traded, $13.50 cost, 121.50 left, 60.75 each.
    # C triples: 60.75 + 182.25 = 243.
    got = one(np.array([[0, 1], [0, 2]]), g, .1)
    say("  hand example: expected $243.00, got $%.2f" % got)
    assert np.isclose(got, 243)
    p = luck(SWAPS, np.ones((len(ROWS), N)), 3, 50, 1, 0)
    assert np.allclose(p, 100)
    say("  my fast engine $%.2f, project $%.2f, blind script $478.04 (saved)" % (RULE, VALUES["Rule"].iloc[-1]))
    assert np.isclose(RULE, VALUES["Rule"].iloc[-1]) and np.isclose(EQUAL, VALUES["All 17"].iloc[-1])
    same = all(set(np.flatnonzero(a)) == set(b) for a, b in zip(THEIRS.to_numpy(), PICKS))
    say("  all %d decisions the same as the project's: %s. Swaps %d." % (len(PICKS), same, SWAPS.sum()))


# ------------------------------------------------------------------ 1 README numbers
def readme():
    title("1. EVERY NUMBER IN STEP 8 OF THE README")
    free, _ = countries.run(OPENS, CLOSES, cost=0)
    yahoo, _ = countries.run(*countries.load("yahoo_adj_close"))
    end = {k: v.iloc[-1] for k, v in VALUES.items()}
    at = {k: v[v.index < SPLIT].iloc[-1] for k, v in VALUES.items()}
    drop = {k: (v / v.cummax() - 1).min() for k, v in VALUES.items()}
    year = {k: (v / 100) ** (1 / YEARS) - 1 for k, v in end.items()}
    a, _ = countries.random_versions(THEIRS, OPENS, CLOSES)
    b, _ = countries.random_versions(THEIRS, OPENS, CLOSES, countries.count_swaps(THEIRS))
    want = [("| **The rule** | **$%.0f** | $%.0f | %.1f%% | **%.0f%%** |" % (end["Rule"], free["Rule"].iloc[-1], 100 * year["Rule"], 100 * drop["Rule"]))]
    want += ["| %s | **$%s** | $%s | %.1f%% | %.0f%% |" % (t, format(end[k], ",.0f"), format(free[k].iloc[-1], ",.0f"), 100 * year[k], 100 * drop[k])
             for k, t in (("All 17", "All 17 funds equally"), ("SPY", "SPY, buy and hold"))]
    want += ["From April 1, 1997 to December 23, 2026".replace("From", "from"),
             "beat %.0f%% of versions that picked three new countries" % beaten(end["Rule"], a),
             "it beat only %.0f%%" % beaten(end["Rule"], b),
             "gained %.0f%% against %.0f%% for all 17" % (at["Rule"] - 100, at["All 17"] - 100),
             "gained %.0f%% against %.0f%%" % (100 * (end["Rule"] / at["Rule"] - 1), 100 * (end["All 17"] / at["All 17"] - 1)),
             "the rule makes $%.0f and all 17 make $%.0f" % (yahoo["Rule"].iloc[-1], yahoo["All 17"].iloc[-1])]
    italy = {c: pd.read_csv(settings.COUNTRY_DATA / "EWI.csv", index_col="date")[c] for c in ("adj_close", "yahoo_adj_close")}
    g5 = {c: s["2005-02-28"] / s["2000-02-29"] for c, s in italy.items()}
    want.append("For Italy the difference was %.0f%% over five years" % (100 * (g5["yahoo_adj_close"] / g5["adj_close"] - 1)))
    want.append("Yahoo lists %d dividends" % sum(len(t) for t in COUNTED_TWICE.values()))
    for w in want:
        say("  %-9s %s" % ("matches" if w in README else "NOT FOUND", w))
    say("  %d of %d found in the README word for word" % (sum(w in README for w in want), len(want)))
    say("Sentences")
    say("  swaps per year: %.1f (%d in %.2f years). One swap sells one fund and buys another." % (SWAPS.sum() / YEARS, SWAPS.sum(), YEARS))
    seen = (SWAPS > 0).sum()
    say("  months with at least one swap: %.1f a year. Average time a fund is held: %.1f months" % (seen / YEARS, 3 * len(PICKS) / (3 + SWAPS.sum())))
    turn = {}
    for k, p in (("rule", PICKS), ("all 17", EVERY)):      # dollars sold, as a share of the account
        money, sold = None, []
        for i in range(len(p)):
            t = np.zeros(N)
            t[p[i]] = 1 / p.shape[1]
            if money is not None:
                money = money * G[i - 1]
                money /= money.sum()
                sold.append(np.maximum(money - t, 0).sum())
            money = t
        turn[k] = sum(sold) / YEARS
    say("  share of the account sold each year: rule %.0f%%, all 17 with its monthly reset %.0f%%" % (100 * turn["rule"], 100 * turn["all 17"]))
    fall = {f: 100 * (CLOSES[f]["2009-03-09"] / CLOSES[f]["2007-10-31"] - 1) for f in FUNDS}
    say("  2008 crash, Oct 31 2007 to Mar 9 2009: %d of 17 funds fell over 50%%, the mildest was %s with %.0f%%" % (
        sum(v < -50 for v in fall.values()), max(fall, key=fall.get), max(fall.values())))
    held = {f: 100 * CL[-1, i] / OP[ROWS[0], i] for i, f in enumerate(FUNDS)}
    say("  'the US did unusually well': SPY beat %d of the 17 funds held alone. Best were %s" % (
        sum(v < end["SPY"] for v in held.values()), ", ".join("%s $%.0f" % x for x in sorted(held.items(), key=lambda x: -x[1])[:3])))
    say("  the break the README suggests, shift(-21): $%s" % format(countries.simulate(
        countries.decide(CLOSES[FUNDS].shift(-21)), OPENS, CLOSES).iloc[-1], ",.0f"))
    say("  funds with no official return in check_countries.py: %d" % (17 - 10))
    say("  RULES.md row for rule 5 still says 'Not tested yet': %s" % ("Not tested yet" in (ROOT / "RULES.md").read_text(encoding="utf-8")))


# ------------------------------------------------------------------ 2 ten good years
def split_date():
    title("2. 'IT WORKED FOR TEN YEARS AND THEN STOPPED'")
    mine, equal = one(PICKS, G, path=True), one(EVERY, G, path=True)
    r = luck(SWAPS, G, 3, 10_000, 21, path=True)
    k = MONTHS.index(SPLIT) - 1                      # value at the open of the split day
    first, second = beaten(mine[k], r[k]), beaten(mine[-1] / mine[k], r[-1] / r[k])
    say("  Against 10,000 random versions with as many swaps, split at June 2007:")
    say("    first part: rule $%.0f, all 17 $%.0f, random middle $%.0f, 99%% line $%.0f. Rule beat %.1f%%" % (
        mine[k], equal[k], np.median(r[k]), np.percentile(r[k], 99), first))
    say("    second part, starting again at $100: rule $%.0f, all 17 $%.0f, random middle $%.0f. Rule beat %.1f%%" % (
        100 * mine[-1] / mine[k], 100 * equal[-1] / equal[k], np.median(100 * r[-1] / r[k]), second))
    f = luck(None, G, 3, 10_000, 22, path=True)
    say("    against three new funds a month: first part %.1f%%, second part %.1f%%" % (beaten(mine[k], f[k]), beaten(mine[-1] / mine[k], f[-1] / f[k])))
    say("  Other split dates (yearly growth ahead of all 17, in points; and share of random versions beaten)")
    ey, em = np.log(mine / equal), np.array([(m - MONTHS[0]).days / 365.25 for m in MONTHS[1:]] + [YEARS])
    for y in range(2000, 2025, 2):
        j = [i for i, m in enumerate(MONTHS) if m >= pd.Timestamp("%d-01-01" % y)][0] - 1
        say("    before / after January %d: %+5.1f / %+5.1f points; beaten %3.0f%% / %3.0f%%" % (
            y, 100 * ey[j] / em[j], 100 * (ey[-1] - ey[j]) / (YEARS - em[j]), beaten(mine[j], r[j]), beaten(mine[-1] / mine[j], r[-1] / r[j])))
    js = np.arange(36, len(G) - 36)
    gap = lambda e: e[js] / em[js, None] - (e[-1] - e[js]) / (YEARS - em[js, None])
    m_gap, r_gap = gap(ey[:, None]), gap(np.log(r / equal[:, None]))
    at = list(js).index(k)
    say("  Gap between the yearly lead before and after June 2007: %.1f points. Random versions with a gap that big: %.1f%%" % (
        100 * m_gap[at, 0], 100 * (r_gap[at] >= m_gap[at, 0]).mean()))
    b = m_gap[:, 0].argmax()
    say("  Biggest gap at any split date: %.1f points at %s. Random versions that reach that at some date: %.1f%%" % (
        100 * m_gap[b, 0], MONTHS[js[b] + 1].date(), 100 * (r_gap.max(0) >= m_gap[b, 0]).mean()))
    lead = VALUES["Rule"] / VALUES["All 17"]
    say("  Lead over all 17 was biggest on %s (%+.0f%%). Last day ahead: %s" % (lead.idxmax().date(), 100 * lead.max() - 100, lead.index[lead > 1][-1].date()))
    marks = ["1999-01-04", "2001-04-02", "2003-04-01", "2005-01-03", "2007-06-01", "2009-03-09"]
    say("  Lead on some days: " + ", ".join("%s %+.0f%%" % (d, 100 * lead[d] - 100) for d in marks))
    say("  Five-year blocks: rule and all 17, and share of random versions beaten in that block")
    for y in range(1997, 2027, 5):
        a = [i for i, m in enumerate(MONTHS) if m >= pd.Timestamp("%d-04-01" % y)][0]
        e = ([i for i, m in enumerate(MONTHS) if m >= pd.Timestamp("%d-04-01" % (y + 5))] or [len(G)])[0]
        x = lambda h: h[e - 1] / (h[a - 1] if a else 100)
        say("    April %d to %s: %+4.0f%% against %+4.0f%%, beaten %3.0f%%" % (y, "April %d" % (y + 5) if e < len(G) else "the end",
            100 * x(mine) - 100, 100 * x(equal) - 100, beaten(x(mine), x(r))))


# ------------------------------------------------------------------ 3 luck
def opponents():
    title("3. ARE THE RANDOM VERSIONS A FAIR OPPONENT?")
    n = 10_000
    say("  %-58s %7s %7s" % ("opponent", "middle", "beaten"))

    def line(name, others, mine=RULE):
        say("  %-58s %7.0f %6.1f%%" % (name, np.median(others), beaten(mine, others)))
    for seed in (1, 2, 3):
        line("three new funds a month (my dice, seed %d)" % seed, luck(None, G, 3, n, seed))
        line("as many swaps as the rule (my dice, seed %d)" % seed, luck(SWAPS, G, 3, n, seed))
    free = one(PICKS, G, 0)
    line("three new funds, NO COSTS for anyone (rule $%.0f)" % free, luck(None, G, 3, n, 4, 0), free)
    line("as many swaps, NO COSTS for anyone (rule $%.0f)" % free, luck(SWAPS, G, 3, n, 4, 0), free)
    rng = np.random.default_rng(5)
    names = rng.permuted(np.tile(np.arange(N), (n, 1)), axis=1)
    line("the rule's own list of picks, country names shuffled", play(lambda k: names[:, PICKS[k]], G))
    slides = np.arange(12, len(G) - 11)
    line("the rule's own list, slid to other dates (all %d)" % len(slides), play(lambda k: PICKS[(k + slides) % len(G)], G))
    trios = np.array(list(combinations(range(N), 3)))
    line("every fixed trio of funds, reset monthly (all %d)" % len(trios), play(lambda k: trios, G))
    swaps = count_swaps(PICKS)
    _, worst_ = decide(CL[:, :N], flip=-1)
    say("  OPPOSITE rule, own the three WEAKEST: $%.0f" % one(worst_, G))
    seen = luck_counts(swaps, 4000)
    say("  how often my random versions own each fund: %.1f%% to %.1f%% of the time (fair is %.1f%%)" % (100 * seen.min(), 100 * seen.max(), 300 / N))
    vol = lambda v: 100 * pd.Series(v).pct_change().std()
    daily = [vol(VALUES[k]) for k in VALUES]
    say("  daily swings: rule %.2f%%, all 17 %.2f%%, SPY %.2f%%" % tuple(daily))
    q = luck(SWAPS, G, 3, n, 1)
    say("  To clear 99%% the rule needed $%.0f, which is %.1f points a year more than the middle random version" % (
        np.percentile(q, 99), 100 * np.log(np.percentile(q, 99) / np.median(q)) / YEARS))


def luck_counts(swaps, tries):
    seen, g = np.zeros(N), np.ones((len(G), N))
    for f in range(N):                       # a fund that doubles each month gives away how often it was owned
        h = g.copy()
        h[:, f] = 1.3
        seen[f] = np.mean(np.log(luck(swaps, h, 3, tries // 10, 9, 0) / 100) / np.log(1.1) / len(G))
    return seen


# ------------------------------------------------------------------ 4 how strong is the evidence
def evidence():
    title("4. IS IT 'EVIDENCE AGAINST THE SECTOR RULE'?")
    pick, every = np.array([G[k][PICKS[k]].mean() for k in range(len(G))]), G.mean(1)
    rng, n = np.random.default_rng(4), len(G)

    def spread(x, reps=10_000, block=12):
        starts = rng.integers(0, len(x), (reps, len(x) // block + 1))
        i = ((starts[:, :, None] + np.arange(block)) % len(x)).reshape(reps, -1)[:, :len(x)]
        return np.percentile(1200 * x[i].mean(1), [2.5, 97.5])
    for label, a, b in (("whole test", 0, n), ("before June 2007", 0, MONTHS.index(SPLIT)), ("from June 2007", MONTHS.index(SPLIT), n)):
        x = (pick - every)[a:b]
        lo, hi = spread(x)
        say("  %-17s picks minus average fund, before costs: %+.1f points a year (likely range %+.1f to %+.1f)" % (label, 1200 * x.mean(), lo, hi))
    free, freeall, mid = one(PICKS, G, 0), one(EVERY, G, 0), np.median(luck(SWAPS, G, 3, 10_000, 1))
    gap = np.log(EQUAL / RULE) / YEARS
    say("  yearly gap behind all 17: %.1f points. Costs explain %.1f of it." % (100 * gap, 100 * (gap - np.log(freeall / free) / YEARS)))
    say("  The middle random version, with no skill, made $%.0f. That is also behind all 17's $%.0f, by %.1f points a year." % (mid, EQUAL, 100 * np.log(EQUAL / mid) / YEARS))
    free3 = np.median(luck(SWAPS, G, 3, 10_000, 4, 0))
    say("  With no costs it is $%.0f against $%.0f, %.1f points a year behind. So its lag is mostly trading costs." % (
        free3, freeall, 100 * np.log(freeall / free3) / YEARS))
    r = np.log(luck(SWAPS, G, 3, 10_000, 1))
    bar = np.percentile(r, 99)
    say("  If the idea truly worked by this much a year, how often would this test pass its 99% bar?")
    for e in (0.4, 1, 2, 3, 4, 5):
        say("    %.1f points: %3.0f%%" % (e, 100 * (r + e / 100 * YEARS > bar).mean()))
    say("  And how often would a rule with that real edge do as badly as $478 or worse?")
    for e in (0.4, 1, 2, 3, 4, 5):
        say("    %.1f points: %4.1f%%" % (e, 100 * (r + e / 100 * YEARS <= np.log(RULE)).mean()))
    say("  The sector rule's lead over all ten funds in step 4 was 10.4% - 10.0% = 0.4 points a year (README).")


# ------------------------------------------------------------------ 5 settings
def grid():
    title("5. OTHER SETTINGS (0.1%% cost, %s random versions each, as many swaps as that setting)" % format(MANY, ","))
    say("  All start April 1997 except the 18-month ones (October 1997). Each is compared over its own dates.")
    say(HEAD)
    out = []
    for skip in (0, 1):
        for top in range(1, 6):
            for look in (3, 6, 9, 12, 18):
                t = trial(top=top, look=look, skip=skip)
                t["name"] = "own %d, look back %2d%s" % (top, look, ", skip last month" if skip else "")
                show(t["name"] + (" <- RULE" if (top, look, skip) == (3, 12, 0) else ""), t)
                out.append((skip, t))
    tally("last month counted", [t for s, t in out if not s])
    tally("last month skipped", [t for s, t in out if s])
    tally("all 50", [t for _, t in out])
    # How lucky is the best of 50? Shuffle which country is which, the same way for all 50 settings.
    # That keeps every setting's pattern of trades and how alike the settings are, but breaks the link to the rise.
    ts, worlds = [t for _, t in out], 2000 if ALL else 500
    names = np.random.default_rng(55).permuted(np.tile(np.arange(N), (worlds, 1)), axis=1)
    scores = np.array([np.searchsorted(np.sort(t["luck"]), play(lambda k: names[:, t["picks"][k]], t["g"])) / len(t["luck"])
                       for t in ts]) * 100
    best = max(ts, key=lambda t: t["beat"])
    say("  With no skill at all (%s shuffled worlds): some setting of the 50 clears 99%% in %.0f%% of them, and the best" % (
        format(worlds, ","), 100 * (scores.max(0) >= 99).mean()))
    say("  one scores %.2f%% or more, as '%s' did, in %.0f%% of them." % (best["beat"], best["name"], 100 * (scores.max(0) >= best["beat"]).mean()))
    say("  Luck alone puts %.0f of 50 above the middle in a typical world. Here it was %d; %.0f%% of worlds have that many." % (
        np.median((scores > 50).sum(0)), sum(t["beat"] > 50 for t in ts), 100 * ((scores > 50).sum(0) >= sum(t["beat"] > 50 for t in ts)).mean()))
    say("  The best one closer up (own 5, look back 9, skip last month)")
    kw = dict(top=5, look=9, skip=1)
    b = DAYS.searchsorted(SPLIT)
    show("  to May 2007", trial(OP[:b], CL[:b], **kw))
    show("  from June 2007", trial(first=SPLIT, **kw))
    show("  one day later", trial(delay=1, **kw))
    show("  look back 8 instead", trial(top=5, look=8, skip=1))
    show("  look back 10 instead", trial(top=5, look=10, skip=1))
    say("  Set to own 3 of 17, the closest to the sector rule's 3 of 10 (30%) is owning 5 (29%).")


def timing():
    title("6. COSTS, TIMING AND STALE OPENING PRICES")
    say(HEAD)
    ts = []
    for c in (0, .0005, .001, .002, .003, .005):
        ts.append(trial(cost=c))
        show("cost %.2f%%" % (100 * c), ts[-1])
    tally("costs", ts)
    ts = []
    for label, kw in (("one day later, at the open", dict(delay=1)), ("two days later, at the open", dict(delay=2)),
                      ("five days later, at the open", dict(delay=5)), ("same day's close (next close)", dict(close="next")),
                      ("the deciding close itself (a peek)", dict(close="same"))):
        ts.append(trial(**kw))
        show(label, ts[-1])
    tally("timing", ts)
    vol = np.column_stack([pd.read_csv(settings.COUNTRY_DATA / ("%s.csv" % f))["volume"] for f in FUNDS])
    y = DAYS.year
    say("  days with no trades at all, over all 17 funds: " + ", ".join("%d: %d" % (a, (vol[y == a] == 0).sum()) for a in range(1996, 2006)))
    old = [(k, f) for k, r in enumerate(ROWS) for f in PICKS[k] if vol[r, f] == 0]
    say("  the rule's %d fund-months: %d were traded on a day with no volume, the last on %s" % (PICKS.size, len(old), MONTHS[old[-1][0]].date()))
    a = np.array([vol[ENDS[m], :].min() == 0 for m in range(len(ENDS))])
    say("  month-end decisions where some fund had no trades that day: %d, last %s" % (a.sum(), DAYS[ENDS[np.flatnonzero(a)[-1]]].date()))
    k = [i for i, m in enumerate(MONTHS) if m >= pd.Timestamp("2004-02-01")][0]
    g = G[k:]
    m = one(PICKS[k:], g)
    say("  from February 2004, after which almost every fund traded every day: rule $%.0f, all 17 $%.0f, beaten %.0f%%" % (
        m, one(EVERY[k:], g), beaten(m, luck(np.r_[0, SWAPS[k + 1:]], g, 3, MANY, 6))))


def dates():
    title("7. OTHER START AND END DATES")
    say(HEAD)
    ts = []
    for y in range(1997, 2026):
        ts.append(trial(first=pd.Timestamp("%d-01-01" % y) if y > 1997 else FIRST))
        show("start %s, end 2026" % ts[-1]["start"].strftime("%b %Y"), ts[-1])
    tally("start years", ts)
    ts = []
    for y in range(1999, 2027):
        b = DAYS.searchsorted(pd.Timestamp("%d-01-01" % (y + 1)))
        ts.append(trial(OP[:b], CL[:b]))
        show("start Apr 1997, end %d" % y, ts[-1])
    tally("end years", ts)
    ahead = [1999 + i for i, t in enumerate(ts) if t["rule"] > t["all"]]
    say("  end years in which it was ahead of all 17: %s" % ahead)


def leave_out():
    title("8. LEAVING OUT ONE FUND AT A TIME")
    say(HEAD)
    ts = []
    for i, f in enumerate(FUNDS):
        ts.append(trial(funds=[j for j in range(N) if j != i]))
        show("without %s (%s)" % (f, settings.COUNTRIES[f]), ts[-1])
    tally("one fund left out", ts)


# ------------------------------------------------------------------ 9 the repair
def repair():
    title("9. THE 24 REMOVED DIVIDENDS")
    listed = {(t, d) for d, ts in COUNTED_TWICE.items() for t in ts}
    price, divs, split = {}, {}, {}
    for f in FUNDS:
        x = pd.read_csv(settings.COUNTRY_DATA / ("%s.csv" % f), index_col="date")
        factor = x["yahoo_adj_close"] / x["close"]
        y = 1 - factor.shift(1) / factor
        price[f] = x["close"]
        d = pd.DataFrame({"div": y * x["close"].shift(1), "yield": y})
        divs[f] = d[d["yield"] > 2e-4]
        split[f] = {"EWJ": 4, "EWM": 4, "EWI": 2, "EWS": 2, "EWU": 2}.get(f, 1)   # shares were merged in 2016
    say("  dividends found inside Yahoo's adjusted prices: %d. On the project's list: %d" % (sum(map(len, divs.values())), len(listed)))
    say("A. Is it a rounded copy? In the money of the day (before the 2016 share mergers), the amount has at most")
    say("   two decimals and is within 1 cent of an earlier dividend, or of two added up, from the 17 months before.")
    copies = {}
    for f, d in divs.items():
        amounts = (d["div"] / split[f]).round(4)
        for i, day in enumerate(d.index):
            if day > "2010" or abs(amounts.iloc[i] * 100 - round(amounts.iloc[i] * 100)) > .02:
                continue
            start = str(pd.Timestamp(day) - pd.DateOffset(months=17))[:10]
            old = [(amounts[p], p) for p in d.index[:i] if p >= start]
            old += [(a + b, p + " + " + q) for (a, p), (b, q) in combinations(old, 2)]
            near = [(abs(a - amounts.iloc[i]), a, p) for a, p in old if abs(a - amounts.iloc[i]) < .0099 and a >= .005]
            if near:
                copies[f, day] = (amounts.iloc[i], *min(near)[1:])
    for key in sorted(listed, key=lambda k: (k[1], k[0])):
        amount = divs[key[0]]["div"][key[1]] / split[key[0]]
        say("   %s %s  $%.3f  %s" % (*key, amount, "copy of $%.3f (%s)" % copies[key][1:] if key in copies else "NO MATCH in the files"))
    say("   %d of the 24 match. Not on the list but fit the same pattern:" % sum(k in copies for k in listed))
    others = sorted(set(copies) - listed, key=lambda k: (k[1], k[0]))
    for k in others:
        say("     %s %s  $%.3f, near $%.3f (%s), worth %.2f%%" % (*k, *copies[k], 100 * divs[k[0]]["yield"][k[1]]))
    say("B. Did the price drop? On the day a real dividend comes off, the price should fall by about its size.")
    say("   Price change that day, compared with funds that paid nothing that day.")
    move = pd.DataFrame(price).pct_change(fill_method=None)
    y_all = pd.DataFrame({f: d["yield"] for f, d in divs.items()}).reindex(move.index).fillna(0)

    def slope(keys):
        """Fits: change that day = one number for the day + slope x dividend, all funds on those days."""
        days_ = sorted({d for _, d in keys})
        x, z = [], []
        for day in days_:
            yy, mm = y_all.loc[day].copy(), move.loc[day]
            keep = [f for f in FUNDS if (f, day) in keys or not (f, day) in every]
            a, b = yy[keep], mm[keep]
            if len(keep) > 2 and a.std() > 0:
                x += list(a - a.mean())
                z += list(b - b.mean())
        x, z = np.array(x), np.array(z)
        s = (x * z).sum() / (x * x).sum()
        return s, np.sqrt(((z - s * x) ** 2).sum() / (len(x) - 1 - len(days_)) / (x * x).sum()), len(keys)
    every = {(f, d) for f, x in divs.items() for d in x.index}
    era = {k for k in every if "1998" <= k[1] < "2006"}
    for label, keys in (("all other dividends, 1998 to 2005", era - listed), ("the 24 removed", listed),
                        ("  of those, December 1998 (3)", {k for k in listed if k[1] < "1999"}),
                        ("  of those, December 2000 (8)", {k for k in listed if "2000" < k[1] < "2001"}),
                        ("  of those, December 2003 (13)", {k for k in listed if k[1] > "2003"}),
                        ("suspects not on the list", set(others))):
        if keys:
            s, e, n = slope(keys)
            say("   %-36s price fell %+.2f of the dividend, give or take %.2f (%d dividends)" % (label, -s, 2 * e, n))
    say("   1 means the price fell by the full dividend, as for a real one. 0 means nothing was paid that day.")
    say("   biggest removed ones: " + ", ".join("%s %s worth %.1f%%, price %+.1f%%, SPY %+.1f%%" % (
        f, d[:4], 100 * y_all.loc[d, f], 100 * move.loc[d, f], 100 * (CLOSES["SPY"].pct_change()[d])) for f, d in
        sorted(listed, key=lambda k: -y_all.loc[k[1], k[0]])[:4]))
    def alone(f, d):
        quiet = [g for g in FUNDS if (g, d) not in every]
        return "%s %s worth %.1f%%, price against non-payers %+.1f%%" % (f, d, 100 * y_all.loc[d, f], 100 * (move.loc[d, f] - move.loc[d, quiet].mean()))
    say("   Sweden, the unclear one: %s. Biggest suspect: %s" % (alone("EWD", "2000-12-20"), alone("EWD", "1999-12-21")))
    say("   check_countries.py compares growth from February 2000 to February 2005, so it says nothing about the 3 from 1998.")
    from check_countries import OFFICIAL
    off = {}
    for f, official in OFFICIAL.items():
        x = pd.read_csv(settings.COUNTRY_DATA / ("%s.csv" % f), index_col="date")
        off[f] = [100 * (x[c]["2005-02-28"] / x[c]["2000-02-29"] / (1 + official) - 1) for c in ("yahoo_adj_close", "adj_close")]
    say("   Too high or low against the official returns typed into check_countries.py (I can't check those), before and after repair:")
    say("     " + ", ".join("%s %+.1f%% %+.1f%%" % (f, *v) for f, v in off.items()))
    say("     Sweden with only its 2000 dividend left in would be %+.1f%%" % (100 * ((1 + off["EWD"][1] / 100) / (1 - y_all.loc["2000-12-20", "EWD"]) - 1)))
    say("C. Gaps: more than 13 months between dividends, which may mean one is missing")
    for f, d in divs.items():
        t = pd.to_datetime(d.index)
        for a, b in zip(t, t[1:]):
            if (b - a).days > 400:
                say("     %s: nothing between %s and %s" % (f, a.date(), b.date()))
    say("D. Does it matter?")
    say(HEAD)

    def adjusted(remove=(), add=()):
        raw = blind.load("yahoo_adj_close")
        op, cl = raw[1].copy(), raw[2].copy()
        for (f, d), sign in [(k, 1) for k in remove] + [(k, -1) for k in add]:
            r, i = DAYS.get_loc(pd.Timestamp(d)), FUNDS.index(f)
            size = y_all.loc[d, f] if sign > 0 else .02
            op[:r, i] /= (1 - size) ** sign
            cl[:r, i] /= (1 - size) ** sign
        return op, cl
    check = adjusted(listed)
    assert np.allclose(check[1], CL, rtol=1e-4), "my repair differs from the project's"
    ts = []
    for label, remove, add in (("the project's repair", listed, ()), ("Yahoo as it is", (), ()),
                               ("only the ones that match in A", {k for k in listed if k in copies}, ()),
                               ("all but Sweden 2000", listed - {("EWD", "2000-12-20")}, ()),
                               ("the 24 and my suspects", listed | set(others), ()),
                               ("the 24, plus 2% for Austria 2006", listed, [("EWO", "2006-12-20")]),
                               ("only December 2003 removed", {k for k in listed if k[1] > "2003"}, ()),
                               ("only 1998 and 2000 removed", {k for k in listed if k[1] < "2003"}, ())):
        ts.append(trial(*adjusted(remove, add)))
        show(label, ts[-1])
    x = pd.DataFrame(price).reindex(columns=FUNDS).to_numpy()
    ops = np.column_stack([pd.read_csv(settings.COUNTRY_DATA / ("%s.csv" % f))["open"] for f in FUNDS])
    ts.append(trial(np.column_stack([ops, OP[:, -1]]), np.column_stack([x, CL[:, -1]])))
    show("no dividends for the funds at all", ts[-1])
    tally("price versions", ts)


# ------------------------------------------------------------------ 10 cheating
def cheating():
    title("10. PEEKING")
    rng = np.random.default_rng(2026)
    cuts = np.unique(np.r_[rng.integers(ROWS[0] + 1, len(CL), 100 if ALL else 25), ROWS[1::12 if ALL else 60],
                           np.array(ROWS[1::15 if ALL else 60]) - 1, len(CL) - 1])
    moved = gone = lucky = 0
    a0 = ROWS[0]
    swaps = countries.count_swaps(THEIRS)
    for c in cuts:
        fo, fc = OPENS.copy(), CLOSES.copy()
        fo.iloc[c:] *= rng.uniform(.2, 5, (len(fo) - c, fo.shape[1]))
        fc.iloc[c:] *= rng.uniform(.2, 5, (len(fo) - c, fo.shape[1]))
        v, p = countries.run(fo, fc)
        day = CLOSES.index[c]
        moved += not (p[:day].equals(THEIRS[:day]) and all(np.allclose(v[k][:c - a0], VALUES[k][:c - a0]) for k in v))
        v, p = countries.run(OPENS.iloc[:c], CLOSES.iloc[:c])
        gone += not (p.equals(THEIRS[p.index[0]:CLOSES.index[c - 1]]) and all(np.allclose(v[k], VALUES[k][:c - a0]) for k in v))
    for c in ROWS[60::60]:
        early = THEIRS.iloc[:ROWS.index(c)]
        x = countries.random_versions(early, OPENS.iloc[:c], CLOSES.iloc[:c], swaps, tries=200)[0]
        y = countries.random_versions(early, OPENS.iloc[:c], CLOSES.iloc[:c], swaps[:len(early)], tries=200)[0]
        lucky += not np.allclose(x, y)
    say("  every price from a date onward replaced by nonsense, %d dates: past decisions or values moved in %d" % (len(cuts), moved))
    say("  the same with the future deleted: the past differed in %d" % gone)
    say("  random versions stopped early, with and without knowing later swap counts, %d dates: differed in %d" % (len(ROWS[60::60]), lucky))
    say("  (the number of swaps comes from the rule itself, so a random version never uses prices to choose)")
    for d in (1, 5, 21):
        p = countries.decide(CLOSES[FUNDS].shift(-d))
        say("  what peeking %2d day(s) ahead would earn: $%s" % (d, format(countries.simulate(p, OPENS, CLOSES).iloc[-1], ",.0f")))


# ------------------------------------------------------------------ 11 broken copies
RUN = "    picks = decide(closes[funds])\n"
LOAD = "    return pd.DataFrame(opens), pd.DataFrame(closes)\n"
END = "    return values[-1], drop\n"
MAIN = "    values, picks = run(opens, closes)\n    free"
TABLE = '''    print(f"{'':10}{'$100 became':>12}{'per year':>10}{'worst drop':>12}{'before costs':>14}")'''


def scale(folder, tickers, change, columns=("adj_close", "yahoo_adj_close")):
    for t in tickers:
        x = pd.read_csv(folder / ("%s.csv" % t))
        change(x, list(columns))
        x.to_csv(folder / ("%s.csv" % t), index=False)


def d_no_dividends(folder):
    def f(x, c):
        late = x["date"] >= "2010-01-01"
        for col in c:                       # growth from 2010 on no longer includes dividends
            last = x.loc[late, col].iloc[0] / x.loc[late, "close"].iloc[0]
            x.loc[late, col] = x.loc[late, "close"] * last
    scale(folder, FUNDS, f)


def d_spike(folder):
    def f(x, c):
        x.loc[x["date"] == "2012-08-31", ["close", "low", "high"] + c] *= 3
    scale(folder, ["EWC"], f)


def d_open(folder):
    def f(x, c):
        x["open"] = x["close"].shift(1).fillna(x["open"])
    scale(folder, FUNDS, f)


def d_short(folder):
    scale(folder, [*FUNDS, "SPY"], lambda x, c: x.drop(x.index[x["date"] > "2025-12-31"], inplace=True))


def d_holes(folder):
    scale(folder, [*FUNDS, "SPY"], lambda x, c: x.drop(x.index[x["date"].str[:7] == "2008-10"], inplace=True))


def d_swap(folder):
    (folder / "EWA.csv").rename(folder / "x")
    (folder / "EWM.csv").rename(folder / "EWA.csv")
    (folder / "x").rename(folder / "EWM.csv")


def d_split(folder):
    def f(x, c):
        x.loc[x["date"] < "2016-11-07", ["open", "close", "high", "low"] + c] /= 4
    scale(folder, ["EWJ"], f)


def d_half(folder):
    def f(x, c):                            # takes out only half of each extra dividend
        x["adj_close"] = np.sqrt(x["adj_close"] * x["yahoo_adj_close"])
    scale(folder, FUNDS, f)


def d_wrong_list(folder):
    """Leaves Mexico's extra dividend in and takes out Mexico's real one of six days later instead."""
    x = pd.read_csv(folder / "EWW.csv")
    x["adj_close"] = x["yahoo_adj_close"]
    from download_jump import fix_double_count
    fix_double_count(x, "2003-12-22")
    x.to_csv(folder / "EWW.csv", index=False)


# label, [(file, old, new)], change to a copy of the prices or None
BREAKS = [
    ("no change (control)", [], None),
    ("PEEK README's own: ranks 21 days ahead", [("countries.py", RUN, RUN.replace("closes[funds]", "closes[funds].shift(-21)"))], None),
    ("PEEK sees one day ahead", [("countries.py", RUN, RUN.replace("closes[funds]", "closes[funds].shift(-1)"))], None),
    ("PEEK only inside main()", [("countries.py", MAIN, MAIN.replace("run(opens, closes)", "run(opens, closes)\n    picks = decide(closes[list(COUNTRIES)].shift(-1))\n    values['Rule'] = simulate(picks, opens, closes)"))], None),
    ("COST the rule pays half", [("countries.py", '"Rule": simulate(picks, opens, closes, cost)', '"Rule": simulate(picks, opens, closes, cost / 2)')], None),
    ("COST 'before costs' still has half the costs", [("countries.py", "run(opens, closes, cost=0)", "run(opens, closes, cost=COST / 2)")], None),
    ("LOOKBACK 11 months in countries.py", [("countries.py", RUN, RUN.replace("closes[funds]", "closes[funds], months=11"))], None),
    ("FUNDS Germany quietly dropped", [("settings.py", '    "EWG": "Germany",\n', "")], None),
    ("FUNDS Mexico and Malaysia names swapped", [("settings.py", '"EWM": "Malaysia"', '"EWM": "Mexico"'), ("settings.py", '"EWW": "Mexico"', '"EWW": "Malaysia"')], None),
    ("RANDOM never picks Mexico", [("countries.py", "        dice = random.random(owned.shape)\n", "        dice = random.random(owned.shape)\n        dice[:, 10] = 1\n")], None),
    ("RANDOM swap one fund fewer", [("countries.py", "new.iloc[0] = 0", "new = (new - 1).clip(lower=0)")], None),
    ("RANDOM pay double costs", [("countries.py", "total - cost * traded)\n\n", "total - 2 * cost * traded)\n\n")], None),
    ("RANDOM best results thrown away", [("countries.py", END, "    return np.minimum(values[-1], np.percentile(values[-1], 60)), drop\n")], None),
    ("DATA dividends after 2009 missing, all funds", [], d_no_dividends),
    ("DATA one false price, Canada x3 on 2012-08-31", [], d_spike),
    ("DATA Japan's 2016 share merger looks like a 300% gain", [], d_split),
    ("DATA opening price is really yesterday's close", [], d_open),
    ("DATA every file stops at the end of 2025", [], d_short),
    ("DATA October 2008 missing from every file", [], d_holes),
    ("DATA Australia's and Malaysia's files swapped", [], d_swap),
    ("REPAIR takes out only half of each extra dividend", [], d_half),
    ("REPAIR takes out a real Mexican dividend instead", [("download_countries.py", '"EWI", "EWM", "EWW", "EWN", "EWS"', '"EWI", "EWM", "EWN", "EWS"'), ("download_countries.py", "COUNTED_TWICE = {\n", 'COUNTED_TWICE = {\n    "2003-12-22": ["EWW"],\n')], d_wrong_list),
    ("PRINT wrong dates in the heading", [("countries.py", 'print(f"{rule.index[0]:%Y-%m-%d} to', 'print(f"{closes.index[0]:%Y-%m-%d} to')], None),
    ("PRINT table headings in the wrong order", [("countries.py", TABLE, TABLE.replace("'$100 became':>12", "'before costs':>12").replace("'before costs':>14", "'$100 became':>14"))], None),
    ("PRINT a false extra row, 'Rule since 2009'", [("countries.py", '    print(f"\\n{RANDOM_TRIES:,} random', '    print(f"{\'Rule\':10}{999:>12,.0f}{0.081:>10.1%}{-0.301:>12.1%}{1100:>14,.0f}")\n    print(f"\\n{RANDOM_TRIES:,} random')], None),
    ("PRINT the bar shown is 30%", [("countries.py", "was {BAR:.0%}.", "was {BAR - 0.69:.0%}.")], None),
    ("PRINT wrong date for the split", [("countries.py", "before and after {split:%Y-%m-%d}", "before and after {split + pd.DateOffset(years=5):%Y-%m-%d}")], None),
    ("PRINT worst drop is an average drop", [("countries.py", "{worst_drop(value):>12.1%}", "{(value / value.cummax() - 1).mean():>12.1%}")], None),
    ("CHART says the rule beat 99% of random versions", [("chart_countries.py", "(luck < rule.iloc[-1]).mean()", "0.99")], None),
]


def broken():
    title("11. BROKEN COPIES OF THE CODE OR PRICES, EACH RUN THROUGH A COPY OF check_countries.py")
    if not ALL:
        say("  Skipped. Add --all to run %d breaks (several minutes)." % (len(BREAKS) - 1))
        return

    def go(item):
        i, (label, changes, data) = item
        d = tmp / ("copy%d" % i)
        d.mkdir()
        for f in ROOT.glob("*.py"):
            shutil.copy(f, d / f.name)
        prices = settings.COUNTRY_DATA
        if data:
            prices = d / "prices"
            shutil.copytree(settings.COUNTRY_DATA, prices)
            data(prices)
        for f, old, new in [("settings.py", 'COUNTRY_DATA = DATA / "countries"', "COUNTRY_DATA = Path(%r)" % str(prices)), *changes]:
            code = (d / f).read_text(encoding="utf-8")
            assert old in code, (label, old)
            (d / f).write_text(code.replace(old, new), encoding="utf-8")

        def run(script):
            x = subprocess.run([sys.executable, "-B", script], cwd=d, capture_output=True, text=True, timeout=900)
            return x.returncode, x.stdout, x.stderr
        result = label, run("check_countries.py"), run("countries.py")
        shutil.rmtree(d)
        return result

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with ThreadPoolExecutor(3) as pool:
            out = list(pool.map(go, enumerate(BREAKS)))
    say("  %-52s %-6s %6s %6s %6s  %s" % ("what was broken", "check", "rule", "all 17", "beaten", "first check that failed"))
    missed = []
    for label, (code, text, err), (_, page, _) in out:
        fails = [x.strip()[6:] for x in text.splitlines() if x.strip().startswith("FAIL")]
        why = fails[0][:60] if fails else "crashed: " + (err.strip().splitlines() or ["?"])[-1][:50] if code else "-"
        get = lambda pattern: (re.findall(pattern, page, re.M) or ["-"])[0]
        if not code and "control" not in label:
            missed.append(label)
        say("  %-52s %-6s %6s %6s %6s  %s" % (label, "FAIL" if code else "PASS", get(r"^Rule +([\d,]+) "), get(r"^All 17 +([\d,]+) "),
                                              get(r"^As many swaps.* ([\d.]+%) +[\d.]+%$"), why))
    say("  Missed %d of %d breaks:" % (len(missed), len(BREAKS) - 1))
    for m in missed:
        say("    - " + m)


if __name__ == "__main__":
    began = time.time()
    say("Attack test, step 8. Money figures are what $100 became. Prices to %s." % DAYS[-1].date())
    say("'Beaten' is the share of random versions that ended with less money than the rule.")
    for part in (own_checks, readme, split_date, opponents, evidence, grid, timing, dates, leave_out, repair, cheating, broken):
        t = time.time()
        part()
        print("  [%.0f seconds]" % (time.time() - t))
    if "--save" in sys.argv:
        (HERE / "attack_results.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    print("\nFinished in %.0f seconds" % (time.time() - began))
