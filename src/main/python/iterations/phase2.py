"""Figures of phase 2 on the networks chosen for the later runs (metis-minconn-const): rust against DSim per pt model.

    cd src/main/python && uv run --group analysis python -m iterations.phase2 [--out DIR] [--data DIR]

One line per engine; the two repetitions of a setting are pooled (RTR: median of iterations 1-2 of both, phases:
iteration 1 of both, see `load.steady`). The slices:
- pt teleported: rust without global sync (partitioning) and DSim (dsim-partitioning-v2): rtr_no_agents, rtr_vs_parts,
  phase_lines, neighbors_vs_parts; the same with rust with global sync: rtr_no_agents_gsync, rtr_vs_parts_gsync.
- pt with transit vehicles: rust with ScheduleBasedTeleportation and global sync (partitioning, variant schedule),
  DSim with the vehicles on the network (dsim-partitioning-schedule) and, once fetched, QSim with the vehicles on the
  network (qsim-partitioning-schedule; its partitions are threads): rtr_vs_parts_schedule; the same without QSim:
  rtr_vs_parts_schedule_no_qsim and phase_lines_schedule (QSim is not in the phase figure).

dsim-partitioning-v2 replaces the metis-minconn-const runs of dsim-partitioning: ReRoute is replaced by SelectExpBeta
there, so that DSim's replanning is the plan selection only, as in rust.
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .load import DATA_ROOT, load_phases, load_runs, phase_summary, rtr_summary  # noqa: E402
from .partitions import load_neighbors  # noqa: E402
from .plots import OUT_DIR, neighbors_vs_parts, phase_lines, rtr_no_agents, rtr_vs_parts, save  # noqa: E402

METHOD = "metis-minconn-const"
EXPERIMENTS = ["partitioning", "partitioning-schedule-v2", "dsim-partitioning-v2", "dsim-partitioning-schedule",
               "qsim-partitioning-schedule"]
# partitioning-schedule-v2 (matsim-rust 970c8f74, with #372) replaces the schedule runs of partitioning (999fe5ea)
REPLACED = {"partitioning-schedule-v2": "partitioning"}
# engine -> (variant, global_sync); None: any (DSim has no global sync)
SLICES = {
    "teleported": {"rust": ("teleported", False), "dsim": ("teleported", None)},
    "gsync": {"rust": ("teleported", True), "dsim": ("teleported", None)},
    "schedule": {"rust": ("schedule", True), "dsim": ("schedule", None), "qsim": ("schedule", None)},
}
# The legends name the engines only (plots.ENGINES); global sync and the pt model are in the file names and the
# captions
LABELS = {"teleported": None, "gsync": None, "schedule": None}


def pooled(runs: pd.DataFrame) -> pd.DataFrame:
    """Phases of all runs, with the repetitions of a setting as one run."""
    phases = load_phases(runs)
    phases["variant"] = phases["run_id"].str.extract(r"_variant-([a-z]+)")[0]
    phases["run_id"] = phases["run_id"].str.replace(r"_r\d+$", "", regex=True)
    phases["rep"] = 0
    return phases


def select(phases: pd.DataFrame, slice_: dict) -> pd.DataFrame:
    mask = pd.Series(False, index=phases.index)
    for engine, (variant, gsync) in slice_.items():
        m = (phases["engine"] == engine) & (phases["variant"] == variant)
        if gsync is not None:
            m &= phases["global_sync"] == gsync
        mask |= m
    return phases[mask]


def figures(runs: pd.DataFrame) -> dict[str, plt.Figure]:
    phases = pooled(runs)
    for new, old in REPLACED.items():
        if new in set(phases["experiment"]):
            phases = phases[~((phases["experiment"] == old) & (phases["variant"] == "schedule"))]
    tel, gsync, schedule = (select(phases, SLICES[name]) for name in ("teleported", "gsync", "schedule"))
    rtr = rtr_summary(tel)
    keys = set(tel["run_id"])
    tel_runs = runs[runs["run_id"].str.replace(r"_r\d+$", "", regex=True).isin(keys)]
    return {
        "rtr_no_agents": rtr_no_agents(rtr),
        "rtr_vs_parts": rtr_vs_parts(rtr),
        "phase_lines": phase_lines(phase_summary(tel)),
        "neighbors_vs_parts": neighbors_vs_parts(load_neighbors(tel_runs), "neighbors_main_modes", references={}),
        "rtr_no_agents_gsync": rtr_no_agents(rtr_summary(gsync), LABELS["gsync"]),
        "rtr_vs_parts_gsync": rtr_vs_parts(rtr_summary(gsync), LABELS["gsync"]),
        "rtr_vs_parts_schedule": threads_label(rtr_vs_parts(rtr_summary(schedule), LABELS["schedule"], share_y=True), schedule),
        # the same without QSim, which makes the figure crowded
        "rtr_vs_parts_schedule_no_qsim": rtr_vs_parts(rtr_summary(schedule[schedule["engine"] != "qsim"]),
                                                      LABELS["schedule"], share_y=True),
        "phase_lines_schedule": phase_lines(phase_summary(schedule[schedule["engine"] != "qsim"])),
    }


def threads_label(fig: plt.Figure, phases: pd.DataFrame) -> plt.Figure:
    """With QSim in the data, the x axes say that its partitions are threads."""
    if (phases["engine"] == "qsim").any():
        for ax in fig.axes:
            if ax.get_xlabel():
                ax.set_xlabel("Partitions (QSim: threads)")
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", default=DATA_ROOT, help="runs-svn directory with the experiments")
    parser.add_argument("--out", default=OUT_DIR / "phase2" / METHOD, help="directory for the figures")
    args = parser.parse_args()

    experiments = [e for e in EXPERIMENTS if (Path(args.data) / e / "runs.csv").exists()]
    if missing := sorted(set(EXPERIMENTS) - set(experiments)):
        print(f"Not fetched, left out: {', '.join(missing)}")
    runs = load_runs(args.data, experiments)
    runs = runs[runs["method"] == METHOD]
    for name, fig in figures(runs).items():
        for path in save(fig, name, Path(args.out)):
            print(f"Written {path}")
        plt.close(fig)


if __name__ == "__main__":
    main()
