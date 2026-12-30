"""Step 6: charts for the edge hunt. Run after 5_edge_hunt.py --open-holdout.

Usage:  python3 6_edge_charts.py
"""
import importlib

import matplotlib.pyplot as plt
import pandas as pd

from vollab import index_rules as ir
from vollab.judge import alpha, bar

charts = importlib.import_module("3_charts")
hunt = importlib.import_module("5_edge_hunt")
BLUE, ORANGE, GREY, INK = charts.BLUE, charts.ORANGE, charts.GREY, charts.INK


def scoreboard(old):
    fig, ax = charts.new_chart("13 ideas, one passed the first round",
                               "Strength of evidence (t-stat) for beating the market after costs, older data only")
    fig.subplots_adjust(left=0.27, right=0.95)
    old = old.sort_values("t")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=charts.GRID, linewidth=0.8)
    ax.barh(old.idea, old.t, color=[BLUE if p else "#c4c9cf" for p in old["pass"]], height=0.66)
    for y, t in enumerate(old.t):
        ax.annotate(f"{t:.1f}", (t, y), xytext=(5 if t > 0 else -5, 0), textcoords="offset points",
                    ha="left" if t > 0 else "right", va="center", fontsize=9.5)
    ax.axvline(0, color=GREY, linewidth=1)
    ax.axvline(bar(hunt.TRIES), color=INK, linewidth=1.5)
    ax.annotate(f"Pass mark {bar(hunt.TRIES):.2f}", (bar(hunt.TRIES), 0), xytext=(6, 0), textcoords="offset points",
                va="center", fontweight="bold", fontsize=10)
    ax.tick_params(axis="y", labelcolor=INK)
    ax.set_xlim(-3.2, 4.2)
    fig.savefig(charts.HERE / "figures" / "4_scoreboard.png")


def dip_edge():
    m = hunt.market()
    net, spy = ir.backtest(m, ir.buy_the_dip(m), "next open")
    s = pd.DataFrame({"net": net, "spy": spy}).iloc[252:].dropna()
    split = hunt.LEAGUES["A"][0]
    old, new = s[s.index < split], s[s.index >= split]
    fig, ax = charts.new_chart("Buying dips worked, then mostly faded",
                               "Running total of what dip-buying earned beyond its market exposure, after costs")
    start = 0
    for part, color in ((old, BLUE), (new, ORANGE)):
        a = alpha(part.net, part.spy)
        path = start + (part.net - a["beta"] * part.spy).cumsum() * 100
        ax.plot(path.index, path, color=color, linewidth=2)
        middle = path.index[len(path) // 2]
        ax.annotate(f"{a['alpha'] * 25200:+.1f}% a year (t = {a['t']:.1f})", (middle, 8), ha="center",
                    fontweight="bold", fontsize=10.5)
        start = path.iloc[-1]
    ax.axvline(pd.Timestamp(split), color=GREY, linewidth=1)
    ax.annotate("Data the rule had never seen", (pd.Timestamp(split), 103), xytext=(8, 0),
                textcoords="offset points", color=GREY, fontsize=10)
    ax.set_ylim(-8, 110)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    fig.savefig(charts.HERE / "figures" / "5_dip_buying.png")


if __name__ == "__main__":
    scoreboard(pd.read_csv(hunt.OUT / "edge_hunt_older.csv"))
    dip_edge()
    plt.close("all")
    print("Saved 2 charts to figures/")
