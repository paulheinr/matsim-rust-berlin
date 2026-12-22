"""Effects of the pt delays on the passengers in the runs of phase 4 (travel times, transfers, change of pt mode).

    cd src/main/python && uv run --group analysis python -m iterations.phase4_traffic [--pct 1 10] [--data DIR]

Cases (128 partitions, repetition 1, last iteration), all with the same drawn delays (seed 1):

- noinfo: delays, no requests, everybody follows the plan (norouters-delays); reference: norouters,
- pretrip: delays, routing before the trip (routers-scaling, no-inveh); reference: routers-costs, versions,
- invehicle: as pretrip, and rerouting in the vehicle before a transfer (routers-scaling, inveh); same reference.

Each case is compared with the run without delays that routes the same way, because the routing before the trip changes
the trips also without delays. Trips are paired by trip_id; a pair counts as pt if it is pt in the case or in the
reference.

Trips that are only in the reference are not in these differences: the person of such a trip is still under way at the
end of the simulation (stranded, mostly at a stop without a later departure), and its later trips do not start.
Without them, the travel times of a case look too good, so they are listed on their own.

The files are not in runs-svn but in the gitignored output/cluster/phase4 (rsync from the cluster). Writes summary.md,
and the figures delay_ccdf, delay_by_transfers and pt_mode_shift (for the largest pct), to
jupyter-notebooks/plots/iterations-vs-dsim/phase4/traffic/.
"""
import argparse
import io
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import zstandard  # noqa: E402

from .phase4 import REQUEST_LOGS as DATA  # noqa: E402
from .plots import FULL_WIDTH, MUTED, OUT_DIR, STYLE, TITLE, save  # noqa: E402

ROUTERS = {1: "8x24", 10: "12x24"}
RUN = "{pct}pct_metis-minconn-const_p128_score-on_events-off_traffic-queue_link-fifo{variant}_r1"
RUNS = {"base-noinfo": ("norouters", ""), "noinfo": ("norouters-delays", ""),
        "base-routed": ("routers-costs", "_variant-versions_routers-{routers}"),
        "pretrip": ("routers-scaling", "_variant-no-inveh_routers-{routers}"),
        "invehicle": ("routers-scaling", "_variant-inveh_routers-{routers}")}
REFERENCE = {"noinfo": "base-noinfo", "pretrip": "base-routed", "invehicle": "base-routed"}
# Gray for no information, then the blues of the router configurations in phase4.py (validated there on white,
# the light end against the gray references)
CASES = {"noinfo": {"label": "No information", "color": "#8a8984", "linestyle": (0, (4, 2)), "marker": "D"},
         "pretrip": {"label": "Routing before the trip", "color": "#338ced", "linestyle": "-", "marker": "o"},
         "invehicle": {"label": "+ rerouting in the vehicle", "color": "#0e3d7e", "linestyle": "-", "marker": "s"}}
MODES = {"bus": "Bus", "tram": "Tram", "subway": "U-Bahn", "Suburban Railway": "S-Bahn", "rail": "Regional", "ferry": "Ferry"}


def seconds(times: pd.Series) -> pd.Series:
    """HH:MM:SS (hours may exceed 24) -> seconds."""
    parts = times.str.split(":", expand=True).astype(int)
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def line_modes(schedule: Path) -> dict[str, str]:
    """Transport mode of every transit line. Lines with routes of several modes raise an error."""
    modes: dict[str, set] = {}
    line = None
    with schedule.open("rb") as file:
        for text in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(file), encoding="utf-8"):
            for found in re.finditer(r'<transitLine id="([^"]*)"|<transportMode>([^<]*)', text):
                if found.group(1) is not None:
                    line = found.group(1)
                else:
                    modes.setdefault(line, set()).add(found.group(2))
    if mixed := {k: v for k, v in modes.items() if len(v) > 1}:
        raise ValueError(f"Lines with several modes: {mixed}")
    return {k: v.pop() for k, v in modes.items()}


def load(output: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Trips by trip_id (dep, trav, arr in s; lines = the lines of the pt legs in order, "" without pt) and pt legs."""
    trips = pd.read_csv(output / "output_trips.csv.zst", sep=";", dtype=str,
                        usecols=["person", "trip_number", "trip_id", "dep_time", "trav_time", "main_mode"])
    trips["trip_number"] = trips["trip_number"].astype(int)
    trips["dep"], trips["trav"] = seconds(trips.pop("dep_time")), seconds(trips.pop("trav_time"))
    trips["arr"] = trips["dep"] + trips["trav"]
    legs = pd.read_csv(output / "output_legs.csv.zst", sep=";",
                       dtype={"trip_id": str, "transit_line": str, "distance": float},
                       usecols=["trip_id", "transit_line", "distance"])
    legs = legs[legs["transit_line"].notna()]  # the legs of a trip are in their order in the file
    by_trip = legs.groupby("trip_id", sort=False)["transit_line"]
    trips = trips.set_index("trip_id", verify_integrity=True)
    trips["lines"] = by_trip.agg(" > ".join).reindex(trips.index).fillna("")
    trips["pt_legs"] = by_trip.size().reindex(trips.index).fillna(0).astype(int)
    return trips, legs


def pairs(case: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    """The trips in both runs that are pt in one of them, columns with the suffixes _c and _r, and the differences."""
    both = case.join(reference, how="inner", lsuffix="_c", rsuffix="_r")
    both = both[(both["main_mode_c"] == "pt") | (both["main_mode_r"] == "pt")].copy()
    for column in ("dep", "trav", "arr"):
        both[f"d_{column}"] = both[f"{column}_c"] - both[f"{column}_r"]
    return both


def stranded(case: pd.DataFrame, reference: pd.DataFrame) -> dict:
    """Trips only in the reference, and the first one of each person: the trip on which the person is stranded."""
    lost = reference[~reference.index.isin(case.index)].sort_values(["person", "trip_number"])
    first = lost.drop_duplicates("person")
    return {"lost trips": len(lost), "stranded persons": len(first),
            "of them on a pt trip": int((first["main_mode"] == "pt").sum())}


def table(rows: list[dict]) -> str:
    def cell(x):
        return f"{x:,.2f}" if isinstance(x, (float, np.floating)) else f"{x:,}" if isinstance(x, (int, np.integer)) else str(x)

    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
    return "\n".join(lines + ["| " + " | ".join(cell(v) for v in row.values()) + " |" for row in rows])


def transfers(legs: pd.Series) -> pd.Series:
    return (legs - 1).clip(lower=0)


def travel_time_rows(paired: dict, runs: dict) -> list[dict]:
    rows = []
    for case, p in paired.items():
        d = p["d_trav"]
        rows.append({"case": case, "pt trips": len(p), "mean ref [s]": p["trav_r"].mean(), "mean Δ [s]": d.mean(),
                     "Δ total [h]": d.sum() / 3600, "longer [%]": 100 * (d > 0).mean(), "shorter [%]": 100 * (d < 0).mean(),
                     "≥ 5 min [%]": 100 * (d >= 300).mean(), "≥ 15 min [%]": 100 * (d >= 900).mean(),
                     "≥ 60 min [%]": 100 * (d >= 3600).mean(), "p90 [s]": d.quantile(.9), "p99 [s]": d.quantile(.99),
                     "mean Δ arrival [s]": p["d_arr"].mean(),
                     **stranded(runs[case][0], runs[REFERENCE[case]][0])})
    return rows


def transfer_rows(paired: dict) -> list[dict]:
    rows = []
    for case, p in paired.items():
        c, r = transfers(p["pt_legs_c"]), transfers(p["pt_legs_r"])
        rows.append({"case": case, "transfers per trip, ref": r.mean(), "case ": c.mean(), "more [%]": 100 * (c > r).mean(),
                     "fewer [%]": 100 * (c < r).mean(), "other lines [%]": 100 * (p["lines_c"] != p["lines_r"]).mean(),
                     "pt to walk": int(((p["pt_legs_c"] == 0) & (p["pt_legs_r"] > 0)).sum()),
                     "walk to pt": int(((p["pt_legs_c"] > 0) & (p["pt_legs_r"] == 0)).sum())})
    return rows


def by_transfers(paired: dict) -> pd.DataFrame:
    """Mean Δ travel time in s per case and number of transfers in the reference (pt trips there). Without an error of
    the mean: the trips share the delayed vehicles, and all runs have the same draw of the delays."""
    frames = []
    for case, p in paired.items():
        p = p[p["pt_legs_r"] > 0]
        g = p.groupby(transfers(p["pt_legs_r"]).clip(upper=3))["d_trav"]
        frames.append(pd.DataFrame({"case": case, "trips": g.size(), "mean": g.mean(),
                                    "Δ total [h]": g.sum() / 3600}).rename_axis("transfers").reset_index())
    return pd.concat(frames, ignore_index=True)


def mode_shift(runs: dict, modes: dict) -> pd.DataFrame:
    """Boardings and passenger km per pt mode in the case and its reference, over the trips that both runs have."""
    rows = []
    for case, reference in REFERENCE.items():
        common = runs[case][0].index.intersection(runs[reference][0].index)
        sums = {}
        for name in (case, reference):
            legs = runs[name][1]
            legs = legs[legs["trip_id"].isin(common)]
            mode = legs["transit_line"].map(modes)
            if mode.isna().any():
                raise ValueError(f"{name}: lines that are not in the schedule")
            sums[name] = legs.groupby(mode)["distance"].agg(boardings="size", km=lambda x: x.sum() / 1000)
        for mode, label in MODES.items():
            c, r = sums[case].loc[mode], sums[reference].loc[mode]
            rows.append({"case": case, "mode": label, "boardings ref": int(r["boardings"]),
                         "Δ boardings": int(c["boardings"] - r["boardings"]),
                         "Δ boardings [%]": 100 * (c["boardings"] / r["boardings"] - 1), "km ref": r["km"],
                         "Δ km": c["km"] - r["km"], "Δ km [%]": 100 * (c["km"] / r["km"] - 1)})
    return pd.DataFrame(rows)


def rerouting_rows(runs: dict) -> list[dict]:
    """In-vehicle rerouting against routing before the trip only, both with delays: who gains and who loses."""
    p = pairs(runs["invehicle"][0], runs["pretrip"][0])
    rows = []
    for label, sel in (("all pt trips", p), ("other lines", p[p["lines_c"] != p["lines_r"]]),
                       ("same lines", p[p["lines_c"] == p["lines_r"]])):
        d = sel["d_trav"]
        rows.append({"trips": label, "n": len(sel), "shorter": int((d < 0).sum()), "longer": int((d > 0).sum()),
                     "mean Δ [s]": d.mean(), "median Δ [s]": d.median(), "Δ total [h]": d.sum() / 3600,
                     "gains [h]": d[d < 0].sum() / 3600, "losses [h]": d[d > 0].sum() / 3600})
    return rows


def delay_ccdf(paired: dict) -> plt.Figure:
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(FULL_WIDTH / 2, 2.6))
        x = np.arange(60, 3601, 60)
        for case, style in CASES.items():
            d = np.sort(paired[case]["d_trav"].to_numpy())
            share = 100 * (1 - np.searchsorted(d, x, side="left") / len(d))
            ax.plot(x / 60, share, color=style["color"], linestyle=style["linestyle"], linewidth=1.4, label=style["label"])
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(lambda y, _: f"{y:g}")
        ax.set_xticks([1, 10, 20, 30, 40, 50, 60])
        ax.set_xlim(0, 61)
        ax.set_xlabel("Additional travel time x [min]")
        ax.set_ylabel("PT trips with at least x [%]")
        ax.legend(loc="upper right")
        fig.tight_layout()
    return fig


def delay_by_transfers(data: pd.DataFrame) -> plt.Figure:
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(FULL_WIDTH / 2, 2.6))
        for case, style in CASES.items():
            g = data[data["case"] == case]
            ax.plot(g["transfers"], g["mean"] / 60, color=style["color"], linestyle=style["linestyle"],
                    marker=style["marker"], markersize=4, linewidth=1.4, label=style["label"])
        ax.set_xticks([0, 1, 2, 3], ["0", "1", "2", "3+"])
        ax.set_ylim(bottom=0)
        ax.set_xlabel("Transfers without delays")
        ax.set_ylabel("Mean additional travel time [min]")
        ax.legend(loc="upper left")
        fig.tight_layout()
    return fig


def pt_mode_shift(shift: pd.DataFrame) -> plt.Figure:
    """Without ferries (few boardings) and without noinfo, where nobody can change the line."""
    modes = [m for m in MODES.values() if m != "Ferry"]
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.3), sharex=True, sharey=True)
        for ax, column, title in zip(axes, ("Δ boardings [%]", "Δ km [%]"), ("Boardings", "Passenger km")):
            for i, case in enumerate(("pretrip", "invehicle")):
                g = shift[shift["case"] == case].set_index("mode").loc[modes]
                y = np.arange(len(modes)) + (i - 0.5) * 0.36
                bars = ax.barh(y, g[column], height=0.32, color=CASES[case]["color"], label=CASES[case]["label"])
                ax.bar_label(bars, fmt="%+.1f", padding=2, fontsize=6.5)
            ax.axvline(0, color=MUTED, linewidth=0.8)
            ax.set_yticks(range(len(modes)), modes)
            ax.grid(axis="y", visible=False)
            ax.margins(x=0.18)
            ax.set_title(title, **TITLE)
            ax.set_xlabel("Change against no delays [%]")
        axes[0].invert_yaxis()
        fig.tight_layout()
        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=2)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", default=DATA, type=Path, help="directory with the fetched experiments")
    parser.add_argument("--out", default=OUT_DIR / "phase4/traffic", type=Path)
    parser.add_argument("--pct", default=[1, 10], type=int, nargs="+", choices=sorted(ROUTERS))
    args = parser.parse_args()

    outputs = {(pct, name): args.data / experiment / "runs"
               / RUN.format(pct=pct, variant=variant.format(routers=ROUTERS[pct])) / "output"
               for pct in args.pct for name, (experiment, variant) in RUNS.items()}
    # the schedules of 1 % and 10 % have the same lines
    schedule = args.data / "routers-scaling/runs" / RUN.format(pct=1, variant="_variant-inveh_routers-8x24") / "output"
    modes = line_modes(schedule / "output_transitSchedule.xml.zst")
    with ProcessPoolExecutor(max_workers=5) as pool:
        loaded = dict(zip(outputs, pool.map(load, outputs.values())))

    text = ["# Effects of the pt delays on the passengers", "", "Definitions: iterations/phase4_traffic.py."]
    for pct in args.pct:
        runs = {name: loaded[pct, name] for name in RUNS}
        paired = {case: pairs(runs[case][0], runs[ref][0]) for case, ref in REFERENCE.items()}
        groups, shift = by_transfers(paired), mode_shift(runs, modes)
        for title, rows in (("travel time against the reference", travel_time_rows(paired, runs)),
                            ("transfers and lines against the reference", transfer_rows(paired)),
                            ("Δ travel time [s] by transfers in the reference", groups.to_dict("records")),
                            ("pt modes against the reference", shift.to_dict("records")),
                            ("invehicle against pretrip", rerouting_rows(runs))):
            text += ["", f"## {pct} %: {title}", "", table(rows)]
        if pct == max(args.pct):
            for name, fig in {"delay_ccdf": delay_ccdf(paired), "delay_by_transfers": delay_by_transfers(groups),
                              "pt_mode_shift": pt_mode_shift(shift)}.items():
                save(fig, name, args.out)
                plt.close(fig)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "summary.md").write_text("\n".join(text) + "\n")
    print("\n".join(text))
    print(f"\nWritten to {args.out}")


if __name__ == "__main__":
    main()
