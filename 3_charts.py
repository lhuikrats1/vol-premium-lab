"""Step 3: draw the three charts in figures/ from the numbers in results/.

Usage:  python3 3_charts.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).parent
BLUE, ORANGE, AQUA, INK, GREY, GRID = "#257de0", "#f47230", "#00b894", "#191919", "#666666", "#e4e4e4"
plt.rcParams.update({"font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": GREY, "text.color": INK,
                     "xtick.color": GREY, "ytick.color": GREY, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.spines.left": False, "axes.axisbelow": True})


def new_chart(title, subtitle):
    fig, ax = plt.subplots(figsize=(9, 5.2), dpi=160)
    fig.subplots_adjust(top=0.82, left=0.09, right=0.86, bottom=0.12)
    fig.text(0.03, 0.945, title, fontsize=15, fontweight="bold")
    fig.text(0.03, 0.89, subtitle, fontsize=10.5, color=GREY)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.tick_params(length=0)
    return fig, ax


def dollars(value, decimals):
    return f"{'-' if value < 0 else ''}${abs(value):.{decimals}f}"


def then_vs_now(table):
    now = table[table.test.str.startswith("PRIMARY")].set_index("costs")["mean"] * 100
    groups = [("Goyal & Saretto draft\n1996 to 2005", 21.9, 4.1),
              ("Your data\nJun 2019 to Oct 2026", now["none (mid)"], now["full spread + fees"])]
    fig, ax = new_chart("An edge that once made 22% a month on paper is mostly gone",
                        "Average monthly return, long cheap-vol straddles and short expensive-vol straddles")
    for i, (_, mid, net) in enumerate(groups):
        for x, value, color in ((i - 0.17, mid, BLUE), (i + 0.17, net, ORANGE)):
            ax.bar(x, value, width=0.31, color=color)
            ax.annotate(f"{value:+.1f}%", (x, value), xytext=(0, 5 if value > 0 else -15),
                        textcoords="offset points", ha="center", fontweight="bold")
    ax.axhline(0, color=GREY, linewidth=1)
    ax.set_xticks([0, 1], [g[0] for g in groups])
    ax.set_ylim(-20, 27)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, ORANGE)]
    ax.legend(handles, ["At mid price", "After paying the spread"], frameon=False, loc="upper right")
    fig.savefig(HERE / "figures" / "1_then_vs_now.png")


def cost_paths(monthly):
    fig, ax = new_chart("How much of the spread you pay decides everything",
                        "Running total of monthly long-short returns, per $1 of premium on each side")
    for col, label, color in (("cost_0pct", "At mid", BLUE), ("cost_50pct", "Pay half\nthe spread", AQUA),
                              ("cost_100pct", "Pay the\nfull spread", ORANGE)):
        path = monthly[col].cumsum()
        ax.plot(path.index, path, color=color, linewidth=2)
        ax.annotate(f"{label}\n{dollars(path.iloc[-1], 1)}", (path.index[-1], path.iloc[-1]), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=10)
    ax.axhline(0, color=GREY, linewidth=1)
    covid = pd.Timestamp("2020-02-21")
    ax.annotate("COVID crash", (covid, monthly.cost_0pct.cumsum()[covid]), xytext=(12, 14),
                textcoords="offset points", color=GREY, fontsize=10)
    ax.set_ylim(-13.5, 4)
    ax.yaxis.set_major_formatter(lambda v, _: dollars(v, 0))
    fig.savefig(HERE / "figures" / "2_cost_paths.png")


def spy_months(spy):
    fig, ax = new_chart("Selling SPY volatility: wins most months, until it doesn't",
                        "Return on one short SPY straddle per month, held to expiry, after costs (% of premium collected)")
    ax.bar(spy.index, spy.net * 100, width=20, color=[BLUE if v > 0 else ORANGE for v in spy.net])
    worst = spy.net.idxmin()
    ax.annotate(f"Feb to Mar 2020: {spy.net[worst] * 100:.0f}%", (worst, spy.net[worst] * 100), xytext=(12, 4),
                textcoords="offset points", fontweight="bold")
    ax.axhline(0, color=GREY, linewidth=1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    fig.savefig(HERE / "figures" / "3_spy_short_straddle.png")


if __name__ == "__main__":
    (HERE / "figures").mkdir(exist_ok=True)
    results = HERE / "results"
    then_vs_now(pd.read_csv(results / "cross_section.csv"))
    cost_paths(pd.read_csv(results / "monthly_returns.csv", index_col="entry", parse_dates=True))
    spy_months(pd.read_csv(results / "spy_short_straddle.csv", index_col="entry", parse_dates=True))
    print("Saved 3 charts to figures/")
