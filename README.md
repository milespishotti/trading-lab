# trading-lab

I used Claude Code to build and test trading rules on real stock prices, with no real money. I wanted to learn three things: how to work with AI agents, how markets work, and how to trust a system without understanding every line of its code.

## How I used Claude

| Who | What they did |
|---|---|
| **Me** | Set the goals, picked each rule from ideas Claude suggested, guessed the result before each test, and decided what got merged |
| **Claude** | Explained the ideas, wrote the code, charts and checks, ran the tests, and drafted this page |
| **The Skeptic,** a second Claude agent | Rebuilt each test without seeing the first one's code, then tried to prove it wrong |

**What worked for me**

- **I asked for the plan first.** Before the bigger pieces, I had Claude explain what it would build and why, and I only said go once it made sense.
- **I guessed before I saw results.** From the second rule on, the exact rule and my guess were also saved in [RULES.md](RULES.md) before the test, so neither could be adjusted afterwards.
- **I had one agent check another.** The Skeptic had no stake in the first answer being right. It found 51 ways to break the code that Claude's own checks missed. The checks now catch all 51.
- **I made testing come before merging.** Claude's first instructions had me merge a change and then test it. I questioned that order, and testing has come first since. Each change arrives as a pull request with steps to try on my own PC.
- **I used checks that don't need the code.** Each test has a small example I can redo on paper, and a way to break it on purpose to see whether the checks notice.

**Claude was not always right.** The numbers held up, but the Skeptic found conclusions that were too strong, including a wrong main reason for how the first rule did after the 2020 crash. I had Claude fix those.

## What five tests taught me

**I tested four well-known trading rules, one of them twice, and nothing clearly beat buying SPY, a fund of about 500 large US companies, and leaving it alone.** Four tests lost badly and one tied.

| Rule | Years | $100 became | Same $100 in SPY | Worst drop, rule and SPY | Beat this share of random versions |
|---|---|---|---|---|---|
| 1. [Own SPY only while it is above its 200-day average](#step-2-does-a-simple-rule-beat-doing-nothing) | 2016-2026 | $248 | **$402** | -24%, -34% | 13% |
| 2. [Own the three strongest sectors](#step-4-ride-the-strongest-sectors) | 2007-2026 | $690 | $683 | -46%, -55% | 77% |
| 3. [Buy SPY after three down days](#step-6-buy-the-dip) | 1993-2026 | $262 | **$2,990** | -35%, -55% | 98.9% |
| 4. [Buy big companies after a big jump](#step-7-follow-the-big-jump) | 2010-2026 | $225 | **$873** | -27%, -34% | 71.8% |
| 5. [Rule 2 again, on countries](#step-8-ride-the-strongest-countries) | 1997-2026 | $478 | **$1,621** | -64%, -55% | 33% |

Compare each rule with SPY on its own row, because the years differ. A random version trades in a similar pattern but leaves the days or the picks to chance. How that was done differs by rule, so the last column is a rough guide.

**What I learned about markets**

- **Waiting in cash is expensive.** Rules 1, 3 and 4 all spent time in cash while the market climbed. Rule 3 owned SPY only 25% of the time. Rule 2 was always invested, and it is the only one that kept up. Being invested wasn't enough for rule 5, though, because most countries grew less than the US.
- **Making money is not the same as skill.** Rule 4 more than doubled its money, but picking stocks at random on the same mornings typically made $202.
- **Beating luck is not the same as beating SPY.** Rule 3 did better than almost every version that bought on random days, though much less so after 2010. Holding SPY still made 11 times as much, and trading costs took more than half of the rule's final money.
- **The best thing I found did not repeat.** Rule 2 fell less than SPY in the 2008, 2020 and 2022 crashes, and only about 1 random try in 20 had as small a worst drop. On countries the same rule's worst drop was no smaller than owning all of them.

**What I learned about testing**

- **A one-day mistake can fake a win.** Let rule 1 use a closing price that morning, before it exists, and its $248 becomes $479. The same kind of slip turns rule 4's $225 into $1,136. Both would then "beat" SPY.
- **Good results can hang on one small choice.** Rule 1's win on Nvidia disappears with a 210-day average. Rule 2 loses to SPY if each trade costs 0.11% instead of 0.1%.
- **Matching numbers are not enough.** [The Skeptic](#step-3-the-skeptic) got the same results as Claude on every rule, and still found claims that were shaky and checks that could be fooled.

**What I still don't know.** All of this uses one free source of prices, in a mostly rising market, and leaves out taxes and interest on cash. Rule 2 now runs in [a practice account](#step-5-paper-trading) with pretend money, to see how it does on days nobody has seen yet.

## The steps

- **Step 1:** have Claude download real daily stock prices and chart them.
- **Step 2:** test one simple trading rule on those prices, which is called a backtest. [Jump to it](#step-2-does-a-simple-rule-beat-doing-nothing).
- **Step 3:** have a second agent, the Skeptic, try to prove that test wrong. [Jump to it](#step-3-the-skeptic).
- **Step 4:** test a second rule, owning the strongest parts of the market. [Jump to it](#step-4-ride-the-strongest-sectors).
- **Step 5:** follow that rule in a practice account, going forward from today. [Jump to it](#step-5-paper-trading).
- **Step 6:** test a third rule, buying the dip. [Jump to it](#step-6-buy-the-dip).
- **Step 7:** test a fourth rule, following big jumps in big companies. [Jump to it](#step-7-follow-the-big-jump).
- **Step 8:** test the step 4 rule again, on countries instead of sectors. [Jump to it](#step-8-ride-the-strongest-countries).

Every rule I try is listed in [RULES.md](RULES.md).

## Step 1: real prices

![Daily closing prices](charts/prices.png)

![What $100 became, compared with the S&P 500](charts/growth.png)

## Run it on Windows

1. Install [Python](https://www.python.org/downloads/) if you don't have it.
2. Open this folder in File Explorer, type `powershell` in the address bar and press Enter.
3. Run these one at a time:

```
python -m pip install -r requirements.txt
python download.py
python chart.py
python check.py
python backtest.py
python chart_backtest.py
python check_backtest.py
python skeptic/step2/blind_test.py
python skeptic/step2/attack_test.py
python sectors.py
python chart_sectors.py
python chart_years.py
python check_sectors.py
python skeptic/step4/blind_test.py
python skeptic/step4/attack_test.py
python check_trade.py
python trade.py
python dip.py
python chart_dip.py
python check_dip.py
python skeptic/step6/blind_test.py
python skeptic/step6/attack_test.py
python download_jump.py
python jump.py
python chart_jump.py
python check_jump.py
python skeptic/step7/blind_test.py
python skeptic/step7/attack_test.py
python download_countries.py
python countries.py
python chart_countries.py
python check_countries.py
python skeptic/step8/blind_test.py
python skeptic/step8/attack_test.py
```

If `python` isn't recognized, use `py` instead. Command Prompt (`cmd`) works as well as PowerShell.

The prices land in `data` (they open in Excel) and the pictures in `charts`. Prices are not saved to GitHub because you can download them again at any time.

## What each file does

| File | In plain English |
|---|---|
| `settings.py` | The list of stocks and the start date. This is the one to edit. |
| `download.py` | Asks Yahoo Finance for each stock's daily prices and saves a table per stock. |
| `chart.py` | Reads those tables and draws the two pictures. |
| `check.py` | Looks for signs that the data is wrong. |
| `backtest.py` | Pretends to follow the rule, and prints how it did against buy and hold. |
| `chart_backtest.py` | Draws that comparison for SPY and Nvidia. |
| `check_backtest.py` | Tries to catch the backtest cheating or getting its sums wrong. |
| `.claude/agents/skeptic.md` | The Skeptic's instructions, in plain English. |
| `skeptic/step2/blind_test.py` | The Skeptic's own version of the backtest. |
| `skeptic/step2/attack_test.py` | The Skeptic's attacks on the step 2 claims. |
| `skeptic/step2/report.md` | What the Skeptic concluded. |
| `RULES.md` | Every rule I have tried, and how each one did. |
| `trade.py` | Works out the practice orders for the step 5 account. Sends nothing unless told to. |
| `alpaca.py` | Talks to Alpaca's paper trading account. |
| `check_trade.py` | Tries to make `trade.py` do something dangerous, using a made-up account. |
| `.github/workflows/paper-trade.yml` | Tells GitHub when to run `trade.py`. |
| `.github/workflows/check.yml` | Tests each pull request before it is merged. |
| `sectors.py` | Pretends to follow the step 4 rule, and prints how it did. |
| `chart_sectors.py` | Draws that comparison, and which funds the rule owned. |
| `chart_years.py` | Draws what the rule and SPY gained or lost in each year. |
| `check_sectors.py` | Tries to catch the step 4 test cheating or getting its sums wrong. |
| `skeptic/step4/` | The Skeptic's own version, attacks and report for step 4. |
| `dip.py` | Pretends to follow the step 6 rule, and prints how it did. |
| `chart_dip.py` | Draws that comparison, and where the random versions ended. |
| `check_dip.py` | Tries to catch the step 6 test cheating or getting its sums wrong. |
| `skeptic/step6/` | The Skeptic's own version, attacks and report for step 6. |
| `sp100_2010.csv` | The S&P 100 as it stood in January 2010, and what became of the companies with no prices. |
| `download_jump.py` | Downloads prices for that list. Separate, so only step 7 waits for about 90 files. |
| `jump.py` | Pretends to follow the step 7 rule, and prints how it did. |
| `chart_jump.py` | Draws that comparison, and where the random versions ended. |
| `check_jump.py` | Tries to catch the step 7 test cheating or getting its sums wrong. |
| `skeptic/step7/` | The Skeptic's own version, attacks and report for step 7. |
| `download_countries.py` | Downloads the 17 country funds and removes 24 dividends that Yahoo lists twice. |
| `countries.py` | Follows the step 4 rule on those funds, and prints how it did. |
| `chart_countries.py` | Draws that comparison, and where the random versions ended. |
| `check_countries.py` | Tries to catch the step 8 test cheating or getting its sums wrong. |
| `skeptic/step8/` | The Skeptic's own version, attacks and report for step 8. |

## How to trust it without reading every line

- **Run `check.py`.** It looks for blank values, repeated or missing days, and impossible prices. It can't tell you whether Yahoo's prices are right, only whether they look sane.
- **Check one number yourself.** Pick a date in `data/LMT.csv` and compare `close` with the price history on another finance site.
- **Break it on purpose.** Change one `low` price in a CSV to 99999 and run `check.py`. It should say FAIL. Run `download.py` to repair the file.

## Market ideas in the data

- **Open, high, low, close:** the first, highest, lowest and last price of the day. Most simple strategies use the close.
- **Volume:** how many shares changed hands that day.
- **Split:** a company turns one share into several cheaper ones. Nobody gets richer, so older prices are scaled down to match. Without that, a split looks like a crash.
- **Dividend:** cash paid to shareholders. `adj_close` accounts for it, `close` doesn't. The $100 chart uses `adj_close`.
- **Benchmark:** SPY holds about 500 of the largest US companies. A stock that rose but lagged SPY did worse than simply owning the fund.

## Things to keep in mind

- The $100 chart starts on August 25, 2021, Rocket Lab's first day under its own name. Before that, its price history belongs to the shell company it merged with, so the code drops it.
- I chose defense, space and tech because I know those companies, and they were picked already knowing some had done very well. The chart does not show that picking stocks like these works. This is called hindsight or survivorship bias, and it matters in step 2.
- Yahoo's price feed is free and needs no account, but it isn't an official product and could change or stop.

## Step 2: does a simple rule beat doing nothing?

**The rule:** own a stock while it closes above its average price of the last 200 trading days. When it closes below, sell and sit in cash. The idea is to ride long climbs and step aside before a fall gets deep.

**The opponent:** buy and hold, which means buying on the first day and never touching it.

![The rule against buy and hold](charts/backtest.png)

What $100 became by December 23, 2026:

| Stock | Test starts | Rule | Buy and hold | Worst drop, rule | Worst drop, hold | Trades |
|---|---|---|---|---|---|---|
| SPY | Oct 2016 | $248 | **$402** | -24% | -34% | 62 |
| LMT | Oct 2016 | $93 | **$347** | -50% | -37% | 113 |
| NOC | Oct 2016 | $174 | **$309** | -37% | -38% | 73 |
| RTX | Oct 2016 | $179 | **$417** | -34% | -52% | 113 |
| RKLB | Jun 2022 | $749 | **$1,324** | -59% | -70% | 32 |
| NVDA | Oct 2016 | **$10,875** | $8,634 | -49% | -66% | 34 |
| MSFT | Oct 2016 | $644 | **$902** | -26% | -37% | 71 |
| PLTR | Jul 2021 | **$1,100** | $990 | -48% | -79% | 29 |

**My guess before the test:** it would not beat buy and hold, except maybe after the recent crashes. That was right for SPY, and Nvidia was the crash exception.

**What happened**

- **The rule made less money on six of the eight.** It won on Nvidia and Palantir.
- **It usually made the worst drop smaller.** On SPY the worst fall was 24% instead of 34%. Lockheed Martin was the exception.
- **On SPY it softened most crashes, then fell behind in the rebound.** In the 2020 crash SPY fell 34% and the rule lost 19%. But by the time SPY was back at its old high, the rule was still down 9%. Two things did most of that. A false alarm cost 6.7%: it sold on February 28 and bought back two trading days later at a higher price. Then it sold on March 6 and waited until May 28 to buy back, which cost 4.3%.
- **Sideways prices hurt it most.** Lockheed Martin kept crossing its average, so the rule kept selling low and buying back higher, 113 trades in all. Traders call this a whipsaw.
- **The Nvidia win is fragile.** On October 6, 2026 the rule was behind. It pulled ahead because it sold before most of the crash that followed.

**How the test is kept fair**

- **No peeking.** You only know a closing price after the market closes, so the rule trades at the next morning's open. Using today's close to trade this morning would be cheating, and it is an easy mistake to make in a backtest.
- **Same start date for both.** The first 200 days have no average yet, so neither side is measured on them.
- **Trading costs.** Every buy or sell loses 0.1%. That is a guess at the gap between buying and selling prices. Change `COST` in `settings.py` to try others.

**Check it without reading the code**

- Run `check_backtest.py`. It includes a seven-day example you can redo on paper.
- Break it on purpose: in `backtest.py`, change `above.shift(1)` to `above.shift(0)`, which lets the rule peek. `backtest.py` will show much better results, and `check_backtest.py` should say FAIL. Then change it back.

**What this does not prove**

- These stocks were picked already knowing how they did, so a win on Nvidia or Palantir says little about the next stock.
- It is one rule over one stretch of history, and mostly a rising one.
- Taxes are left out, and selling often usually means paying them sooner. Interest on the cash is left out too, which is slightly unfair to the rule.

## Step 3: the Skeptic

The Skeptic is a second Claude agent whose only job is to prove a backtest wrong. I wanted one because the agent that built a test is a poor judge of it. **[Read its report on step 2](skeptic/step2/report.md).**

It worked in two jobs, each started fresh with no memory of my conversations with Claude:

1. **Blind.** It got the rule in words and the prices, and was told not to open the first agent's code or results. It wrote its own backtest.
2. **Attack.** It got that code and the claims on this page, and tried to break each one.

It reports problems and is told not to fix them. Its report describes step 2 as it was when the Skeptic read it.

**Fixed since the report:** the explanation of the 2020 crash, and the two kinds of cheating that `check_backtest.py` missed. So section 8 of `attack_test.py` now says FAIL for every kind of cheating it tries, where the saved `attack_results.txt` still shows two as PASS.

**The blind job was not perfectly blind.** The project's saved notes reached it by accident, and they held the results for SPY, Nvidia and Palantir. Its matches on the other five stocks are the stronger evidence.

**Use it on another rule.** Open this folder in Claude Code and ask: "Use the skeptic agent on my new backtest. The rule is ..., the prices are in `data`, and it should save its work in `skeptic/step5`." To keep the first job blind, give it only the rule and the prices, then ask for the second job separately.

The report describes prices up to December 23, 2026. If you run `download.py` again later, the new days will change the numbers a little and the README comparison in `attack_test.py` will no longer match.

## Step 4: ride the strongest sectors

**The rule:** at the end of each month, rank ten funds by how much they rose over the past year, and own the top three. Nine of the funds cover one part of the market each, such as tech or energy, and the tenth is defense. The exact wording is in [RULES.md](RULES.md), saved before the test was run.

![The rule against SPY and all ten funds](charts/sectors.png)

What $100 became from June 1, 2007 to December 23, 2026:

| | $100 became | Per year | Worst drop |
|---|---|---|---|
| **The rule** | **$690** | 10.4% | **-46%** |
| SPY, buy and hold | $683 | 10.3% | -55% |
| All ten funds equally | $649 | 10.0% | -54% |

**My guess before the test:** the worst drop would be smaller than SPY's, but the rule would not beat SPY. The first half was right, and the second was off by $7.

**What happened**

- **On money it was a tie.** The rule finished $7 ahead of SPY after 19 years, which is about 1%. By the test set in advance it won, but a gap that small is not evidence that it works.
- **The win is recent.** The rule was behind SPY from March 2023 until October 12, 2026, and was behind on more than half of all days.
- **Its worst drop was smaller,** 46% against 55%, both ending on March 9, 2009. It also fell less than SPY in the 2020 and 2022 crashes. In 2022 it owned energy all year, and gained 8% while SPY lost 18%.
- **It paid for that in the good years.** From the 2009 low to September 2021 the rule grew $100 to $495, and SPY to $848.
- **SPY won more of the years.** The rule beat it in 8 of 20, counting 2007 and 2026, which are partial years. One of the 8 is really a tie: in 2018 both lost about 5%.
- **It leans on a few funds.** Without ITA, the defense fund added by hand because I like defense, the rule made $613. That is less than SPY, and slightly less than owning the other nine equally ($618). It also loses to SPY without tech ($495), energy ($552) or everyday goods ($647).

![The rule and SPY, year by year](charts/years.png)

**What the Skeptic found**

It wrote its own version first, without seeing Claude's code or results, and got the same numbers. Then it attacked Claude's version. **[Read its report](skeptic/step4/report.md).**

- **The $7 win means nothing.** Picking three funds at random, with the same number of swaps, beat SPY in 24% of 20,000 tries. If each trade cost 0.11% instead of 0.1%, SPY would win.
- **The setting matters too much.** Looking back 8, 9 or 11 months also beat SPY. Looking back 10 or 13 months lost to it.
- **The smaller worst drop is a better result.** Only about 1 random try in 20 did as well. But there were only three big crashes, so it is a hint and not proof.

**Fixed since the report:** the report calls "Defense did the work" wrong, and this page no longer says it. It also lists nine ways to break the test that `check_sectors.py` missed. The checks now catch all nine, so `attack_test.py` shows FAIL for them where the saved `attack_results.txt` shows PASS.

**Check it without reading the code**

- Run `check_sectors.py`. It includes a two-fund example you can redo on paper.
- Break it on purpose: in `sectors.py`, change `.set_axis(first_days)` to `.shift(-1).set_axis(first_days)`, which lets the rule see a month ahead. `sectors.py` will show far better results, and `check_sectors.py` should say FAIL. Then change it back.

**What this does not prove**

- It is one stretch of history, with only a few big crashes in it.
- Taxes are left out. The rule swaps funds about eight times a year, so in a normal account it would owe tax far sooner than someone holding SPY.
- This is the second rule I have tried. The more I try, the likelier one wins by luck.

## Step 5: paper trading

`trade.py` follows the step 4 rule in an [Alpaca](https://alpaca.markets) paper account, which holds pretend money at real prices. Claude wrote it, but no AI makes any decision when it runs. It uses the same `decide()` function that was tested in step 4.

**What happens on its own**

- GitHub runs it every weekday evening, at 6:37 PM New York time in winter and 7:37 PM in summer. GitHub sometimes starts late or skips a run, so a backup runs five hours later.
- On most nights it only writes down what the account is worth.
- When the month's last trading day has just ended, it ranks the ten funds and queues orders for the next market open.

**Where to look**

- [The log](../../blob/paper-log/log.csv) appears after the first evening run. It has one line per day: what it did, why, and what the same money would be worth in SPY. It lives on its own branch, called `paper-log`, so my copy of `main` never changes by itself.
- The **Actions** tab has everything each run printed.
- If a run fails, it opens an issue called "Paper trading needs a look" and assigns it to me.

**Turn it off**

On GitHub, open **Actions**, click **Paper trade** on the left, then the **...** button, then **Disable workflow**. Orders already queued stay in place, so cancel those on Alpaca's site if you don't want them.

**Run it by hand**

On that same page, **Run workflow** gives three choices:

- **practice** shows the orders and sends nothing.
- **send** is what the evening run does, so it only trades at the end of a month.
- **send late** uses the last month end, for when that night was missed or an order did not fill.

**It refuses to trade when**

- a price is missing or old, or Yahoo and Alpaca disagree
- one buy would use more than 40% of the account
- the account holds something the rule never buys, or has an order it did not place
- the market is open or about to open

**My keys** live in GitHub's Secrets page, not in the code. This repository is public, so anyone can read the log and what each run printed. Neither ever includes the keys.

**How it differs from the step 4 test**

- It keeps 1% in cash and buys whole shares only, because the opening price isn't known when the order is sent.
- Alpaca's paper account doesn't pay dividends, so the SPY comparison leaves them out as well.
- It pays no trading costs, and Alpaca's practice fills are often a little off the official opening price.

One trade a month is very little evidence. This shows whether the system works by itself, not whether the rule is good.

## Step 6: buy the dip

**The rule:** when SPY closes lower three days in a row, buy it at the next morning's open and sell five trading days later. The rest of the time, wait in cash. The exact wording is in [RULES.md](RULES.md), saved before the test was run.

![The rule against holding SPY and against random days](charts/dip.png)

What $100 became from February 4, 1993 to December 23, 2026:

| | After costs | Before costs | Worst drop, after costs |
|---|---|---|---|
| **The rule** | **$262** | $609 | -35% |
| SPY, buy and hold | **$2,990** | $2,993 | -55% |
| The middle of 10,000 random versions | $100 | $232 | |

The random versions trade as often as the rule and pay the same costs, but buy on random days.

**My guess before the test:** it would not beat holding SPY, but it would beat buying on random days. Both were right.

**What happened**

- **It lost badly to holding SPY,** even with no costs. It owned SPY only 25% of the time, so its money sat still for most of the climb.
- **It beat buying on random days.** It finished ahead of 98.9% of the random versions. The bar set in advance was 98.3%, so it passed. That pass is fragile, as the Skeptic shows below.
- **Dips did help.** SPY rose 0.46% in the average trade, against 0.23% over any five trading days.
- **Costs took more than half of the final money.** Each trade costs 0.2% to get in and out, out of an average gain of 0.46%. With 421 trades, that turned $609 into $262.

**What the Skeptic found**

It wrote its own version first, without seeing Claude's code or results, and got the same numbers. Then it attacked Claude's version. **[Read its report](skeptic/step6/report.md).**

- **Losing to SPY is solid.** It tried 80 versions of the rule, with two to five lower closes and holds of 1 to 20 days. After costs, none beat holding.
- **Beating random days is real over the whole period, but faded.** The rule beat 98.7% of random versions in the first half and 81.7% in the second. If the test started in 2013, dips would have shown no edge at all.
- **The bar is easy to miss.** Holding six days instead of five scores 97.2%, and three days scores 84.6%.
- **"Three in a row" may not be special.** Against random days that also followed a three-day fall, in any order, the rule beat only 82.5%.

**Fixed since the report:** it lists eleven ways to break the test that `check_dip.py` missed. The checks now catch all eleven, and the saved `attack_results.txt` is from a rerun after that fix, so it says FAIL for every one. This page also words two claims more carefully than the version it read.

**Check it without reading the code**

- Run `check_dip.py`. It includes an eleven-day example you can redo on paper.
- Break it on purpose: in `dip.py`, change `quoted.diff()` to `quoted.diff(-1)`. That compares each close with the next day's instead of the day before's, so the rule knows tomorrow's close before it buys. `dip.py` will show about $624 instead of $262, and `check_dip.py` should say FAIL. Then change it back.

**What this does not prove**

- It is one fund over one stretch of history, and mostly a rising one.
- Much of the edge comes from the 1990s, and I have no second source to check those opening prices.
- Cash earns nothing here. In real life it would earn some interest, which would help the rule against holding but not against random days, because both sit in cash equally long.
- Taxes are left out, and this rule would owe them every year.
- This is the third rule I have tried. The more I try, the likelier one looks good by luck.

## Step 7: follow the big jump

**The rule:** when a big company's stock beats SPY by 8 points or more in one day, buy it at the next morning's open and sell 42 trading days later, which is about two months. Put a tenth of the account in each, up to ten at once. The exact wording is in [RULES.md](RULES.md), saved before the test was run.

**The companies:** the S&P 100 as it stood in January 2010, from [the Wikipedia page of January 12, 2010](https://en.wikipedia.org/w/index.php?title=S%26P_100&oldid=337347752). Nobody could pick winners with hindsight, because the list was fixed before the test begins. That page lists 101 names, so one is probably a mistake, and all of them were kept.

![The rule against holding SPY and against random stocks](charts/jump.png)

What $100 became from January 5, 2010 to December 23, 2026:

| | After costs | Before costs | Worst drop, after costs |
|---|---|---|---|
| **The rule** | **$225** | $241 | -27% |
| SPY, buy and hold | **$873** | $874 | -34% |
| The middle of 10,000 random versions | $202 | $216 | |

The random versions buy on the same mornings as the rule, with the same size, holding time and costs, but pick any company on the list.

**My guess before the test:** it would beat neither SPY nor random stocks. I was right about SPY. It did finish a little ahead of the middle random version, but not by enough to rule out luck.

**What happened**

- **It lost badly to holding SPY.** Big jumps are rare in big companies, so on an average day it owned only 3.4 of its 10 places and the rest of the money sat in cash.
- **It beat 71.8% of the random versions.** The bar set in advance was 98.75%. A rule with no skill would do at least this well about 28% of the time, so this is not evidence that jumps keep going.
- **The average trade gained 3.25%,** against 2.49% for the average stock on the list bought on the same mornings, and 2.32% over any 42 trading days. That is before costs of about 0.2% a trade, and a gap that small could be luck.
- **It leans on two trades.** Intel (+153%) and Xerox (+149%), both bought in April 2026. Without them the rule makes $174 and beats only 21% of the random versions.

**What is missing**

- **15 of the 101 companies have no free prices,** mostly because they were bought by another company. [The list](sp100_2010.csv) says what happened to each.
- **I can't say how much that matters.** A stock often jumps on the day a buyout is announced and then barely moves until the deal closes, and the rule would have bought some of those. The Skeptic added 15 made-up trades like that. The money hardly changed, but the share of random versions beaten fell from 73% to 65%.

**What the Skeptic found**

It wrote its own version first, without seeing Claude's code or results, and picked the same 351 trades. Then it attacked Claude's version. **[Read its report](skeptic/step7/report.md).**

- **Losing to SPY is solid, and cash is the reason.** The same amounts put into SPY on the same days would also have made $225. The stocks weren't bad, there just weren't enough of them. Keeping the spare cash in SPY would have made $807, which still loses.
- **Smaller jumps looked much better.** A 6-point jump held 42 days beat 99.7% of random versions and made $649. That is a hint and not a pass: it was one of 42 settings tried, and I only know it did well because the Skeptic looked. Testing it properly needs its own line in RULES.md and prices nobody has tested it on.

**Fixed since the report:** it lists 15 ways to break the test that `check_jump.py` missed. The checks now catch all 15, and the saved `attack_results.txt` is from a rerun after that fix. The report also calls three sentences on this page shaky, and those are now reworded.

**Check it without reading the code**

- Run `check_jump.py`. It includes a seven-day example you can redo on paper.
- Break it on purpose: in `jump.py`, change `jumps[day - 1, s] > 0` to `jumps[day, s] > 0` and `-jumps[day - 1]` to `-jumps[day]`. The rule then buys in the morning, before the jump has happened. `jump.py` will show about $1,136 instead of $225, and `check_jump.py` should say FAIL. Then change it back.

**What this does not prove**

- It is one list of companies over one stretch of history, and mostly a rising one.
- Cash earns nothing here. The Skeptic found that a steady 3% a year on it would lift the rule to $312, still far behind.
- I could not check Yahoo's prices against a second source. Claude fixed one mistake in them: Xerox's 2017 spin-off was counted twice.
- Taxes are left out, and this rule would owe them every year.
- This is the fourth rule I have tried. The more I try, the likelier one looks good by luck.

**A side note that does not count:** on my own seven stocks from step 1 since 2016 the rule made $191, against $441 for SPY.

## Step 8: ride the strongest countries

**Why this test:** the sector rule from step 4 tied with SPY and had a smaller worst drop. I wanted to know whether that was the rule or luck, and testing it again on the same ten funds can't say. So I kept the rule exactly the same and changed only the funds. The exact wording is in [RULES.md](RULES.md), saved before the test was run.

**The rule:** at the end of each month, rank 17 country funds by how much they rose over the past year, and own the top three. They are all the single-country funds that launched together in March 1996, so nobody could pick winners with hindsight.

![The rule against all 17 funds, SPY and random picks](charts/countries.png)

What $100 became from April 1, 1997 to December 23, 2026:

| | After costs | Before costs | Per year, after costs | Worst drop, after costs |
|---|---|---|---|---|
| **The rule** | **$478** | $587 | 5.4% | **-64%** |
| All 17 funds equally | **$744** | $752 | 7.0% | -62% |
| SPY, buy and hold | **$1,621** | $1,623 | 9.8% | -55% |

**My guess before the test:** it would beat owning all 17 but not SPY, and its worst drop would be much smaller than all 17's. I was right about SPY and wrong about the other two.

**What happened**

- **Picking the strongest countries made less than owning all of them,** even before costs.
- **It did not beat luck.** The bar set in advance was 99%. The rule beat 71% of versions that picked three new countries every month, but those trade far more and pay far more in costs. Against versions that traded as often as the rule, it beat only 33%.
- **The worst drop was no smaller.** Both lost more than 60% in the 2008 crash, which hit nearly every country at once. The smaller drop was the best thing about the sector rule, and it did not show up here.
- **It started well and then fell behind.** By June 2007, when the sector test begins, the rule had gained 271% against 214% for all 17. From then on it gained 29% against 137%. It last led in January 2011. The good early years beat only 81% of random versions, so they may have been luck too.

**What this says about the sector rule.** It makes a big advantage from riding the strongest unlikely, because that should have shown up here too. It can't rule out a small one. The sector rule grew only 0.4 points a year faster than owning all ten sectors, and the Skeptic worked out that a real edge that small would still do this badly 23% of the time. The practice account keeps running the sector rule, since that was always about whether the system works by itself.

**A mistake in the prices.** Yahoo's history for these funds includes 24 dividends that look false. Most are copies of dividends paid months earlier. Claude found them before running the test, by comparing Yahoo with the returns the fund company reported to US regulators in [2004](https://www.sec.gov/Archives/edgar/data/930667/000119312504189595/dncsr.htm) and [2005](https://www.sec.gov/Archives/edgar/data/930667/000119312505101030/dncsrs.htm), and removed them. For Italy the difference was 14% over five years. With them left in, the rule makes $479 and all 17 make $775, so the answer is the same.

**What the Skeptic found**

It wrote its own version first, without seeing Claude's code or results, and got the same numbers. Then it attacked Claude's version. **[Read its report](skeptic/step8/report.md).**

- **Losing is solid.** It tried 50 versions, owning one to five funds and looking back 3 to 18 months. None beat SPY and 11 beat all 17. No level of trading costs or time of day saved the rule.
- **One version passed the 99% bar, and I don't trust it.** It owns five funds, looks back nine months and ignores the latest month. With 50 tries, luck gives some version a score that high 9% of the time, and since June 2007 this one lost to all 17.
- **Two of the claims on this page were too strong.** An earlier draft said the rule "worked for ten years and then stopped", and that this was simply evidence against the sector rule. Both are now reworded, and so is the part about the dividends.

**Fixed since the report:** it lists 14 ways to break the test that `check_countries.py` missed. The checks now catch all 14, and the saved `attack_results.txt` is from a rerun after that fix. It says NOT FOUND for one README sentence, about the 24 dividends, because that is one I reworded.

**Check it without reading the code**

- Run `check_countries.py`. It includes a four-fund example you can redo on paper, and compares ten of the funds with the returns the fund company reported.
- Break it on purpose: in `countries.py`, change `picks = decide(closes[funds])` to `picks = decide(closes[funds].shift(-21))`, which lets the rule see about a month ahead. `countries.py` will show far better results, and `check_countries.py` should say FAIL. Then change it back.

**What this does not prove**

- It is one stretch of history, and the US did unusually well in it.
- In the early years some of these funds hardly traded, so some opening prices may be old ones.
- Seven of the 17 funds, including Japan and Canada, could not be checked against the fund company's reported returns.
- Taxes are left out. The rule swaps funds about ten times a year, so it would owe them far sooner than someone holding all 17.
