"""Step 5a: talk to Alpaca's paper trading account. Practice money only."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

# The paper address. Real accounts live at a different one, which appears nowhere in this project.
PAPER = "https://paper-api.alpaca.markets/v2"
PRICES = "https://data.alpaca.markets/v2/stocks/bars"


class Stop(Exception):
    """Something is not right, so do not trade."""


def keys():
    """The two keys, read from outside the code. None if neither has been set."""
    found = [os.environ.get(name, "").strip() for name in ("ALPACA_KEY_ID", "ALPACA_SECRET_KEY")]
    if any(found) and not all(found):
        raise Stop("Only one of the two Alpaca keys is set. Both are needed.")
    if not all(re.fullmatch("[!-~]*", key) for key in found):
        # Python's own error would print the key, so catch a bad paste here instead.
        raise Stop("An Alpaca key has a space or a strange character in it. Copy it again.")
    return found if all(found) else None


def call(method, url, body=None):
    """Send one request. Questions are asked again if the connection fails. Orders never are."""
    key, secret = keys()
    headers = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret, "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body else None
    tries = 3 if method == "GET" else 1
    for attempt in range(1, tries + 1):
        try:
            request = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            said = error.read().decode(errors="replace")[:300]
            if attempt == tries or error.code not in (429, 500, 502, 503, 504):
                hint = " Check that both keys were copied fully and belong to the paper account." * (error.code == 401)
                raise Stop(f"Alpaca answered with error {error.code}: {said}{hint}") from None
        except OSError as error:  # no connection, or no answer in time
            if attempt == tries:
                raise Stop(f"Could not reach Alpaca: {error}") from None
        time.sleep(5 * attempt)


def get(path, **options):
    return call("GET", f"{PAPER}/{path}?{urllib.parse.urlencode(options)}")


def send_order(symbol, side, shares, name):
    """Queue an order for the next market open. Alpaca turns away a second order with the same name."""
    return call("POST", f"{PAPER}/orders", {
        "symbol": symbol, "side": side, "qty": str(shares), "type": "market",
        "time_in_force": "day", "client_order_id": name,
    })


def daily_prices(tickers, start, end, adjustment, feed):
    """Daily prices from Alpaca, as {ticker: [bars]}."""
    options = {"symbols": ",".join(tickers), "timeframe": "1Day", "start": start, "end": end,
               "adjustment": adjustment, "feed": feed, "limit": 10000}
    bars = {}
    while True:
        page = call("GET", f"{PRICES}?{urllib.parse.urlencode(options)}")
        for ticker, more in (page["bars"] or {}).items():
            bars.setdefault(ticker, []).extend(more)
        if not page.get("next_page_token"):
            return bars
        options["page_token"] = page["next_page_token"]
