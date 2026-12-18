"""Figure of phase 2: real-time ratio of rust and DSim over the partitions for each partitioning method.

    cd src/main/python && uv run --group analysis python -m iterations.methods [--out DIR] [--data DIR]

Experiments partitioning (rust), dsim-partitioning-v2 (DSim on metis-minconn-const) and dsim-partitioning (DSim on
the bisection networks), all with pt teleported; rust without global sync. dsim-partitioning-v2 replaces the
metis-minconn-const runs of dsim-partitioning: it replaces ReRoute by SelectExpBeta, so that DSim does not set up its
routers in every replanning. That changes the replanning, not the mobsim, so the RTR of both experiments compare. The
RTR of a setting is the median of iterations 1-2 of both repetitions (3 iterations without replanning; iteration 0
includes the setup). One partition has no partitioning, so its runs (on metis-minconn-const) belong to every method.
Below the figure, a note lists the versions and the configuration of both engines, read from the runs (build_info.json,
params.json, run.env and runs.csv), so it matches the plotted runs; only the node (192 cores, exclusive) is a fact of
the cluster settings.
"""
import argparse
import json
import re
import shlex
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from .load import DATA_ROOT, load_phases, load_runs, setting  # noqa: E402
from .plots import (ENGINES, FULL_WIDTH, MUTED, OUT_DIR, STYLE, TITLE, compact, label_points, log_y,  # noqa: E402
                    parts_axis, pct_label, present, save)

# experiment -> (engine, methods taken from it)
EXPERIMENTS = {"partitioning": ("rust", ["metis-minconn-const", "bisect-x", "bisect-alternating"]),
               "dsim-partitioning-v2": ("dsim", ["metis-minconn-const"]),
               "dsim-partitioning": ("dsim", ["bisect-x", "bisect-alternating"])}
# validated: OKLab distance >= 20.9 (normal vision) and >= 13.9 (protan, deutan, tritan) for all pairs, contrast to
# white >= 3.7. None of them is a pct, phase or engine color of plots.py.
METHODS = {"metis-minconn-const": {"label": "METIS (MinConn, const. weights)", "color": "#3d3c39"},
           "bisect-x": {"label": "Bisection in x", "color": "#b87800"},
           "bisect-alternating": {"label": "Bisection, alternating x/y", "color": "#0f8b8d"}}
UNPARTITIONED = "metis-minconn-const"  # method of the runs with one partition
PCTS = [1, 3, 10]
ITERATIONS = [1, 2]


def load_selected(root: Path = DATA_ROOT) -> pd.DataFrame:
    """The plotted runs: pt teleported, rust without global sync, pct with agents. One row per run with the RTR of
    ITERATIONS as a list (values)."""
    runs = load_runs(root, list(EXPERIMENTS))
    taken = runs.apply(lambda r: r["method"] in EXPERIMENTS[r["experiment"]][1], axis=1)
    runs = runs[taken & (runs["variant"] == "teleported") & ~((runs["engine"] == "rust") & runs["global_sync"])
                & runs["pct"].isin(PCTS)]
    phases = load_phases(runs)
    mobsim = phases[(phases["phase"] == "mobsim") & phases["iteration"].isin(ITERATIONS)]
    # run ids are unique only within an experiment: rust without global sync and DSim share them
    values = mobsim.groupby(["experiment", "run_id"])["rtr"].apply(list).rename("values")
    runs = runs.set_index(["experiment", "run_id"]).join(values).reset_index()
    if not runs["values"].map(len).eq(len(ITERATIONS)).all():
        raise ValueError(f"Runs without iterations {ITERATIONS}")
    return runs


def rtr_by_setting(runs: pd.DataFrame) -> pd.DataFrame:
    """RTR per engine, method, pct and parts: median over ITERATIONS of all repetitions. The runs with one partition
    are added to every method."""
    df = (runs.groupby(["engine", "method", "pct", "parts"])["values"]
          .agg(lambda v: np.median(np.concatenate(list(v)))).rename("rtr").reset_index())
    one = df[(df["method"] == UNPARTITIONED) & (df["parts"] == 1)]
    return pd.concat([df] + [one.assign(method=m) for m in METHODS if m != UNPARTITIONED], ignore_index=True)


def config_note(runs: pd.DataFrame) -> str:
    """Versions and configuration of the plotted runs, one line per experiment and one for all. Raises if the runs of
    an experiment differ in anything but pct, parts, method and repetition."""
    def single(values, what):
        values = set(values)
        if len(values) != 1:
            raise ValueError(f"Plotted runs differ in {what}: {sorted(values)}")
        return values.pop()

    lines = []
    for experiment, (engine, methods) in EXPERIMENTS.items():
        r = runs[runs["experiment"] == experiment]
        params = [json.loads((p / "params.json").read_text()) for p in r["path"]]
        # the config differs only in the pct: berlin-v7.1.1pct.pt.config.yml -> berlin-v7.1.<pct>pct.pt.config.yml
        config = single((re.sub(r"\d+pct", "<pct>pct", Path(p["config"]).name) for p in params), "config")
        args = single((extra_args(p / "run.env") for p in r["path"]), "arguments")
        library = setting(r["path"].iloc[0].parents[1]).split("(", 1)[1].rstrip(")")
        which = "all methods" if set(methods) == set(METHODS) else ", ".join(METHODS[m]["label"] for m in methods)
        lines.append(f"{ENGINES[engine]['label']}, {which} ({experiment}): {library}, {config}, {args}")
    reps = single(runs.groupby(["engine", "method", "pct", "parts"]).size(), "number of repetitions")
    lines.append(f"All: traffic {single(runs['traffic'], 'traffic')}, links {single(runs['link'], 'link')}, "
                 f"scoring {'on' if single(runs['scoring'], 'scoring') else 'off'}, "
                 f"events {'on' if single(runs['events'], 'events') else 'off'}, "
                 f"{single(runs['iterations'], 'iterations')} iterations; RTR: median of iterations "
                 f"{ITERATIONS[0]}-{ITERATIONS[-1]} of {reps} repetitions; one exclusive node with 192 cores per run; "
                 f"1 partition: same runs for all methods")
    # wrapped to the width of the figure (FULL_WIDTH at the font size of rtr_by_method)
    return "\n".join(textwrap.fill(line, width=165, subsequent_indent="    ") for line in lines)


def extra_args(run_env: Path) -> str:
    """EXTRA_ARGS of run.env, shortened: "--set a=1 --set b=2" (rust) -> "--set a=1, b=2",
    "--config:a=1 --config:b=2" (DSim) -> "--config: a=1, b=2". Arguments that differ only in the subpopulation are
    written once, with subpopulation=*."""
    line = re.search(r"^EXTRA_ARGS=\((.*)\)$", run_env.read_text(), re.MULTILINE).group(1)
    args = shlex.split(line)
    if all(a.startswith("--config:") for a in args):
        args = dict.fromkeys(re.sub(r"\[subpopulation=[^]]+]", "[subpopulation=*]", a) for a in args)
        return "--config: " + ", ".join(a.removeprefix("--config:") for a in args)
    if args[::2] and all(a == "--set" for a in args[::2]):
        return "--set " + ", ".join(args[1::2])
    return " ".join(args)


def rtr_by_method(rtr: pd.DataFrame, note: str | None = None) -> plt.Figure:
    """RTR over the partitions, one panel per pct on the same y scale: color = partitioning method, line style and
    marker = engine (as in plots.rtr_vs_parts). The maximum of each engine is marked and labeled. note: text below the
    figure (config_note)."""
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, len(PCTS), figsize=(FULL_WIDTH, 2.8), sharex=True, sharey=True)
        labels = {}
        for i, (ax, pct) in enumerate(zip(axes, PCTS)):
            labels[ax] = []
            for engine, style in present(rtr).items():
                data = rtr[(rtr["engine"] == engine) & (rtr["pct"] == pct)]
                for method, ms in METHODS.items():
                    g = data[data["method"] == method].sort_values("parts")
                    ax.plot(g["parts"], g["rtr"], color=ms["color"], linestyle=style["linestyle"],
                            marker=style["marker"], markeredgecolor="white", markeredgewidth=0.6)
                best = data.loc[data["rtr"].idxmax()]
                color = METHODS[best["method"]]["color"]
                ax.plot(best["parts"], best["rtr"], marker="o", markersize=7, markerfacecolor="none",
                        markeredgecolor=color, markeredgewidth=0.8)
                labels[ax].append((best["parts"], best["rtr"], compact(best["rtr"]), color))
            parts_axis(ax, ticks=[1, 4, 16, 64, 192])
            log_y(ax, minor_grid=False)
            ax.margins(y=0.22)
            ax.set_title(pct_label(pct), loc="left", **TITLE)
            if i == 0:
                ax.set_ylabel("RTR")
        axes[0].set_xlim(right=380)  # room to center the labels of maxima at 192 partitions (x is shared)

        handles = [Line2D([], [], color=s["color"], linewidth=2, label=s["label"]) for s in METHODS.values()]
        handles += [Line2D([], [], color=MUTED, linestyle=s["linestyle"], marker=s["marker"], label=s["label"])
                    for s in present(rtr).values()]
        fig.legend(handles=handles, ncols=len(handles), loc="lower center", bbox_to_anchor=(0.5, 1.0),
                   handlelength=2.6, columnspacing=1.2)
        fig.tight_layout(w_pad=1.5)
        for ax, points in labels.items():
            label_points(ax, points)
        if note:
            fig.text(0.0, 0.0, note, ha="left", va="top", fontsize=5.5, color=MUTED, linespacing=1.5)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=DATA_ROOT, help="runs-svn directory with the experiments")
    parser.add_argument("--out", type=Path, default=OUT_DIR, help="directory for the figure")
    args = parser.parse_args()

    runs = load_selected(args.data)
    fig = rtr_by_method(rtr_by_setting(runs), config_note(runs))
    for path in save(fig, "rtr_by_method", args.out):
        print(f"Written {path}")


if __name__ == "__main__":
    main()
