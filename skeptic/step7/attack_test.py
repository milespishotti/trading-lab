"""Attack on the step 7 claims (follow the big jump). Prints every number that report.md uses.

Run from the project folder:  python skeptic/step7/attack_test.py
Needs pandas and numpy. Takes about 5 minutes. Changes no project file: broken copies of the
code live in a temporary folder that is deleted at the end.

By default only 3 of the 30 broken copies, and fewer random versions, are tried. Add --all for
everything (about 15 minutes). Add --save to also write what is printed to attack_results.txt.
The saved attack_results.txt was made with --all --save.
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
import jump
import settings

COST, HOLD, PLACES, BAR = 0.001, 42, 10, 98.75
OPENS, CLOSES = jump.load()
DAYS, N = CLOSES.index, len(CLOSES)
FIRST = jump.first_buy(CLOSES)
NAMES = [n for n in CLOSES.columns if n != "SPY"] + ["SPY"]     # SPY goes last
STOCKS = len(NAMES) - 1                                        # stock numbers 0..STOCKS-1, SPY is number STOCKS
O, C = OPENS[NAMES].to_numpy(), CLOSES[NAMES].to_numpy()
SPYO, SPYC = O[:, -1], C[:, -1]
RULE, TRADES = jump.follow(OPENS, CLOSES, FIRST)
MINE = RULE.iloc[-1]
BUYS = TRADES["buy"].to_numpy(int)
PICKS = np.array([NAMES.index(s) for s in TRADES["stock"]])
K = len(BUYS)
LINES = []
ALL = "--all" in sys.argv
MANY = 60 if ALL else 8        # repeats of the slowest what-if


def say(text=""):
    print(text, flush=True)
    LINES.append(text)


def title(text):
    say("\n" + "=" * 78 + "\n" + text + "\n" + "=" * 78)


# ------------------------------------------------------------------ my own engine
def lasts(c):
    return np.array([np.flatnonzero(np.isfinite(c[:, s]))[-1] for s in range(c.shape[1])])


def pick(buys, tries, rng, near=None, hold=HOLD, o=None):
    """tries x purchases: random stock numbers, never one that version already owns.
    near[k]: the stocks purchase k may choose from (default: everything trading except SPY)."""
    o = O if o is None else o
    out = np.empty((tries, len(buys)), dtype=np.int64)
    for k, b in enumerate(buys):
        pool = np.flatnonzero(np.isfinite(o[b, :-1])) if near is None else near[k]
        owned = [j for j in range(k) if buys[j] + hold > b]
        left = np.arange(tries)
        for _ in range(5000):
            out[left, k] = pool[rng.integers(0, len(pool), len(left))]
            left = left[(out[left][:, owned] == out[left, k][:, None]).any(1)]
            if not len(left):
                break
        else:
            raise RuntimeError("could not find a stock that is not owned yet")
    return out


def play(buys, picks, o=None, c=None, hold=HOLD, places=PLACES, cost=COST, skip=None, track=False):
    """What $100 becomes in every version (one row of picks each). Sells first, then buys.
    skip: purchases to leave out, whose money stays in cash. track: also the invested share each day."""
    o, c = O if o is None else o, C if c is None else c
    picks = np.atleast_2d(picks)
    tries, end = len(picks), len(c) - 1
    last, cash, lots, share = lasts(c), np.full(tries, 100.0), {}, []
    gone_days = set(last[last < end].tolist())
    days = range(int(min(buys)), end + 1) if track else sorted(
        {int(b) for b in buys} | {int(b) + hold for b in buys if b + hold <= end} | gone_days)
    by_day = {}
    for k, b in enumerate(buys):
        by_day.setdefault(int(b), []).append(k)
    for d in days:
        for k in [k for k in lots if buys[k] + hold == d]:
            cash = cash + lots.pop(k) * np.nan_to_num(o[d, picks[:, k]]) * (1 - cost)
        for k in by_day.get(d, []):
            worth = cash + sum(u * np.nan_to_num(o[d, picks[:, j]]) for j, u in lots.items())
            spend = np.minimum(worth / places, cash)
            if skip is not None:
                spend = np.where(skip[:, k], 0, spend)
            cash = cash - spend
            lots[k] = spend * (1 - cost) / o[d, picks[:, k]]
        if track:
            held = sum(u * np.nan_to_num(c[d, picks[:, j]]) for j, u in lots.items())
            share.append(np.mean(held / (cash + held)))
        if d in gone_days and d < end:
            for k in lots:
                gone = last[picks[:, k]] == d
                cash = cash + np.where(gone, lots[k] * np.nan_to_num(c[d, picks[:, k]]) * (1 - cost), 0)
                lots[k] = np.where(gone, 0, lots[k])
    final = cash + sum(u * np.nan_to_num(c[end, picks[:, k]]) for k, u in lots.items())
    return (final, np.array(share)) if track else final


def beaten(mine, others):
    return 100 * (np.asarray(others) < mine - 1e-9).mean()


def verdict(b):
    return "clears 98.75" if b >= BAR else "beats the middle" if b > 50 else "BELOW THE MIDDLE"


def test(opens, closes, first, rng, tries=2000 if ALL else 1000, jump_=0.08, hold=HOLD, places=PLACES, cost=COST):
    """Rule, SPY, middle random, share beaten, trades. Uses jump.follow, which section 0 checks."""
    there = closes.columns[closes.notna().any()]          # Howmet has no prices before November 2016
    opens, closes = opens[there], closes[there]
    v, t = jump.follow(opens, closes, first, jump_, hold, places, cost)
    names = [n for n in closes.columns if n != "SPY"] + ["SPY"]
    o, c = opens[names].to_numpy(), closes[names].to_numpy()
    buys = t["buy"].to_numpy(int)
    luck = play(buys, pick(buys, tries, rng, hold=hold, o=o), o, c, hold, places, cost)
    spy = 100 * (1 - cost) * c[-1, -1] / o[first, -1]
    return v.iloc[-1], spy, np.median(luck), beaten(v.iloc[-1], luck), len(t)


def gains(buys, picks, hold=HOLD):
    """Gain of each purchase before costs. Still open: up to the last close. Prices ended: last close."""
    last = lasts(C)[picks]
    sell = np.asarray(buys) + hold
    out = np.where(last < N - 1, C[last, picks], C[-1, picks])
    ok = (sell < N) & (last >= sell)
    return np.where(ok, O[np.minimum(sell, N - 1), picks], out) / O[buys, picks] - 1


def row(day):
    return int(DAYS.searchsorted(pd.Timestamp(day)))


# ------------------------------------------------------------------ 0 and 1
def own_checks():
    title("0. CHECKS OF THIS SCRIPT")
    o = np.array([[10, 10, 1], [10, 10, 1], [10, 20, 1], [10, 30, 1], [20, 30, 1]], float)
    # By hand: 2 places, hold 2 days, 10% cost. Buy stock 0 on day 1 and stock 1 on day 2.
    # Day 1: spend 50, get 4.5 shares. Day 2: account 50 + 45 = 95, spend 47.5, get 42.75 / 20 = 2.1375 shares.
    # Day 3: sell 4.5 shares at 10 = 45, less 10% = 40.5. Cash 2.5 + 40.5 = 43.
    # Day 4: sell 2.1375 shares at 30 = 64.125, less 10% = 57.7125. End: 100.7125.
    a = play([1, 2], [[0, 1]], o, o, hold=2, places=2, cost=.1)[0]
    b = play([1, 2], [[0, 1]], o, o, hold=2, places=2, cost=.1, skip=np.array([[False, True]]))[0]
    say("My engine, small example worked by hand: %s" % (np.isclose(a, 100.7125) and np.isclose(b, 50 + 40.5)))
    say("My engine gives the rule $%.4f, jump.py gives $%.4f" % (play(BUYS, PICKS)[0], MINE))
    rng = np.random.default_rng(1)
    p = pick(BUYS, 10000, rng)
    clash = sum((p[:, k][:, None] == p[:, [j for j in range(k) if BUYS[j] + HOLD > BUYS[k]]]).any() for k in range(K))
    say("My random versions never own a stock twice: %s" % (clash == 0))
    luck = play(BUYS, p)
    theirs = jump.random_versions(BUYS, OPENS, CLOSES)
    say("Random versions, 5th / 25th / middle / 75th / 95th:  mine %s   jump.py %s" % tuple(
        " / ".join("%.0f" % x for x in np.percentile(r, [5, 25, 50, 75, 95])) for r in (luck, theirs)))


def readme():
    title("1. README NUMBERS AGAINST THE BLIND SCRIPT")
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    text = text[text.index("## Step 7"):]
    saved = (HERE / "blind_results.txt").read_text(encoding="utf-8")
    grab = lambda pattern: [float(x) for x in re.findall(pattern, saved)]
    rule1, rule0 = grab(r"Rule: \$100 became \$([\d.]+)")
    spy1, spy0 = grab(r"SPY:  \$100 became \$([\d.]+)")
    drops = grab(r"worst drop -([\d.]+)%")
    mid = grab(r"middle \$([\d.]+), 95th")
    done = gains(BUYS, PICKS)[BUYS + HOLD < N]
    any42 = O[FIRST + HOLD:, :-1] / O[FIRST:-HOLD, :-1] - 1
    best = np.argsort(-gains(BUYS, PICKS))[:3]
    cells = [("rule after costs $", "**$225**", rule1, 0), ("rule before costs $", "$241", rule0, 0),
             ("rule worst drop %", "-27%", drops[0], 0), ("SPY after costs $", "**$873**", spy1, 0),
             ("SPY before costs $", "$874", spy0, 0), ("SPY worst drop %", "-34%", drops[1], 0),
             ("places filled", "3.4 of", grab(r"stocks owned: ([\d.]+)")[0], 1),
             ("average finished trade % (this script)", "3.25%", 100 * done.mean(), 2),
             ("any stock, any 42 days % (this script)", "2.32%", 100 * np.nanmean(any42), 2),
             ("best trade % (this script)", "+153%", 100 * gains(BUYS, PICKS)[best[0]], 0),
             ("second best % (this script)", "+149%", 100 * gains(BUYS, PICKS)[best[1]], 0)]
    bad = 0
    for label, claim, value, digits in cells:
        ok = claim in text and np.isclose(float(re.sub(r"[^\d.]", "", claim)), round(value, digits))
        bad += not ok
        say("  %-40s README %-9s mine %9.4f  %s" % (label, claim, value, "match" if ok else "NO MATCH"))
    say("  Exact numbers that do not match: %d of %d" % (bad, len(cells)))
    say("  Random numbers cannot match exactly. Middle after costs: README $202, blind $%.2f. Before: $216, blind $%.2f." % tuple(mid))
    say("  Random versions beaten: README 71.8%%, blind %.2f%%" % grab(r"beat ([\d.]+)% of random")[0])
    _, ot, _ = blind.run_rule(O[:, :-1], C[:, :-1], SPYC, FIRST - 1)
    same = sorted((t["buy"], t["stock"]) for t in ot) == sorted(zip(BUYS.tolist(), PICKS.tolist()))
    say("  The blind script picks the same %d trades as jump.py: %s" % (len(ot), same))
    say("  The 3.03%% average in the blind file includes the %d trades still open at the end; README's 3.25%% leaves them out. Both: %.2f%%, %.2f%%"
        % ((BUYS + HOLD >= N).sum(), 100 * gains(BUYS, PICKS).mean(), 100 * done.mean()))
    listed = pd.read_csv(ROOT / "sp100_2010.csv", keep_default_na=False)
    no = listed[listed.prices == "no"]
    say("  Companies on the list %d, without prices %d. Notes that say bought, taken private or merged: %d"
        % (listed.ticker.nunique(), len(no), no.note.str.contains("ought|private|erged").sum()))


# ------------------------------------------------------------------ 2 luck
def seeds():
    title("2. HOW SURE IS THE 71.8%?")
    each, pool = [], []
    for s in range(12 if ALL else 5):
        pool.append(play(BUYS, pick(BUYS, 10000, np.random.default_rng(100 + s))))
        each.append(beaten(MINE, pool[-1]))
    pool = np.concatenate(pool)
    say("%d different seeds, 10,000 versions each: %.2f%% to %.2f%%, all together %.2f%%" % (len(each), min(each), max(each), beaten(MINE, pool)))
    say("Share of no-skill versions that do as well: %.1f%%, about one in %.1f" % (100 - beaten(MINE, pool), 100 / (100 - beaten(MINE, pool))))
    say("To clear the 98.75%% bar the rule needed $%.0f. To clear 95%%, $%.0f. It made $%.0f." % (
        *np.percentile(pool, [BAR, 95]), MINE))
    say("Random versions that beat holding SPY ($%.0f): %d of %d. The best one made $%.0f" % (
        100 * (1 - COST) * SPYC[-1] / SPYO[FIRST], (pool > 873).sum(), len(pool), pool.max()))


def bumpiness():
    """Daily swing of each stock against SPY over 60 days, ending the day before the jump day."""
    r = C[1:] / C[:-1] - 1
    x = pd.DataFrame(np.vstack([np.full(STOCKS, np.nan), r[:, :-1] - r[:, -1:]]))
    return x.rolling(60, min_periods=15).std().shift(2).to_numpy()   # row b: known at the close of b - 2


def opponents():
    title("3. ARE RANDOM STOCKS A FAIR OPPONENT?")
    vol = bumpiness()
    mine_vol, any_vol, near20, near10, other = [], [], [], [], []
    signal = jump.find_jumps(CLOSES).reindex(columns=NAMES[:-1]).to_numpy()
    for b, s in zip(BUYS, PICKS):
        ok = np.flatnonzero(np.isfinite(O[b, :-1]))
        v = vol[b, ok]
        if not np.isfinite(vol[b, s]):       # first weeks of 2010: no history yet, so use any stock
            near20.append(ok), near10.append(ok), other.append(ok)
            continue
        mine_vol.append(vol[b, s]), any_vol.append(np.nanmean(v))
        rank = np.argsort(np.argsort(np.where(np.isfinite(v), v, np.inf)))
        r = rank[ok == s][0]
        lists = []
        for n in (20, 10):
            low = int(np.clip(r - n // 2, 0, np.isfinite(v).sum() - n - 1))
            lists.append(ok[(rank >= low) & (rank <= low + n)])
        near20.append(lists[0]), near10.append(lists[1])
        other.append(np.array([q for q in lists[0] if not signal[b - 1, q] > 0]))
    say("Usual daily swing against SPY in the 60 days before the jump: stocks the rule bought %.2f%%, average stock %.2f%%"
        % (100 * np.mean(mine_vol), 100 * np.mean(any_vol)))
    say("  %d of %d purchases had enough history for this" % (len(mine_vol), K))
    say("  %-66s %8s %7s   %s" % ("opponent, always on the same mornings", "middle $", "beaten", ""))
    rng, res = np.random.default_rng(33), {}
    own = [np.array([q for q in PICKS if np.isfinite(O[b, q])]) for b in BUYS]
    for label, near in (("any stock (the README's)", None), ("the 20 stocks closest in recent bumpiness, and itself", near20),
                        ("the 10 closest, and itself", near10), ("the 20 closest, leaving out any that jumped that day", other),
                        ("the rule's own purchases, shuffled between its mornings", own)):
        p = pick(BUYS, 10000, rng, near)
        r = play(BUYS, p)
        res[label] = p
        say("  %-66s %8.0f %6.1f%%   %s" % (label, np.median(r), beaten(MINE, r), verdict(beaten(MINE, r))))
    # Same stocks and same pattern of days, slid along the calendar. AA and HWM are one company.
    o, c = O.copy(), C.copy()
    a, h = NAMES.index("AA"), NAMES.index("HWM")
    cut = row("2016-11-01")
    scale = C[cut - 1, a] / O[cut, h]
    o[cut:, a], c[cut:, a] = O[cut:, h] * scale, C[cut:, h] * scale
    p = np.where(PICKS == h, a, PICKS)
    full = np.isfinite(o).all(0)
    say("  (sliding needs every stock to have prices all along: %s)" % full[np.unique(p)].all())
    span, out = N - HOLD - FIRST, []
    rule_done = BUYS + HOLD < N
    b0, p0 = BUYS[rule_done], p[rule_done]
    for shift in range(21, span - 21, 4):
        b = FIRST + (b0 - FIRST + shift) % span
        order = np.argsort(b, kind="stable")
        out.append(play(b[order], p0[order], o, c)[0])
    base = play(b0, p0, o, c)[0]
    say("  %-66s %8.0f %6.1f%%   %s" % ("same stocks, whole pattern slid to %d other dates" % len(out), np.median(out),
                                        beaten(base, out), verdict(beaten(base, out))))
    say("    (finished trades only: the rule makes $%.0f. Slides overlap, so they are far fewer than %d separate tries)" % (base, len(out)))

    say("\nIs the average trade really better? Finished trades, before costs")
    done = BUYS + HOLD < N
    g = gains(BUYS, PICKS)
    any42 = np.nanmean(O[FIRST + HOLD:, :-1] / O[FIRST:-HOLD, :-1] - 1)
    month = np.array([DAYS[b].year * 12 + DAYS[b].month for b in BUYS])
    say("  rule %.2f%%; any stock over any 42 days %.2f%%" % (100 * g[done].mean(), 100 * any42))
    for label, key in (("any stock on the same mornings", "any stock (the README's)"),
                       ("similar bumpiness on the same mornings", "the 20 stocks closest in recent bumpiness, and itself")):
        q = gains(BUYS[:, None], res[key].T[:, :3000])
        base = q.mean(1)
        say("  %s: %.2f%%" % (label, 100 * base[done].mean()))
        diff = (g - base)[done]
        by = pd.Series(diff).groupby(month[done]).agg(["sum", "count"]).to_numpy()
        i = rng.integers(0, len(by), (20000, len(by)))
        boot = by[i, 0].sum(1) / by[i, 1].sum(1)
        say("    rule minus that: %+.2f points a trade; likely range (95%%, re-drawing whole months) %+.2f to %+.2f" % (
            100 * diff.mean(), *(100 * np.percentile(boot, [2.5, 97.5]))))
    say("  middle (median) trade of the rule %.2f%%" % (100 * np.median(g[done])))


def few_trades():
    title("4. IS IT DOWN TO A FEW TRADES?")
    rng = np.random.default_rng(4)
    p = pick(BUYS, 10000, rng)
    q = gains(BUYS[:, None], p.T).T
    g = gains(BUYS, PICKS)
    full = play(BUYS, p)
    big = np.argsort(-g)
    say("  %-46s %7s %14s %32s" % ("leave out (the money stays in cash)", "rule $", "beaten, full", "beaten, random loses its best too"))
    order = np.argsort(-q, 1)
    for n in (0, 1, 2, 3, 5, 10):
        skip = np.zeros((1, K), bool)
        skip[0, big[:n]] = True
        m = play(BUYS, PICKS, skip=skip)[0]
        rs = np.zeros(p.shape, bool)
        np.put_along_axis(rs, order[:, :n], True, 1)
        what = "best %d%s" % (n, " (%s)" % ", ".join(NAMES[PICKS[i]] + " " + str(DAYS[BUYS[i]].date()) for i in big[:n]) if 0 < n < 3 else "")
        say("  %-46s %7.0f %13.1f%% %31.1f%%" % (what, m, beaten(m, full), beaten(m, play(BUYS, p, skip=rs))))
    for n in (1, 2, 5):
        skip = np.zeros((1, K), bool)
        skip[0, big[-n:]] = True
        m = play(BUYS, PICKS, skip=skip)[0]
        rs = np.zeros(p.shape, bool)
        np.put_along_axis(rs, order[:, -n:], True, 1)
        say("  %-46s %7.0f %13.1f%% %31.1f%%" % ("worst %d" % n, m, beaten(m, full), beaten(m, play(BUYS, p, skip=rs))))
    say("  Leaving a company off the list, for both sides")
    for out in (["XRX"], ["INTC"], ["XRX", "INTC"], ["NVDA"], ["NOV"], ["WMB"], ["DVN"]):
        if set(out) <= set(CLOSES):
            m, _, mid, b, n = test(OPENS.drop(columns=out), CLOSES.drop(columns=out), FIRST, rng, 10000)
            say("    without %-10s rule $%.0f, middle $%.0f, beaten %.1f%% (%d trades)" % ("+".join(out), m, mid, b, n))
    # Companies whose quoted share price was under $5 on the morning it was bought.
    raw = {n: pd.read_csv(settings.JUMP_DATA / ("%s.csv" % n), index_col="date")["open"].to_numpy() for n in set(TRADES["stock"])}
    start = {n: N - len(x) if n != "AA" else 0 for n, x in raw.items()}
    cheap = np.array([raw[s][b - start[s]] < 5 for s, b in zip(TRADES["stock"], BUYS)])
    m = play(BUYS, PICKS, skip=cheap[None])[0]
    say("  %d purchases were of shares priced under $5 (%s). Without them the rule makes $%.0f, beaten %.1f%% of the full random versions" % (
        cheap.sum(), ", ".join(sorted({NAMES[i] for i in PICKS[cheap]})), m, beaten(m, full)))


# ------------------------------------------------------------------ 5 cash
def cash():
    title("5. HOW MUCH OF THE LOSS TO SPY IS IDLE CASH?")
    rng = np.random.default_rng(5)
    p = pick(BUYS, 10000, rng)
    final, share = play(BUYS, PICKS, track=True)
    share = np.r_[np.zeros(BUYS.min() - FIRST), share]
    held = np.array([((BUYS <= d) & (BUYS + HOLD > d)).sum() for d in range(FIRST, N)])
    spy = 100 * (1 - COST) * SPYC[-1] / SPYO[FIRST]
    say("On an average day %.0f%% of the money was invested. Days owning nothing %.0f%%, all ten places full %.0f%%" % (
        100 * share.mean(), 100 * (held == 0).mean(), 100 * (held >= PLACES).mean()))
    say("Trades and signals: %d signals, %d trades" % (jump.find_jumps(CLOSES).iloc[FIRST - 1:-1].notna().sum().sum(), K))
    alt = play(BUYS, np.full(K, STOCKS))[0]
    say("NOT THE RULE: the same money on the same days, but in SPY: $%.0f after costs. The rule's stocks made $%.0f." % (alt, MINE))
    gap = np.log(spy / MINE)
    say("  In percentage-growth terms (logarithms), idle cash and trading costs explain %.0f%% of the gap to SPY; stock choice explains %.0f%%" % (
        100 * np.log(spy / alt) / gap, 100 * np.log(alt / MINE) / gap))
    say("  Before costs: $%.0f in SPY on the same days, $%.0f for the rule" % (play(BUYS, np.full(K, STOCKS), cost=0)[0], play(BUYS, PICKS, cost=0)[0]))
    say("NOT THE RULE: idle cash waits in SPY instead of earning nothing, for the rule and the random versions")
    # Measure every price in shares of SPY. Then 'cash' is SPY, and the end is turned back into dollars.
    oo, cc = O / SPYO[:, None], C / SPYC[:, None]
    back = SPYC[-1] / SPYO[FIRST] * (1 - COST)
    for label, cost in (("stock trades cost 0.1%, moving the SPY money is free", COST), ("both legs cost 0.1%", 2 * COST)):
        m, r = play(BUYS, PICKS, oo, cc, cost=cost)[0] * back, play(BUYS, p, oo, cc, cost=cost) * back
        say("  %-54s rule $%.0f, middle random $%.0f, SPY $%.0f, beaten %.1f%%; random versions beating SPY %.0f%%" % (
            label, m, np.median(r), spy, beaten(m, r), 100 * (r > spy).mean()))
    say("Interest on idle cash. ASSUMPTION: one flat rate all along. I had no data on real rates.")
    t = np.arange(N) / 252
    for rate in (0, .01, .02, .03, .04, .05, .10, .15, .20):
        d = (1 + rate) ** t
        say("  %2.0f%% a year: rule $%4.0f, middle random $%4.0f, beaten %.1f%%" % (100 * rate, *(
            lambda m, r: (m, np.median(r), beaten(m, r)))(play(BUYS, PICKS, O / d[:, None], C / d[:, None])[0] * d[-1] / d[FIRST],
                                                          play(BUYS, p[:3000], O / d[:, None], C / d[:, None]) * d[-1] / d[FIRST])))


# ------------------------------------------------------------------ 6 settings
def grid():
    title("6. OTHER SETTINGS (after costs, %s random versions each)" % ("2,000" if ALL else "1,000"))
    rng = np.random.default_rng(6)
    jumps, holds = (5, 6, 7, 8, 9, 10, 12), (5, 10, 21, 42, 63, 126)
    res = {(j, h): test(OPENS, CLOSES, FIRST, rng, jump_=j / 100, hold=h) for h in holds for j in jumps}
    for i, words, form in ((0, "Rule, what $100 became (holding SPY made $%.0f)" % res[8, 42][1], "%.0f"),
                           (2, "Middle random version, $", "%.0f"),
                           (3, "Percent of random versions beaten (* clears 98.75)", "%.1f"), (4, "Number of trades", "%d")):
        say(words)
        say("  held     " + "".join("%9s" % ("%d pts" % j) for j in jumps))
        for h in holds:
            say("  %3d days " % h + "".join("%9s" % ((form % res[j, h][i]) + ("*" if i == 3 and res[j, h][3] >= BAR else " ")) for j in jumps))
    v = list(res.values())
    say("Of %d settings: beat SPY %d; beat the middle random version %d; clear 95%% %d; clear 98.75%% %d (luck alone would give about %.1f)" % (
        len(v), sum(x[0] > x[1] for x in v), sum(x[3] > 50 for x in v), sum(x[3] >= 95 for x in v), sum(x[3] >= BAR for x in v), .0125 * len(v)))
    say("  Settings share many trades, so these are not separate proofs.")
    for h in holds:
        say("  held %3d days: average share beaten %.0f%%" % (h, np.mean([res[j, h][3] for j in jumps])))
    say("Number of places (each gets an equal slice)")
    for n in (1, 2, 3, 5, 7, 10, 15, 20, 30):
        m, s, mid, b, k = test(OPENS, CLOSES, FIRST, rng, places=n)
        say("  %2d places: rule $%4.0f, middle random $%4.0f, SPY $%.0f, beaten %5.1f%% (%d trades)" % (n, m, mid, s, b, k))
    say("Costs per buy or sell")
    for c in (0, .0005, .001, .002, .003, .004, .005):
        m, s, mid, b, k = test(OPENS, CLOSES, FIRST, rng, 5000, cost=c)
        say("  %.2f%%: rule $%4.0f, middle random $%4.0f, SPY $%.0f, beaten %5.1f%%" % (100 * c, m, mid, s, b))


def alike(vol, buys, picks, n=20):
    """For each purchase: the n stocks closest in recent bumpiness, and the bought stock itself."""
    out = []
    for b, s in zip(buys, picks):
        ok = np.flatnonzero(np.isfinite(O[b, :-1]) & np.isfinite(vol[b]))
        if s not in ok:
            out.append(np.flatnonzero(np.isfinite(O[b, :-1])))
            continue
        ok = ok[np.argsort(vol[b, ok])]
        r = int(np.flatnonzero(ok == s)[0])
        low = int(np.clip(r - n // 2, 0, len(ok) - n - 1))
        out.append(ok[low:low + n + 1])
    return out


def neighbours():
    title("6b. A CLOSER LOOK AT SMALLER JUMPS (looked at only because section 6 scored them high)")
    rng, vol = np.random.default_rng(66), bumpiness()
    for j, h in ((.06, 42), (.06, 63), (.05, 42), (.07, 42), (.08, 42)):
        _, t = jump.follow(OPENS, CLOSES, FIRST, j, h)
        b, s = t["buy"].to_numpy(int), np.array([NAMES.index(x) for x in t["stock"]])
        m = play(b, s, hold=h)[0]
        any_, near = (play(b, pick(b, 4000, rng, x, hold=h), hold=h) for x in (None, alike(vol, b, s)))
        g = gains(b, s, h)
        p = pick(b, 4000, rng, hold=h)
        q = gains(b[:, None], p.T, h).T
        skip, rs = np.zeros((1, len(b)), bool), np.zeros(p.shape, bool)
        skip[0, np.argsort(-g)[:5]] = True
        np.put_along_axis(rs, np.argsort(-q, 1)[:, :5], True, 1)
        both = beaten(play(b, s, hold=h, skip=skip)[0], play(b, p, hold=h, skip=rs))
        mid = (FIRST + N) // 2
        halves = [test(OPENS.iloc[:e], CLOSES.iloc[:e], a, rng, 3000, j, h)[3] for a, e in ((FIRST, mid), (mid, N))]
        early = test(OPENS.iloc[:row("2026-01-01")], CLOSES.iloc[:row("2026-01-01")], FIRST, rng, 3000, j, h)
        noix = test(OPENS.drop(columns=["INTC", "XRX"]), CLOSES.drop(columns=["INTC", "XRX"]), FIRST, rng, 3000, j, h)[3]
        spyd = play(b, np.full(len(b), STOCKS), hold=h)[0]
        say("  %d points, %d days: $%.0f, beaten %.1f%%; same money and days in SPY $%.0f" % (100 * j, h, m, beaten(m, any_), spyd))
        say("      beaten: similar bumpiness %.1f%%; both lose best five %.1f%%; first half %.1f%%, second half %.1f%%; to end of 2025 %.1f%%; no Intel or Xerox %.1f%%"
            % (beaten(m, near), both, *halves, early[3], noix))
    say("Average gain per finished trade minus the average stock on the same mornings, before costs. Real jumps cluster (many")
    say("  oil stocks at once, say) and random picks do not, so 'beaten' overstates the certainty. Re-drawing whole months does not:")
    signal = CLOSES[NAMES] / CLOSES[NAMES].shift(1) - 1
    signal = signal.iloc[:, :-1].sub(signal["SPY"], axis=0).to_numpy()
    for j, h in ((.06, 42), (.06, 63), (.08, 42), (.08, 63)):
        _, t = jump.follow(OPENS, CLOSES, FIRST, j, h)
        taken = set(zip(t["buy"], (NAMES.index(x) for x in t["stock"])))
        d, k = np.nonzero(signal >= j)
        keep = (d >= FIRST - 1) & (d < N - 1 - h)
        d, k = d[keep] + 1, k[keep]
        all_ = O[d + h, :-1] / O[d, :-1] - 1
        x = all_[np.arange(len(d)), k] - np.nanmean(all_, 1)
        mine = np.array([(q, z) in taken for q, z in zip(d, k)])
        ok = mine & np.isfinite(x)
        month = np.asarray(DAYS[d].year * 12 + DAYS[d].month)
        by = pd.Series(x[ok]).groupby(month[ok]).agg(["sum", "count"]).to_numpy()
        i = rng.integers(0, len(by), (20000, len(by)))
        boot = by[i, 0].sum(1) / by[i, 1].sum(1)
        say("  %d points, %d days: %d bought %+.2f points, likely range %+.2f to %+.2f, above zero in %.1f%% of re-draws; %d jumps not bought %+.2f"
            % (100 * j, h, ok.sum(), 100 * x[ok].mean(), *(100 * np.percentile(boot, [2.5, 97.5])), 100 * (boot > 0).mean(),
               (~mine).sum(), 100 * np.nanmean(x[~mine])))
    if ALL:
        say("Settings in between: percent beaten (1,000 random versions each), holds of 35, 42, 50 and 63 days")
        for j in (.055, .06, .065, .07, .075, .08, .085):
            say("  %.1f points" % (100 * j) + "".join("%8.1f" % test(OPENS, CLOSES, FIRST, rng, 1000, j, h)[3] for h in (35, 42, 50, 63)))
        say("6 points with 5, 7, 8, 12, 15 and 20 places: percent beaten at 42 days, then at 63")
        for h in (42, 63):
            say("  " + "".join("%8.1f" % test(OPENS, CLOSES, FIRST, rng, 1000, .06, h, n)[3] for n in (5, 7, 8, 12, 15, 20)))
    say("Every jump, with no limit on places: gain from the next open, minus the average stock on the same mornings, before costs")
    say("  (points per jump; brackets: likely 95% range from re-drawing whole months)")
    r = CLOSES[NAMES] / CLOSES[NAMES].shift(1) - 1
    beat = r.iloc[:, :-1].sub(r["SPY"], axis=0).to_numpy()
    bands = ((.05, .06), (.06, .07), (.07, .08), (.08, .10), (.10, 9), (.05, .08), (.08, 9))
    say("  %-16s %6s" % ("jump", "count") + "".join("%25s" % ("%d days" % h) for h in (10, 21, 42, 63)))
    for lo, hi in bands:
        d, k = np.nonzero((beat >= lo) & (beat < hi))
        keep = (d >= FIRST - 1) & (d < N - 1 - 63)
        d, k = d[keep], k[keep]
        text = "  %-16s %6d" % ("%g to %g" % (100 * lo, 100 * hi) if hi < 9 else "%g or more" % (100 * lo), len(d))
        month = DAYS[d].year * 12 + DAYS[d].month
        for h in (10, 21, 42, 63):
            all_ = O[d + 1 + h, :-1] / O[d + 1, :-1] - 1
            x = all_[np.arange(len(d)), k] - np.nanmean(all_, 1)
            ok = np.isfinite(x)
            by = pd.Series(x[ok]).groupby(np.asarray(month)[ok]).agg(["sum", "count"]).to_numpy()
            i = rng.integers(0, len(by), (4000, len(by)))
            boot = by[i, 0].sum(1) / by[i, 1].sum(1)
            text += "%25s" % ("%+.2f [%+.1f, %+.1f]" % (100 * x[ok].mean(), *(100 * np.percentile(boot, [2.5, 97.5]))))
        say(text)


def readings():
    title("7. OTHER READINGS OF THE RULE (after costs)")
    rng = np.random.default_rng(7)

    def show(label, buys, picks, **k):
        buys, picks = np.asarray(buys), np.asarray(picks)
        r = play(buys, pick(buys, 5000, rng), **k)
        m = play(buys, picks, **k)[0]
        say("  %-60s rule $%4.0f, middle $%4.0f, beaten %5.1f%%" % (label, m, np.median(r), beaten(m, r)))

    show("as written", BUYS, PICKS)
    for late in (1, 2, 3, 5, 10, 21, 42):
        k = BUYS + late < N
        show("everything %d trading day(s) late" % late, BUYS[k] + late, PICKS[k])
    show("buy and sell at the close of the day after the jump", BUYS, PICKS, o=C)
    raw = {}
    for n in NAMES:
        raw[n] = pd.read_csv(settings.JUMP_DATA / ("%s.csv" % n), index_col="date", parse_dates=True)["close"].reindex(DAYS)
    raw = pd.DataFrame(raw)[CLOSES.columns]
    real = jump.find_jumps

    def variant(label, fake):
        jump.find_jumps = fake
        try:
            _, t = jump.follow(OPENS, CLOSES, FIRST)
        finally:
            jump.find_jumps = real
        show(label + " (%d trades)" % len(t), t["buy"].to_numpy(int), [NAMES.index(s) for s in t["stock"]])

    variant("jumps measured without dividends", lambda c, j: real(raw, j))
    r = CLOSES / CLOSES.shift(1)
    ratio = r.drop(columns="SPY").div(r["SPY"], axis=0) - 1
    variant("'8 points' as a ratio, not a difference", lambda c, j: ratio.where(ratio >= j))
    plain = r.drop(columns="SPY") - 1
    variant("up 8% outright, whatever SPY did", lambda c, j: plain.where(plain >= j))
    down = -(r.drop(columns="SPY").sub(r["SPY"], axis=0))
    variant("OPPOSITE: buy after LAGGING SPY by 8 points", lambda c, j: down.where(down >= j))
    # Yahoo counted Xerox's Conduent spin-off twice. The project takes one count out. Put it back.
    k = row("2017-01-03")
    o2, c2 = OPENS.copy(), CLOSES.copy()
    for x in (o2, c2):
        x.iloc[:k, x.columns.get_loc("XRX")] /= 1.15
    say("  Xerox's double-counted spin-off put back (about 15%%): rule $%.0f, middle $%.0f, beaten %.1f%% (%d trades)" % (
        *(lambda t: (t[0], t[2], t[3], t[4]))(test(o2, c2, FIRST, rng, 5000)),))
    hwm = TRADES[(TRADES.stock == "HWM") & (TRADES["buy"] < row("2016-12-23"))]
    say("  Howmet has zero volume until 2016-12-22, so those prices may be made up. Rule trades in it then: %d" % len(hwm))


# ------------------------------------------------------------------ 8 dates
def dates():
    title("8. DATES (after costs, 4,000 random versions each)")
    rng = np.random.default_rng(8)

    def period(label, a, b):
        m, s, mid, x, n = test(OPENS.iloc[:b], CLOSES.iloc[:b], a, rng, 4000)
        say("  %-32s %4d trades  rule $%4.0f  SPY $%4.0f  middle $%4.0f  beaten %5.1f%%" % (label, n, m, s, mid, x))
        return m > s, x

    mid = (FIRST + N) // 2
    period("first half, to %s" % DAYS[mid - 1].date(), FIRST, mid)
    period("second half", mid, N)
    period("all but 2026", FIRST, row("2026-01-01"))
    period("to the day before Intel, Apr 1 2026", FIRST, row("2026-04-02"))
    say("Starting later, all ending 2026-12-23")
    a = [period("from %d" % y, row("%d-01-01" % y) if y > 2010 else FIRST, N) for y in range(2010, 2026)]
    say("Ending earlier, all starting 2010")
    b = [period("to the end of %d" % y, FIRST, row("%d-01-01" % (y + 1))) for y in range(2012, 2026)]
    for words, r in (("start", a), ("end", b)):
        say("  of %d %s years: beat SPY %d, beat the middle %d, clear 98.75%% %d; share beaten %.0f%% to %.0f%%" % (
            len(r), words, sum(x[0] for x in r), sum(x[1] > 50 for x in r), sum(x[1] >= BAR for x in r),
            min(x[1] for x in r), max(x[1] for x in r)))


# ------------------------------------------------------------------ 9 missing companies
def missing():
    title("9. DO THE 15 MISSING COMPANIES FLATTER THE RULE? A WHAT-IF WITH MADE-UP TRADES")
    rng = np.random.default_rng(9)
    say("A. Only add made-up buyout trades that earn exactly nothing, on random mornings when there is a free place.")
    say("   Random versions buy a real random stock on those mornings too. Average of %d tries each." % MANY)
    oo, cc = np.hstack([O[:, :-1], np.ones((N, 60)), O[:, -1:]]), np.hstack([C[:, :-1], np.ones((N, 60)), C[:, -1:]])
    for n in (0, 5, 15, 30, 60):
        out = []
        for _ in range(MANY if n else 3):
            b, p, made = BUYS.tolist(), PICKS.tolist(), 0
            while made < n:
                d = int(rng.integers(FIRST, N - HOLD))
                window = [sum(x <= e < x + HOLD for x in b) for e in range(d, d + HOLD)]
                if max(window) < PLACES:
                    b.append(d), p.append(STOCKS + made)
                    made += 1
            order = np.argsort(b, kind="stable")
            b, p = np.array(b)[order], np.array(p)[order]
            m = play(b, p, oo, cc)[0]
            r = play(b, pick(b, 1500, rng))
            out.append((m, np.median(r), beaten(m, r)))
        say("   %2d added: rule $%.1f, middle random $%.0f, beaten %.1f%%" % (n, *np.mean(out, 0)))
    say("B. Add 15 whole made-up companies to the list, for both sides. Each borrows a random real company's daily moves")
    say("   against SPY from other dates, and stops trading on a random day between 2012 and 2026. Average of %d tries." % MANY)
    names = list(CLOSES.columns)
    so, sc = OPENS["SPY"].to_numpy(), CLOSES["SPY"].to_numpy()
    donors = [n for n in names if n != "SPY" and CLOSES[n].notna().all()]
    night = {n: (OPENS[n].to_numpy()[1:] / CLOSES[n].to_numpy()[:-1]) / (so[1:] / sc[:-1]) for n in donors}
    day = {n: (CLOSES[n].to_numpy()[1:] / OPENS[n].to_numpy()[1:]) / (sc[1:] / so[1:]) for n in donors}
    for label, kind in (("they vanish with no buyout jump", "none"),
                        ("30% buyout jump, then flat until the deal closes 126 days later", "flat"),
                        ("same, but they never jump by 8 points before the buyout", "calm")):
        out = []
        for _ in range(MANY):
            fo, fc = {}, {}
            for i in range(15):
                n, s = donors[rng.integers(len(donors))], int(rng.integers(100, N - 100))
                a = np.roll(night[n], s) * (so[1:] / sc[:-1])
                b = np.roll(day[n], s) * (sc[1:] / so[1:])
                if kind == "calm":
                    spy = sc[1:] / sc[:-1]
                    a = np.where(a * b - spy >= .08, spy / b, a)
                deal = int(rng.integers(row("2012-01-01"), N - 130))
                if kind != "none":
                    a[deal:], b[deal:] = 1, 1
                    a[deal] = 1.3
                c = np.r_[1, np.cumprod(a * b)]
                o = np.r_[1, c[:-1] * a]
                gone = deal + 126 if kind != "none" else deal
                o[gone + 1:], c[gone + 1:] = np.nan, np.nan
                fo["made up %d" % i], fc["made up %d" % i] = o, c
            x, y = (pd.concat([p, pd.DataFrame(f, index=DAYS)], axis=1) for p, f in ((OPENS, fo), (CLOSES, fc)))
            v, t = jump.follow(x, y, FIRST)
            nm = [q for q in y if q != "SPY"] + ["SPY"]
            xo, yc, bu = x[nm].to_numpy(), y[nm].to_numpy(), t["buy"].to_numpy(int)
            r = play(bu, pick(bu, 600, rng, o=xo), xo, yc)
            out.append((v.iloc[-1], np.median(r), beaten(v.iloc[-1], r), len(t), v.iloc[-1] > MINE))
        out = np.array(out)
        say("   %-66s rule $%.0f, middle $%.0f, beaten %.0f%%, %.0f trades; the rule ended above $225 in %.0f%% of tries" % (
            label, *out[:, :4].mean(0), 100 * out[:, 4].mean()))


# ------------------------------------------------------------------ 10 cheating
def cheating():
    title("10. CHEATING")
    rng = np.random.default_rng(2026)
    cuts = np.unique(np.r_[rng.integers(FIRST + 1, N, 80 if ALL else 30), BUYS[::12], BUYS[5::40] + HOLD - 1, N - 1])
    cuts = cuts[cuts < N]
    moved = gone = luck_moved = 0
    for cut in cuts:
        fo, fc = OPENS.copy(), CLOSES.copy()
        fo.iloc[cut:] *= rng.uniform(.2, 5, (N - cut, OPENS.shape[1]))
        fc.iloc[cut:] *= rng.uniform(.2, 5, (N - cut, OPENS.shape[1]))
        v, t = jump.follow(fo, fc, FIRST)
        past = lambda t, end: [] if t.empty else t.loc[t["buy"] <= end, ["stock", "buy"]].to_numpy().tolist()
        moved += not (past(t, cut) == past(TRADES, cut) and np.allclose(v.iloc[:cut - FIRST], RULE.iloc[:cut - FIRST]))
        there = CLOSES.columns[CLOSES.iloc[:cut].notna().any()]
        v, t = jump.follow(OPENS[there].iloc[:cut], CLOSES[there].iloc[:cut], FIRST)
        gone += not (past(t, cut - 1) == past(TRADES, cut - 1) and np.allclose(v, RULE.iloc[:cut - FIRST]))
    for cut in cuts[::8]:
        b = BUYS[BUYS + HOLD < cut]
        if len(b):
            fo, fc = OPENS.copy(), CLOSES.copy()
            fo.iloc[cut:] *= rng.uniform(.2, 5, (N - cut, OPENS.shape[1]))
            fc.iloc[cut:] *= rng.uniform(.2, 5, (N - cut, OPENS.shape[1]))
            luck_moved += not np.allclose(jump.random_versions(b, OPENS, CLOSES, tries=200), jump.random_versions(b, fo, fc, tries=200))
    say("Every price from a date onward replaced by nonsense, %d dates: past trades or values moved in %d" % (len(cuts), moved))
    say("Same, with the future deleted instead: the past differed in %d" % gone)
    say("Random versions whose trades had all finished, nonsense afterwards, %d dates: moved in %d" % (len(cuts[::8]), luck_moved))
    say("What peeking would earn: buying at the open of the jump day itself")
    b = BUYS - 1
    say("  $%.0f instead of $%.0f" % (play(b, PICKS)[0], MINE))


WANT = "np.isfinite(open_[day, s])]"
ALLOW = "            pick = np.where(allowed"
END = "    return cash + sum(shares * np.nan_to_num(close[end, stock]) for stock, shares, _ in owned)"
RUN = "rule, trades = follow(opens, closes, first, cost=cost)"
LUCK = 'luck = random_versions(trades["buy"], opens, closes, cost=cost)'
GONE = "                    cash[gone] += lot[1][gone] * close[day, lot[0][gone]] * (1 - cost)\n"
# label, file, [(old, new)], part of the quick run. Every copy of `old` is replaced.
BREAKS = [
    ("no change (control)", "jump.py", [], True),
    ("PEEK uses the jump day's own close", "jump.py", [("jumps[day - 1", "jumps[day")], True),
    ("PEEK skips trades that will lose over 10%", "jump.py", [(WANT, "np.isfinite(open_[day, s])\n                  and (day + hold_days >= len(close) or open_[day + hold_days, s] > .9 * open_[day, s])]")], False),
    ("PEEK only inside main()", "jump.py", [(RUN, "rule, trades = follow(opens, closes.shift(-1).ffill(), first, cost=cost)")], False),
    ("SELL one day late", "jump.py", [("day + hold_days, trade)", "day + hold_days + 1, trade)")], False),
    ("COST none on the rule's sales", "jump.py", [("cash += shares * open_[day, stock] * (1 - cost)", "cash += shares * open_[day, stock]")], False),
    ("COST rule pays half, inside main()", "jump.py", [(RUN, "rule, trades = follow(opens, closes, first, cost=cost / 2)")], False),
    ("SORT smallest jumps go first", "jump.py", [("np.argsort(-jumps", "np.argsort(jumps")], False),
    ("ORDER buys before it sells", "jump.py", [("wanted[:places - len(owned)]", "wanted[:places - len(owned) - sum(d == day for _, d, _ in before)]"), ("        for stock in [s for s, (_, sell_day, _) in owned.items()", "        before = list(owned.values())\n        for stock in [s for s, (_, sell_day, _) in owned.items()")], False),
    ("DATA dividends dropped", "jump.py", [('table["open"] * table["adj_close"] / table["close"]', 'table["open"]'), ('closes[ticker] = table["adj_close"]', 'closes[ticker] = table["close"]')], False),
    ("DATA two bad companies quietly taken off the list", "list", ["NOV", "WMB"], True),
    ("DATA Xerox's spin-off counted twice again", "xrx", [], False),
    ("RANDOM may own the same stock twice", "jump.py", [("                allowed[rows[shares > 0], stock[shares > 0]] = False", "                pass")], False),
    ("RANDOM pays nothing to sell", "jump.py", [("np.nan_to_num(open_[day, lot[0]]) * (1 - cost)", "np.nan_to_num(open_[day, lot[0]])")], False),
    ("RANDOM pays double costs inside main()", "jump.py", [(LUCK, LUCK.replace("cost=cost", "cost=2 * cost"))], False),
    ("RANDOM sells one day late", "jump.py", [("day + hold_days])", "day + hold_days + 1])")], False),
    ("RANDOM only 200 different versions, repeated", "jump.py", [(END, END.replace("return ", "result = ") + "\n    return np.resize(result[:200], tries)")], False),
    ("RANDOM each result is a blend of two versions", "jump.py", [(END, END.replace("return ", "result = ") + "\n    return np.sqrt(result * np.roll(result, 1))")], True),
    ("RANDOM the best results are thrown away", "jump.py", [(END, END.replace("return ", "result = ") + "\n    return np.minimum(result, np.percentile(result, 80))")], False),
    ("RANDOM never picks Nike, Amazon or Apple", "jump.py", [(ALLOW, "            allowed[:, stocks.isin(['NKE', 'AMZN', 'AAPL'])] = False\n" + ALLOW)], False),
    ("RANDOM never picks that day's best future stock", "jump.py", [(ALLOW, "            later = np.nan_to_num(open_[min(day + hold_days, end)] / open_[day])\n            allowed[:, later.argmax()] = False\n" + ALLOW)], False),
    ("RANDOM Alcoa's money is lost when it stops", "jump.py", [(GONE, "                    pass\n")], False),
    ("RANDOM only 1,000 versions", "settings.py", [("RANDOM_TRIES = 10_000", "RANDOM_TRIES = 1_000")], False),
    ("PRINT compares the rule's best day", "jump.py", [("(luck < rule.iloc[-1])", "(luck < rule.max())")], False),
    ("PRINT per year is inflated by a fifth", "jump.py", [("per_year(value):", "per_year(value) * 1.2:")], False),
    ("PRINT '9 in 10' range is really 1 in 2", "jump.py", [("[5, 95]", "[25, 75]")], False),
    ("PRINT any-stock average uses 21 days, not 42", "jump.py", [("opens.shift(-JUMP_HOLD_DAYS)", "opens.shift(-21)")], False),
    ("PRINT 'Made money' counts small losses", "jump.py", [("(done['gain'] > 0)", "(done['gain'] > -0.05)")], False),
    ("PRINT places owned counts signals, not trades", "jump.py", [("lengths.sum() / len(rule)", "jumps * JUMP_HOLD_DAYS / len(rule)")], False),
    ("PRINT best and worst trades leaves out losers", "jump.py", [("ranked.tail(3)", "ranked[ranked['gain'] > -0.2].tail(3)")], False),
    ("SETTING jump of 7 points", "settings.py", [("JUMP = 0.08 ", "JUMP = 0.07 ")], False),
]


def broken():
    title("11. BROKEN COPIES OF THE CODE, EACH RUN THROUGH A COPY OF check_jump.py")
    chosen = [b for b in BREAKS if b[3] or ALL]
    if len(chosen) < len(BREAKS):
        say("Quick run: %d of %d. Add --all for the rest." % (len(chosen) - 1, len(BREAKS) - 1))

    def one(item):
        i, (label, file, changes, _) = item
        d = tmp / ("copy%d" % i)
        d.mkdir()
        for f in ("settings.py", "backtest.py", "sectors.py", "jump.py", "check_jump.py", "sp100_2010.csv"):
            shutil.copy(ROOT / f, d / f)
        s = (d / "settings.py").read_text(encoding="utf-8")
        assert 'DATA = ROOT / "data"' in s
        s = s.replace('DATA = ROOT / "data"', "DATA = Path(%r)" % str(ROOT / "data"), 1)
        if file in ("list", "xrx"):               # these two change the data, so they get their own price folder
            shutil.copytree(settings.JUMP_DATA, d / "prices")
            assert 'JUMP_DATA = DATA / "sp100"' in s
            s = s.replace('JUMP_DATA = DATA / "sp100"', 'JUMP_DATA = ROOT / "prices"')
        (d / "settings.py").write_text(s, encoding="utf-8")
        if file == "list":
            table = pd.read_csv(d / "sp100_2010.csv", keep_default_na=False)
            table.loc[table.ticker.isin(changes), "prices"] = "no"
            table.to_csv(d / "sp100_2010.csv", index=False)
            for n in changes:
                (d / "prices" / ("%s.csv" % n)).unlink()
        elif file == "xrx":
            table = pd.read_csv(d / "prices" / "XRX.csv")
            table.loc[table.date < "2017-01-03", "adj_close"] /= 1.15
            table.to_csv(d / "prices" / "XRX.csv", index=False)
        else:
            code = (d / file).read_text(encoding="utf-8")
            for old, new in changes:
                assert old in code, (label, old)
                code = code.replace(old, new)
            (d / file).write_text(code, encoding="utf-8")

        def go(script):
            x = subprocess.run([sys.executable, "-B", script], cwd=d, capture_output=True, text=True, timeout=900)
            return x.returncode, x.stdout, x.stderr
        return label, go("check_jump.py"), go("jump.py")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with ThreadPoolExecutor(4) as pool:
            out = list(pool.map(one, enumerate(chosen)))
    say("  %-51s %-5s %5s %6s %6s  %s" % ("what was broken", "check", "rule", "middle", "beaten", "first check that failed"))
    missed = []
    for label, (code, text, err), (_, shown, _) in out:
        fails = [x.strip()[6:] for x in text.splitlines() if x.strip().startswith("FAIL")]
        why = fails[0][:58] if fails else ("crashed: " + (err.strip().splitlines() or ["?"])[-1][:48] if code else "-")
        get = lambda pattern: (re.findall(pattern, shown, re.M) or ["-"])[0]
        if not code and not label.startswith("no change"):
            missed.append(label)
        say("  %-51s %-5s %5s %6s %6s  %s" % (label, "FAIL" if code else "PASS", get(r"^  Rule +([\d,]+)"),
                                              get(r"^  Middle random version +([\d,]+)"), get(r"beat ([\d.]+%)"), why))
    say("Missed %d of %d breaks:" % (len(missed), len(chosen) - 1))
    for m in missed:
        say("  - " + m)


if __name__ == "__main__":
    began = time.time()
    say("Attack test, step 7. Money figures are what $100 became. Prices to %s." % DAYS[-1].date())
    for part in (own_checks, readme, seeds, opponents, few_trades, cash, grid, neighbours, readings, dates, missing, cheating, broken):
        if "--skip-broken" in sys.argv and part is broken:
            continue
        t = time.time()
        part()
        print("  [%.0f seconds]" % (time.time() - t))
    if "--save" in sys.argv:
        (HERE / "attack_results.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    print("\nFinished in %.0f seconds" % (time.time() - began))
