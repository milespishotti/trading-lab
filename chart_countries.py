"""Step 8b: draw the country rule against all 17 funds, SPY and random picks."""
import matplotlib.pyplot as plt
import numpy as np

from chart import BLUE, GRAY, GRID, INK, MUTED, save
from chart_sectors import ORANGE
from countries import count_swaps, load, random_versions, run
from settings import COST, TOP

STYLE = {"SPY": (GRAY, 1.8), "All 17": (ORANGE, 1.8), "Rule": (BLUE, 1.8)}
NAMES = {"Rule": f"The rule (strongest {TOP})", "All 17": "All 17 funds equally", "SPY": "SPY, buy and hold"}


def main():
    opens, closes = load()
    values, picks = run(opens, closes)
    rule = values["Rule"]
    luck, _ = random_versions(picks, opens, closes, count_swaps(picks))

    fig, (money, drop, random) = plt.subplots(3, 1, figsize=(12, 14), height_ratios=[4, 2.6, 2.6])
    fig.subplots_adjust(left=0.08, right=0.95, top=0.885, bottom=0.055, hspace=0.3)
    fig.suptitle("Ride the strongest countries: worse than owning all 17, and the crashes were no smaller",
                 x=0.03, y=0.98, ha="left", fontsize=16, color=INK, weight="bold")
    fig.text(0.03, 0.95, f"{rule.index[0]:%b %d, %Y} to {rule.index[-1]:%b %d, %Y}. Dividends included, "
             f"{COST:.1%} cost per trade. Source: Yahoo Finance.", fontsize=11, color=MUTED)

    lines = {}
    for name, (color, width) in STYLE.items():
        value = values[name]
        lines[name], = money.plot(value, color=color, linewidth=width,
                                  label=f"{NAMES[name]}: \\${value.iloc[-1]:,.0f}")
        if name != "SPY":
            drop.plot(value / value.cummax() - 1, color=color, linewidth=1.2)
    fig.legend(handles=[lines[name] for name in NAMES], loc="upper left", bbox_to_anchor=(0.022, 0.943),
               ncols=3, frameon=False, fontsize=11, labelcolor=INK)
    money.set_title(r"What \$100 became. Each line up is a doubling.", loc="left", fontsize=12, color=INK)
    money.set_yscale("log", base=2)
    money.set_yticks([100 * 2 ** n for n in range(5)])
    money.set_ylim(75, 2000)
    money.yaxis.set_major_formatter("${x:,.0f}")
    drop.set_title("How far the rule and all 17 were below their own highest points", loc="left", fontsize=12, color=INK)
    drop.set_ylim(top=0)
    drop.yaxis.set_major_formatter(lambda y, _: f"{y:.0%}")
    for ax in (money, drop):
        ax.margins(x=0)

    top = 1500  # a few lucky versions end higher, and are counted in the last bar
    random.hist(np.minimum(luck, top - 1), bins=range(0, top + 1, 50), color=GRAY, rwidth=0.88)
    random.axvline(rule.iloc[-1], color=BLUE, linewidth=2)
    random.text(0.63, 0.95, f"The rule (blue line): \\${rule.iloc[-1]:,.0f}\nbeat {(luck < rule.iloc[-1]).mean():.0%} of them.\n"
                "The bar was 99%.", transform=random.transAxes, color=INK, fontsize=11, va="top")
    random.set_title(f"Where {len(luck):,} versions that picked countries at random, and traded as often, ended",
                     loc="left", fontsize=12, color=INK)
    random.set_xlabel(r"What \$100 became", color=MUTED)
    random.set_ylabel("Number of random versions", color=MUTED)
    random.set_xlim(0, top)
    random.set_xticks(range(0, top + 1, 250), [f"${x:,}" for x in range(0, top, 250)] + [f"${top:,}+"])

    for ax in (money, drop, random):
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(which="both", colors=MUTED, length=0, labelsize=10)
    save(fig, "countries.png")


if __name__ == "__main__":
    main()
