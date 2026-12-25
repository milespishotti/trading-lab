"""The things you are most likely to change live here."""
from pathlib import Path

# Ticker: company name. Add or remove lines to change what gets downloaded.
STOCKS = {
    "SPY": "S&P 500 fund",
    "LMT": "Lockheed Martin",
    "NOC": "Northrop Grumman",
    "RTX": "RTX Corp",
    "RKLB": "Rocket Lab",
    "NVDA": "Nvidia",
    "MSFT": "Microsoft",
    "PLTR": "Palantir",
}

BENCHMARK = "SPY"  # what every other stock is compared with
START = "2016-01-01"

# Rocket Lab joined the market by merging with a shell company that already
# traded. Prices before this date belong to the shell, not to Rocket Lab.
FIRST_REAL_DAY = {"RKLB": "2021-08-25"}

ROOT = Path(__file__).parent
DATA = ROOT / "data"
CHARTS = ROOT / "charts"

# Step 2: the trading rule being tested.
AVERAGE_DAYS = 200  # hold a stock while it closes above its average of this many days
COST = 0.001        # lost on every buy and every sell (0.001 = 0.1%, or $1 per $1,000)

# How far each of these has to fall from its high before backtest.py calls it a crash.
CRASH = {"SPY": 0.10, "NVDA": 0.30}

# Step 4: ride the strongest. The full rule is written out in RULES.md.
SECTORS = {
    "XLK": "Tech",
    "XLE": "Energy",
    "XLV": "Health care",
    "XLF": "Finance",
    "XLI": "Industrials",
    "XLU": "Utilities",
    "XLB": "Materials",
    "XLP": "Everyday goods",
    "XLY": "Consumer spending",
    "ITA": "Defense and aerospace",
}
SECTOR_START = "2006-05-01"      # the month ITA, the youngest of the ten, began
SECTOR_DATA = DATA / "sectors"   # a separate folder, because these go back further
TOP = 3                          # how many funds to own at once
LOOKBACK_MONTHS = 12             # rank them by how much they rose over this many months

# Step 6: buy the dip. The full rule is written out in RULES.md.
DIP_START = "1993-01-01"      # SPY itself began on January 29, 1993
DIP_DATA = DATA / "long"      # a separate folder, because this goes back further still
DOWN_DAYS = 3                 # buy after this many lower closes in a row
HOLD_DAYS = 5                 # sell this many trading days after buying
RANDOM_TRIES = 10_000         # how many random versions to compare the rule with

# Step 7: follow the big jump. The full rule is written out in RULES.md.
JUMP_LIST = ROOT / "sp100_2010.csv"   # the S&P 100 as it stood in January 2010
JUMP_START = "2009-12-01"             # a little early, because a jump is measured from the day before
JUMP_FIRST_BUY = "2010-01-05"         # the open after the first possible signal
JUMP_DATA = DATA / "sp100"            # a separate folder, because it holds about 100 stocks
JUMP = 0.08                           # buy after beating SPY by this much in one day
JUMP_HOLD_DAYS = 42                   # sell this many trading days after buying
PLACES = 10                           # own at most this many at once, each a tenth of the account

# Step 8: ride the strongest countries. The full rule is written out in RULES.md. It uses TOP,
# LOOKBACK_MONTHS and COST from above, because only the funds are different.
COUNTRIES = {
    "EWA": "Australia",
    "EWO": "Austria",
    "EWK": "Belgium",
    "EWC": "Canada",
    "EWQ": "France",
    "EWG": "Germany",
    "EWH": "Hong Kong",
    "EWI": "Italy",
    "EWJ": "Japan",
    "EWM": "Malaysia",
    "EWW": "Mexico",
    "EWN": "Netherlands",
    "EWS": "Singapore",
    "EWP": "Spain",
    "EWD": "Sweden",
    "EWL": "Switzerland",
    "EWU": "United Kingdom",
}
COUNTRY_START = "1996-03-18"         # the first day the 17 funds traded
COUNTRY_DATA = DATA / "countries"    # a separate folder, because these go back further

# Step 5: paper trading, which is practice money only.
SPARE_CASH = 0.01         # keep 1% back, because the opening price is not known in advance
BIGGEST_BUY = 0.40        # refuse to buy more than this share of the account in one order
PRETEND_MONEY = 100_000   # what practice mode pretends to have when there are no Alpaca keys
LOG = ROOT / "log" / "log.csv"
