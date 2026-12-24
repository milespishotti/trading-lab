"""Step 5b: follow the sector rule in an Alpaca paper account.

python trade.py          practice: show the orders, send nothing
python trade.py --send   send them, but only if the month's last trading day has just ended
python trade.py --late   with either one: use the last month end, for when that night was missed
"""
import argparse
import csv
import sys
import time

import pandas as pd

import alpaca
from alpaca import Stop
from download import NEW_YORK, fetch, to_table
from sectors import decide
from settings import (BENCHMARK, BIGGEST_BUY, LOG, LOOKBACK_MONTHS, PRETEND_MONEY, SECTORS,
                      SPARE_CASH, TOP)

TICKERS = [BENCHMARK, *SECTORS]
COLUMNS = ["trading_day", "checked_at", "result", "account", "same_money_in_spy", "owns", "orders", "why"]
SETTLE = pd.Timedelta(minutes=20)  # wait this long after the close for final prices


# ---- Which day is it? ----

def trading_days(now):
    """Alpaca's calendar, as each day's opening and closing time. It knows the holidays."""
    days = alpaca.get("calendar", start=f"{now - pd.DateOffset(months=15):%Y-%m-%d}",
                      end=f"{now + pd.Timedelta(days=14):%Y-%m-%d}")
    index = pd.to_datetime([day["date"] for day in days])
    return pd.DataFrame({
        side: pd.to_datetime([f"{day['date']} {day[side]}" for day in days]).tz_localize(NEW_YORK)
        for side in ("open", "close")
    }, index=index)


def last_finished_day(now, calendar):
    if calendar is None:  # no keys, so go by the clock. Holidays show up as days with no prices.
        return (now if now.hour >= 17 else now - pd.Timedelta(days=1)).tz_localize(None).normalize()
    return calendar.index[calendar["close"] + SETTLE <= now][-1]


# ---- Prices ----

def from_yahoo(start, day, now):
    """Three tables: closes with dividends counted, plain closes, and plain opens."""
    tables = {}
    for ticker in TICKERS:
        for attempt in range(3):
            try:
                result = fetch(ticker, start)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(5 * (attempt + 1))
        table = to_table(ticker, result, start, before=f"{day + pd.Timedelta(days=1):%Y-%m-%d}")
        tables[ticker] = table.drop_duplicates("date", keep="last").set_index("date")
        time.sleep(0.5)  # be polite to a free service
    return as_tables(tables, "adj_close", "close", "open")


def from_alpaca(start, day, now):
    # Free accounts cannot see the last 15 minutes, so never ask for them.
    midnight = (day + pd.Timedelta(days=1)).tz_localize(NEW_YORK)
    end = min(now - pd.Timedelta(minutes=16), midnight - pd.Timedelta(seconds=1)).tz_convert("UTC")
    end = f"{end:%Y-%m-%dT%H:%M:%SZ}"
    try:
        grown, plain = [alpaca.daily_prices(TICKERS, start, end, kind, "sip") for kind in ("all", "split")]
    except Stop as problem:
        if "error 403" not in str(problem):
            raise
        # Some free accounts only get prices from one exchange, IEX. They are close, not exact.
        grown, plain = [alpaca.daily_prices(TICKERS, start, end, kind, "iex") for kind in ("all", "split")]
    tables = {}
    for ticker in TICKERS:
        table = pd.DataFrame(plain.get(ticker, []), columns=["t", "o", "c"]).set_index("t")
        table["grown"] = pd.DataFrame(grown.get(ticker, []), columns=["t", "c"]).set_index("t")["c"]
        table.index = pd.to_datetime(table.index, utc=True).tz_convert(NEW_YORK).strftime("%Y-%m-%d")
        tables[ticker] = table
    return as_tables(tables, "grown", "c", "o")


def as_tables(tables, *columns):
    made = [pd.DataFrame({ticker: table[column] for ticker, table in tables.items()}) for column in columns]
    for table in made:
        table.index = pd.to_datetime(table.index)
        table.sort_index(inplace=True)
    return made


def get_prices(start, day, now, have_keys):
    """Yahoo's prices, the ones the rule was tested on, checked against Alpaca's when there are keys."""
    found, notes = {}, []
    for name, source in [("Yahoo", from_yahoo), ("Alpaca", from_alpaca)][:1 + have_keys]:
        try:
            found[name] = source(f"{start:%Y-%m-%d}", day, now)
        except (OSError, KeyError, TypeError, IndexError, ValueError, Stop) as problem:
            notes.append(f"{name} prices were not available ({problem})")
    if not found:
        raise Stop("No prices. " + ". ".join(notes))
    if len(found) == 2:
        compare(found["Yahoo"], found["Alpaca"])
        notes.append("Yahoo and Alpaca prices agree")
    return next(iter(found.values())), notes


def compare(yahoo, other):
    for (name, limit), mine, theirs in zip([("growth", 0.02), ("price", 0.01)], yahoo, other):
        both = mine.index.intersection(theirs.index)
        if both.empty:
            raise Stop("Yahoo and Alpaca have no days in common.")
        first, last = both[0], both[-1]
        gap = mine.loc[last] / theirs.loc[last]
        if name == "growth":
            gap = gap / (mine.loc[first] / theirs.loc[first])
        wrong = gap.index[~((gap - 1).abs() <= limit)]
        if len(wrong):
            raise Stop(f"Yahoo and Alpaca disagree about the {name} of {', '.join(wrong)}, so one of them is wrong.")


def check_prices(prices, day, calendar):
    grown, plain, _ = prices
    if calendar is None:
        if grown.empty or day - grown.index[-1] > pd.Timedelta(days=5):
            raise Stop("The newest prices are more than five days old.")
        day = grown.index[-1]
        expected = grown.index
    else:
        expected = calendar.index[(calendar.index >= grown.index.min()) & (calendar.index <= day)]
    for table in (grown, plain):
        rows = table.reindex(expected.union([day]))
        gaps = rows.isna() | (rows <= 0)
        if gaps.any().any():
            ticker = gaps.any().idxmax()
            raise Stop(f"{ticker} has no price for {gaps.index[gaps[ticker]][-1]:%Y-%m-%d}.")
    return day


# ---- The rule ----

def pick(grown, month_end):
    """The funds to own, using the same decide() that was tested, and how much each fund rose."""
    known = grown.loc[:month_end, list(SECTORS)]
    # decide() ranks a month once the next one has begun, so add an empty first day to the next month.
    next_month = (month_end + pd.offsets.MonthBegin(1)).normalize()
    known = pd.concat([known, pd.DataFrame(index=[next_month], columns=known.columns, dtype=float)])
    shares = decide(known)
    if shares.empty or shares.index[-1] != next_month:
        raise Stop("There is not a full year of prices to rank the funds on.")
    year_ago = month_end.replace(day=1) - pd.DateOffset(months=LOOKBACK_MONTHS - 1)
    rise = known.loc[month_end] / known.loc[known.index < year_ago].iloc[-1] - 1
    chosen = shares.iloc[-1]
    return list(chosen.index[chosen > 0]), rise.sort_values(ascending=False)


# ---- The account ----

def look_at_account(plain):
    """Cash, whole account value at the last close, and shares owned. Stops if anything is odd."""
    account = alpaca.get("account")
    if account["status"] != "ACTIVE" or account["trading_blocked"] or account["account_blocked"]:
        raise Stop(f"Alpaca says the account cannot trade (status {account['status']}).")
    owned = {p["symbol"]: float(p["qty"]) for p in alpaca.get("positions")}
    strange = [symbol for symbol, shares in owned.items() if symbol not in SECTORS or shares < 0]
    if strange:
        raise Stop(f"The account holds {', '.join(strange)}, which the rule never buys. Sell it on Alpaca's site.")
    value = float(account["cash"]) + sum(shares * plain[symbol] for symbol, shares in owned.items())
    equity = float(account["equity"])
    if value <= 0 or abs(equity / value - 1) > 0.05:
        raise Stop(f"Alpaca says the account is worth ${equity:,.0f}, but its shares at the last close "
                   f"come to ${value:,.0f}.")
    return value, owned, float(account["buying_power"])


def plan(value, owned, chosen, plain):
    """Whole-share orders that move the account to a third in each chosen fund. Sells come first."""
    orders = []
    for symbol in SECTORS:
        want = int(value * (1 - SPARE_CASH) / TOP / plain[symbol]) if symbol in chosen else 0
        change = want - int(owned.get(symbol, 0))
        if change:
            orders.append((symbol, "buy" if change > 0 else "sell", abs(change)))
    for symbol, side, shares in orders:
        if side == "buy" and shares * plain[symbol] > BIGGEST_BUY * value:
            raise Stop(f"Buying {shares} {symbol} would use more than {BIGGEST_BUY:.0%} of the account.")
    return sorted(orders, key=lambda order: order[1], reverse=True)


def order_name(day, symbol, side):
    return f"trading-lab-{day:%Y-%m-%d}-{symbol}-{side}"


def orders_since(day):
    found = alpaca.get("orders", status="all", after=f"{day:%Y-%m-%d}T00:00:00Z", limit=500, direction="desc")
    if len(found) == 500:
        raise Stop("The account has 500 recent orders, far more than this rule places.")
    return {order["client_order_id"]: order for order in found}


def check_last_night(orders, day, before, owned):
    """Did the orders lined up the evening before `day` all go through?"""
    placed = {name: order for name, order in orders.items() if name.startswith(f"trading-lab-{before:%Y-%m-%d}-")}
    fix = 'Run it again with "send late" to put it right.'
    unfilled = [f"{o['side']} {o['qty']} {o['symbol']} ({o['status']}, {o['filled_qty']} done)"
                for o in placed.values() if o["status"] != "filled"]
    if unfilled:
        raise Stop(f"These orders did not go through: {', '.join(unfilled)}. {fix}")
    if day.month != before.month and owned and not placed:
        raise Stop(f"No orders were placed after the month ended on {before:%Y-%m-%d}. {fix}")


def send(orders, day, existing, buying_power, plain, row):
    """Send the orders that have not been sent yet, so running twice in one night is harmless."""
    to_send = [order for order in orders if order_name(day, *order[:2]) not in existing]
    cost = sum(shares * plain[symbol] for symbol, side, shares in to_send if side == "buy")
    if cost > buying_power:
        raise Stop(f"The buys cost about ${cost:,.0f}, but Alpaca only allows ${buying_power:,.0f}.")
    sent = []
    for symbol, side, shares in to_send:
        try:
            alpaca.send_order(symbol, side, shares, order_name(day, symbol, side))
        except Stop as problem:
            raise Stop(f"Sent {words(sent)}, then failed to {side} {shares} {symbol}. {problem}") from None
        sent.append((symbol, side, shares))
        row["orders"] = words(sent)  # kept up to date, in case the next one fails
    return sent


# ---- The log ----

def words(orders):
    return ", ".join(f"{side} {shares} {symbol}" for symbol, side, shares in orders) or "nothing"


def read_log():
    if not LOG.exists():
        return []
    with LOG.open(newline="") as file:
        return list(csv.DictReader(file))


def write_log(row):
    rows = read_log()
    same = ("trading_day", "result", "orders", "why")
    if rows and all(rows[-1][column] == str(row.get(column, "")) for column in same):
        return  # the backup run found nothing new
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS)
        if not rows:
            writer.writeheader()
        writer.writerow(row)


def first_order(rows):
    """The first time the log says orders were sent: the day, and what the account was worth."""
    for row in rows:
        if row["orders"] and row["account"]:
            return pd.Timestamp(row["trading_day"]), float(row["account"])
    return None


def same_money_in_spy(began, prices):
    """What the starting money would be worth in SPY, bought at the same open. Dividends are left
    out, because Alpaca's paper account does not pay them either."""
    _, plain, opens = prices
    after = opens.index[opens.index > began[0]]
    return began[1] * plain[BENCHMARK].iloc[-1] / opens[BENCHMARK][after[0]] if len(after) else None


# ---- Putting it together ----

def run(args, now, row):
    have_keys = alpaca.keys() is not None
    if args.send and not have_keys:
        raise Stop("There are no Alpaca keys, so nothing can be sent.")
    calendar = trading_days(now) if have_keys else None
    day = last_finished_day(now, calendar)
    row["trading_day"] = f"{day:%Y-%m-%d}"

    began = first_order(read_log())
    start = (day - pd.DateOffset(months=LOOKBACK_MONTHS + 1)).replace(day=1)
    prices, notes = get_prices(min(start, began[0]) if began else start, day, now, have_keys)
    if calendar is not None and began and began[0] < calendar.index[0]:
        prices_to_check = [table[table.index >= calendar.index[0]] for table in prices]
    else:
        prices_to_check = prices
    day = check_prices(prices_to_check, day, calendar)
    grown, plain = prices[0], prices[1].loc[day]
    print(f"Prices up to {day:%A, %B %d, %Y}. " + ". ".join(notes))

    if have_keys:
        value, owned, buying_power = look_at_account(plain)
        next_day = calendar.index[calendar.index > day][0]
        month_over = next_day.month != day.month
    else:
        print(f"No Alpaca keys found, so this pretends to have ${PRETEND_MONEY:,} and own nothing.")
        value, owned, buying_power, next_day, month_over = PRETEND_MONEY, {}, PRETEND_MONEY, None, False
    row["account"] = f"{value:.2f}"
    row["owns"] = " ".join(f"{symbol}:{shares:g}" for symbol, shares in owned.items())
    print(f"Account: ${value:,.2f}. Owns: {row['owns'] or 'nothing yet'}")
    if began:
        spy = same_money_in_spy(began, prices)
        if spy:
            row["same_money_in_spy"] = f"{spy:.2f}"
            print(f"The same money in SPY since {began[0]:%B %d, %Y}: ${spy:,.2f} (neither counts dividends)")

    if have_keys:
        before = calendar.index[calendar.index < day][-1]
        existing = orders_since(before - pd.Timedelta(days=1))
        others = [o["symbol"] for name, o in existing.items() if not name.startswith("trading-lab-")
                  and o["status"] in ("new", "accepted", "pending_new", "partially_filled", "held")]
        if others:
            raise Stop(f"There is an open order for {', '.join(others)} that this script did not place.")
        if not args.late:
            check_last_night(existing, day, before, owned)

    trading_tonight = month_over or args.late
    if args.send and not trading_tonight:
        row["result"], row["why"] = "nothing to do", f"The month is not over. The next trading day is {next_day:%Y-%m-%d}."
        return
    if args.send and now >= calendar["open"][next_day] - pd.Timedelta(minutes=5):
        raise Stop("The market is open or about to open. Run this after the close.")

    if args.late and not month_over:
        month_end = grown.index[grown.index < day.replace(day=1)][-1]
    else:
        month_end = day
    chosen, rise = pick(grown, month_end)
    print(f"\nHow much each fund rose in the year to {month_end:%B %d, %Y}")
    for symbol, change in rise.items():
        print(f"  {symbol}  {change:>7.1%}  {SECTORS[symbol]}{'  <- own' if symbol in chosen else ''}")

    orders = plan(value, owned, chosen, plain)
    if args.send:
        why = "Rose most in the year to " + f"{month_end:%Y-%m-%d}: " + ", ".join(f"{s} {rise[s]:.1%}" for s in rise.index[:TOP])
        sent = send(orders, day, existing, buying_power, plain, row)
        already = len(orders) - len(sent)
        if not sent:
            row["result"], row["why"] = "nothing to do", "Every order for tonight is already in place."
            return
        row["result"], row["why"] = "orders sent", why
        print(f"\nSENT to the paper account: {words(sent)}" + (f" ({already} were already sent)" if already else ""))
        print(f"They should fill when the market opens on {next_day:%A, %B %d}.")
    else:
        if have_keys and month_over:
            print("\nThe month is over, so tonight's real run would send these orders.")
        elif not args.late:
            print("\nThe month is not over, so a real run would do nothing tonight. If it were, it would:")
        print("\nPRACTICE ONLY, nothing was sent")
        for symbol, side, shares in orders:
            print(f"  {side:4} {shares:>6,} {symbol}  about ${shares * plain[symbol]:>9,.0f}  (${plain[symbol]:,.2f} each)")
        row["result"] = "practice"


def main(arguments=None, now=None):
    parser = argparse.ArgumentParser(description="Follow the sector rule with practice money.")
    parser.add_argument("--send", action="store_true", help="send the orders to the Alpaca paper account")
    parser.add_argument("--late", action="store_true", help="use the last month end, if that night was missed")
    args = parser.parse_args(arguments)
    now = now or pd.Timestamp.now(tz=NEW_YORK)
    row = {"checked_at": f"{now:%Y-%m-%d %H:%M}"}
    try:
        run(args, now, row)
    except Stop as problem:
        row["result"], row["why"] = "stopped", str(problem)
    except Exception as problem:  # a surprise still belongs in the log
        row["result"], row["why"] = "stopped", f"Unexpected problem: {type(problem).__name__}: {problem}"
    if args.send:
        write_log(row)
    if row["result"] == "stopped":
        print(f"\nSTOPPED: {row['why']}")
        return 1
    if row["result"] == "nothing to do":
        print(f"\nNothing to do. {row['why']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
