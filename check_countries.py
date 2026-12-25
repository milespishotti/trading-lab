"""Step 8c: try to catch the country test cheating or doing its sums wrong. Takes about a minute."""
import contextlib
import io
import sys

import numpy as np
import pandas as pd

import chart_countries
import countries
from countries import count_swaps, load, random_versions, run
from download_countries import COUNTED_TWICE
from sectors import decide, simulate
from settings import (BENCHMARK, COST, COUNTRIES, COUNTRY_DATA, COUNTRY_START, LOOKBACK_MONTHS, RANDOM_TRIES,
                      TOP)

NAMES = {"EWA": "Australia", "EWO": "Austria", "EWK": "Belgium", "EWC": "Canada", "EWQ": "France",
         "EWG": "Germany", "EWH": "Hong Kong", "EWI": "Italy", "EWJ": "Japan", "EWM": "Malaysia",
         "EWW": "Mexico", "EWN": "Netherlands", "EWS": "Singapore", "EWP": "Spain", "EWD": "Sweden",
         "EWL": "Switzerland", "EWU": "United Kingdom"}
FUNDS = list(NAMES)

# The 24 extra dividends named in RULES.md, typed in again so a slip in one list shows up.
EXTRA = {("1998-12-22", t) for t in "EWO EWK EWL".split()}
EXTRA |= {("2000-12-20", t) for t in "EWO EWQ EWI EWJ EWN EWP EWL EWD".split()}
EXTRA |= {("2003-12-16", t) for t in "EWA EWK EWC EWQ EWH EWI EWM EWW EWN EWS EWD EWL EWU".split()}

# What iShares itself reported for the five years to February 28, 2005, at market prices. From
# https://www.sec.gov/Archives/edgar/data/930667/000119312505101030/dncsrs.htm
OFFICIAL = {"EWO": 2.3419, "EWK": 0.7472, "EWQ": -0.0432, "EWG": -0.2191, "EWI": 0.1660, "EWN": -0.1018,
            "EWP": 0.3698, "EWD": -0.2286, "EWL": 0.2601, "EWU": 0.1337}

# How the plain prices of the other seven moved over the same five years, noted when this check was
# written. It can't show that those prices are right, only that no two files have been mixed up.
NOTED = {"EWA": 0.7202, "EWC": 0.0129, "EWH": -0.1054, "EWJ": -0.2882, "EWM": -0.0195, "EWW": 0.5132, "EWS": 0.0198}

problems = 0


def report(ok, message):
    global problems
    problems += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {message}", flush=True)


def worked_example():
    """Four made-up funds, owning the three that rose most over the past month, with a 10% cost."""
    print("Made-up prices, worked out by hand")
    days = pd.to_datetime(["2023-01-31", "2023-02-01", "2023-02-28", "2023-03-01", "2023-03-31", "2023-04-03"])
    opens = pd.DataFrame({"A": [10, 10, 10, 10, 10, 20.0], "B": [10, 10, 10, 10, 10, 10.0],
                          "C": [10, 10, 10, 10, 10, 30.0], "D": [10, 10, 10, 10, 10, 10.0]}, index=days)
    closes = pd.DataFrame({"A": [10, 10, 14, 10, 14, 90.0], "B": [10, 10, 13, 10, 26, 20.0],
                           "C": [10, 10, 12, 10, 18, 30.0], "D": [10, 10, 11, 10, 22, 5.0]}, index=days)
    # February: A, B and C rose most, so own them from March 1. $100 less $10 of costs buys
    # $30 of each, which is 3 shares each at $10.
    # March: A went nowhere and the others rose, so own B, C and D from April 3. That morning
    # A is worth $60, B $30 and C $90, so $180 in all, and each should be $60. Selling $60 of A
    # and $30 of C and buying $30 of B and $60 of D is $180 of trades, which costs $18.
    # That leaves $162, or $54 each. By the close B has doubled to $108, C is still $54 and D
    # has halved to $27. Total: $189.
    picks = decide(closes, top=3, months=1)
    owned = [set(picks.columns[row > 0]) for row in picks.to_numpy()]
    report(owned == [{"A", "B", "C"}, {"B", "C", "D"}], "picks the three that rose most")
    value = simulate(picks, opens, closes, cost=0.10)
    report(np.isclose(value.iloc[-1], 189), f"$100 becomes $189 after costs (got ${value.iloc[-1]:.2f})")
    report(count_swaps(picks).tolist() == [0, 1], "counts one swap")


def raw_prices(column="adj_close"):
    """Read the downloaded files again, without using countries.py."""
    files = {t: pd.read_csv(COUNTRY_DATA / f"{t}.csv", index_col="date", parse_dates=True) for t in [BENCHMARK, *FUNDS]}
    opens = pd.DataFrame({t: file[column] / file["close"] * file["open"] for t, file in files.items()})
    return files, opens, pd.DataFrame({t: file[column] for t, file in files.items()})


def right_data(files, opens, closes):
    report(COUNTRIES == NAMES and list(COUNTRIES) == FUNDS and (TOP, LOOKBACK_MONTHS, COST, RANDOM_TRIES, countries.BAR)
           == (3, 12, 0.001, 10_000, 0.99), "settings match the rule in RULES.md, with the same 17 funds")
    for column in ("adj_close", "yahoo_adj_close"):
        used, raw = load(column), raw_prices(column)[1:]
        report(all(np.allclose(a, b) and a.columns.equals(b.columns) for a, b in zip(used, raw)),
               f"prices match the downloaded files ({column})")
    report(opens.notna().all().all() and closes.notna().all().all() and (opens > 0).all().all()
           and closes.index[0] == pd.Timestamp(COUNTRY_START), "every fund has a price on every day SPY traded")
    report(closes.index[-1] >= pd.Timestamp("2026-12-23"), "the prices run to December 23, 2026 or later")
    report(all((f["open"] <= f["high"] * 1.0001).all() and (f["open"] >= f["low"] * 0.9999).all() for f in files.values()),
           "every opening price sits between that day's low and high")
    jump = closes.pct_change().abs().max().max()
    report(jump < 0.25, f"no fund moves more than 25% in a day (the biggest move is {jump:.0%})")
    # A dividend shows up as a day when adj_close moves differently from close.
    paid = pd.DataFrame({t: (files[t]["adj_close"] / files[t]["close"]).pct_change().abs() > 2e-5 for t in FUNDS})
    empty = paid.groupby(paid.index.year).any().loc[1997:2026].apply(lambda years: years.index[~years].tolist())
    report({t: years for t, years in empty.items() if years} == {"EWO": [2006], "EWJ": [2001, 2002]},
           "every fund paid a dividend every year, apart from Austria in 2006 and Japan in 2001 and 2002")
    plain = pd.DataFrame({t: file["close"] for t, file in files.items()})
    moved = plain.loc["2005-02-28"] / plain.loc["2000-02-29"] - 1
    report(all(abs(moved[t] - noted) < 0.001 for t, noted in NOTED.items()), "the other seven funds' files are not mixed up")

    # The repair may change the growth on the days in the list, and on no other day.
    changed = set()
    for ticker, file in files.items():
        ratio = (file["adj_close"] / file["yahoo_adj_close"]).pct_change().abs()
        changed |= {(f"{day:%Y-%m-%d}", ticker) for day in ratio.index[ratio > 1e-6]}
    listed = {(day, ticker) for day, tickers in COUNTED_TWICE.items() for ticker in tickers}
    report(len(EXTRA) == 24 and changed == listed == EXTRA, "only the 24 extra dividends in the list were removed")
    ends = closes.loc["2005-02-28"] / closes.loc["2000-02-29"]
    before = raw_prices("yahoo_adj_close")[2]
    before = before.loc["2005-02-28"] / before.loc["2000-02-29"]
    gap = max(abs(ends[t] / (1 + official) - 1) for t, official in OFFICIAL.items())
    old_gap = max(abs(before[t] / (1 + official) - 1) for t, official in OFFICIAL.items())
    report(gap < 0.015, f"five years of growth is within {gap:.1%} of what iShares reported, for ten funds "
                        f"(up to {old_gap:.0%} off without the repair)")


def second_way(closes):
    """Every decision worked out again, by looking up two dates on the calendar."""
    first, last = pd.Timestamp("1997-04-01"), closes.index[-1]
    decisions = []
    for month in pd.date_range(first, last, freq="MS"):
        now = closes[closes.index < month].iloc[-1]
        then = closes[closes.index < month - pd.DateOffset(years=1)].iloc[-1]
        trade_day = closes.index[closes.index >= month][0]
        decisions.append((trade_day, sorted(FUNDS, key=lambda t: -now[t] / then[t])[:3]))
    return decisions


def account(decisions, opens, closes, cost):
    """The value of $100 every day, counted in shares."""
    open_, close = opens.to_dict("index"), closes.to_dict("index")
    todo, shares, cash, values = dict(decisions), {}, 100.0, []
    for day in closes.index[closes.index >= decisions[0][0]]:
        if day in todo:
            worth = {t: n * open_[day][t] for t, n in shares.items()}
            total, wanted = cash + sum(worth.values()), todo[day]
            traded = sum(abs((total / len(wanted) if t in wanted else 0) - worth.get(t, 0)) for t in {*wanted, *worth})
            each = (total - cost * traded) / len(wanted)
            shares, cash = {t: each / open_[day][t] for t in wanted}, 0.0
        values.append(sum(n * close[day][t] for t, n in shares.items()))
    return pd.Series(values, index=closes.index[closes.index >= decisions[0][0]])


def worst(value):
    return (value / value.cummax() - 1).min()


def random_again(decisions, swaps, opens, closes, cost):
    """Every random version worked out again, with the same dice, counted in shares."""
    random = np.random.default_rng(1)
    open_, close = opens[FUNDS].to_numpy(), closes[FUNDS].to_numpy()
    starts = [closes.index.get_loc(day) for day, _ in decisions] + [len(closes)]
    everyone = np.arange(RANDOM_TRIES)
    shares, peak, drop, fair, held = None, np.zeros(RANDOM_TRIES), np.zeros(RANDOM_TRIES), True, None
    for month, (start, end) in enumerate(zip(starts, starts[1:])):
        dice = random.random((RANDOM_TRIES, 17))
        if held is None or swaps is None:
            order = np.argsort(dice, axis=1)
            new = np.zeros((RANDOM_TRIES, 17), dtype=bool)
            for place in range(3):
                new[everyone, order[:, place]] = True
        else:
            new = held.copy()
            selling, buying = np.where(held, dice, np.inf), np.where(held, np.inf, dice)
            for _ in range(swaps[month]):  # one at a time: the lowest dice go first
                sell, buy = selling.argmin(axis=1), buying.argmin(axis=1)
                new[everyone, sell], new[everyone, buy] = False, True
                selling[everyone, sell] = buying[everyone, buy] = np.inf
            fair = fair and ((new & ~held).sum(axis=1) == swaps[month]).all()
        fair = fair and (new.sum(axis=1) == 3).all()
        worth = np.zeros((RANDOM_TRIES, 17)) if shares is None else shares * open_[start]
        total = np.full(RANDOM_TRIES, 100.0) if shares is None else worth.sum(axis=1)
        third = np.where(new, total[:, None] / 3, 0)
        left = total - cost * np.abs(third - worth).sum(axis=1)
        shares = np.where(new, left[:, None] / 3, 0) / open_[start]
        held = new
        values = close[start:end] @ shares.T
        for step in range(0, len(values)):
            np.maximum(peak, values[step], out=peak)
            np.minimum(drop, values[step] / peak - 1, out=drop)
    return values[-1], drop, fair


def real_prices():
    print("Real prices")
    files, raw_opens, raw_closes = raw_prices()
    right_data(files, raw_opens, raw_closes)
    opens, closes = load()
    values, picks = run(opens, closes)
    decisions = second_way(raw_closes)
    report(picks.index.tolist() == [day for day, _ in decisions]
           and all(set(picks.columns[row > 0]) == set(best) for row, (_, best) in zip(picks.to_numpy(), decisions)),
           f"all {len(picks)} decisions match a second way of working them out")

    ways = {"Rule": decisions, "All 17": [(day, FUNDS) for day, _ in decisions],
            "SPY": [(decisions[0][0], [BENCHMARK])]}
    again = {name: account(way, raw_opens, raw_closes, COST) for name, way in ways.items()}
    free = {name: account(way, raw_opens, raw_closes, 0) for name, way in ways.items()}
    report(list(values) == list(again) and all(np.allclose(values[n], again[n]) and values[n].index.equals(again[n].index)
                                               for n in again), "every day's value matches a second way of adding it up")
    report(all(free[n].iloc[-1] > again[n].iloc[-1] for n in again), "trading costs lower every result")

    # Make up a different future from many days. Anything decided or earned before must stay the
    # same, including the decision for the first fake day, which was made the evening before.
    random = np.random.default_rng(1)
    first = closes.index.get_loc(picks.index[0])
    same = True
    for start in [*random.integers(first + 1, len(closes), 12),
                  *(closes.index.get_loc(day) for day in picks.index[5::30]), len(closes) - 1]:
        fake = random.uniform(0.5, 2, (len(closes) - start, closes.shape[1]))
        fake_opens, fake_closes = opens.copy(), closes.copy()
        fake_opens.iloc[start:] *= fake
        fake_closes.iloc[start:] *= fake
        fake_values, fake_picks = run(fake_opens, fake_closes)
        day = closes.index[start]
        same = same and fake_picks[:day].equals(picks[:day])
        same = same and all(np.allclose(fake_values[n][:start - first], values[n][:start - first]) for n in values)
    report(same, "changing future prices does not change past decisions")

    owned = [set(best) for _, best in decisions]
    swaps = [0] + [len(new - old) for old, new in zip(owned, owned[1:])]
    report(count_swaps(picks).tolist() == swaps, f"the rule's {sum(swaps)} swaps are counted right")
    luck = {}
    for name, count in (("Three new funds a month", None), ("As many swaps as the rule", swaps)):
        money, drop = random_versions(picks, opens, closes, count)
        money2, drop2, fair = random_again(decisions, count, raw_opens, raw_closes, COST)
        report(fair and money.shape == money2.shape and np.allclose(money, money2) and np.allclose(drop, drop2),
               f"{name.lower()}: all {RANDOM_TRIES:,} random versions match a second way of working them out")
        luck[name] = money2, drop2
    _, yahoo_opens, yahoo_closes = raw_prices("yahoo_adj_close")
    ways["Rule"] = second_way(yahoo_closes)
    yahoo = {name: account(way, yahoo_opens, yahoo_closes, COST) for name, way in ways.items()}
    printed_page(again, free, luck, yahoo, decisions, swaps)
    drawn_chart(again, luck["As many swaps as the rule"][0])


def printed_page(values, free, luck, yahoo, decisions, swaps):
    """Work out every number that countries.py prints, then look for each line on its page."""
    page = io.StringIO()
    with contextlib.redirect_stdout(page):
        countries.main()
    lines = [" ".join(line.split()) for line in page.getvalue().splitlines()]
    rule, equal, spy = values.values()
    days = rule.index

    known = set()

    def printed(expected, message):
        known.update(expected)
        missing = [line for line in expected if line not in lines]
        report(not missing, message + (f". Not found: {missing[:3]}" if missing else ""))

    years = (days[-1] - days[0]).days / 365.25
    printed([f"{n} {v.iloc[-1]:,.0f} {(v.iloc[-1] / 100) ** (1 / years) - 1:.1%} {worst(v):.1%} {free[n].iloc[-1]:,.0f}"
             for n, v in values.items()], "the printed table is right")
    expected = []
    for name, (money, drop) in luck.items():
        low, high = np.percentile(money, [5, 95])
        expected.append(f"{name} {np.median(money):,.0f} {low:,.0f} and {high:,.0f} "
                        f"{np.mean(money < rule.iloc[-1]):.1%} {np.mean(drop >= worst(rule)):.1%}")
    printed(expected, "the printed shares of random versions beaten are right")

    split = days[days >= "2007-06-01"][0]
    printed(["Each month, own the 3 of 17 country funds that rose most over 12 months.",
             f"{days[0]:%Y-%m-%d} to {days[-1]:%Y-%m-%d}. Each buy or sell costs 0.1%.",
             "$100 became per year worst drop before costs",
             "10,000 random versions of each kind, after costs. The bar set in advance was 99%.",
             "middle 9 in 10 ended between rule beat as small a worst drop",
             f"Growth before and after {split:%Y-%m-%d}, when the sector test in step 4 began", "before after",
             "SPY falls of 20% or more, and what each did between the same two days",
             "high low Rule All 17 SPY", "Year by year", "Rule All 17 SPY", "How often each fund was owned:"],
            "the printed headings and dates are right")
    middle = {n: v[v.index < split].iloc[-1] for n, v in values.items()}
    printed([f"{n} {middle[n] / 100 - 1:.0%} {v.iloc[-1] / middle[n] - 1:.0%}" for n, v in values.items()]
            + [f"The rule was ahead of all 17 on {np.mean(rule > equal):.0%} of days, and ahead of SPY on "
               f"{np.mean(rule > spy):.0%}."], "the printed split at June 2007 is right")

    falls, high = [], days[0]  # each fall of 20% in SPY, found one day at a time
    for day in days:
        if spy[day] >= spy[high]:
            high = day
        elif spy[day] <= 0.8 * spy[high]:
            if falls and falls[-1][0] == high:
                falls[-1][1] = min(falls[-1][1], day, key=lambda d: spy[d])
            else:
                falls.append([high, day])
    printed([f"{a:%Y-%m-%d} {b:%Y-%m-%d} " + " ".join(f"{v[b] / v[a] - 1:.0%}" for v in values.values())
             for a, b in falls], f"the printed falls in all {len(falls)} crashes are right")

    yearly, before = {}, dict.fromkeys(values, 100.0)
    for year in sorted(set(days.year)):
        ends = {n: v[v.index.year == year].iloc[-1] for n, v in values.items()}
        yearly[year] = [ends[n] / before[n] - 1 for n in values]
        before = ends
    won = [sum(row[0] > row[other] for row in yearly.values()) for other in (1, 2)]
    printed([f"{year} " + " ".join(f"{change:.0%}" for change in row) for year, row in yearly.items()]
            + [f"The rule beat all 17 in {won[0]} of {len(yearly)} years, and SPY in {won[1]}."],
            "the printed years are right")
    often = {t: np.mean([t in best for _, best in decisions]) for t in FUNDS}
    printed([f"{t} {share:.0%} {COUNTRIES[t]}" for t, share in often.items()]
            + [f"{len(decisions)} monthly decisions, {sum(swaps)} times a new fund was swapped in.",
               "Owned now: " + ", ".join(COUNTRIES[t] for t in FUNDS if t in decisions[-1][1]),
               "With Yahoo's extra dividends left in: "
               + ", ".join(f"{n} ${v.iloc[-1]:,.0f}" for n, v in yahoo.items())],
            "the printed swaps, funds owned and unrepaired result are right")
    extra = [line for line in lines if line and line not in known]
    report(not extra and sum(map(bool, lines)) == len(known), "nothing else is printed" + (f". Found: {extra[:3]}" if extra else ""))


def drawn_chart(values, luck):
    """Draw the chart without saving it, and compare what it shows."""
    drawn = []
    chart_countries.save = lambda fig, name: drawn.append(fig)
    chart_countries.main()
    money, drop, bars = drawn[0].axes
    rule, equal, spy = values.values()
    lines = [np.asarray(line.get_ydata(), dtype=float) for line in (*money.lines, *drop.lines)]
    expected = [spy, equal, rule, equal / equal.cummax() - 1, rule / rule.cummax() - 1]
    words = " ".join(text.get_text() for text in (*drawn[0].legends[0].get_texts(), *bars.texts)).replace("\\", "")
    wanted = [f"The rule (strongest 3): ${rule.iloc[-1]:,.0f}", f"All 17 funds equally: ${equal.iloc[-1]:,.0f}",
              f"SPY, buy and hold: ${spy.iloc[-1]:,.0f}", f"The rule (blue line): ${rule.iloc[-1]:,.0f}",
              f"beat {np.mean(luck < rule.iloc[-1]):.0%} of them.", "The bar was 99%."]
    heights = [bar.get_height() for bar in bars.patches]
    report(len(lines) == 5 and all(np.allclose(a, b) for a, b in zip(lines, expected))
           and np.array_equal(heights, np.histogram(np.minimum(luck, 1499), range(0, 1501, 50))[0])
           and all(text in words for text in wanted), "the chart shows these same lines and numbers")


if __name__ == "__main__":
    worked_example()
    real_prices()
    print()
    print(f"{problems} checks FAILED." if problems else "All checks passed.")
    sys.exit(bool(problems))
