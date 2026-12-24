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
