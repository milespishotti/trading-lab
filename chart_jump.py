"""Step 7b: draw the big jump rule against holding SPY and against random stocks."""
import matplotlib.pyplot as plt
import numpy as np

from chart import BLUE, GRAY, GRID, INK, MUTED, save
from jump import first_buy, follow, hold, load, random_versions
from settings import COST, JUMP, JUMP_HOLD_DAYS


def main():
    opens, closes = load()
    first = first_buy(closes)
    rule, trades = follow(opens, closes, first)
    spy = hold(opens, closes, first)
    luck = random_versions(trades["buy"], opens, closes)
    beaten = (luck < rule.iloc[-1]).mean()

    fig, (money, random) = plt.subplots(2, 1, figsize=(12, 11), height_ratios=[3, 2])
    fig.subplots_adjust(left=0.08, right=0.95, top=0.86, bottom=0.07, hspace=0.32)
    fig.suptitle("Follow the big jump: far behind SPY, and no better than luck explains",
                 x=0.03, y=0.98, ha="left", fontsize=17, color=INK, weight="bold")
    fig.text(0.03, 0.94, f"Buy after a stock beats SPY by {JUMP * 100:.0f} points in a day, sell {JUMP_HOLD_DAYS} trading days "
             f"later. {rule.index[0]:%b %Y} to {rule.index[-1]:%b %d, %Y}. Dividends included. Source: Yahoo Finance.",
             fontsize=11, color=MUTED)

    lines = [
        money.plot(spy, color=GRAY, linewidth=1.8, label=f"SPY, buy and hold: \\${spy.iloc[-1]:,.0f}")[0],
        money.plot(rule, color=BLUE, linewidth=1.8, label=f"The rule after {COST:.1%} costs: \\${rule.iloc[-1]:,.0f}")[0],
    ]
    fig.legend(handles=lines, loc="upper left", bbox_to_anchor=(0.022, 0.93), ncols=2, frameon=False,
               fontsize=11, labelcolor=INK)
    money.set_title(r"What \$100 became. Each line up is a doubling.", loc="left", fontsize=12, color=INK)
    money.set_yscale("log", base=2)
    money.set_yticks([100 * 2 ** n for n in range(4)])
    money.set_ylim(75, 1000)
    money.yaxis.set_major_formatter("${x:,.0f}")
    money.margins(x=0)

    top = 400  # a few lucky versions end higher, and are counted in the last bar
    random.hist(np.minimum(luck, top - 1), bins=range(100, top + 1, 10), color=GRAY, rwidth=0.88)
    random.axvline(rule.iloc[-1], color=BLUE, linewidth=2)
    random.text(rule.iloc[-1] + 24, random.get_ylim()[1] * 0.97,
                f"The rule: \\${rule.iloc[-1]:,.0f}\nbeat {beaten:.1%} of them.\nThe bar was 98.75%.",
                color=INK, fontsize=11, va="top")
    random.set_title(f"Where {len(luck):,} versions that bought random stocks on the same days ended, after costs",
                     loc="left", fontsize=12, color=INK)
    random.set_xlabel(r"What \$100 became", color=MUTED)
    random.set_ylabel("Number of random versions", color=MUTED)
    random.set_xlim(100, top)
    random.set_xticks(range(100, top + 1, 50), [f"${x}" for x in range(100, top, 50)] + [f"${top}+"])

    for ax in (money, random):
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(which="both", colors=MUTED, length=0, labelsize=10)
    save(fig, "jump.png")


if __name__ == "__main__":
    main()
