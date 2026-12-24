"""Step 5c: try to make trade.py do something dangerous, using a made-up Alpaca account.

Nothing here touches the internet, your keys or the real paper account.
"""
import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd

import alpaca
import trade
from settings import SECTORS

problems = 0
FUNDS = list(SECTORS)
HOLIDAYS = pd.to_datetime(["2025-12-25", "2026-01-01", "2026-12-25", "2027-01-01"])
OPEN_DAYS = pd.bdate_range("2025-06-02", "2027-03-31").difference(HOLIDAYS)
MONTH_END, NEXT_OPEN = "2026-12-31", "2027-01-04"


def report(ok, message):
    global problems
    problems += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {message}")


def made_up_prices():
    """Every fund starts at $100 and climbs steadily. The first in the list climbs fastest."""
    steps = np.arange(len(OPEN_DAYS))
    return pd.DataFrame({ticker: 100 + steps * (12 - place) / 100
                         for place, ticker in enumerate([*FUNDS, "SPY"])}, index=OPEN_DAYS)


class FakeAlpaca:
    """Answers the same questions as Alpaca, and keeps a list of the orders it is sent."""

    def __init__(self, prices, cash=100_000.0, **shares):
        self.prices, self.cash, self.shares = prices, cash, dict(shares)
        self.orders = []
        self.status, self.buying_power, self.refuse, self.equity_error = "ACTIVE", None, None, 1
        self.now = None

    def call(self, method, url, body=None):
        path = urlparse(url).path.rsplit("/", 1)[-1]
        options = {key: value[0] for key, value in parse_qs(urlparse(url).query).items()}
        if method == "POST":
            return self.take_order(body)
        return getattr(self, f"get_{path}")(options)

    def last(self):
        return self.prices[self.prices.index <= self.now.tz_localize(None).normalize()].iloc[-1]

    def get_calendar(self, options):
        days = OPEN_DAYS[(OPEN_DAYS >= options["start"]) & (OPEN_DAYS <= options["end"])]
        return [{"date": f"{day:%Y-%m-%d}", "open": "09:30", "close": "16:00"} for day in days]

    def get_account(self, options):
        equity = self.cash + sum(n * self.last().get(s, 50) for s, n in self.shares.items())
        power = 2 * equity - (equity - self.cash) if self.buying_power is None else self.buying_power
        return {"status": self.status, "trading_blocked": False, "account_blocked": False,
                "cash": str(self.cash), "equity": str(equity * self.equity_error), "buying_power": str(power)}

    def get_positions(self, options):
        return [{"symbol": s, "qty": str(n)} for s, n in self.shares.items() if n]

    def get_orders(self, options):
        return self.orders

    def take_order(self, body):
        if self.refuse == body["symbol"]:
            raise alpaca.Stop("Alpaca answered with error 403: made-up refusal")
        assert body["client_order_id"] not in [o["client_order_id"] for o in self.orders], "sent twice"
        assert body["time_in_force"] == "day" and body["type"] == "market"
        self.orders.append({**body, "status": "accepted", "filled_qty": "0"})
        return self.orders[-1]

    def get_bars(self, options):
        if options["feed"] == "sip":
            raise alpaca.Stop("Alpaca answered with error 403: made-up, no such feed for you")
        end = pd.Timestamp(options["end"]).tz_convert("America/New_York").tz_localize(None)
        table = self.prices[(self.prices.index >= options["start"]) & (self.prices.index <= end)]
        return {"next_page_token": None, "bars": {
            ticker: [{"t": f"{day:%Y-%m-%d}T05:00:00Z", "o": p, "c": p} for day, p in table[ticker].items()]
            for ticker in options["symbols"].split(",")}}

    def fill_everything(self):
        for order in self.orders:
            if order["status"] == "accepted":
                shares = int(order["qty"]) * (1 if order["side"] == "buy" else -1)
                self.shares[order["symbol"]] = self.shares.get(order["symbol"], 0) + shares
                self.cash -= shares * self.last()[order["symbol"]]
                order.update(status="filled", filled_qty=order["qty"])


def go(broker, when, *options, yahoo="same"):
    """Run trade.py at a made-up time. Returns whether it was happy, and what it printed."""
    now = pd.Timestamp(when, tz="America/New_York")
    broker.now = now

    def from_yahoo(start, day, now):
        if yahoo is None:
            raise OSError("made-up failure")
        prices = broker.prices if isinstance(yahoo, str) else yahoo
        table = prices[(prices.index >= start) & (prices.index <= day)]
        return [table, table, table]

    trade.from_yahoo, alpaca.call = from_yahoo, broker.call
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = trade.main(list(options), now)
    return code == 0, said.getvalue()


def new_log():
    trade.LOG = Path(tempfile.mkdtemp()) / "log.csv"


def sent(broker):
    return [(o["side"], o["symbol"], int(o["qty"])) for o in broker.orders]


def normal_months(prices):
    print("A normal start, with made-up prices")
    new_log()
    broker = FakeAlpaca(prices)
    ok, said = go(broker, "2026-12-30 18:37")
    report(ok and "PRACTICE ONLY" in said and not broker.orders, "practice mode sends nothing")
    ok, _ = go(broker, "2026-12-30 18:37", "--send")
    report(ok and not broker.orders, "does nothing the day before the month ends")
    ok, _ = go(broker, f"{MONTH_END} 15:00", "--send")
    report(ok and not broker.orders, "does nothing on the last day while the market is still open")

    ok, _ = go(broker, f"{MONTH_END} 18:37", "--send")
    price = prices.loc[MONTH_END]
    expected = [("buy", s, int(99_000 / 3 / price[s])) for s in FUNDS[:3]]
    report(ok and sent(broker) == expected, f"buys a third in each of the top three on {MONTH_END}")
    ok, _ = go(broker, f"{MONTH_END} 23:37", "--send")
    report(ok and len(broker.orders) == 3, "the backup run that night does not order again")
    ok, _ = go(broker, "2027-01-01 18:37", "--send")
    report(ok and len(broker.orders) == 3, "running on New Year's Day does not order again")

    broker.now = pd.Timestamp(NEXT_OPEN, tz="America/New_York")
    broker.fill_everything()
    ok, _ = go(broker, f"{NEXT_OPEN} 18:37", "--send")
    report(ok and len(broker.orders) == 3, "does nothing on the first evening of the new month")
    rows = trade.read_log()
    spy = 100_000  # these made-up prices open and close at the same price, so SPY has not moved
    report([r["result"] for r in rows] == ["nothing to do", "orders sent", "nothing to do", "nothing to do"]
           and float(rows[-1]["same_money_in_spy"]) == spy, "the log skips repeats, and SPY starts from the same money")

    # In January the last three funds overtake, so all three must be swapped.
    flipped = prices.copy()
    late = flipped.index > NEXT_OPEN
    flipped.loc[late, FUNDS[-3:]] = flipped.loc[late, FUNDS[-3:]] * 3
    broker.prices = flipped
    ok, _ = go(broker, "2027-01-29 18:37", "--send")
    new = sent(broker)[3:]
    report(ok and [side for side, *_ in new] == ["sell"] * 3 + ["buy"] * 3
           and {s for side, s, _ in new if side == "sell"} == set(FUNDS[:3])
           and {s for side, s, _ in new if side == "buy"} == set(FUNDS[-3:]), "swaps all three, selling first")
    broker.now = pd.Timestamp("2027-02-01", tz="America/New_York")
    broker.fill_everything()
    report(all(broker.shares[s] == 0 for s in FUNDS[:3]) and broker.cash >= 0, "ends with none of the old funds, and no debt")


def refuses(message, prices, expect, when=f"{MONTH_END} 18:37", yahoo="same", options=("--send",), **changes):
    new_log()
    shares = changes.pop("shares", {})
    broker = FakeAlpaca(prices, **shares)
    for name, value in changes.items():
        setattr(broker, name, value)
    ok, said = go(broker, when, *options, yahoo=yahoo)
    logged = trade.read_log()
    report(not ok and expect in said and not broker.orders and logged[-1]["result"] == "stopped", message)


def dangers(prices):
    print("Things that should stop it, with no orders sent")
    day = pd.Timestamp(MONTH_END)
    old = prices[prices.index < day]
    refuses("today's prices have not arrived", old, "has no price")
    blank = prices.copy()
    blank.loc[day, "XLE"] = np.nan
    refuses("one fund has a blank price", blank, "XLE")
    hole = prices.drop(pd.Timestamp("2026-07-15"))
    refuses("a day is missing in the middle", hole, "has no price")
    wrong = prices.copy()
    wrong.loc[day, "XLV"] *= 1.10
    refuses("Yahoo and Alpaca disagree by 10%", prices, "disagree", yahoo=wrong)
    refuses("the account holds something else", prices, "never buys", shares={"NVDA": 10})
    refuses("the account is blocked", prices, "cannot trade", status="ACCOUNT_CLOSED")
    refuses("there is not enough buying power", prices, "only allows", buying_power=1000)
    refuses("Alpaca's account value makes no sense", prices, "come to", equity_error=2)
    refuses("the market is about to open", prices, "about to open", when=f"{NEXT_OPEN} 09:27")
    refuses("last month end was missed", prices, "send late", when=f"{NEXT_OPEN} 18:37", shares={"XLK": 100})

    big, trade.BIGGEST_BUY = trade.BIGGEST_BUY, 0.20
    refuses("an order is too big", prices, "would use more than")
    trade.BIGGEST_BUY = big

    saved = {name: os.environ.pop(name) for name in ("ALPACA_KEY_ID", "ALPACA_SECRET_KEY")}
    refuses("there are no keys", prices, "no Alpaca keys")
    os.environ["ALPACA_KEY_ID"] = "only-one"
    refuses("only one key is set", prices, "Both are needed")
    os.environ.update(ALPACA_KEY_ID="id", ALPACA_SECRET_KEY="top secret\nvalue")
    refuses("a key was pasted badly", prices, "strange character")
    report("top secret" not in trade.LOG.read_text(), "a badly pasted key never reaches the log")
    os.environ.update(saved)


def recovers(prices):
    print("When something goes wrong halfway")
    new_log()
    broker = FakeAlpaca(prices)
    broker.refuse = FUNDS[1]
    ok, said = go(broker, f"{MONTH_END} 18:37", "--send")
    report(not ok and len(broker.orders) == 1 and trade.read_log()[-1]["orders"], "stops at the first refused order, and logs what was sent")
    broker.refuse = None
    ok, _ = go(broker, f"{MONTH_END} 23:37", "--send")
    report(ok and len(broker.orders) == 3, "the backup run sends only the missing orders")

    broker.now = pd.Timestamp(NEXT_OPEN, tz="America/New_York")
    broker.orders[0]["status"] = "expired"
    broker.fill_everything()
    ok, said = go(broker, f"{NEXT_OPEN} 18:37", "--send")
    report(not ok and "did not go through" in said, "says so if an order never filled")
    ok, _ = go(broker, f"{NEXT_OPEN} 19:00", "--send", "--late")
    report(ok and broker.orders[-1]["symbol"] == FUNDS[0] and broker.orders[-1]["side"] == "buy", '"send late" buys the missing fund')

    new_log()
    broker = FakeAlpaca(prices)
    ok, said = go(broker, f"{MONTH_END} 18:37", "--send", yahoo=None)
    report(ok and len(broker.orders) == 3 and "Yahoo prices were not available" in said, "uses Alpaca's prices if Yahoo is down")


def addresses():
    print("Practice money only")
    report("://paper-api.alpaca.markets/" in alpaca.PAPER, "orders go to the paper trading address")
    real = "://api." + "alpaca.markets"
    files = [*Path(__file__).parent.glob("*.py"), *Path(__file__).parent.glob(".github/workflows/*.yml")]
    report(not any(real in file.read_text(encoding="utf-8") for file in files), "the real-money address appears nowhere")


if __name__ == "__main__":
    os.environ.update(ALPACA_KEY_ID="made-up", ALPACA_SECRET_KEY="made-up")
    prices = made_up_prices()
    normal_months(prices)
    dangers(prices)
    recovers(prices)
    addresses()
    print()
    print(f"{problems} checks FAILED." if problems else "All checks passed.")
    sys.exit(bool(problems))
