"""Blind re-test of the 200-day average rule, written only from the rule in words.

Run from the folder that contains "data":  python skeptic/step2/blind_test.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

WINDOW = 200
COST = 0.001      # 0.1% of the money traded, on each buy and each sell
START = 100.0


def worst_drop(values):
    """Largest fall from an earlier high, using closing values and the $100 start."""
    v = np.array([START] + list(values))
    return (v / np.maximum.accumulate(v) - 1).min()


def run(df, window=WINDOW, cost=COST, signal="close", dividends=True):
    """Walk forward one day at a time. The decision made at yesterday's close
    is traded at today's open. Money left at the end is valued at the last close."""
    # Same-day factor turns the open into a dividend-adjusted open.
    factor = (df["adj_close"] / df["close"]).to_numpy() if dividends else np.ones(len(df))
    opens = df["open"].to_numpy() * factor
    closes = df["close"].to_numpy() * factor
    sig = df[signal]
    average = sig.rolling(window).mean()
    want = (sig > average).to_numpy()      # above only; equal means cash

    first = window          # row after the first row that has a full average
    cash, shares, trades = START, 0.0, []
    rule_values, hold_values = [], []
    hold_shares = START * (1 - cost) / opens[first]
    for i in range(first, len(df)):
        if want[i - 1] and shares == 0:
            shares, cash = cash * (1 - cost) / opens[i], 0.0
            trades.append((df["date"].iloc[i], "buy"))
        elif not want[i - 1] and shares > 0:
            cash, shares = shares * opens[i] * (1 - cost), 0.0
            trades.append((df["date"].iloc[i], "sell"))
        rule_values.append(cash + shares * closes[i])
        hold_values.append(hold_shares * closes[i])
    return {
        "start": df["date"].iloc[first], "end": df["date"].iloc[-1],
        "rule": rule_values[-1], "hold": hold_values[-1],
        "rule_drop": worst_drop(rule_values), "hold_drop": worst_drop(hold_values),
        "trades": trades, "holding": shares > 0, "values": rule_values,
    }


def hand_example():
    """3-day average, 10% cost, seven days.
    Day 3: close 10, average 10. Equal, so stay in cash. Test starts day 4.
    Day 4: close 12, average 10.67. Above, so buy at day 5's open of 10:
           $100 less 10% = $90 = 9 shares.
    Day 5: close 14, worth $126 (the high).
    Day 6: close 8, average 11.33. Below. Worth $72, a drop of 54/126 = 42.857%.
           Sell at day 7's open of 9: $81 less 10% = $72.90.
    Hold: buys at day 4's open of 10 = 9 shares, worth 9 x 10 = $90 on day 7.
    Second pass: a dividend on day 7 that doubles a holder's money, so prices
    before day 7 are halved in adj_close. Both answers double: $145.80, $180.
    """
    df = pd.DataFrame({
        "date": ["day%d" % d for d in range(1, 8)],
        "open": [10.0, 10, 10, 10, 10, 14, 9],
        "close": [10.0, 10, 10, 12, 14, 8, 10],
    })
    df["adj_close"] = df["close"]
    a = run(df, 3, 0.10)
    df["adj_close"] = df["close"] * np.array([.5] * 6 + [1.0])
    b = run(df, 3, 0.10)
    ok = (np.allclose([a["rule"], a["hold"], b["rule"], b["hold"]], [72.9, 90, 145.8, 180])
          and np.allclose([a["rule_drop"], a["hold_drop"]], [-54 / 126] * 2)
          and a["start"] == "day4"
          and a["trades"] == [("day5", "buy"), ("day7", "sell")] == b["trades"])
    print("Hand-worked example: rule $%.2f (expect 72.90), hold $%.2f (expect 90.00), "
          "worst drop %.3f%% (expect -42.857%%)" % (a["rule"], a["hold"], 100 * a["rule_drop"]))
    print("  with a dividend: rule $%.2f (expect 145.80), hold $%.2f (expect 180.00)"
          % (b["rule"], b["hold"]))
    print("  hand-worked example check: %s" % ("PASS" if ok else "FAIL"))
    return ok


def future_check(df):
    """Scramble every price after a cut-off; results up to it must not move."""
    base = run(df)["values"]
    rng = np.random.default_rng(1)
    for cut in np.linspace(WINDOW + 1, len(df) - 2, 10).astype(int):
        fake = df.copy()
        k = len(df) - cut - 1
        cols = ["open", "close", "adj_close"]
        fake.loc[cut + 1:, cols] = fake.loc[cut + 1:, cols].to_numpy() * rng.uniform(.2, 5, (k, 1))
        n = cut + 1 - WINDOW
        if not np.allclose(base[:n], run(fake)["values"][:n], rtol=1e-12):
            return False
    return True


def data_problems(df):
    px = df[["open", "high", "low", "close", "adj_close"]]
    out = []
    if px.isna().any().any() or (px <= 0).any().any():
        out.append("missing or non-positive prices")
    if not df["date"].is_monotonic_increasing or df["date"].duplicated().any():
        out.append("dates out of order or repeated")
    bad = ((df["high"] < df[["open", "close", "low"]].max(axis=1) * (1 - 1e-6))
           | (df["low"] > df[["open", "close"]].min(axis=1) * (1 + 1e-6)))
    if bad.any():
        out.append("%d rows with open/close outside high/low" % bad.sum())
    gap = pd.to_datetime(df["date"]).diff().dt.days.max()
    if gap > 5:
        out.append("gap of %d days" % gap)
    return out


def main():
    ok = hand_example()
    files = sorted(Path("data").glob("*.csv"))
    if not files:
        raise SystemExit("No CSV files in ./data - run from the folder that contains data")
    data = {f.stem: pd.read_csv(f) for f in files}

    print("\nMain result: signal on close, dividends reinvested, last day valued at the close")
    print("%-5s %-10s %-10s %11s %11s %10s %10s %7s %-7s %s" % (
        "stock", "start", "end", "rule $", "hold $", "rule drop", "hold drop",
        "trades", "at end", "ahead"))
    for name, df in data.items():
        r = run(df)
        print("%-5s %-10s %-10s %11.2f %11.2f %9.1f%% %9.1f%% %7d %-7s %s" % (
            name, r["start"], r["end"], r["rule"], r["hold"], 100 * r["rule_drop"],
            100 * r["hold_drop"], len(r["trades"]), "stock" if r["holding"] else "cash",
            "rule" if r["rule"] > r["hold"] else "hold"))

    print("\nOther fair readings of the words (rule $ / hold $ / trades)")
    print("%-5s %30s %30s" % ("stock", "signal on adj_close", "dividends ignored"))
    for name, df in data.items():
        cells = ["%.2f / %.2f / %d" % (r["rule"], r["hold"], len(r["trades"]))
                 for r in (run(df, signal="adj_close"), run(df, dividends=False))]
        print("%-5s %30s %30s" % (name, *cells))

    print("\nChecks on each file")
    for name, df in data.items():
        print("%-5s future-price check: %s; data: %s" % (
            name, "PASS" if future_check(df) else "FAIL",
            "; ".join(data_problems(df)) or "no problems found"))
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
