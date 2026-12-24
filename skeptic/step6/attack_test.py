"""Attack on the step 6 claims (buy the dip). Prints every number that report.md uses.

Run from the project folder:  python skeptic/step6/attack_test.py
Needs pandas and numpy. Takes about a minute or less. Changes no project file:
broken copies of the code live in a temporary folder that is deleted at the end.
Add --save to also write everything printed to attack_results.txt.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(ROOT), str(HERE)]

import numpy as np
import pandas as pd

import blind_test as blind
import dip

COST, BAR = 0.001, 98.3
P = dip.load()
DAYS, N = P.index, len(P)
O, C, Q = (P[c].to_numpy() for c in ("open", "close", "quoted"))
FIRST = 4
TRADES = dip.find_trades(P["quoted"])
BUYS = np.array([b for b, _ in TRADES])
K = len(TRADES)
LOG5 = np.log(O[5:] / O[:-5])          # LOG5[b]: growth of money (as a logarithm) from buying at open b
MINE = LOG5[BUYS].sum()                # the rule before costs
LINES = []


def say(text=""):
    print(text, flush=True)
    LINES.append(text)


def title(text):
    say("\n" + "=" * 78 + "\n" + text + "\n" + "=" * 78)


# ------------------------------------------------------------------ helpers
def draw(rng, k, first, last_sell, hold, tries, gap=None):
    """tries x k buy rows, at least `gap` apart (default hold + 1), all sold by last_sell.
    Every allowed set of days is equally likely."""
    gap = hold + 1 if gap is None else gap
    m = last_sell - hold - first + 1 - (k - 1) * (gap - 1)
    if k == 0 or m < k:
        return None
    x = np.empty((tries, k), dtype=np.int64)
    for i in range(tries):
        x[i] = rng.choice(m, k, replace=False)
    x.sort(1)
    return first + x + np.arange(k) * (gap - 1)


def pct(mine, others):
    """Share of the random versions that ended with less money, in percent."""
    return 100 * (others < mine - 1e-12).mean()


def find(q, down=3, hold=5, start=None, fresh=0, stop=None):
    """My own trade finder. fresh=1: every lower close must come after the sale.
    fresh=2: the close they are compared with must come after it too."""
    stop = len(q) if stop is None else stop
    low = np.r_[False, q[1:] < q[:-1]]
    t, out = (down if start is None else start), []
    while t < stop - 1:
        if low[t - down + 1:t + 1].all():
            out.append((t + 1, t + 1 + hold))
            t = t + 1 + hold + (0 if fresh == 0 else down - 2 + fresh)
        else:
            t += 1
    return out


def growth(trades, stop=N, cost=COST, price=None):
    """What $100 becomes. A trade still open at the end is valued at the last close."""
    price = O if price is None else price
    x = 0.0
    for b, s in trades:
        x += np.log(1 - cost) + (np.log(price[s] / price[b]) + np.log(1 - cost) if s < stop
                                 else np.log(C[stop - 1] / price[b]))
    return 100 * np.exp(x)


def hold_money(first=FIRST, stop=N, cost=COST):
    return 100 * (1 - cost) * C[stop - 1] / O[first]


def test(trades, first, hold, tries, rng, stop=N, price=None):
    """(rule $, middle random $, % of random versions beaten), after costs."""
    price = O if price is None else price
    k, g = len(trades), np.log(price[hold:] / price[:-hold])
    b = draw(rng, k, first, stop - 1, hold, tries)
    if b is None:
        return growth(trades, stop, price=price), np.nan, np.nan
    r = 100 * np.exp(g[b].sum(1)) * (1 - COST) ** (2 * k)
    mine = growth(trades, stop, price=price)
    return mine, np.median(r), pct(mine, r)


def row(day):
    return int(DAYS.searchsorted(pd.Timestamp(day)))


# ------------------------------------------------------------------ 0 and 1
def own_checks():
    title("0. CHECKS OF THIS SCRIPT")
    say("My trade finder agrees with dip.py: %s; with the blind script: %s" % (
        find(Q) == TRADES, [b for b, _ in blind.find_trades(Q)] == list(BUYS)))
    say("My money sum agrees with dip.py: %s" % np.isclose(growth(TRADES), dip.simulate(TRADES, P, FIRST).iloc[-1]))
    b = draw(np.random.default_rng(0), 2, 0, 9, 3, 20000)       # by hand: 10 days, two 3-day trades
    seen = pd.Series([tuple(x) for x in b]).value_counts()
    want = {(i, j) for i in range(7) for j in range(i + 4, 7)}  # 0-4 0-5 0-6 1-5 1-6 2-6
    say("Random days, small example worked by hand: %d possible pairs, all found, about equally often: %s" % (
        len(want), set(seen.index) == want and seen.min() > .93 * 20000 / 6))
    # Fresh start by hand: closes fall every day, 2 lower closes, hold 2. Buy 3, sell 5.
    # Lower closes 5 and 6 come after the sale, so buy 7. If close 5 may only be the yardstick: 6 and 7, so buy 8.
    q = np.arange(20, 9, -1.0)
    say("Fresh start, worked by hand: %s" % ([find(q, 2, 2, fresh=f)[1][0] for f in (0, 1, 2)] == [6, 7, 8]))


def readme():
    title("1. README NUMBERS AGAINST THE BLIND SCRIPT")
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    text = text[text.index("## Step 6"):]
    saved = (HERE / "blind_results.txt").read_text(encoding="utf-8")
    grab = lambda pattern: [float(x) for x in re.findall(pattern, saved)]
    rule0, rule1 = grab(r"rule: \$100 -> \$([\d.]+)")
    hold0, hold1 = grab(r"hold: \$100 -> \$([\d.]+)")
    drops = grab(r"worst drop -([\d.]+)%")
    mid = grab(r"alternative\): middle \$([\d.]+)")
    beat = grab(r"alternative\).*?rule beat ([\d.]+)%")[0]
    dips = grab(r"per trade before costs: ([\d.]+)%")[0]
    usual = grab(r"any five trading days: ([\d.]+)%")[0]
    cells = [("rule after costs $", "**$262**", rule1, 0), ("rule before costs $", "$609", rule0, 0),
             ("rule worst drop %", "-35%", drops[2], 0), ("SPY after costs $", "**$2,990**", hold1, 0),
             ("SPY before costs $", "$2,993", hold0, 0), ("SPY worst drop %", "-55%", drops[3], 0),
             ("average trade %", "0.46%", dips, 2), ("any five days %", "0.23%", usual, 2),
             ("trades", "421", grab(r"Trades: (\d+)")[0], 0), ("time owned %", "25%", grab(r"at the close: ([\d.]+)%")[0], 0)]
    bad = 0
    for label, claim, value, digits in cells:
        ok = claim in text and np.isclose(float(re.sub(r"[*$,%-]", "", claim)), round(value, digits))
        bad += not ok
        say("  %-24s README %-10s blind %9.4f  %s" % (label, claim, value, "match" if ok else "NO MATCH"))
    say("  Exact numbers that do not match: %d of %d" % (bad, len(cells)))
    say("  Random numbers cannot match exactly. Middle after costs: README $100, blind $%.2f. Before: $232, blind $%.2f."
        % (mid[1], mid[0]))
    say("  Random versions beaten: README 98.9%%, blind %.2f%% (6 days apart, which is how dip.py does it)" % beat)
    say("  Costs took %.0f%% of the final money before costs" % (100 * (1 - rule1 / rule0)))
    up, mineup = np.log(hold0 / 100), np.log(rule0 / 100)
    say("  'Missed most of the climb', before costs: SPY multiplied by %.1f, the rule by %.1f." % (hold0 / 100, rule0 / 100))
    say("    In percent-growth terms (logarithms) the rule caught %.0f%% of SPY's climb while owning it %.0f%% of the time."
        % (100 * mineup / up, 100 * 5 * K / (N - FIRST)))
    say("    While the rule sat in cash, SPY multiplied by %.1f. In dollars of profit it caught %.0f%%."
        % (hold0 / rule0, 100 * (rule0 - 100) / (hold0 - 100)))
    say("    Growth given up to costs is %.0f%% of SPY's climb; growth missed in cash is %.0f%%"
        % (100 * -2 * K * np.log(1 - COST) / up, 100 * (1 - mineup / up)))


# ------------------------------------------------------------------ 2 how sure is 98.9%
def certainty():
    title("2. HOW SURE IS THE 98.9%?")
    say("Same test repeated with 30 different random seeds, 10,000 versions each")
    pools = {}
    for gap, words in ((6, "6 days apart (cannot rebuy on the day it sells, like the rule)"),
                       (5, "5 days apart (may rebuy at the same open it sells)")):
        runs = [LOG5[draw(np.random.default_rng(1000 * gap + s), K, FIRST, N - 1, 5, 10000, gap)].sum(1) for s in range(30)]
        each = np.array([pct(MINE, r) for r in runs])
        r = pools[gap] = np.concatenate(runs)
        say("  %s" % words)
        say("    beaten: all %d together %.2f%%; single seeds %.2f%% to %.2f%%; seeds under %.1f%%: %d of 30"
            % (len(r), pct(MINE, r), each.min(), each.max(), BAR, (each < BAR).sum()))
        say("    middle version after costs $%.2f, before costs $%.2f"
            % tuple(100 * np.exp(np.median(r)) * np.array([(1 - COST) ** (2 * K), 1])))
    r = pools[6]
    need = 100 * np.exp(np.percentile(r, BAR)) * (1 - COST) ** (2 * K)
    say("  To clear the bar the rule needed $%.0f. It made $%.0f, so its cushion is %.1f%% of the money," % (
        need, growth(TRADES), 100 * (1 - need / growth(TRADES))))
    say("    or %.4f%% per trade. The bar for four rules tried (98.75%%) would need $%.0f." % (
        100 * (MINE - np.percentile(r, BAR)) / K, 100 * np.exp(np.percentile(r, 98.75)) * (1 - COST) ** (2 * K)))
    g, every = np.exp(LOG5[BUYS]) - 1, np.exp(LOG5[FIRST:]) - 1
    se = g.std(ddof=1) / np.sqrt(K)
    say("Another way: is the average gain after a dip really higher?")
    say("  after a dip %.3f%%, any five days %.3f%%, difference %.3f%%, uncertainty (standard error) %.3f%%, ratio %.2f"
        % (100 * g.mean(), 100 * every.mean(), 100 * (g.mean() - every.mean()), 100 * se, (g.mean() - every.mean()) / se))
    say("  swings of one trade (standard deviation): after a dip %.2f%%, any five days %.2f%%" % (100 * g.std(), 100 * every.std()))
    rng = np.random.default_rng(3)
    boot = np.concatenate([LOG5[BUYS][rng.integers(0, K, (5000, K))].mean(1) for _ in range(4)])
    gb = np.concatenate([g[rng.integers(0, K, (5000, K))].mean(1) for _ in range(4)])
    say("  re-drawing the rule's own 421 trades 20,000 times: average trade 95%% range %.2f%% to %.2f%%" % tuple(
        100 * np.percentile(gb, [2.5, 97.5])))
    say("    that is %.1f to %.1f times any five days; it grew faster than average days in %.1f%% of re-draws" % (
        *(np.percentile(gb, [2.5, 97.5]) / every.mean()), 100 * (boot > LOG5[FIRST:].mean()).mean()))


# ------------------------------------------------------------------ 3 fairer opponents
def grouped(rng, group, tries, first=FIRST):
    """Each rule trade swapped for a random day from the same group. Clashes are redrawn."""
    ok = np.arange(first, N - 5)
    members = {g: ok[group[ok] == g] for g in np.unique(group[BUYS])}
    size = np.array([len(members[g]) for g in group[BUYS]])
    table = np.zeros((K, size.max()), dtype=np.int64)
    for i, g in enumerate(group[BUYS]):
        table[i, :size[i]] = members[g]
    pick = lambda rows, cols: table[cols, (rng.random(len(cols)) * size[cols]).astype(np.int64)]
    rr, cc = np.divmod(np.arange(tries * K), K)
    x = pick(rr, cc).reshape(tries, K)
    left = np.arange(tries)
    for _ in range(400):
        sub = x[left]
        order = np.argsort(sub, 1)
        clash = np.diff(np.take_along_axis(sub, order, 1), axis=1) < 6
        r, c = np.nonzero(clash)
        if not len(r):
            break
        c = order[r, c + rng.integers(0, 2, len(r))]
        x[left[r], c] = pick(r, c)
        left = left[np.unique(r)]
    else:
        x = np.delete(x, left, 0)      # the few versions that never untangled are dropped
    return x


def walk(rng, chance, tries):
    """Go forward one day at a time. When owning nothing, buy at open t with chance[t].
    Unlike picking whole patterns at once, this can never use what happened later.
    Returns the total growth and the number of trades of each version."""
    free, total, count = np.full(tries, FIRST), np.zeros(tries), np.zeros(tries)
    for t in range(FIRST, N - 5):
        if chance[t] <= 0:
            continue
        go = (free <= t) & (rng.random(tries) < chance[t])
        total[go] += LOG5[t]
        count[go] += 1
        free[go] = t + 6
    return total, count


def walk_like_rule(rng, group, tries):
    """Chances set per group so that each group gets about as many trades as the rule gave it."""
    ok = np.arange(FIRST, N - 5)
    want = np.bincount(group[BUYS], minlength=group.max() + 1).astype(float)
    odds = want / np.maximum(np.bincount(group[ok], minlength=len(want)), 1)
    for _ in range(12):
        free, got = np.full(150, FIRST), np.zeros(len(want))
        for t in ok:
            go = (free <= t) & (rng.random(150) < odds[group[t]])
            got[group[t]] += go.sum()
            free[go] = t + 6
        odds = np.minimum(odds * want / np.maximum(got / 150, 1e-9), 1) * (want > 0)
    total, count = walk(rng, odds[group], tries)
    return total / count * K, count      # same number of trades for everyone


def opponents():
    title("3. ARE RANDOM DAYS A FAIR OPPONENT?")
    ret = np.r_[0, np.diff(np.log(C))]
    vol = pd.Series(ret).rolling(20).std().shift(1).to_numpy()      # known the evening before buying
    say("Do dips come in rough times? Typical daily swing in the 20 days before buying %.2f%%, before any day %.2f%%"
        % (100 * np.nanmean(vol[BUYS]), 100 * np.nanmean(vol[FIRST:])))
    rng = np.random.default_rng(44)
    say("  %-52s %9s %9s" % ("opponent", "middle $", "beaten"))
    fee = (1 - COST) ** (2 * K)

    def show(label, x, mine=MINE):
        r = LOG5[x].sum(1)
        say("  %-52s %9.0f %8.1f%%   %s (%d versions)" % (label, 100 * np.exp(np.median(r)) * fee, pct(mine, r),
                                                          "clears 98.3" if pct(mine, r) >= BAR else "BELOW 98.3", len(r)))

    show("any random days (the README's)", draw(rng, K, FIRST, N - 1, 5, 10000))
    span = N - 5 - FIRST
    shifts = np.arange(1, span)
    slid = FIRST + (BUYS[None] - FIRST + shifts[:, None]) % span
    s = np.sort(slid, 1)
    assert np.diff(s, axis=1).min() >= 6
    show("whole pattern slid, every possible distance", slid)
    far = np.minimum(shifts, span - shifts) > 5
    show("  same, leaving out slides of 5 days or less", slid[far])
    near = (np.minimum(shifts, span - shifts) > 5) & (np.minimum(shifts, span - shifts) <= 250)
    show("  same, only slides of 6 to 250 days", slid[near])
    show("random days in the same year", grouped(rng, DAYS.year.to_numpy(), 10000))
    show("random days in the same quarter", grouped(rng, (DAYS.year * 4 + DAYS.quarter).to_numpy(), 5000))
    rank = np.full(N, -1)
    good = np.arange(21, N)
    rank[good] = (pd.Series(vol[good]).rank(pct=True) * 9.999).astype(int)
    rank[:21] = rank[21]
    fell = np.r_[np.zeros(4), np.log(Q[3:-1] / Q[:-4])] < 0            # over the three closes before the open
    assert fell[BUYS].all()
    decade = (DAYS.year.to_numpy() - 1990) // 10
    say("  Below, days are picked walking forward, so the count varies a little and is scaled to %d trades" % K)
    for label, group in (("any random days (should agree with the first line)", np.zeros(N, int)),
                         ("random days that were just as jumpy (ten groups)", rank),
                         ("same jumpiness (three groups) and same decade", np.minimum(rank // 4, 2) * 10 + decade),
                         ("random days after SPY fell over three days", fell.astype(int))):
        r, count = walk_like_rule(rng, group, 5000)
        say("  %-52s %9.0f %8.1f%%   %s (5000 versions, %.0f trades on average)" % (
            label, 100 * np.exp(np.median(r)) * fee, pct(MINE, r), "clears 98.3" if pct(MINE, r) >= BAR else "BELOW 98.3", count.mean()))
    x = grouped(rng, fell.astype(int), 2000)
    say("  DISCARDED: picking the last group's days all at once gives a middle of $%.0f and %.1f%% beaten. That is my own" % (
        100 * np.exp(np.median(LOG5[x].sum(1))) * fee, pct(MINE, LOG5[x].sum(1))))
    say("    first version, and it peeks: avoiding overlaps favours short falls, which are the ones that soon bounced.")
    streak = np.zeros(N, bool)
    streak[4:] = (Q[3:-1] < Q[2:-2]) & (Q[2:-2] < Q[1:-3]) & (Q[1:-3] < Q[:-4])
    ok = np.arange(N) < N - 5
    ok[:FIRST] = False
    avg = lambda m: (100 * (np.exp(LOG5[np.flatnonzero(m & ok)]) - 1).mean(), (m & ok).sum())
    say("  average five-day gain, overlaps allowed: after three lower closes %.2f%% (%d days); after any three-day fall"
        " that was not three in a row %.2f%% (%d days); all other days %.2f%% (%d days)" % (*avg(streak), *avg(fell & ~streak), *avg(~fell)))


# ------------------------------------------------------------------ 4 settings
def grid():
    title("4. OTHER SETTINGS: 2 to 5 lower closes, held 1 to 20 days (after costs)")
    rng = np.random.default_rng(5)
    res = {}
    for d in range(2, 6):
        for h in range(1, 21):
            t = find(Q, d, h)
            m, mid, beat = test(t, d + 1, h, 5000, rng)
            res[d, h] = (m, beat, growth(t, cost=0), hold_money(d + 1), len(t))
    for i, words, form in ((0, "Rule, what $100 became (holding SPY made $%.0f)" % hold_money(), "%7.0f"),
                           (2, "Rule before costs, $", "%7.0f"),
                           (1, "Percent of 5,000 random versions beaten (same number of trades and same hold; * clears 98.3)", "%6.1f"),
                           (4, "Number of trades", "%7d")):
        say(words)
        say("  held  " + "".join("%9s" % ("%d lower" % d) for d in range(2, 6)))
        for h in range(1, 21):
            say("  %4d  " % h + "".join("%9s" % ((form % res[d, h][i]) + (("*" if res[d, h][1] >= BAR else " ") if i == 1 else ""))
                                        for d in range(2, 6)))
    v = list(res.values())
    say("Of %d settings: beat holding SPY after costs %d, before costs %d; ended above $100 after costs %d" % (
        len(v), sum(x[0] > x[3] for x in v), sum(x[2] > x[3] * 1 / (1 - COST) for x in v), sum(x[0] > 100 for x in v)))
    say("  beat the middle random version %d; clear 95%% %d; clear 98.3%% %d (luck alone would give about %.1f)" % (
        sum(x[1] > 50 for x in v), sum(x[1] >= 95 for x in v), sum(x[1] >= BAR for x in v), .017 * len(v)))
    say("  settings that clear 98.3%%: %s" % (", ".join("%d lower/%d days (%.1f)" % (*k, x[1]) for k, x in res.items() if x[1] >= BAR)))
    for d in range(2, 6):
        x = [res[d, h][1] for h in range(1, 21)]
        say("  %d lower closes: clear 98.3%% at %d of 20 holds, beat the middle at %d, average %.0f%%" % (
            d, sum(y >= BAR for y in x), sum(y > 50 for y in x), np.mean(x)))
    near = [(3, 4), (3, 6), (2, 5), (4, 5)]
    say("  one step away from the rule: %s" % "; ".join("%d lower/%d days $%.0f, %.1f%%" % (*k, res[k][0], res[k][1]) for k in near))
    best = max(res, key=lambda k: res[k][0])
    say("  most money: %d lower/%d days, $%.0f" % (*best, res[best][0]))


def readings():
    title("5. OTHER READINGS OF THE RULE (after costs, 30,000 random versions each)")
    rng = np.random.default_rng(6)
    say("  %-58s %6s %7s %8s" % ("", "trades", "rule $", "beaten"))

    def show(label, t, price=None):
        m, _, b = test(t, FIRST, 5, 30000, rng, price=price)
        say("  %-58s %6d %7.0f %7.1f%%  %s" % (label, len(t), m, b, "clears 98.3" if b >= BAR else "BELOW 98.3"))

    show("as written", TRADES)
    show("fresh start: all three lower closes after the sale", find(Q, fresh=1))
    show("fresh start, and the close before them too", find(Q, fresh=2))
    show("'lower' counts dividends", find(C))
    show("buy and sell at the next close, not the next open", TRADES, price=C)
    late = [(b + 1, s + 1) for b, s in TRADES if s + 1 < N]
    show("everything one trading day late", late)
    late = [(b + 2, s + 2) for b, s in TRADES if s + 2 < N]
    show("everything two trading days late", late)


# ------------------------------------------------------------------ 6 costs and interest
def costs():
    title("6. COSTS AND INTEREST")
    say("Costs do not change the 98.9%: both sides pay the same number of times.")
    for c in np.arange(0, .00201, .00025):
        say("  cost %.3f%% per buy or sell: rule $%4.0f, holding SPY $%.0f" % (100 * c, growth(TRADES, cost=c), hold_money(cost=c)))
    say("  break-even: the rule only returns $100 at %.3f%% per buy or sell" % (100 * (1 - np.exp(-MINE / (2 * K)))))
    mid = np.median(LOG5[draw(np.random.default_rng(8), K, FIRST, N - 1, 5, 10000)].sum(1))
    say("  the middle random version breaks even at %.3f%%" % (100 * (1 - np.exp(-mid / (2 * K)))))
    nights = N - 1 - FIRST - 5 * K
    say("Interest on cash. ASSUMPTION: one flat rate for all 33.9 years. Real rates moved a lot, and I had no data on them.")
    for r in (0, .01, .02, .03, .04, .05):
        say("  %.0f%% a year: rule $%5.0f, middle random version $%4.0f, percent beaten unchanged" % (
            100 * r, growth(TRADES) * (1 + r) ** (nights / 252), 100 * np.exp(mid) * (1 - COST) ** (2 * K) * (1 + r) ** (nights / 252)))
    say("  rate needed to match holding SPY: %.1f%% a year after costs, %.1f%% before costs" % tuple(
        100 * ((a / b) ** (252 / nights) - 1) for a, b in ((hold_money(), growth(TRADES)), (hold_money(cost=0), growth(TRADES, cost=0)))))
    years = (N - FIRST) / 252
    say("  the rule's own growth was %.1f%% a year, so cash at that rate all along would have tied it" % (
        100 * ((growth(TRADES) / 100) ** (1 / years) - 1)))


# ------------------------------------------------------------------ 7 dates
def dates():
    title("7. DATES AND BIGGEST TRADES (after costs)")
    rng = np.random.default_rng(7)

    def period(label, a, b, tries=10000):
        """The rule started fresh at row a, last day row b-1."""
        t = find(Q, start=a - 1, stop=b)
        m, mid, beat = test(t, a, 5, tries, rng, stop=b)
        h = hold_money(a, b)
        usual = 100 * (np.exp(LOG5[a:min(b, N) - 5]) - 1).mean()
        g = 100 * np.mean([np.exp(LOG5[x]) - 1 for x, s in t if s < b])
        say("  %-26s %4d %8.0f %8.0f %8.0f %7.1f%%  %6.2f%% %6.2f%%" % (label, len(t), m, h, mid, beat, g, usual))
        return m > h, beat

    head = "  %-26s %4s %8s %8s %8s %8s  %7s %7s" % ("", "n", "rule $", "hold $", "random $", "beaten", "dip avg", "any avg")
    say("Halves and decades")
    say(head)
    mid = (FIRST + N) // 2
    period("first half, to %s" % DAYS[mid - 1].date(), FIRST, mid)
    period("second half", mid, N)
    for a, b in ((1993, 1999), (2000, 2009), (2010, 2019), (2020, 2026)):
        period("%d-%d" % (a, b), max(FIRST, row("%d-01-01" % a)), row("%d-01-01" % (b + 1)))
    say("Starting later, all ending 2026-12-23")
    say(head)
    r = [period("from %d" % y, row("%d-01-01" % y), N, 4000) for y in range(1994, 2023)]
    say("  of %d start years: beat holding %d, beat the middle random version %d, clear 98.3%% %d" % (
        len(r), sum(x[0] for x in r), sum(x[1] > 50 for x in r), sum(x[1] >= BAR for x in r)))
    say("  the 2013 start is the weakest one, chosen after seeing this table")
    say("Ending earlier, all starting 1993")
    say(head)
    r = [period("to the end of %d" % y, FIRST, row("%d-01-01" % (y + 1)), 4000) for y in range(1998, 2026)]
    say("  of %d end years: beat holding %d, beat the middle random version %d, clear 98.3%% %d" % (
        len(r), sum(x[0] for x in r), sum(x[1] > 50 for x in r), sum(x[1] >= BAR for x in r)))

    say("Is the edge from a few trades?")
    mine = np.sort(LOG5[BUYS])
    rand = np.sort(LOG5[draw(rng, K, FIRST, N - 1, 5, 10000)], 1)
    say("  %-34s %8s %18s %26s" % ("leave out", "rule $", "beaten, full", "beaten, random also loses its"))
    for n in (0, 1, 2, 3, 5, 10, 20):
        fee = (1 - COST) ** (2 * (K - n))
        a, r = mine[:K - n].sum(), rand[:, :K - n].sum(1)
        say("  %-34s %8.0f %17.1f%% %17.1f%%" % ("best %d" % n, 100 * np.exp(a) * fee, pct(a, rand.sum(1)), pct(a, r)))
    for n in (1, 3, 5, 10):
        fee = (1 - COST) ** (2 * (K - n))
        a, r = mine[n:].sum(), rand[:, n:].sum(1)
        say("  %-34s %8.0f %17.1f%% %17.1f%%" % ("worst %d" % n, 100 * np.exp(a) * fee, pct(a, rand.sum(1)), pct(a, r)))
    say("  Leaving out one calendar year, for both sides")
    yrs, out = DAYS.year.to_numpy(), []
    b = draw(rng, K, FIRST, N - 1, 5, 5000)
    vals, by = LOG5[b], yrs[b]
    usual = LOG5[FIRST:].mean()
    for y in range(1993, 2027):
        keep = yrs[BUYS] != y
        # put both on the same footing: growth beyond an average trade
        a = (LOG5[BUYS][keep] - usual).sum()
        out.append((pct(a, ((vals - usual) * (by != y)).sum(1)), y, (LOG5[BUYS][~keep] - usual).sum()))
    say("    percent beaten: lowest %s" % ", ".join("%.1f without %d" % x[:2] for x in sorted(out)[:5]))
    say("    of 34 years, left-out results that stay above 98.3%%: %d" % sum(x[0] >= BAR for x in out))
    up = [x for x in out if x[2] > 0]
    say("    the rule did better than average days in %d of 34 years" % len(up))


# ------------------------------------------------------------------ 8 cheating
def cheating():
    title("8. CHEATING")
    rng = np.random.default_rng(2026)
    real_load, real_luck = dip.load, dip.random_results
    values, trades, _ = dip.run()
    v, spy = values["Rule"], values["SPY"]
    cuts = np.unique(np.r_[rng.integers(FIRST + 2, N, 80), BUYS[::15], BUYS[5::60] + 5, N - 1])
    moved = gone = 0
    dip.random_results = lambda *a, **k: None          # not needed here, and slow
    try:
        for cut in cuts:
            fake = P.copy()
            fake.iloc[cut:] *= rng.uniform(.2, 5, (N - cut, 3))
            dip.load = lambda: fake
            fv, ft, _ = dip.run()
            k = cut - FIRST
            moved += not ([t for t in ft if t[0] <= cut] == [t for t in trades if t[0] <= cut]
                          and np.allclose(fv["Rule"].iloc[:k], v.iloc[:k]) and np.allclose(fv["SPY"].iloc[:k], spy.iloc[:k]))
            short = P.iloc[:cut]
            dip.load = lambda: short
            sv, st, _ = dip.run()
            gone += not (st == [t for t in trades if t[0] < cut] and np.allclose(sv["Rule"], v.iloc[:k]))
    finally:
        dip.load, dip.random_results = real_load, real_luck
    say("Whole run() with every price from a date onward replaced by nonsense, %d dates: the past moved in %d" % (len(cuts), moved))
    say("Same, with the future deleted instead: the past differed in %d" % gone)

    find_line = 'trades = find_trades(prices["quoted"])'
    rule_line = '"Rule": simulate(trades, prices, first, cost)'
    luck_line = "random_results(len(trades), prices, first, cost)"
    spy_line = "simulate([(first, len(prices))], prices, first, cost)"
    push = "results.append(100 * np.prod(opens[buys + HOLD_DAYS] / opens[buys]) * (1 - cost) ** (2 * count))"
    mark = "value.append(cash + shares * closes[day])"
    last = "    return np.array(results)"
    breaks = [      # label, file, [(old, new)], price file: full or cut while a trade is open
        ("no change (control)", "dip.py", [], "full"),
        ("no change, prices end while a trade is open", "dip.py", [], "open"),
        ("PEEK README's example, diff(-1)", "dip.py", [("quoted.diff()", "quoted.diff(-1)")], "full"),
        ("PEEK buys at the open of the third lower day", "dip.py", [("buy = today + 1", "buy = today")], "full"),
        ("PEEK run() finds trades with tomorrow's close", "dip.py", [(find_line, 'trades = find_trades(prices["quoted"].shift(-1))')], "full"),
        ("PEEK run() drops trades that lost", "dip.py", [(find_line, find_line + '\n    o = prices["open"].to_numpy()\n    trades = [t for t in trades if t[1] >= len(o) or o[t[1]] > o[t[0]] * .97]')], "full"),
        ("PEEK run() buys at the day's low-side price", "dip.py", [(rule_line, '"Rule": simulate(trades, prices.assign(open=prices[["open", "close"]].min(axis=1)), first, cost)')], "full"),
        ("PEEK only in the no-cost run", "dip.py", [(find_line, 'trades = find_trades(prices["quoted"] if cost else prices["quoted"].shift(-1))')], "full"),
        ("PEEK README's example, only in the no-cost run", "dip.py", [(find_line, 'trades = find_trades(prices["quoted"] if cost else -prices["quoted"].shift(-1))')], "full"),
        ("COST none on sales", "dip.py", [("shares * opens[day] * (1 - cost)", "shares * opens[day]")], "full"),
        ("COST rule pays half, inside run()", "dip.py", [(rule_line, '"Rule": simulate(trades, prices, first, cost / 2)')], "full"),
        ("COST same, prices end while a trade is open", "dip.py", [(rule_line, '"Rule": simulate(trades, prices, first, cost / 2)')], "open"),
        ("COST SPY pays ten times, inside run()", "dip.py", [(spy_line, "simulate([(first, len(prices))], prices, first, 10 * cost)")], "full"),
        ("RANDOM pays double costs", "dip.py", [("(2 * count))", "(4 * count))")], "full"),
        ("RANDOM pays to buy but not to sell", "dip.py", [("(2 * count))", "count)")], "full"),
        ("RANDOM pays double costs inside run()", "dip.py", [(luck_line, "random_results(len(trades), prices, first, 2 * cost)")], "full"),
        ("RANDOM pays 0.004% extra, except the first", "dip.py", [("** (2 * count))", "** (2 * count * (1.04 if results else 1)))")], "full"),
        ("RANDOM makes half as many trades, in run()", "dip.py", [(luck_line, "random_results(len(trades) // 2, prices, first, cost)")], "full"),
        ("RANDOM each result is a blend of two versions", "dip.py", [(last, "    results = np.array(results)\n    results[1:] = np.sqrt(results[1:] * results[:-1])\n    return results")], "full"),
        ("RANDOM only 200 different versions, repeated", "dip.py", [(last, "    return np.resize(results[:200], tries)")], "full"),
        ("RANDOM may overlap itself, except the first", "dip.py", [("        " + push, "        if results:\n            buys = random.integers(first, len(prices) - HOLD_DAYS, count)\n        " + push)], "full"),
        ("RANDOM never buys in 1995-1999, except the first", "dip.py", [("        " + push, '        bad = (prices.index[buys].year >= 1995) & (prices.index[buys].year < 2000)\n        if results:\n            buys = np.where(bad, first + (buys * 7) % (len(prices) - first - HOLD_DAYS), buys)\n        ' + push)], "full"),
        ("RANDOM same draw every time", "dip.py", [("    for _ in range(tries):\n", "    for _ in range(tries):\n        random = np.random.default_rng(1)\n")], "full"),
        ("RANDOM no-cost run pays costs anyway", "dip.py", [(luck_line, "random_results(len(trades), prices, first, cost or 0.001)")], "full"),
        ("VALUE uses the day's better price (worst drop)", "dip.py", [(mark, "value.append(cash + shares * max(closes[day], opens[day]))")], "full"),
        ("VALUE uses tomorrow's close", "dip.py", [(mark, "value.append(cash + shares * closes[min(day + 1, len(closes) - 1)])")], "full"),
        ("DATA nobody gets dividends", "dip.py", [('scale = table["adj_close"] / table["close"]', "scale = 1.0"), ('"close": table["adj_close"]', '"close": table["close"]')], "full"),
        ("PRINT main() compares the rule's best day", "dip.py", [('(luck < values["Rule"].iloc[-1])', '(luck < values["Rule"].max())')], "full"),
        ("PRINT main() average gain leaves out losses over 7%", "dip.py", [("gains = trade_gains(trades, prices)", "gains = trade_gains(trades, prices)\n    gains = gains[gains > -0.07]")], "full"),
        ("SETTING holds 4 days, not the 5 in RULES.md", "settings.py", [("HOLD_DAYS = 5", "HOLD_DAYS = 4")], "full"),
        ("SETTING cost 0.05%, not 0.1%", "settings.py", [("COST = 0.001 ", "COST = 0.0005 ")], "full"),
    ]

    def one(item):
        i, (label, file, changes, prices) = item
        d = tmp / prices / ("copy%d" % i)
        d.mkdir(parents=True)
        for f in ("settings.py", "backtest.py", "sectors.py", "dip.py", "check_dip.py"):
            shutil.copy(ROOT / f, d / f)
        s = (d / "settings.py").read_text(encoding="utf-8")
        assert 'DATA = ROOT / "data"' in s
        (d / "settings.py").write_text(s.replace('DATA = ROOT / "data"', 'DATA = ROOT.parent / "data"', 1), encoding="utf-8")
        code = (d / file).read_text(encoding="utf-8")
        for old, new in changes:
            assert old in code, (label, old)
            code = code.replace(old, new, 1)
        (d / file).write_text(code, encoding="utf-8")

        def go(script):
            try:
                x = subprocess.run([sys.executable, "-B", script], cwd=d, capture_output=True, text=True, timeout=40)
                return x.returncode, x.stdout, x.stderr
            except subprocess.TimeoutExpired:
                return 1, "", "stopped after 40 seconds, it never finished"
        return label, go("check_dip.py"), go("dip.py")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for name in ("full", "open"):
            (tmp / name / "data" / "long").mkdir(parents=True)
        shutil.copy(dip.DIP_DATA / "SPY.csv", tmp / "full" / "data" / "long" / "SPY.csv")
        table = pd.read_csv(dip.DIP_DATA / "SPY.csv")
        table.iloc[:BUYS[-1] + 3].to_csv(tmp / "open" / "data" / "long" / "SPY.csv", index=False)
        with ThreadPoolExecutor(4) as pool:
            out = list(pool.map(one, enumerate(breaks)))
    say("\nBroken copies of the code, each run through a copy of check_dip.py. $ and drop as dip.py printed them.")
    say("  %-51s %-5s %5s %5s %6s %6s  %s" % ("what was broken", "check", "after", "befor", "drop", "beaten", "first check that failed"))
    missed, control = [], None
    for label, (code, text, err), (_, shown, _) in out:
        fails = [x.strip()[6:] for x in text.splitlines() if x.strip().startswith("FAIL")]
        why = fails[0][:52] if fails else ("crashed: " + (err.strip().splitlines() or ["?"])[-1][:44] if code else "-")
        rows = re.findall(r"^  Rule +([\d,.]+) +\S+ +(\S+)$", shown, re.M)
        beat = re.findall(r"beat ([\d.]+%)", shown)
        cells = [rows[0][0], rows[1][0], rows[0][1]] if len(rows) == 2 else ["-"] * 3
        cells = [("%.0f" % float(c.replace(",", "")) if c != "-" else c) if j < 2 else c for j, c in enumerate(cells)]
        if not code and not label.startswith("no change"):
            missed.append(label)
        say("  %-51s %-5s %5s %5s %6s %6s  %s" % (label, "FAIL" if code else "PASS", *cells, beat[0] if beat else "-", why))
        if label.startswith("PRINT main() average"):
            say("      that one printed: %s" % "".join(re.findall(r"Average gain per trade before costs: [\d.]+%", shown)))
        if "open" in label and not label.startswith("PEEK"):
            say("      checks skipped: %d" % text.count("SKIP"))
    n = len(breaks) - 2
    say("Missed %d of %d breaks:" % (len(missed), n))
    for m in missed:
        say("  - " + m)
    owned_end = np.mean([any(b <= d < b + 5 for b in BUYS[max(0, np.searchsorted(BUYS, d) - 2):np.searchsorted(BUYS, d) + 1])
                         for d in range(FIRST, N)])
    say("A trade is open at the close on %.0f%% of days, which is how often the multiply-together check skips itself" % (100 * owned_end))


if __name__ == "__main__":
    began = time.time()
    say("Attack test, step 6. Money figures are what $100 became. Prices to %s." % DAYS[-1].date())
    for part in (own_checks, readme, certainty, opponents, grid, readings, costs, dates, cheating):
        t = time.time()
        part()
        print("  [%.0f seconds]" % (time.time() - t))
    if "--save" in sys.argv:
        (HERE / "attack_results.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    print("\nFinished in %.0f seconds" % (time.time() - began))
