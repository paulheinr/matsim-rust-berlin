#!/usr/bin/env python3
"""Share of late stops per line in a simulated run, against the punctuality targets of input/pt-delays.

The runs are 0pct runs of berlin_iterations_v7 with drawn stop delays and events (see input/pt-delays/README.md).
Each stop of a departure is measured as by the source of its target (input/pt-delays/targets.csv): departures from
stops 0..n-2 (BVG) or arrivals at stops 1..n-1 (S-Bahn, regional trains), late if the time is more than
`punctual_max_s` after the original schedule (SCHEDULE, without the arrival shift of berlin_iterations_v7).
Lines without a target of their own are compared with the Σ of their mode, as in `pt_punctuality.py estimate`.

evaluate RUN SCHEDULE
    Writes RUN/calibration.csv (one row per target: measured stops, simulated and target late share) and prints a
    summary per mode, with the shares of late stops above 1, 2, 4 and 6 min.

update RUN SCHEDULE LINES_IN LINES_OUT
    Like evaluate, then writes the next --stop-delay-lines file: p <- min(1, p * target / simulated) for all
    schedule lines of a target. Targets with no late stop keep their p.

Run in the repository root, e.g.:

    uv run --group analysis python src/main/python/scripts/pt_delay_calibration.py evaluate \
        output/pt-delay-calibration/r0-seed1 \
        ../../public-svn/matsim/scenarios/countries/de/berlin/berlin-v7.1/calibrated-1pct/output/berlin-v7.1-1pct.output_transitSchedule.xml.gz
"""

import argparse
import gzip
import io
import re
import sys
from pathlib import Path
from xml.etree.ElementTree import iterparse

import numpy as np
import pandas as pd
import zstandard

sys.path.insert(0, str(Path(__file__).parent))
import pt_punctuality as pp  # noqa: E402

EVENT = re.compile(r'time="([\d.]+)" type="(\w+)"')
ATTR = re.compile(r'(\w+)="([^"]*)"')
STOP_EVENTS = {"VehicleArrivesAtFacility", "VehicleDepartsAtFacility"}
THRESHOLDS_S = [60, 120, 240, 360]


def departure_times(schedule: Path) -> dict[tuple[str, str], float]:
    """(route id, departure id) -> departure time in s."""
    times = {}
    route = None
    with gzip.open(schedule) as f:
        for event, elem in iterparse(f, events=("start", "end")):
            if event == "start":
                if elem.tag == "transitRoute":
                    route = elem.get("id")
                continue
            if elem.tag == "departure":
                times[(route, elem.get("id"))] = pp.seconds(elem.get("departureTime"))
            elif elem.tag == "transitLine":
                elem.clear()
    return times


def stop_events(run: Path) -> pd.DataFrame:
    """One row per stop event of a transit vehicle: vehicle, kind (arrival/departure), time, stop index in the trip, and
    the line, route and departure of the vehicle from TransitDriverStarts."""
    trips = {}
    rows = []
    for file in sorted((run / "output_events").glob("events.*.xml.zst")):
        with open(file, "rb") as f:
            for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"):
                m = EVENT.search(line)
                if not m:
                    continue
                kind = m.group(2)
                if kind == "TransitDriverStarts":
                    a = dict(ATTR.findall(line))
                    trips[a["vehicleId"]] = (a["transitLineId"], a["transitRouteId"], a["departureId"])
                elif kind in STOP_EVENTS:
                    a = dict(ATTR.findall(line))
                    rows.append((a["vehicle"], kind == "VehicleArrivesAtFacility", float(m.group(1))))
    df = pd.DataFrame(rows, columns=["vehicle", "arrival", "time"])
    # events of a vehicle are in time order within one file, but a vehicle moves between partitions
    df = df.sort_values(["vehicle", "time", "arrival"], ascending=[True, True, False], kind="stable")
    df["stop"] = df.groupby(["vehicle", "arrival"]).cumcount()
    trip = pd.DataFrame.from_dict(trips, orient="index", columns=["line_id", "route_id", "departure_id"])
    return df.join(trip, on="vehicle")


def evaluate(run: Path, schedule: Path) -> pd.DataFrame:
    target = pd.read_csv(pp.OUT / "targets.csv")
    routes = pp.schedule_routes(schedule).set_index("route_id")
    times = departure_times(schedule)
    events = stop_events(run)
    missing = events.line_id.isna().sum()
    assert missing == 0, f"{missing} stop events without TransitDriverStarts"

    # assignment of schedule lines to targets, as in pt_punctuality.estimate
    own = {lid: (r.source, r.line) for r in target.dropna(subset=["schedule_line_ids"]).itertuples()
           for lid in r.schedule_line_ids.split()}
    line_mode = routes.groupby("line_id")["mode"].agg(lambda m: m.value_counts().index[0])
    assignment = {lid: own.get(lid) or pp.FALLBACK.get(mode) for lid, mode in line_mode.items()}
    target_of = target.set_index(["source", "line"])

    # scheduled time of each event in the original schedule
    offsets = {rid: (r.arrivals, r.departures_offsets) for rid, r in routes.iterrows()}
    n_stops = events.route_id.map(lambda r: len(offsets[r][0]))
    start = [times[(r, d)] for r, d in zip(events.route_id, events.departure_id)]
    offset = [offsets[r][0 if a else 1][s] for r, a, s in zip(events.route_id, events.arrival, events.stop)]
    events["delay"] = events.time.to_numpy() - np.array(start) - np.array(offset)
    events["n"] = n_stops
    events["key"] = events.line_id.map(assignment)
    events = events.dropna(subset=["key"])
    # per schedule line, so that the lookups are not per event
    line_measured_at = {lid: target_of.loc[k, "measured_at"] for lid, k in assignment.items() if k}
    line_threshold = {lid: target_of.loc[k, "punctual_max_s"] for lid, k in assignment.items() if k}
    measured_at = events.line_id.map(line_measured_at)
    threshold = events.line_id.map(line_threshold)
    measured = np.where(measured_at == "departure", ~events.arrival & (events.stop <= events.n - 2),
                        events.arrival & (events.stop >= 1))
    events = events[measured].assign(threshold=threshold[measured])
    events["late"] = events.delay > events.threshold
    for x in THRESHOLDS_S:
        events[f"late_{x}"] = events.delay > x

    g = events.groupby("key").agg(measured=("late", "size"), late=("late", "sum"),
                                  **{f"late_{x}": (f"late_{x}", "mean") for x in THRESHOLDS_S})
    g.index = pd.MultiIndex.from_tuples(g.index, names=["source", "line"])
    g["simulated"] = g.late / g.measured
    g = g.join(target_of[["mode", "late_share", "measured_at", "punctual_max_s"]])
    g["ratio"] = g.simulated / g.late_share
    g = g.reset_index()
    g.round(5).to_csv(run / "calibration.csv", index=False)

    print(f"{run}: {len(events)} measured stops, {len(g)} targets -> {run / 'calibration.csv'}")
    by = g.groupby("mode").apply(lambda x: pd.Series(dict(
        targets=len(x), measured=x.measured.sum(),
        simulated=x.late.sum() / x.measured.sum(), target=(x.late_share * x.measured).sum() / x.measured.sum(),
        ratio_median=x.ratio.median(), ratio_p10=x.ratio.quantile(0.1), ratio_p90=x.ratio.quantile(0.9),
        **{f"late_{s // 60}min": (x[f"late_{s}"] * x.measured).sum() / x.measured.sum() for s in THRESHOLDS_S})),
        include_groups=False)
    print(by.round(3).to_string())
    return g


def update(run: Path, schedule: Path, lines_in: Path, lines_out: Path) -> None:
    g = evaluate(run, schedule)
    target = pd.read_csv(pp.OUT / "targets.csv")
    routes = pp.schedule_routes(schedule)
    own = {lid: (r.source, r.line) for r in target.dropna(subset=["schedule_line_ids"]).itertuples()
           for lid in r.schedule_line_ids.split()}
    line_mode = routes.groupby("line_id")["mode"].agg(lambda m: m.value_counts().index[0])
    factor = {(r.source, r.line): (r.late_share / r.simulated if r.late > 0 else 1.0) for r in g.itertuples()}
    lines = pd.read_csv(lines_in)
    keys = lines.line_id.map(lambda lid: own.get(lid) or pp.FALLBACK.get(line_mode.get(lid)))
    lines["probability"] = [round(min(1.0, p * factor.get(k, 1.0)), 5) if k else p
                            for p, k in zip(lines.probability, keys)]
    lines.to_csv(lines_out, index=False)
    print(f"-> {lines_out}, {int((lines.probability >= 1).sum())} lines at p = 1")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("evaluate")
    p.add_argument("run", type=Path)
    p.add_argument("schedule", type=Path)
    p = sub.add_parser("update")
    p.add_argument("run", type=Path)
    p.add_argument("schedule", type=Path)
    p.add_argument("lines_in", type=Path)
    p.add_argument("lines_out", type=Path)
    args = parser.parse_args()
    if args.command == "evaluate":
        evaluate(args.run, args.schedule)
    else:
        update(args.run, args.schedule, args.lines_in, args.lines_out)


if __name__ == "__main__":
    main()
