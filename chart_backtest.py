"""Step 2b: draw the rule against buy and hold for SPY and Nvidia."""
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from backtest import run
from chart import BLUE, GRAY, GRID, INK, MUTED, save
from settings import AVERAGE_DAYS, COST, STOCKS


def main():
    fig, axes = plt.subplots(2, 1, figsize=(12, 9))
    fig.subplots_adjust(left=0.07, right=0.88, top=0.82, bottom=0.05, hspace=0.3)
    fig.suptitle(f"What $100 became: the {AVERAGE_DAYS}-day rule vs buy and hold",
                 x=0.03, y=0.975, ha="left", fontsize=17, color=INK, weight="bold")
    for ax, ticker in zip(axes, ["SPY", "NVDA"]):
        followed, held, holding = run(ticker)
        ax.plot(held, color=GRAY, linewidth=1.8, label="Buy and hold")
        ax.plot(followed, color=BLUE, linewidth=1.8, label=f"{AVERAGE_DAYS}-day rule")
        ax.fill_between(holding.index, 0, 1, where=~holding, step="post", color="#f0f0f0",
                        linewidth=0, transform=ax.get_xaxis_transform(), zorder=0)
        for value, name in [(held, "Hold"), (followed, "Rule")]:
            ax.annotate(f"{name} \\${value.iloc[-1]:,.0f}", (value.index[-1], value.iloc[-1]),
                        xytext=(8, 0), textcoords="offset points", va="center", fontsize=11, color=INK)
        ax.set_title(f"{STOCKS[ticker]} ({ticker})", loc="left", fontsize=12, color=INK)
        ax.set_ylim(bottom=0)
        ax.margins(x=0)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.tick_params(colors=MUTED, length=0, labelsize=10)
        ax.yaxis.set_major_formatter("${x:,.0f}")
    fig.text(0.03, 0.915, f"{held.index[0]:%b %d, %Y} to {held.index[-1]:%b %d, %Y}. Dividends included, "
             f"{COST:.1%} cost per trade. Each panel has its own scale. Source: Yahoo Finance.",
             fontsize=11, color=MUTED)
    lines = axes[0].get_legend_handles_labels()[0][::-1]
    fig.legend(handles=[*lines, Patch(color="#e4e4e4", label="Rule is in cash")], loc="upper left",
               bbox_to_anchor=(0.022, 0.907), ncols=3, frameon=False, fontsize=11, labelcolor=INK)
    save(fig, "backtest.png")


if __name__ == "__main__":
    main()
