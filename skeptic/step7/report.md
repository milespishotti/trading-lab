# Skeptic's report on step 7

**Main finding: the sums are right, and following 8-point jumps lost badly to holding SPY. The cause is idle cash, not bad stocks.** Putting the same money into SPY on the same days would also have made $225. Against random stocks it finished slightly ahead, but two trades from 2026 supply that lead. This is no evidence of skill. Smaller jumps scored much better, which is a hint and not a pass.

The numbers are printed by `attack_test.py --all` and saved in `attack_results.txt`, with every setting I tried. The quick run without `--all` uses fewer random versions, so some shift slightly. "Beaten" means the share of random versions that ended with less money than the rule.

## Verdicts

| Claim | Verdict | What decided it |
|---|---|---|
| The table and the exact numbers | **Holds up** | 11 of 11 match, and the blind script made the same 351 trades |
| It lost badly to holding SPY | **Holds up** | It lost from all 16 start years and to all 14 end years. 2 of 42 other settings beat SPY |
| That is because most of the money sat in cash | **Holds up** | 34% was invested on an average day. Cash and costs explain all of the gap |
| It beat 71.8% of random versions, far below the bar | **Holds up** | 12 different seeds gave 70.8% to 72.3% |
| No skill would do this well "about one time in four" | **Shaky** | It is 28%, nearer two times in seven |
| "Not evidence that jumps keep going" | **Holds up** for this rule | The edge per trade could be anything from -1.3 to +3.1 points |
| The average trade gained 3.25%, against 2.32% | **Shaky** as a comparison | Both numbers are right, but on the same mornings the average stock gained 2.49% |
| Two trades stand out | **Holds up** | Without them it makes $174 and beats 21% |
| 15 of 101 companies have no prices | **Holds up** | Counted. I could not check the reasons given |
| The missing ones "probably" flatter the rule | **Shaky** | They hardly change the money. They might lower the score to about 65% |
| The test never uses a future price | **Holds up** | I faked the future from 117 dates. Nothing in the past moved |
| `check_jump.py` would catch mistakes | **Shaky** | It caught all 3 kinds of peeking by the rule, but missed 15 of my 30 breaks |

**Your guess.** "It does not beat SPY" was right. "It does not beat random stocks" depends on which bar in RULES.md you use. By the low one, the middle random version, you were wrong: $225 beat $202. By the strict one, 98.75%, you were right, and not narrowly: the rule needed $309.

## The details

**Why it lost.** If idle cash had waited in SPY instead (not the rule), it would have made $807 against $873, or $753 if moving that money also cost 0.1%. Both still lose. Cash earning a steady 3% a year would lift the rule to $312.

**Are random stocks a fair opponent?** Yes. The stocks it bought swing about a third more than average (2.03% a day against 1.51%), so I tried fairer opponents. None changes the answer.

| Opponent | Beaten |
|---|---|
| Any stock, same mornings (the README's) | 71.3% |
| The 20 stocks closest in recent bumpiness | 71.9% |
| The 10 closest | 59.8% |
| The rule's own purchases, shuffled between its mornings | 66.0% |
| The same stocks and pattern, slid to other dates | 79.0% |

**A few trades.** Without Intel and Xerox from April 2026 the rule beats 21% of the full random versions. If each random version also loses its best two, it beats 41%. Either way it falls below the middle. Ending in 2025 it beats 64%.

**Other settings.** The percentage of random versions beaten (* clears 98.75):

| Held | 5 pts | 6 pts | 7 pts | **8 pts** | 9 pts | 10 pts | 12 pts |
|---|---|---|---|---|---|---|---|
| 5 days | 90 | 71 | 61 | 34 | 73 | 55 | 68 |
| 10 days | 90 | 94 | 94 | 78 | 90 | 85 | 99.8* |
| 21 days | 98 | 99.6* | 99.5* | 84 | 93 | 91 | 95 |
| **42 days** | 94 | 99.7* | 72 | **70** | 74 | 74 | 97 |
| 63 days | 91 | 100* | 98 | 87 | 87 | 51 | 93 |
| 126 days | 98 | 88 | 94 | 57 | 15 | 0.1 | 45 |

38 of 42 beat the middle and 5 clear the bar, where luck alone would give about 0.5. They share many trades, so they are not separate proofs. The best was 6 points held 63 days ($1,134).

I attacked the 6-point result and could not fully break it. It survives similar bumpiness (99.2%), other numbers of places, and leaving out Intel and Xerox. But real jumps come in bunches, such as many oil stocks at once, and random picks do not. That makes a score like 99.7% look surer than it is. Allowing for bunching, its edge per trade is +1.35 points, with a likely range of -0.1 to +2.8. We found it by looking, so it would need its own line in RULES.md and new prices.

Buying every jump of 8 points or more, with no limit on places, gives an edge of +2.6 points (likely range -0.8 to +5.7). That is also not clear of zero.

**Places, costs, timing and dates.** With 1 to 30 places it always lost to SPY and beat 56% to 94%. Costs from 0% to 0.5% moved the money from $241 to $170, but not the share beaten (70% to 72%). Trading one day late gives 86.5%, and ten days late 99.6%. Counting any 8% rise, whatever SPY did, gives 34.5%. The first half (to June 2018) beat 46% and the second half 75%. No start or end year clears the bar.

**Missing companies.** I added 15 made-up trades that earned nothing. The money barely moved ($224.6 to $223.9), because they mostly use idle cash. The share beaten fell from 73% to 65%, because random stocks usually gain. I also added 15 whole made-up companies. When they had ordinary jumps before their buyouts, the rule made *more* ($244 on average), and still beat only 65%. So "flatters" is plausible for the score and unproven for the money.

**What the checks miss.** They caught peeking by the rule, a wrong sell day, wrong costs and a wrong order. The 15 misses fall into three groups:

- *The random versions (7).* Owning a stock twice, repeating 200 versions, making only 1,000, blending pairs (78.5%), cutting off the best results, never picking Nike, Amazon or Apple (74.2%), and losing Alcoa's money.
- *What gets printed (6).* Among them, the 2.32% and the 3.4 places, which the README quotes. Nothing checks either.
- *The data (2).* Quietly dropping two bad companies from the list gives $250 and 86.4%. Putting back Xerox's double-counted spin-off also passes, but changes almost nothing.

None of these faults is in the real code.

## What I could not check

- Whether Yahoo's prices are right, or whether the list matches the 2010 page. We all used the same files.
- What the 15 missing companies really did. My what-if is made up.
- Whether you could trade at the open for 0.1%, above all Xerox at under $5 a share.
- Tax, and what cash really earned.
- Whether anyone saw results before writing the rule. The project's history saved the rule 8 minutes before the test code, but cannot show what was run in between. (That is the one number here from git, not my script.)
