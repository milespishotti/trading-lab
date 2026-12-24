# Skeptic's report on step 2

**Main finding: the sums are right, and the rule clearly loses on SPY. But the two wins, Nvidia and Palantir, are too fragile to count as evidence that the rule works.** Nvidia's win vanishes if you use a 210-day average instead of 200. Palantir's vanishes from 47 of 54 other starting dates. One reason in the README is also wrong: buying back late was not the main reason the rule lagged after the 2020 crash.

Every number here is printed by `attack_test.py` and saved in `attack_results.txt`, which also lists every setting I tried.

## Verdicts

| Claim | Verdict | What decided it |
|---|---|---|
| 1. Dollars, worst drops and trade counts in the table | **Holds up** | My separate script matched all 48 cells |
| 2. The rule loses on SPY | **Holds up** | Lost at all 51 average lengths (50 to 300 days) and from all 110 start dates. Won in only 2% of shorter windows |
| 3. It made less on six of eight stocks | **Holds up** | It lost on 6 to 8 of them at every cost and length I listed. On October 6, 2026 it was 7 |
| 4a. It beats holding on Nvidia | **Shaky** | $10,875 against $8,634, but it loses at 210 days (96% of holding) |
| 4b. That win is fragile | **Holds up** | Behind on October 6, 2026. Loses at 50, 100 and 150 days |
| 5. It beats holding on Palantir | **Shaky** | Won from only 7 of 54 start dates. Loses if each trade costs 0.5% |
| 6a. It usually made the worst drop smaller | **Holds up** | 7 of 8 stocks. Across the other settings, 5 to 7 |
| 6b. Lockheed was the only exception | **Shaky** | Northrop is nearly a tie (-37% against -38%), and was gentler at only 19 of 51 lengths |
| 7a. The backtest never uses a future price | **Holds up** | I faked the future 200 times. No past decision or value moved |
| 7b. `check_backtest.py` would catch it if it did | **Shaky** | Caught 5 of the 6 future-peeking breaks I made |
| 8a. The 2020 SPY numbers | **Holds up** | -34%, -19% and -9% all match |
| 8b. Lagging "because it bought back in late" | **Wrong** as the main reason | Late buying cost 4.3%. A two-day false alarm cost 6.7% |
| 8c. It softens crashes, then misses the rebound | **Shaky** as a general rule | True for SPY. Across all stocks, behind after only 16 of 33 recoveries |
| 9a. "Sideways prices hurt it most" | **Shaky** | Lockheed lost about as much ground in its other years |
| 9b. Lockheed sold low and bought back higher | **Holds up** | 54 of 57 times |
| 9c. Nvidia's sale came before most of the crash | **Holds up** | Sold after 36% of the fall |
| 9d. The caveats | **Holds up** | See below |

## The details

**The numbers.** My blind script, written only from the rule in words, agrees with `backtest.py` to many decimal places. One warning: my starting notes held the project's SPY, Nvidia and Palantir dollar results and the "6 of 8" count. My match on those is weaker evidence than my match on LMT, NOC, RTX, RKLB and MSFT, for which I had been given no dollar figures. Averaging dividend-adjusted prices instead of plain ones is also a fair reading of the rule. It changes no winner.

**The two wins.** I tried every length from 50 to 300 days in steps of 5. Nvidia won at 24 of 51 and Palantir at 27, and neither won below 170 days. Then I slid the rule's pattern of buying and selling to other dates, so it had no skill. It still matched or beat the real rule 8% of the time on Nvidia and 15% on Palantir. Two or more wins in eight would happen by luck about 16% of the time if the stocks moved independently, which is too often to rule luck out. In fairness, the Nvidia rule was ahead on 65% of all days, not only after the last crash.

**Smaller drops.** Sitting partly in cash shrinks drops without any skill. Keeping a steady 66% in SPY and the rest in cash gave a slightly smaller worst drop than the rule (-23.3%) and more money ($262 against $248).

**Will the checks catch cheating?** I broke copies of the code on purpose. The checks caught the README's own example (using today's close, which does make results much better) and four other peeks. They missed two things:

- *A version that peeks only from 2025 on.* The check fakes prices from the middle of the history only, so it can miss cheating that starts later. I built this one to slip through. It is not a likely accident.
- *Trading at the same close the rule just used, except on the first day.* That is not a future price, but nobody could make that trade.

**The 2020 crash.** The rule sold SPY on February 28 and bought back two trading days later at a higher price, which cost it 6.7%. It sold again on March 6 and bought back on May 28, which cost 4.3%. Only the second is a "late" purchase. In Nvidia's 2020 crash the rule softened nothing: both sides fell 38%.

**Sideways prices.** I called a year sideways if holding moved 10% or less. The rule trailed in all 10 of those, so they do hurt reliably. But it lost 8.6% of ground on average in them, against 9.1% to 11.8% in rising years. Lockheed's sideways years left the rule with 52% of holding, and its other years with 55%. RTX also made 113 trades but kept 43% of holding, against Lockheed's 27%.

**The caveats.** All eight stocks rose, so "mostly a rising" market is fair. A made-up 4% interest on idle cash lifts SPY only from 62% to 66% of holding, and the rule still loses on six. One tiny slip: the average first exists on day 200, so 199 days lack one, not 200. The test still starts on the right day.

## Weak spots in my own tests

- My start and end dates overlap heavily, so they are not separate tests. There is only one history to slide the pattern over, and the end wraps to the beginning.
- These stocks often move together, so the 16% luck figure is rough.
- The 10% cut-off for "sideways" is my own choice.

## What I could not check

- Whether Yahoo's prices are right. I used the same files, so an error there would fool us both.
- Whether you could really trade at the opening price for 0.1%, what tax would do, or what cash really earned.
- How the stocks were chosen. The README says their success was already known, which weakens any win on them.
- Other stocks, or years before 2016.
