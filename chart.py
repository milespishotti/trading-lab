"""Step 1b: turn the downloaded prices into two pictures in the charts folder."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from settings import BENCHMARK, CHARTS, DATA, STOCKS

BLUE, GRAY, INK, MUTED, GRID = "#257de0", "#9c9c9c", "#191919", "#666666", "#e6e6e6"


def load(column):
    """One column per stock, one row per day."""
    return pd.DataFrame({
        t: pd.read_csv(DATA / f"{t}.csv", index_col="date", parse_dates=True)[column]
        for t in STOCKS
    })


def grid(title, subtitle):
    fig, axes = plt.subplots(2, 4, figsize=(15, 7.4))
    fig.suptitle(title, x=0.03, y=0.975, ha="left", fontsize=17, color=INK, weight="bold")
    fig.text(0.03, 0.905, subtitle, fontsize=11, color=MUTED)
    fig.subplots_adjust(left=0.045, right=0.985, top=0.83, bottom=0.06, hspace=0.36, wspace=0.24)
    for ax in axes.flat:
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.tick_params(colors=MUTED, length=0, labelsize=9)
        ax.yaxis.set_major_formatter("${x:,.0f}")
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=6))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    return fig, list(axes.flat)


def save(fig, name):
    CHARTS.mkdir(exist_ok=True)
    fig.savefig(CHARTS / name, dpi=150, facecolor="white")
    print(f"Saved charts/{name}")


def price_chart():
    close = load("close")
    fig, axes = grid("Daily closing prices", f"Adjusted for stock splits, through "
                     f"{close.index[-1]:%b %d, %Y}. Each panel has its own scale. Source: Yahoo Finance.")
    for ax, ticker in zip(axes, STOCKS):
        prices = close[ticker].dropna()
        ax.plot(prices, color=BLUE, linewidth=1.5)
        ax.set_ylim(bottom=0)
        ax.set_title(f"{STOCKS[ticker]} ({ticker})  ${prices.iloc[-1]:,.2f}",
                     loc="left", fontsize=11, color=INK)
    save(fig, "prices.png")


def growth_chart():
    # adj_close also counts dividends, so this is what an investor really earned.
    prices = load("adj_close").dropna()  # only days when every stock existed
    growth = prices / prices.iloc[0] * 100
    fig, axes = grid(
        f"What $100 became since {growth.index[0]:%b %d, %Y}",
        f"Blue is the stock, gray is the S&P 500 fund (SPY). Dividends included, through "
        f"{growth.index[-1]:%b %d, %Y}. Each panel has its own scale. Source: Yahoo Finance.")
    others = [t for t in STOCKS if t != BENCHMARK]
    for ax, ticker in zip(axes, others):
        ax.plot(growth[BENCHMARK], color=GRAY, linewidth=1.5)
        ax.plot(growth[ticker], color=BLUE, linewidth=1.5)
        ax.set_ylim(bottom=0)
        ax.set_title(f"{STOCKS[ticker]}  \\${growth[ticker].iloc[-1]:,.0f}"
                     f"  vs SPY \\${growth[BENCHMARK].iloc[-1]:,.0f}",
                     loc="left", fontsize=11, color=INK)
    for ax in axes[len(others):]:
        ax.set_visible(False)
    save(fig, "growth.png")


if __name__ == "__main__":
    price_chart()
    growth_chart()
