# Skeptic's report on step 6

**Main finding: the sums are right, and buying the dip did beat random days, but "passed the bar" is fragile.** The 98.9% itself is solid. The pass depends on the choices and on early history: of the 29 start years from 1994 to 2022, only 1995 clears 98.3%, and only just (98.4%). It lost to holding SPY in every setting and period I tried, except 2000-2009.

Every number here is printed by `attack_test.py` and saved in `attack_results.txt`, with every setting I tried. "Beaten" means the share of random versions that ended with less money than the rule.

## Verdicts

| Claim | Verdict | What decided it |
|---|---|---|
| The table and the exact numbers | **Holds up** | 10 of 10 match the blind script |
| It lost badly to holding SPY, even with no costs | **Holds up** | After costs, 0 of 80 settings beat holding. Before costs, 1 did |
| "So it missed most of the climb" | **Shaky** | True in dollars (it caught 18% of the profit). In percentage growth it caught 53%, before costs |
| It beat buying on random days | **Holds up** | It beat the middle random version in 75 of 80 settings and all four decades |
| It finished ahead of 98.9% | **Holds up** | 98.84% over 300,000 versions. 30 different seeds gave 98.67% to 99.00% |
| It passed the 98.3% bar, "but only just" | **Shaky** | True as measured, but it clears the bar from only 1 of 29 later start years |
| Dips helped, "about twice" the usual gain | **Shaky** on the size | 2.0 times as measured, but the likely range is 1.0 to 3.1 times |
| Costs took more than half of the final money | **Holds up** | 57% |
| Interest helps against holding, not against random days | **Holds up** | At any flat rate. It would take 10% a year to catch holding |
| The test never uses a future price | **Holds up** | I faked the future from 116 dates. Nothing in the past moved |
| `check_dip.py` would catch cheating | **Shaky** | It caught the README's example ($624, as stated), but missed 11 of my 29 breaks |

**Your guess was right on both counts.** It does not beat holding, and it does beat random days.

## The details

**Is 98.9% solid?** Yes. "Never overlapping" has two readings: random versions may buy again on the day they sell, or must wait a day as the rule does. They give 98.88% and 98.84%, and no seed fell below the bar under either. The gap in the blind job was chance. The cushion is thin, though: the rule needed $246 and made $262. Without its single best trade it beats 98.2%.

**Are random days a fair opponent?** Mostly yes. I expected dips to come at unusually jumpy times, but the 20 days before them were as calm as any others.

| Opponent | Beaten |
|---|---|
| The rule's own pattern, slid to every other date | 98.8% |
| The same, slid by a year or less (few truly separate tries) | 98.0% |
| Random days in the same year | 99.7% |
| Random days that were just as jumpy | 98.9% |
| **Random days after SPY had fallen over three days, in any order** | **82.5%** |

The last line matters. Much of the gain comes from buying after *any* short fall. These tests do not show that three lower closes *in a row* is special. My first version of that line was itself peeking and gave 13.7%. I threw it out, and the results file says why.

**Other settings.** 29 of 80 clear the bar, where luck alone would give about one. Neighbouring settings share trades, so they are not 29 separate proofs.

| Lower closes | 2 | **3 (the rule)** | 4 | 5 |
|---|---|---|---|---|
| Holds that clear 98.3%, out of 20 | 5 | **3** | 20 | 1 |
| Beat the middle version, out of 20 | 20 | **19** | 20 | 16 |

With three lower closes, only holds of 2, 4 and 5 days pass. Holding 3 days gives 84.6% and 6 days gives 97.2%. Four lower closes looks best, but we learned that by looking, so it would need a new test on new prices.

**Other readings.** Making all three lower closes come after the sale changes little ($269, 99.2%). Counting dividends when deciding what is "lower" drops it to 97.6%, below the bar. Trading a day late still passes (98.7%).

**Dates.** The edge was stronger early on.

| Period | Rule | Holding SPY | Beaten |
|---|---|---|---|
| First half, to January 8, 2010 | $183 | $346 | 98.7% |
| Second half | $143 | $859 | 81.7% |
| 1993-1999 | $169 | $373 | 98.5% |
| 2000-2009 | $107 | $89 | 88.7% |
| 2010-2019 | $114 | $349 | 66.5% |
| 2020-2026 | $127 | $250 | 81.5% |

Shorter periods have fewer trades, so passing is harder. But starting in 2013, the average dip trade gained 0.27% against 0.28% for any five days: no edge at all. I picked 2013 after seeing it was the weakest start. Ending the test earlier instead, 24 of 28 end years pass.

**Is it a few lucky trades?** No. Without its best 10 trades the rule falls to $147. But if the random versions lose their best 10 too, it still beats 99.3%.

**Costs.** At 0.05% per buy or sell it makes $400, at 0.2% it makes $113, and at 0.214% it only returns your $100. Costs do not change the 98.9%, because both sides trade equally often.

**Interest, as an assumption.** I had no data on real rates, so I used one flat rate for all 33.9 years. At 3% the rule makes $557. It made 2.9% a year, so cash earning that all along would have tied it.

**What the checks miss.** They caught cheating in the main result inside `run()`, and doubled or halved costs on any one side. The 11 they missed fall into four gaps:

- *The random versions.* Only the first is checked in detail, plus the middle. These passed: blending pairs, repeating 200 versions, letting them overlap, and charging them slightly more. The first two push the score to 100.0%.
- *The no-cost run.* It is only checked for being higher. The README's own cheat, used only there, turned $609 into $1,953. Charging the random versions costs in that run also passed.
- *What gets printed.* Nothing checks `main()`. Comparing the rule's best day, or dropping big losses from the average trade, both passed. Nor is the worst drop checked: a slightly flattering version (-34.5%, not -34.9%) passed.
- *The settings.* Holding 4 days or charging 0.05% passes, because nothing compares `settings.py` with `RULES.md`.

None of these faults is in the real code.

## What I could not check

- Whether Yahoo's prices are right, above all the 1990s opening prices, where much of the edge sits. We all used the same file.
- Whether you could trade at the open for 0.1%, especially in the 1990s.
- Tax, and what cash really earned.
- Whether anyone looked at results before writing the rule down. "Buy the dip" was already a well-known idea, so the true number of tries may be more than three.
