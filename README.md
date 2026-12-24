# trading-lab

A small project for learning about markets, and about working with an AI agent, using real prices and no real money.

**Step 1 (this one): download real daily stock prices and chart them.**

![Daily closing prices](charts/prices.png)

![What $100 became, compared with the S&P 500](charts/growth.png)

## Run it on Windows

1. Install [Python](https://www.python.org/downloads/) if you don't have it.
2. Open this folder in File Explorer, type `powershell` in the address bar and press Enter.
3. Run these one at a time:

```
py -m pip install -r requirements.txt
py download.py
py chart.py
py check.py
```

If `py` isn't recognized, use `python` instead. Command Prompt (`cmd`) works as well as PowerShell.

The prices land in `data` (they open in Excel) and the pictures in `charts`. Prices are not saved to GitHub because you can download them again at any time.

## What each file does

| File | In plain English |
|---|---|
| `settings.py` | The list of stocks and the start date. This is the one to edit. |
| `download.py` | Asks Yahoo Finance for each stock's daily prices and saves a table per stock. |
| `chart.py` | Reads those tables and draws the two pictures. |
| `check.py` | Looks for signs that the data is wrong. |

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
- We picked these companies already knowing some did very well. The chart does not show that picking stocks like these works. This is called hindsight or survivorship bias, and it will matter in step 2.
- Yahoo's price feed is free and needs no account, but it isn't an official product and could change or stop.
