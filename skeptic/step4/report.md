# Skeptic's report on step 4

**Main finding: the sums are right, but the $7 win over SPY means nothing.** Picking three funds at random, and swapping as often as the rule does, beat SPY in 24% of 20,000 tries. The smaller worst drop is a better result: only about 1 random try in 20 did as well. That is a hint of something real, not proof, because it rests on very few crashes.

Every number here is printed by `attack_test.py` and saved in `attack_results.txt`, with every setting I tried.

## Verdicts

| Claim | Verdict | What decided it |
|---|---|---|
| Every number in the table and bullets | **Holds up** | 16 of 16 match the blind script, and so do $495 and $848 |
| It beat both opponents, so it "won" by the test set in advance | **Shaky** | True by $6.71. At a cost of 0.11% a trade instead of 0.1%, SPY wins |
| "On money it was a tie", and not evidence that it works | **Holds up** | Luck alone could easily move the result by 30%. The lead is 1% |
| The win is recent, and it was behind on over half of all days | **Holds up** | Behind on 53.8% of days. It retook the lead on October 12, 2026 |
| Its worst drop was smaller than SPY's | **Holds up** | Smaller in 45 of 46 settings, and in all 50 of a second grid (3 to 12 months, 1 to 5 funds) |
| It fell less in the 2020 and 2022 crashes | **Holds up** | -30% against -34%, and -5% against -24% |
| It paid for that in the good years | **Holds up** | It beat SPY in only 4 of the 16 full years when SPY rose. The $495 against $848 example stops at the rule's worst day against SPY |
| Without ITA it loses to SPY and to equal holding | **Holds up** | $613 against $683 and $618 |
| "Defense did the work" | **Wrong** as the main reason | Leaving out tech costs $195, energy $138, defense $76 |
| The test never uses a future price | **Holds up** | I faked the future from 80 dates. Nothing in the past moved |
| `check_sectors.py` would catch cheating | **Shaky** | It caught the README's example, but missed 9 of my 18 breaks |
| The caveats (few big crashes, tax, second rule tried) | **Holds up** | Three SPY falls of 20% or more. About 8 swaps a year. I did not work out the tax |

**Your guess.** *"The worst drop will be smaller"*: right, and solid. *"It won't beat SPY"*: wrong by $7, but not by enough to matter. SPY won in 27 of the 46 settings and 34 of the 50 in the grid.

## The details

**Other settings.** The rule as written looks back 12 months and owns three funds. Small changes flip the winner:

- *Looking back 3 to 11 months:* it beat SPY at 8, 9 and 11 only. At 13, 14, 15, 18 and 24 it lost.
- *Owning 1, 2, 4 or 5 funds:* only 5 beat SPY.
- *Other fair readings:* it lost to SPY if you skip the latest month ($546), rank without dividends ($682), trade at the close ($658), or never trim back to a third ($660).
- *Deciding 1 to 18 trading days later in the month:* it won on 12 of 18 days, ending between $519 and $863.

**Other dates.** Ending today, the rule beat SPY from 54% of starting months, but from none of the Januaries from 2008 to 2015. Over all stretches of five years or more it won 12% of the time, though these overlap.

**Without defense, and without each other fund.** Same dates, so SPY always made $683.

| Left out | Rule | Other nine equally | | Left out | Rule | Other nine equally |
|---|---|---|---|---|---|---|
| Tech (XLK) | $495 | $573 | | Materials (XLB) | $692 | $685 |
| Energy (XLE) | $552 | $672 | | Consumer (XLY) | $700 | $631 |
| **Defense (ITA)** | **$613** | **$618** | | Health care (XLV) | $704 | $637 |
| Everyday goods (XLP) | $647 | $654 | | Industrials (XLI) | $721 | $649 |
| Finance (XLF) | $686 | $704 | | Utilities (XLU) | $813 | $667 |

So ITA did turn a loss into a win, but so did tech, energy and everyday goods. ITA still deserves suspicion because it was added by hand. It helped in 36 of 50 settings, and without it the rule beat SPY in only 10 of 50.

**Is the smaller worst drop skill, luck or one crash?** Random picks had a middle worst drop of -55%, the same as SPY. Only 5% did as well as the rule's -46%. Two other luck tests gave 3% and 11%. Most of the gap came from one move: at the end of September 2008 the rule went into everyday goods, health care and utilities, then lost 30% while SPY lost 41%.

It is not only that crash. Starting after the 2009 low, the worst drop was still smaller (-30% against -34%), but SPY made more money ($1,279 against $1,015). It does not always protect you: of SPY's eight falls of 10% or more, the rule fell further in two (2015-16 and late 2018).

**What the checks miss.** I broke 18 copies of `sectors.py`. The nine that still said "All checks passed" fall into four gaps:

- *Cheating inside `run()`.* The checks test `decide` and `simulate`, but never compare the rule's result from `run()` with them. Seeing a month ahead there gave $4,946. Ranking on the trade day's own close gave $815, and free trades for the rule gave $766.
- *Dividends.* Taking them from SPY alone cuts it to $477 and hands the rule a fake win. Taking them from everyone, or from opening prices only, also passed.
- *Details the hand example is too small to see.* No cost on trims ($692), and an 11-month lookback instead of 12 ($760).
- *The equal-holding opponent.* Charging it ten times the cost cut it to $610.

None of the missed faults is in the real code, which agrees with the blind script.

## What I could not check

- Whether Yahoo's prices are right. We all used the same files.
- Whether you could really trade at the open for 0.1%. That matters here, because 0.11% erases the win.
- What tax would do.
- Whether anyone looked at results before writing the rule down.
- Years before 2007. My settings all share the same few crashes, so they are not independent proof.
