# Skeptic's report on step 8

**Main finding: the sums are right, and picking the strongest three countries failed.** It lost to owning all 17 and to SPY, and did no better than picking at random. Two sentences about what that *means* go too far. "It worked for ten years and then stopped" reads a pattern into what may be luck. "Evidence against the sector rule" is true only if the sector rule was supposed to have a big edge.

Every number comes from `attack_test.py --all` and is saved in `attack_results.txt`, with every setting I tried. "Beaten" means the share of random versions, swapping as often as the rule, that ended with less money. "Points" are percentage points of growth a year.

## Verdicts

| Claim | Verdict | What decided it |
|---|---|---|
| The table and the exact numbers | **Holds up** | 11 of 11 match. The blind script got $478.04, $744.27 and $1,620.90 |
| It made less than all 17, even before costs | **Holds up** | 0 of 6 cost levels, 0 of 5 trading times and 0 of 17 leave-one-out tests beat all 17 |
| It lost to SPY | **Holds up** | 0 of 50 settings beat SPY. Only 1 of 29 start years and 7 of 28 end years did |
| It did not beat luck (71% and 33%) | **Holds up** | Six new sets of dice gave 71% to 72%, and 32% to 33% |
| The worst drop was no smaller | **Holds up** | -63.7% against -62.4%. 16 of 17 funds fell over 50% in that crash |
| "It worked for ten years and then stopped" | **Shaky** | The early lead beat only 81% of random versions, and was down to 1% in April 2001 |
| "This is evidence against" the sector rule | **Shaky** (too strong) | An edge of 0.4 points, like the sector rule's, would do this badly 23% of the time |
| About ten swaps a year, and tax owed far sooner | **Holds up** | 10.1 a year. It sells 343% of the account a year, against 15% for all 17 |
| Yahoo lists 24 dividends twice | **Shaky** as worded | 23 look like copies. Sweden's from 2000 does not |
| Leaving them in gives the same answer | **Holds up** | 0 of 9 versions of the prices beat all 17 |
| The US did unusually well | **Holds up** | SPY beat every one of the 17 funds held alone |
| The test never uses a future price | **Holds up** | I faked the future from 154 dates. Nothing in the past moved |
| `check_countries.py` would catch mistakes | **Shaky** | It caught every kind of peeking I tried, but missed 14 of 28 breaks |

**Your guess.** You were right that it would not beat SPY. You were wrong that it would beat all 17 ($478 against $744), and wrong that its worst drop would be much smaller (it was 1.3 points bigger).

## The details

**Ten good years?** June 2007 was not picked to look good. The code uses it because the sector test starts then. But the story depends on it:

- Most of the early lead came at the start. The rule was 52% ahead of all 17 in August 1998 and 1% ahead in April 2001. It built a second lead after that.
- It did not stop in June 2007. It was still 14% ahead at the bottom of the crash in March 2009, and last led in January 2011.
- It beat 81% of random versions before the split and 3.5% after. If you hunt for the most dramatic split date, 21% of random versions show a break at least as big as the rule's biggest.

A fair wording: "it was ahead until the 2008 crash and behind since 2011, but neither half is clearly more than luck."

**How strong is the evidence?** Before costs, the rule's picks did 0.7 points a year worse than the average fund. The likely range is -3.9 to +2.5, so a modest real edge is still possible. To clear the 99% bar half the time, the idea would need a true edge of about 3 points a year. The sector rule led its ten funds by only 0.4 points, and an edge that small would pass this test 2% of the time. So this counts strongly against a *big* edge, and says almost nothing about a small one. Owning 5 of 17, closer to the sector rule's 3 of 10, lands in the middle of luck (56%).

**Is the random test fair?** Yes. With no costs for anyone, both sets agree: 32%. Shuffling the country names gives 33%, and sliding the rule's picks to other dates gives 41%. Two surprises: it beat only 6.5% of fixed trios that never changed, and owning the three *weakest* made $575, more than the rule.

**Other settings.** What $100 became, then the share beaten. All 17 made $744 ($661 for 18 months, which starts later). Bold beats all 17.

| Look back | Own 1 | Own 2 | Own 3 | Own 4 | Own 5 |
|---|---|---|---|---|---|
| 3 months | $252, 30% | **$825, 89%** | **$787, 89%** | $729, 86% | $637, 72% |
| 6 months | $561, 66% | $532, 56% | $558, 54% | $527, 42% | $685, 72% |
| 9 months | $432, 50% | $399, 29% | $720, 74% | **$866, 89%** | **$867, 91%** |
| **12 months** | $467, 52% | $441, 35% | **the rule:** $478, 33% | $589, 47% | $650, 56% |
| 18 months | $582, 67% | $601, 69% | $414, 26% | $405, 18% | $468, 24% |

I ran the same 25 again ignoring the latest month, a common variation. Seven beat all 17, and one cleared 99%: own 5, look back 9 months ($1,233, 99.7%). Don't chase it. With 50 tries, luck alone gives some setting a score that high 9% of the time, and since June 2007 that one lost to all 17 and beat 48%.

**Costs, timing and dates.** Costs of 0% to 0.5% gave $587 to $210, always about 33% beaten. Trading later, or at closing prices, beat 22% to 42%. Stale opening prices hardly matter: 6 of the rule's 1,071 monthly holdings were traded on a day with no volume. Of 29 start years, 2 beat all 17 (2020 and 2025). Of 28 end years, 9 did, all in 2008 or earlier. None cleared 99%.

**The removed dividends.** The files alone support the repair as a whole. When a real dividend is paid, the price falls by about that much: other dividends show 94% of it. The 24 removed ones show 10%, give or take 30, so most were never paid on those days. Sweden's is the exception. It matches nothing earlier, and Sweden's price did fall that day (one day proves little). Only the official return supports removing it, and it changes the all-17 result by about $2. The project's check starts in 2000, so it cannot test the three from 1998. Eight others look a bit like copies, but their prices fell as if real. One dividend may be *missing*: Austria shows none in 2006.

**What the checks miss.** Peeking, costs and unfair random versions were all caught. The 14 misses:

- *Prices (6).* No dividends after 2009 ($361 against $444), one false price for Canada, a share merger in Japan counted as a gain, stale opening prices, files ending in 2025, and two countries' files swapped.
- *The repair (1).* Removing a real Mexican dividend instead of the extra one.
- *Names, headings and the chart (7).* Two country names swapped, wrong dates, wrong column headings, an invented extra row, a wrong bar, a wrong split date, and a chart claiming 99%.

None of these faults is in the real code or prices, as far as I can see.

## What I could not check

- The official returns, or whether these 17 funds are the full 1996 group. I used only the given files.
- Whether Yahoo's prices are right. We all used the same ones.
- Whether you could really trade for 0.1% in the 1990s, when some funds went days without a trade.
- The actual tax bill.
- Whether anyone saw results before writing the rule. The project's history saved the rule 6 minutes before the test code, but can't show what was run in between. (That is the one number here from git, not my script.)
