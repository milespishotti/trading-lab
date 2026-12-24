"""Step 4b: draw the sector rule against SPY, and which funds it owned."""
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from chart import BLUE, GRAY, GRID, INK, MUTED, save
from sectors import run
from settings import COST, SECTORS, TOP

ORANGE = "#d9622b"
STYLE = {"All ten": (ORANGE, 1.3), "SPY": (GRAY, 1.8), "Rule": (BLUE, 1.8)}
NAMES = {"Rule": f"The rule (strongest {TOP})", "SPY": "SPY, buy and hold", "All ten": "All ten funds equally"}


def main():
    values, picks = run()
    end = values["Rule"].index[-1]
    fig, (money, drop, owned) = plt.subplots(3, 1, figsize=(12, 13), height_ratios=[4, 2.6, 3], sharex=True)
    fig.subplots_adjust(left=0.18, right=0.95, top=0.88, bottom=0.04, hspace=0.2)
    fig.suptitle("Ride the strongest sectors: almost a tie with SPY, with smaller crashes",
                 x=0.03, y=0.98, ha="left", fontsize=17, color=INK, weight="bold")
    fig.text(0.03, 0.945, f"{values['Rule'].index[0]:%b %d, %Y} to {end:%b %d, %Y}. Dividends included, "
             f"{COST:.1%} cost per trade. Source: Yahoo Finance.", fontsize=11, color=MUTED)

    lines = {}
    for name, (color, width) in STYLE.items():
        value = values[name]
        lines[name], = money.plot(value, color=color, linewidth=width,
                                  label=f"{NAMES[name]}: \\${value.iloc[-1]:,.0f}")
        if name != "All ten":  # left out here because it nearly hides behind the other two
            drop.plot(value / value.cummax() - 1, color=color, linewidth=1.2)
    fig.legend(handles=[lines[name] for name in NAMES], loc="upper left", bbox_to_anchor=(0.022, 0.938),
               ncols=3, frameon=False, fontsize=11, labelcolor=INK)
    money.set_title("What $100 became".replace("$", r"\$"), loc="left", fontsize=12, color=INK)
    money.set_ylim(bottom=0)
    money.yaxis.set_major_formatter("${x:,.0f}")
    drop.set_title("How far the rule and SPY were below their own highest points", loc="left", fontsize=12, color=INK)
    drop.set_ylim(top=0)
    drop.yaxis.set_major_formatter(lambda y, _: f"{y:.0%}")

    ends = [*picks.index[1:], end]
    for row, ticker in enumerate(SECTORS):
        spells = [(mdates.date2num(a), (b - a).days) for a, b, own in zip(picks.index, ends, picks[ticker]) if own]
        owned.broken_barh(spells, (row - 0.36, 0.72), color=BLUE, linewidth=0)
    owned.set_title("Which funds the rule owned", loc="left", fontsize=12, color=INK)
    owned.set_yticks(range(len(SECTORS)), [f"{name} ({ticker})" for ticker, name in SECTORS.items()])
    owned.invert_yaxis()

    for ax in (money, drop, owned):
        ax.margins(x=0)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(colors=MUTED, length=0, labelsize=10, labelbottom=True)
    save(fig, "sectors.png")


if __name__ == "__main__":
    main()
