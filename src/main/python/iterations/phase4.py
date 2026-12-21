"""Figures of phase 4: rust with external pt routers (metis-minconn-const, pt with transit vehicles and global sync).

    cd src/main/python && uv run --group analysis python -m iterations.phase4 [--out DIR] [--data DIR]

All runs: 3 iterations without innovation, queue/FIFO, scoring on, events off, trips written; Δ = 60 s and, unless
said, g = 120 s, early requests with tolerance 60 s and rerouting in the vehicle with the lead Δ + g. The two
repetitions of a setting are pooled: RTR = median of iterations 1-2 of both, band = min-max of these four values.

- rtr_vs_parts_routers (4.A, 4.B): RTR over the partitions 16-128 per router configuration 1x1 (1 % only), 1x24 and
  8x24 (nodes x threads), with delays (routers-scaling, variant inveh); synchronous routing with 1x24 (routers-sync)
  and the runs without routers (norouters) as references. Left out as they say nothing new (the user's choice): 12x24
  (about as fast as 8x24; in the text of the paper), 192 partitions and the variant no-inveh without rerouting in the
  vehicle (4.A'). The values at 128 partitions are labeled in one column; double arrows
  right of it give the factors synchronous -> fastest routers -> no routers.
- rtr_per_hour_routers: the RTR of every simulated hour (3600 s / wall time of the hour) at 10 % and 128 partitions,
  for the lines of rtr_vs_parts_routers (only 10 %, the user's choice). From the hourly lines "#0 of Qsim at HH:00"
  of rank 0 in the Slurm log. In a flat panel below, sharing the x axis, the routing requests sent in every simulated
  hour (by `now` of the request logs, iteration 1; iterations 1 and 2 are identical without innovation). They come
  from one run with routers (routers-scaling inveh, repetition 1, 8x24 if its logs are there, else 12x24): the
  requests depend on the plans and delays, not on the routers (8x24 and 12x24 are identical in every hour,
  synchronous differs by 0.5 % in all). The request logs are not in runs-svn but in the gitignored REQUEST_LOGS
  (--requests); without them the panel is left out.
- rtr_steps (4.D): what each part of the routing costs, one line per pct and partition count (light: 16, dark: 128
  partitions) over the steps, each of which adds to the one before: no routers (norouters), routers with snapshots
  only, requests without versions, requests with versions (all three routers-costs, without delays), and requests with
  versions and delays (routers-scaling, variant inveh). Routers 8x24 at 1 %, 12x24 at 10 %.
- rtr_vs_infodelay (4.C): RTR over the information delay g at 128 partitions (routers-infodelay and, for g = 120,
  routers-scaling inveh), routers 8x24 at both pct (INFODELAY_ROUTERS). The variant g120-lead-g of routers-infodelay
  (lead g instead of Δ + g) is not shown.
"""
import argparse
import re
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
# an ordinal ramp of one hue (validated with the dataviz validator, --ordinal, on white; the light end against the gray
# references ΔE >= 17 for every color vision deficiency). 1x1 exists at 1 % only.
ROUTER_COLORS = {"1x1": "#84b9f3", "1x24": "#338ced", "8x24": "#0e3d7e"}
ROUTER_LABELS = {"1x1": "1 node × 1", "1x24": "1 node × 24", "8x24": "8 nodes × 24", "12x24": "12 nodes × 24"}
# The router configuration of 4.C and 4.D per pct
BEST_ROUTERS = {1: "8x24", 10: "12x24"}
# rtr_vs_infodelay at both pct with the routers of rtr_vs_parts_routers (the user's choice, 2026-12-21; 10 % with 8x24
# over g is the extension of routers-infodelay). Until those runs are fetched, 10 % falls back to BEST_ROUTERS.
INFODELAY_ROUTERS = {1: "8x24", 10: "8x24"}
REFERENCE = {"norouters": {"color": "#8a8984", "linestyle": (0, (4, 2)), "marker": "D",
                           "label": "No within-day routing"},
             "sync": {"color": MUTED, "linestyle": (0, (1, 1.5)), "marker": "v", "label": "Synchronous, 1 node × 24"}}
# Each step adds to the one before
# Lines of rtr_steps: the pct hue, light at 16 and dark at 128 partitions (validated as four categorical colors, all
# pairs; the light ones are below 3:1 against white, so the first and last point of every line are labeled)
STEP_COLORS = {(1, 16): "#6aabf1", (1, 128): "#1757ac", (10, 16): "#2fbd88", (10, 128): "#08704b"}
STEPS = ["No within-day routing", "Snapshots", "Requests", "+ versions", "+ delays"]
PARTS = [16, 64, 128]
# Request logs of the routers (routers/<node>/requests.csv.gz per run), fetched by rsync, not in runs-svn
REQUEST_LOGS = Path(__file__).resolve().parents[4] / "output/cluster/phase4"
# The requests per hour in their own panel of rtr_per_hour_routers: neutral, as context of the RTR lines and not a
# series to compare with them
REQUEST_COLOR = MUTED
# Hourly line of rank 0 in the Slurm log; with routers, srun --label puts "0: " in front
HOUR_LINE = re.compile(r"^(?:\d+: )?(\S+Z)\s+INFO run\{rank=0 iteration=(\d+)\}: .*#0 of Qsim at (\d+):00;")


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
            routed = pick(p, "routers-scaling", "inveh")
            best = routed[(routed["parts"] == last) & routed["routers"].isin(ROUTER_COLORS)]["rtr"].max()
            none = pick(p, "norouters").set_index("parts")["rtr"][last]
            factor(ax, 250, sync, best)
            factor(ax, 250, best, none)
        axes[0].set_ylabel("RTR")
        # Left column: synchronous above no within-day routing; right column: the router configurations. The legend
        # fills column by column, so an empty entry pads the left column to the height of the right one.
        references = [Line2D([], [], color=REFERENCE[k]["color"], linestyle=REFERENCE[k]["linestyle"],
                             marker=REFERENCE[k]["marker"], label=REFERENCE[k]["label"]) for k in ("sync", "norouters")]
        routers = [Line2D([], [], color=c, marker="o", markeredgecolor="white", label=ROUTER_LABELS[r])
                   for r, c in ROUTER_COLORS.items()]
        blank = [Line2D([], [], linestyle="none", label=" ")] * (len(routers) - len(references))
        fig.legend(handles=references + blank + routers, ncols=2, loc="lower center", bbox_to_anchor=(0.5, 1.0),
                   handlelength=2.6)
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


def infodelay_routers(rtr: pd.DataFrame, pct: int) -> str:
    """INFODELAY_ROUTERS[pct] if routers-infodelay has its runs, else BEST_ROUTERS[pct]."""
    routers = INFODELAY_ROUTERS[pct]
    done = rtr[(rtr["experiment"] == "routers-infodelay") & (rtr["pct"] == pct) & (rtr["routers"] == routers)]
    return routers if not done.empty else BEST_ROUTERS[pct]


def infodelay(rtr: pd.DataFrame, pct: int) -> pd.DataFrame:
    p = rtr[(rtr["pct"] == pct) & (rtr["parts"] == 128) & (rtr["routers"] == infodelay_routers(rtr, pct))]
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
                          label=f"{p} %, {ROUTER_LABELS[infodelay_routers(rtr, p)]}") for p in (1, 10)]
        fig.legend(handles=handles, ncols=2, loc="lower center", bbox_to_anchor=(0.5, 1.0))
        fig.tight_layout()
        setting_note(fig, rtr[rtr["experiment"].isin(["routers-infodelay", "routers-scaling"])])
    return fig


def hour_walls(run_dir: Path) -> pd.DataFrame:
    """Wall seconds of every simulated hour of rank 0 (columns iteration, hour, wall) from the Slurm log of a run."""
    rows = [(int(m[2]), int(m[3]), pd.Timestamp(m[1])) for log in run_dir.glob("slurm-*.log")
            for text in log.open(errors="replace") if (m := HOUR_LINE.match(text))]
    df = pd.DataFrame(rows, columns=["iteration", "hour", "time"]).sort_values(["iteration", "hour"])
    following = df.groupby("iteration").shift(-1)
    df["wall"] = (following["time"] - df["time"]).dt.total_seconds()
    # only consecutive hours (the last line of an iteration is 36:00, which has no successor)
    return df[following["hour"] == df["hour"] + 1][["iteration", "hour", "wall"]]


def hourly(runs: pd.DataFrame, pct: int, experiment: str, variant: str = "", routers: str | None = None,
           parts: int = 128) -> pd.DataFrame:
    """RTR per simulated hour of one setting: median and min-max over iterations 1-2 of both repetitions."""
    m = ((runs["experiment"] == experiment) & (runs["pct"] == pct) & (runs["parts"] == parts)
         & (runs["variant"].fillna("") == variant))
    if routers is not None:
        m &= runs["routers"].fillna("") == routers
    if not m.any():
        return pd.DataFrame(columns=["hour", "rtr", "rtr_min", "rtr_max"])
    walls = pd.concat([hour_walls(path) for path in runs.loc[m, "path"]])
    walls = walls[walls["iteration"].isin([1, 2])]
    walls["rtr"] = 3600 / walls["wall"]
    return walls.groupby("hour")["rtr"].agg(rtr="median", rtr_min="min", rtr_max="max").reset_index()


def requests_per_hour(logs: Path, pct: int, parts: int = 128) -> pd.Series:
    """Routing requests per simulated hour (by `now`) in iteration 1 of one run of routers-scaling inveh, empty if no
    request logs are there."""
    for routers in ("8x24", "12x24", "1x24"):
        files = sorted(logs.glob(f"routers-scaling/runs/{pct}pct_*_p{parts}_*_variant-inveh_routers-{routers}_r1"
                                 "/routers/*/requests.csv.gz"))
        if files:
            df = pd.concat([pd.read_csv(f, usecols=["now", "iteration"]) for f in files])
            return (df.loc[df["iteration"] == 1, "now"] // 3600).astype(int).value_counts().sort_index()
    return pd.Series(dtype=int)


def rtr_per_hour_routers(runs: pd.DataFrame, rtr: pd.DataFrame, logs: Path = REQUEST_LOGS) -> plt.Figure:
    pct = 10
    requests = requests_per_hour(logs, pct)
    with plt.rc_context(STYLE):
        if requests.empty:
            fig, ax = plt.subplots(figsize=(FULL_WIDTH / 2, 2.8))
            bottom = ax
        else:
            # the requests in a flat panel below, sharing the x axis, instead of a second y axis over the RTR lines
            fig, (ax, bottom) = plt.subplots(2, 1, sharex=True, figsize=(FULL_WIDTH / 2, 3.3),
                                             gridspec_kw={"height_ratios": [3, 1]})
            bottom.fill_between(requests.index, requests.values, color=REQUEST_COLOR, alpha=0.2, linewidth=0)
            bottom.plot(requests.index, requests.values, color=REQUEST_COLOR, linewidth=1)
            bottom.set_ylim(0, requests.max() * 1.15)
            bottom.yaxis.set_major_locator(FixedLocator([0, 30e3, 60e3]))
            bottom.yaxis.set_major_formatter(lambda y, _: f"{y / 1e3:g}k" if y else "0")
            bottom.set_ylabel("Requests")
        series = [(hourly(runs, pct, "norouters"), REFERENCE["norouters"]["color"],
                   REFERENCE["norouters"]["linestyle"])]
        series += [(hourly(runs, pct, "routers-scaling", "inveh", r), c, "-") for r, c in ROUTER_COLORS.items()]
        series += [(hourly(runs, pct, "routers-sync", "", "1x24"), REFERENCE["sync"]["color"],
                    REFERENCE["sync"]["linestyle"])]
        for g, color, linestyle in series:
            if not g.empty:
                line(ax, g, "hour", color, linestyle=linestyle, marker=None)
        bottom.set_xticks(range(0, 37, 6))
        bottom.set_xlim(0, 36)
        bottom.set_xlabel("Simulated hour")
        rtr_ticks(ax)
        ax.set_ylabel("RTR of the hour")
        # as in rtr_vs_parts_routers: references left, router configurations right
        handles = [Line2D([], [], color=REFERENCE[k]["color"], linestyle=REFERENCE[k]["linestyle"],
                          label=REFERENCE[k]["label"]) for k in ("sync", "norouters")]
        handles += [Line2D([], [], color=c, label=ROUTER_LABELS[r]) for r, c in ROUTER_COLORS.items() if r != "1x1"]
        fig.legend(handles=handles, ncols=2, loc="lower center", bbox_to_anchor=(0.5, 1.0), handlelength=2.6)
        fig.tight_layout()
        fig.align_ylabels([ax, bottom])
        setting_note(fig, rtr[rtr["experiment"].isin(["routers-scaling", "routers-sync", "norouters"])
                              & (rtr["parts"] == 128) & (rtr["pct"] == pct)])
    return fig


def figures(runs: pd.DataFrame, logs: Path = REQUEST_LOGS) -> dict[str, plt.Figure]:
    rtr = summary(runs)
    return {"rtr_vs_parts_routers": rtr_vs_parts_routers(rtr),
            "rtr_per_hour_routers": rtr_per_hour_routers(runs, rtr, logs),
            "rtr_steps": rtr_steps(rtr),
            "rtr_vs_infodelay": rtr_vs_infodelay(rtr)}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", default=DATA_ROOT, help="runs-svn directory with the experiments")
    parser.add_argument("--out", default=OUT_DIR / "phase4", help="directory for the figures")
    parser.add_argument("--requests", default=REQUEST_LOGS, type=Path,
                        help="directory with the fetched request logs of the routers (routers-scaling/runs/...)")
    args = parser.parse_args()

    experiments = [e for e in EXPERIMENTS if (Path(args.data) / e / "runs.csv").exists()]
    if missing := sorted(set(EXPERIMENTS) - set(experiments)):
        raise SystemExit(f"Not fetched: {', '.join(missing)}")
    runs = load_runs(args.data, experiments)
    for column in ("variant", "routers"):
        if column not in runs:
            runs[column] = ""
    for name, fig in figures(runs, args.requests).items():
        for path in save(fig, name, Path(args.out)):
            print(f"Written {path}")
        plt.close(fig)


if __name__ == "__main__":
    main()
