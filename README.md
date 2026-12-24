# trading-lab

A small project for learning about markets, and about working with an AI agent, using real prices and no real money.

- **Step 1:** download real daily stock prices and chart them.
- **Step 2:** test one simple trading rule on those prices, which is called a backtest. [Jump to it](#step-2-does-a-simple-rule-beat-doing-nothing).
- **Step 3:** have a second agent, the Skeptic, try to prove that test wrong. [Jump to it](#step-3-the-skeptic).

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
| `skeptic/step2/attack_test.py` | The Skeptic's attacks on our claims. |
| `skeptic/step2/report.md` | What the Skeptic concluded. |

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
- We picked these companies already knowing some did very well. The chart does not show that picking stocks like these works. This is called hindsight or survivorship bias, and it matters in step 2.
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

- We picked these stocks already knowing how they did, so a win on Nvidia or Palantir says little about the next stock.
- It is one rule over one stretch of history, and mostly a rising one.
- Taxes are left out, and selling often usually means paying them sooner. Interest on the cash is left out too, which is slightly unfair to the rule.

## Step 3: the Skeptic

The Skeptic is an agent whose only job is to prove a backtest wrong. **[Read its report on step 2](skeptic/step2/report.md).**

It worked in two jobs, each started fresh with no memory of our conversation:

1. **Blind.** It got the rule in words and the prices, and was told not to open our code or results. It wrote its own backtest.
2. **Attack.** It got our code and our claims, and tried to break each one.

It reports problems and is told not to fix them. Its report describes step 2 as it was when the Skeptic read it.

**Fixed since the report:** the explanation of the 2020 crash, and the two kinds of cheating that `check_backtest.py` missed. So section 8 of `attack_test.py` now says FAIL for every kind of cheating it tries, where the saved `attack_results.txt` still shows two as PASS.

**The blind job was not perfectly blind.** The project's saved notes reached it by accident, and they held our results for SPY, Nvidia and Palantir. Its matches on the other five stocks are the stronger evidence.

**Use it on another rule.** Open this folder in Claude Code and ask: "Use the skeptic agent on my new backtest. The rule is ..., the prices are in `data`, and it should save its work in `skeptic/step4`." To keep the first job blind, give it only the rule and the prices, then ask for the second job separately.

The report describes prices up to December 23, 2026. If you run `download.py` again later, the new days will change the numbers a little and the README comparison in `attack_test.py` will no longer match.
