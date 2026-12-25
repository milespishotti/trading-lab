# Every rule we have tried

From rule 2 on, each rule is written here before it is tested, so nobody can quietly adjust it until it wins. Rule 1 is the exception: it was tested in step 2, before this list existed. Every rule we try stays on the list, because the more you try, the likelier one of them looks good by luck.

| # | Rule | Step | Result |
|---|---|---|---|
| 1 | Own a stock while it closes above its 200-day average | 2 | Dropped. It lost to buy and hold on SPY and on six of eight stocks |
| 2 | Ride the strongest: own the three sector funds that rose most in the past year | 4 | A tie. $690 against $683 for SPY, which luck easily explains. Its worst drop was smaller, 46% against 55% |
| 3 | Buy the dip: buy SPY after three lower closes in a row, sell five trading days later | 6 | Lost badly to holding SPY, $262 against $2,990. It did beat 98.9% of random versions, just over the 98.3% bar, but that pass is fragile |
| 4 | Follow the big jump: buy a big company's stock after it beats SPY by 8 points in a day, sell 42 trading days later | 7 | Lost badly to holding SPY, $225 against $873. It ended ahead of the middle random version ($202) but beat only 71.8% of them, far under the 98.75% bar |

## Rule 2: ride the strongest

**The idea.** Investors often react slowly to news, so a sector that has been strong may stay strong for a while. Traders call this momentum.

**The choices.** Ten funds, each holding many companies from one part of the market:

XLK (tech), XLE (energy), XLV (health care), XLF (banks and finance), XLI (industrials), XLU (utilities), XLB (materials), XLP (everyday goods), XLY (consumer spending), ITA (defense and aerospace).

**When to decide.** After the close on the last trading day of each month, rank the ten by how much they rose since the last trading day of the same month one year earlier. Dividends count as part of the rise.

**What to buy.** At the next trading day's open, put a third of the money in each of the top three. That means selling any fund that dropped out, and trimming or topping up the ones that stayed so each is a third again. Always own three funds, even if all ten fell.

**Costs.** 0.1% of every dollar bought or sold. Dividends are put back into the fund that paid them.

**When it starts.** The first month when all ten funds have a year of history. ITA is the youngest and began in May 2006, so the first decision is at the end of May 2007 and the first purchase is on June 1, 2007.

**What it has to beat.** Both of these, bought at the same open on the first day and with the same cost:

1. Buying SPY and holding it.
2. Owning all ten funds equally, reset to a tenth each at every month's first open. This shows whether the picking helps, or whether owning sectors is enough.

**What counts as a win.** Ending with more money than both.

**Decided in advance.** ITA was added because we like defense, which is a bit of hand-picking. So the Skeptic also tests the same rule on the other nine funds, over the same dates. It will try other settings too, to see how fragile the result is. Those never replace the rule above.

**Miles's guess, before the test:** the worst drop will be smaller than SPY's, but it won't beat SPY.

## Rule 3: buy the dip

**The idea.** Panicked or forced sellers can push prices too low for a short time, and then the price bounces. Traders call this mean reversion. It is the opposite bet from rules 1 and 2, which both count on a move to keep going.

**What to trade.** SPY only, so there is no picking of stocks.

**When to buy.** When SPY closes lower three days in a row, buy with all the money at the next trading day's open. "Lower" means each day's close is below the close of the day before, using the ordinary quoted price, without adding dividends back.

**When to sell.** At the open five trading days after buying. Buy on a Monday, and with no holidays you sell the next Monday.

**While holding.** Ignore any new signal. The rule only looks for one at the close of a day when it ends up owning nothing, which includes the day it sold. Those three lower closes may include days when it still owned SPY.

**The rest of the time.** Wait in cash, which earns nothing.

**Costs.** 0.1% to buy and 0.1% to sell. Dividends count while SPY is owned. The result is also shown with no costs.

**When it starts.** SPY began on January 29, 1993. The first three lower closes need four closes, so the first possible purchase is at the open of the fifth trading day. Everything is measured from there to the last finished day.

**What it has to beat.** Two separate questions:

1. **Holding SPY the whole time,** bought at that same first open with one cost. The rule wins if it ends with more money.
2. **Buying on random days.** Make 10,000 random versions. Each makes as many trades as the rule, holds for five trading days, pays the same costs and never overlaps itself, but buys on random days. The rule wins if it ends with more money than the middle one.

**What counts as more than luck.** Beating the middle random version is a low bar, because half of them do that. For a single rule, a common bar is to beat 95 in 100. This is the third rule we have tried, and three tries give luck three chances, so the bar here is stricter: beat 98.3 in 100 (a 5% chance of luck, split three ways).

**Decided in advance.** The Skeptic will try other settings, such as two or four lower closes and shorter or longer holds, to see how fragile the result is. Those never replace the rule above.

**Miles's guess, before the test:** it does not beat holding SPY, but it does beat buying on random days.

## Rule 4: follow the big jump

**The idea.** Big company news can take weeks to sink in, so a stock that jumps on news may keep climbing. Traders call this drift. Like rules 1 and 2, it bets that a move keeps going.

**What to trade.** The companies in the S&P 100, about 100 of the biggest in the US, as the list stood in January 2010. Using a list from the start means nobody could pick the winners with hindsight. The list never changes after that, even when a company later leaves the S&P 100.

**The signal.** At the close, a stock's rise since the day before is at least 8 percentage points more than SPY's. Dividends count for both.

**When to buy.** At the next trading day's open, so the jump itself is missed.

**When to sell.** At the open 42 trading days after buying, which is about two months.

**How much.** 10% of what the whole account is worth at that open, in up to ten stocks at once. If there is less cash than that, use the cash there is. The rest waits in cash, which earns nothing.

**Costs.** 0.1% to buy and 0.1% to sell. The result is also shown with no costs.

**When it starts.** The first signal can come at the close of January 4, 2010, so the first possible purchase is at the open of January 5, 2010. Everything is measured from there to the last finished day.

**Cases the short version left open,** settled here before any result was seen:

- **A second jump in a stock it already owns** is ignored. It looks at that stock again at the close of the day it sold.
- **More jumps than free places:** the biggest jumps go first. The ones that don't fit are skipped, not saved for later.
- **Selling and buying on the same morning:** it sells first, so that place can be filled again.
- **A company that is bought out or stops trading** is sold at its last closing price.
- **A company that changed its name or ticker** is followed under the new one when it is the same company and its price history carries on. If the history under a ticker belongs to a different company, it is left out and counted as missing.
- **Trades still open on the last day** are counted at that day's close.

**What it has to beat.** Two separate questions:

1. **Holding SPY the whole time,** bought at that same first open with one cost. The rule wins if it ends with more money.
2. **Random stocks from the same list, bought on the same days.** Make 10,000 random versions. Each time the rule buys, a random version buys too, but picks any company on the list that is trading and that it doesn't already own. It uses the same size, holding time and costs. The rule wins if it ends with more money than the middle one.

**What counts as more than luck.** This is the fourth rule we have tried, so the bar is higher again: beat 98.75 in 100 random versions (a 5% chance of luck, split four ways).

**Known weak spot.** Free price data often leaves out companies that were bought out or failed. The result will say how many are missing.

**Decided in advance.** The same rule is also run on our own stocks from step 1, as a side note that does not count, because we picked them knowing they had done well. The Skeptic will try other settings, such as smaller and bigger jumps and shorter and longer holds. Those never replace the rule above.

**Miles's guess, before the test:** it does not beat SPY, and it does not beat random stocks.
