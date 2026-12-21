"""Figures of phase 4: rust with external pt routers (metis-minconn-const, pt with transit vehicles and global sync).

    cd src/main/python && uv run --group analysis python -m iterations.phase4 [--out DIR] [--data DIR]

All runs: 3 iterations without innovation, queue/FIFO, scoring on, events off, trips written; Δ = 60 s and, unless
said, g = 120 s, early requests with tolerance 60 s and rerouting in the vehicle with the lead Δ + g. The two
repetitions of a setting are pooled: RTR = median of iterations 1-2 of both, band = min-max of these four values.

- rtr_vs_parts_routers (4.A, 4.B): RTR over the partitions 16-128 per router configuration 1x24 and 8x24 (nodes x
  threads), with delays (routers-scaling, variant inveh); synchronous routing with 1x24 (routers-sync) and the runs
  without routers (norouters) as references. Left out as they say nothing new (the user's choice): 1x1 (as slow as
  synchronous), 12x24 (about as fast as 8x24; in the text of the paper), 192 partitions and the variant no-inveh
  without rerouting in the vehicle (4.A'). The values at 128 partitions are labeled in one column; double arrows
  right of it give the factors synchronous -> fastest routers -> no routers.
- rtr_steps (4.D): what each part of the routing costs, one line per pct and partition count (light: 16, dark: 128
  partitions) over the steps, each of which adds to the one before: no routers (norouters), routers with snapshots
  only, requests without versions, requests with versions (all three routers-costs, without delays), and requests with
  versions and delays (routers-scaling, variant inveh). Routers 8x24 at 1 %, 12x24 at 10 %.
- rtr_vs_infodelay (4.C): RTR over the information delay g at 128 partitions (routers-infodelay and, for g = 120,
  routers-scaling inveh). The variant g120-lead-g of routers-infodelay (lead g instead of Δ + g) is not shown.
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter  # noqa: E402

from .load import DATA_ROOT, RUN_KEYS, load_phases, load_runs  # noqa: E402
from .plots import (FULL_WIDTH, MUTED, OUT_DIR, PCT_COLORS, STYLE, TEXT, TITLE, compact, label_points, log_y,  # noqa: E402
                    parts_axis, save, setting_note)

EXPERIMENTS = ["routers-scaling", "routers-sync", "routers-infodelay", "routers-costs", "norouters",
               "norouters-delays"]
# Router configurations in rtr_vs_parts_routers (nodes x threads per node), light to dark with the number of threads:
# two steps of an ordinal ramp of one hue (validated with the dataviz validator, --ordinal, on white)
ROUTER_COLORS = {"1x24": "#338ced", "8x24": "#0e3d7e"}
ROUTER_LABELS = {"1x1": "1 thread", "1x24": "1 node × 24", "8x24": "8 nodes × 24", "12x24": "12 nodes × 24"}
# The router configuration of 4.C and 4.D per pct
BEST_ROUTERS = {1: "8x24", 10: "12x24"}
REFERENCE = {"norouters": {"color": "#8a8984", "linestyle": (0, (4, 2)), "marker": "D", "label": "No routers"},
             "sync": {"color": MUTED, "linestyle": (0, (1, 1.5)), "marker": "v", "label": "Synchronous, 1 node × 24"}}
# Each step adds to the one before
# Lines of rtr_steps: the pct hue, light at 16 and dark at 128 partitions (validated as four categorical colors, all
# pairs; the light ones are below 3:1 against white, so the first and last point of every line are labeled)
STEP_COLORS = {(1, 16): "#6aabf1", (1, 128): "#1757ac", (10, 16): "#2fbd88", (10, 128): "#08704b"}
STEPS = ["No routers", "Snapshots", "Requests", "+ versions", "+ delays"]
PARTS = [16, 64, 128]


def summary(runs: pd.DataFrame) -> pd.DataFrame:
    """RTR per setting, the repetitions pooled, with the columns variant and routers ("" if the grid has none)."""
    phases = load_phases(runs)
    extra = runs[["experiment", "run_id", "variant", "routers"]].fillna("")
    phases = phases.merge(extra, on=["experiment", "run_id"])
    phases["run_id"] = phases["run_id"].str.replace(r"_r\d+$", "", regex=True)
    phases["rep"] = 0
    keys = RUN_KEYS + ["variant", "routers"]
    mobsim = phases[(phases["phase"] == "mobsim") & phases["iteration"].isin([1, 2])]
    return mobsim.groupby(keys)["rtr"].agg(rtr="median", rtr_min="min", rtr_max="max").reset_index()


def rtr_ticks(ax):
    """Log y axis with labeled ticks at 1, 2 and 5 of every decade (e.g. 20k)."""
    log_y(ax, minor_grid=False)
    ax.yaxis.set_major_locator(FixedLocator([m * 10 ** e for e in range(1, 7) for m in (1, 2, 5)]))
    ax.yaxis.set_major_formatter(lambda y, _: f"{y / 1e3:g}k" if y >= 1e3 else f"{y:g}")
    ax.yaxis.set_minor_formatter(NullFormatter())


def line(ax, g: pd.DataFrame, x: str, color: str, linestyle="-", marker="o", hollow=False, band=True, **kwargs):
    g = g.sort_values(x)
    if band:
        ax.fill_between(g[x], g["rtr_min"], g["rtr_max"], color=color, alpha=0.15, linewidth=0)
    face = "white" if hollow else color
    ax.plot(g[x], g["rtr"], color=color, linestyle=linestyle, marker=marker, markerfacecolor=face,
            markeredgecolor=color if hollow else "white", markeredgewidth=0.8 if hollow else 0.6, **kwargs)


def pick(rtr: pd.DataFrame, experiment: str, variant: str = "", routers: str | None = None) -> pd.DataFrame:
    m = (rtr["experiment"] == experiment) & (rtr["variant"] == variant)
    if routers is not None:
        m &= rtr["routers"] == routers
    return rtr[m]


def factor(ax, x: float, low: float, high: float):
    """A vertical double arrow from low to high at x, with the factor high / low written to its right."""
    ax.annotate("", (x, high), (x, low), arrowprops=dict(arrowstyle="<->", color=MUTED, linewidth=0.6,
                                                          shrinkA=1, shrinkB=1))
    ax.annotate(f"×{high / low:.1f}", (x, (low * high) ** 0.5), xytext=(3, 0), textcoords="offset points",
                ha="left", va="center", fontsize=6.5, color=TEXT)


def rtr_vs_parts_routers(rtr: pd.DataFrame) -> plt.Figure:
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.6), sharey=True)
        for ax, pct in zip(axes, (1, 10)):
            p = rtr[(rtr["pct"] == pct) & rtr["parts"].isin(PARTS)]
            labels = []
            for routers, color in ROUTER_COLORS.items():
                g = pick(p, "routers-scaling", "inveh", routers)
                if g.empty:
                    continue
                line(ax, g, "parts", color)
                last = g.loc[g["parts"].idxmax()]
                labels.append((last["parts"], last["rtr"], compact(last["rtr"]), color))
            for name, g in (("norouters", pick(p, "norouters")), ("sync", pick(p, "routers-sync", "", "1x24"))):
                s = REFERENCE[name]
                line(ax, g, "parts", s["color"], linestyle=s["linestyle"], marker=s["marker"])
                last = g.loc[g["parts"].idxmax()]
                labels.append((last["parts"], last["rtr"], compact(last["rtr"]), s["color"]))
            parts_axis(ax, ticks=PARTS)
            ax.set_xlim(12, 420)  # room right of 128 for the column of labels and the factors
            rtr_ticks(ax)
            ax.margins(y=0.08)
            ax.set_title(f"{pct} %", loc="left", **TITLE)
            column_labels(ax, labels, "right")
            # The factors at the largest number of partitions: synchronous -> the fastest routers -> no routers
            last = max(PARTS)
            sync = pick(p, "routers-sync", "", "1x24").set_index("parts")["rtr"][last]
            best = max(pick(p, "routers-scaling", "inveh", r).set_index("parts")["rtr"][last] for r in ROUTER_COLORS)
            none = pick(p, "norouters").set_index("parts")["rtr"][last]
            factor(ax, 250, sync, best)
            factor(ax, 250, best, none)
        axes[0].set_ylabel("RTR")
        handles = [Line2D([], [], color=c, marker="o", markeredgecolor="white", label=ROUTER_LABELS[r])
                   for r, c in ROUTER_COLORS.items()]
        handles += [Line2D([], [], color=s["color"], linestyle=s["linestyle"], marker=s["marker"], label=s["label"])
                    for s in REFERENCE.values()]
        fig.legend(handles=handles, ncols=4, loc="lower center", bbox_to_anchor=(0.5, 1.0), handlelength=2.6)
        fig.tight_layout()
        setting_note(fig, rtr[rtr["experiment"].isin(["routers-scaling", "routers-sync", "norouters"])])
    return fig


def steps(rtr: pd.DataFrame, pct: int, parts: int) -> pd.DataFrame:
    """The five steps of rtr_steps for one pct and partition count, with x = position of the step."""
    p = rtr[(rtr["pct"] == pct) & (rtr["parts"] == parts)]
    routers = BEST_ROUTERS[pct]
    frames = [pick(p, "norouters"), pick(p, "routers-costs", "snapshots", routers),
              pick(p, "routers-costs", "no-versions", routers), pick(p, "routers-costs", "versions", routers),
              pick(p, "routers-scaling", "inveh", routers)]
    return pd.concat([f.assign(x=i) for i, f in enumerate(frames)])


def column_labels(ax, points: list[tuple[float, float, str, str]], side: str):
    """Writes the labels of points that share an x value in one column left or right of them, each at the height of its
    point, moved apart vertically where they would overlap. The axis limits must be final."""
    px = ax.figure.dpi / 72  # pixels per point
    height = 13  # points between the centers of two labels
    ys = [ax.transData.transform((x, y))[1] / px for x, y, _, _ in points]
    order = sorted(range(len(points)), key=lambda i: ys[i])
    placed = {}
    for i in order:
        below = max((placed[j] for j in placed), default=None)
        placed[i] = ys[i] if below is None else max(ys[i], below + height)
    # Center the moved group on the points again, so that it does not drift upwards
    shift = (sum(ys) - sum(placed.values())) / len(points)
    dx = -8 if side == "left" else 8
    for i, (x, y, text, color) in enumerate(points):
        ax.annotate(text, (x, y), xytext=(dx, placed[i] + shift - ys[i]), textcoords="offset points",
                    ha="right" if side == "left" else "left", va="center", fontsize=6.5, color=TEXT,
                    bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor=color, linewidth=0.8))


def rtr_steps(rtr: pd.DataFrame) -> plt.Figure:
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(FULL_WIDTH / 2, 3.0))
        first, last = [], []
        for (pct, parts), color in STEP_COLORS.items():
            g = steps(rtr, pct, parts).sort_values("x")
            ax.plot(g["x"], g["rtr"], color=color, marker="o", markeredgecolor="white", markeredgewidth=0.6,
                    label=f"{pct} %, {parts} partitions")
            first.append((g["x"].iloc[0], g["rtr"].iloc[0], compact(g["rtr"].iloc[0]), color))
            last.append((g["x"].iloc[-1], g["rtr"].iloc[-1], compact(g["rtr"].iloc[-1]), color))
        ax.set_xticks(range(len(STEPS)), STEPS, rotation=30, ha="right", rotation_mode="anchor")
        ax.set_xlim(-0.9, len(STEPS) - 0.1)
        ax.grid(axis="x", visible=False)
        rtr_ticks(ax)
        ax.margins(y=0.08)
        ax.set_ylabel("RTR")
        column_labels(ax, first, "left")
        column_labels(ax, last, "right")
        fig.legend(ncols=2, loc="lower center", bbox_to_anchor=(0.5, 1.0))
        fig.tight_layout()
        setting_note(fig, rtr[rtr["experiment"].isin(["norouters", "routers-costs", "routers-scaling"])])
    return fig


def infodelay(rtr: pd.DataFrame, pct: int) -> pd.DataFrame:
    p = rtr[(rtr["pct"] == pct) & (rtr["parts"] == 128) & (rtr["routers"] == BEST_ROUTERS[pct])]
    frames = [pick(p, "routers-infodelay", f"g{g}-inveh").assign(g=g) for g in (0, 300, 600)]
    frames.append(pick(p, "routers-scaling", "inveh").assign(g=120))
    return pd.concat(frames)


def rtr_vs_infodelay(rtr: pd.DataFrame) -> plt.Figure:
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(FULL_WIDTH / 2, 2.6))
        labels = []
        for pct in (1, 10):
            color = PCT_COLORS[pct]
            g = infodelay(rtr, pct)
            line(ax, g, "g", color)
            labels += [(r.g, r.rtr, compact(r.rtr), color) for r in g.itertuples()]
        ax.set_xticks([0, 120, 300, 600])
        ax.set_xlim(-40, 660)
        ax.set_xlabel("Information delay g [s]")
        ax.set_ylabel("RTR")
        rtr_ticks(ax)
        ax.margins(y=0.15)
        label_points(ax, labels)
        handles = [Line2D([], [], color=PCT_COLORS[p], marker="o", markeredgecolor="white",
                          label=f"{p} %, {BEST_ROUTERS[p].replace('x', ' nodes × ')}") for p in (1, 10)]
        fig.legend(handles=handles, ncols=2, loc="lower center", bbox_to_anchor=(0.5, 1.0))
        fig.tight_layout()
        setting_note(fig, rtr[rtr["experiment"].isin(["routers-infodelay", "routers-scaling"])])
    return fig


def figures(runs: pd.DataFrame) -> dict[str, plt.Figure]:
    rtr = summary(runs)
    return {"rtr_vs_parts_routers": rtr_vs_parts_routers(rtr),
            "rtr_steps": rtr_steps(rtr),
            "rtr_vs_infodelay": rtr_vs_infodelay(rtr)}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", default=DATA_ROOT, help="runs-svn directory with the experiments")
    parser.add_argument("--out", default=OUT_DIR / "phase4", help="directory for the figures")
    args = parser.parse_args()

    experiments = [e for e in EXPERIMENTS if (Path(args.data) / e / "runs.csv").exists()]
    if missing := sorted(set(EXPERIMENTS) - set(experiments)):
        raise SystemExit(f"Not fetched: {', '.join(missing)}")
    runs = load_runs(args.data, experiments)
    for column in ("variant", "routers"):
        if column not in runs:
            runs[column] = ""
    for name, fig in figures(runs).items():
        for path in save(fig, name, Path(args.out)):
            print(f"Written {path}")
        plt.close(fig)


if __name__ == "__main__":
    main()
