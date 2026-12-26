"""Step 4c: draw what the sector rule and SPY gained or lost in each year."""
import matplotlib.pyplot as plt
import pandas as pd

from chart import BLUE, GRAY, GRID, INK, MUTED, save
from sectors import run
from settings import COST, TOP

WIDTH = 0.38  # of the space each year gets, so a pair of bars leaves a gap before the next
STYLE = {"Rule": (BLUE, -WIDTH / 2), "SPY": (GRAY, WIDTH / 2)}
NAMES = {"Rule": f"The rule (strongest {TOP})", "SPY": "SPY, buy and hold"}


def by_year(values):
    """The gain or loss in each calendar year, worked out the same way as the table in sectors.py."""
    table = pd.DataFrame(values)
    ends = table.groupby(table.index.year).last()
    return ends / ends.shift(1).fillna(100) - 1


def main():
    values, _ = run()
    values = {name: values[name] for name in STYLE}
    start, end = values["Rule"].index[[0, -1]]
    yearly = by_year(values)
    wins = (yearly["Rule"] > yearly["SPY"]).sum()

    fig, ax = plt.subplots(figsize=(12, 7))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.82, bottom=0.07)
    fig.suptitle(f"Ride the strongest sectors: the rule beat SPY in {wins} of {len(yearly)} years",
                 x=0.03, y=0.97, ha="left", fontsize=17, color=INK, weight="bold")
    fig.text(0.03, 0.89, f"{start:%b %d, %Y} to {end:%b %d, %Y}, so the first and last years may be partial. "
             f"Dividends included, {COST:.1%} cost per trade. Source: Yahoo Finance.", fontsize=11, color=MUTED)

    for name, (color, shift) in STYLE.items():
        ax.bar(yearly.index + shift, yearly[name], WIDTH, color=color,
               label=f"{NAMES[name]}: \\$100 became \\${values[name].iloc[-1]:,.0f}")
    fig.legend(loc="upper left", bbox_to_anchor=(0.022, 0.88), ncols=2, frameon=False, fontsize=11, labelcolor=INK)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xticks(yearly.index)
    ax.set_xlim(yearly.index[0] - 0.6, yearly.index[-1] + 0.6)
    ax.yaxis.set_major_formatter(lambda y, _: f"{y:.0%}")

    ax.spines[["top", "right", "left", "bottom"]].set_visible(False)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, length=0, labelsize=10)
    save(fig, "years.png")


if __name__ == "__main__":
    main()
