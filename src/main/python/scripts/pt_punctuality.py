#!/usr/bin/env python3
"""Punctuality data of public transport in Berlin and Brandenburg, as targets for the exogenous pt delays.

Sources and definitions are in input/pt-delays/README.md. Two steps:

extract PDF_DIR
    Reads the monthly punctuality per line from the PDFs in PDF_DIR with `pdftotext -layout` and writes them to
    input/pt-delays/raw/:
    - bvg-monthly.csv from S19-21316.pdf, Anlage 1 (BVG, U-Bahn, tram and bus, 2024),
    - vbb-regio-monthly.csv from Pkt_2025-12.pdf (VBB, RE, RB and FEX, 2025).
    The S-Bahn values (raw/vbb-sbahn-monthly.csv) come from the VBB website, see the README.

targets SCHEDULE
    Combines the raw files into input/pt-delays/punctuality.csv (one row per line, year and month), computes the target
    per line (input/pt-delays/targets.csv: share of late stops above the threshold of the source, mean over the months
    of the chosen year) and matches the lines to the transit lines of SCHEDULE (output_transitSchedule.xml.gz) by the
    part of the line id before "---". Prints the lines that do not match in either direction.

estimate SCHEDULE [--mean S | --mode-means CSV] [--arrival-shift S] [--recovery]
    Start values of the probability p_L that a departure of line L is delayed (model D01: one delay per delayed
    departure, at a stop H drawn uniformly from 1..n-1, exponential with mean --mean), so that the expected share of
    late stops matches the target. With --mode-means (columns mode, mean_s, e.g. input/pt-delays/mean-by-mode-tail.csv),
    each target takes the mean of its mode instead, and stop-delay-lines.csv gets the column `mean`. p_L is capped at 1. It follows the time rules of matsim-rust: the arrival offsets are moved
    --arrival-shift earlier (as --pt-arrival-shift of berlin_iterations_v7), the travel time between stops is kept, and
    a late vehicle halts as long as scheduled (transit.delay_recovery None, the default), or with --recovery departs at
    max(scheduled departure, arrival) (AtStops), so that its halts absorb the delay.
    Lines without a target of their own get the target of their mode (Σ of the source), ferries none. Writes
    input/pt-delays/estimate.csv (one row per target) and input/pt-delays/stop-delay-lines.csv (one row per transit
    line of the schedule: line_id, probability[, mean]; the input of --stop-delay-lines).

Run in the repository root, e.g.:

    uv run --group analysis python src/main/python/scripts/pt_punctuality.py extract \
        "$HOME/Nextcloud/Ablage/3Papers/MATSim Rust Real-Time PT Routing"
    uv run --group analysis python src/main/python/scripts/pt_punctuality.py targets \
        ../../public-svn/matsim/scenarios/countries/de/berlin/berlin-v7.1/calibrated-1pct/output/berlin-v7.1-1pct.output_transitSchedule.xml.gz
"""

import argparse
import gzip
import re
import subprocess
import sys
from pathlib import Path
from xml.etree.ElementTree import iterparse

import numpy as np
import pandas as pd

OUT = Path("input/pt-delays")
RAW = OUT / "raw"

NUMBER = re.compile(r"\d{1,3},\d{1,2}(?=\s*%?)")


def pdf_text(path: Path) -> list[str]:
    return subprocess.run(
        ["pdftotext", "-layout", str(path), "-"], check=True, capture_output=True, text=True
    ).stdout.splitlines()


def column_values(line: str, columns: list[int], first_value: int) -> list[float | None]:
    """The numbers of a table row after position `first_value`, each assigned to the column whose position is closest
    to the number's end. Empty cells (months without service) stay None."""
    values: list[float | None] = [None] * len(columns)
    for m in NUMBER.finditer(line, first_value):
        end = m.end()
        i = min(range(len(columns)), key=lambda c: abs(columns[c] - end))
        if values[i] is not None:
            raise ValueError(f"two values in column {i}: {line!r}")
        values[i] = float(m.group(0).replace(",", "."))
    return values


def extract_bvg(pdf: Path) -> pd.DataFrame:
    """Anlage 1 of S19-21316: punctuality in % per BVG line and month of 2024."""
    lines = pdf_text(pdf)
    start = next(i for i, l in enumerate(lines) if "Anlage 1: Pünktlichkeitsquoten" in l)
    end = next(i for i, l in enumerate(lines) if "Anlage 2:" in l and i > start)
    rows = []
    columns = None
    for l in lines[start:end]:
        m = re.match(r"\s*(Σ [\w-]+|[A-Z]?\d+[A-Z]?)\s{2,}", l)
        if not m:
            continue
        nums = list(NUMBER.finditer(l, m.end(1)))
        if len(nums) == 12:
            # data rows are aligned among themselves (not with the month labels): a full row gives the columns for
            # the rows with empty cells that follow it on the same page
            columns = [n.end() for n in nums]
        elif not nums or columns is None:
            continue
        values = column_values(l, columns, m.end(1))
        name = m.group(1)
        for month, v in enumerate(values, start=1):
            if v is not None:
                rows.append((name, 2024, month, v))
    df = pd.DataFrame(rows, columns=["line", "year", "month", "punctuality_pct"])
    df["mode"] = df["line"].map(bvg_mode)
    return df


def bvg_mode(line: str) -> str:
    if line.startswith("Σ"):
        return {"Σ U-Bahn": "subway", "Σ Tram": "tram"}.get(line, "bus")
    if line.startswith("U"):
        return "subway"
    if line in TRAM_LINES:
        return "tram"
    return "bus"


# BVG tram lines in 2024 (all other lines but U are buses, also the metro buses M11, M19, M21, ...)
TRAM_LINES = {"M1", "M2", "M4", "M5", "M6", "M8", "M10", "M13", "M17"} | {
    "12", "16", "18", "21", "27", "37", "50", "60", "61", "62", "63", "67", "68"}


def extract_regio(pdf: Path) -> pd.DataFrame:
    """Pkt_2025-12: punctuality in % per regional line (RE, RB, FEX) and month of 2025."""
    lines = pdf_text(pdf)
    header = next(l for l in lines if re.match(r"\s*Linie\s+01\s", l))
    columns = [m.end() + 10 for m in re.finditer(r"\b(0[1-9]|1[0-2])\b", header)]
    rows = []
    for l in lines:
        m = re.match(r"\s*((?:RE|RB|FEX)\d*|Gesamtergebnis)\s{2,}", l)
        if not m:
            continue
        nums = list(NUMBER.finditer(l, m.end(1)))
        # the last number is the annual result ("2025 Ergebnis"), not a month
        annual = nums[-1]
        values = column_values(l[: annual.start()], columns, m.end(1))
        name = "Σ Regio" if m.group(1) == "Gesamtergebnis" else m.group(1)
        for month, v in enumerate(values, start=1):
            if v is not None:
                rows.append((name, 2025, month, v))
        rows.append((name, 2025, 0, float(annual.group(0).replace(",", "."))))
    df = pd.DataFrame(rows, columns=["line", "year", "month", "punctuality_pct"])
    df["mode"] = "regio"
    return df


def extract(pdf_dir: Path) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    bvg = extract_bvg(pdf_dir / "S19-21316.pdf")
    bvg.to_csv(RAW / "bvg-monthly.csv", index=False)
    print(f"BVG: {bvg.line.nunique()} lines, {len(bvg)} values -> {RAW / 'bvg-monthly.csv'}")
    print(bvg.groupby("mode").line.nunique().to_string())
    regio = extract_regio(pdf_dir / "Pkt_2025-12.pdf")
    regio.to_csv(RAW / "vbb-regio-monthly.csv", index=False)
    print(f"Regio: {regio.line.nunique()} lines, {len(regio)} values -> {RAW / 'vbb-regio-monthly.csv'}")


# Per source: the year used for the targets, where the delay is measured, and the largest delay that still counts as
# punctual (a stop is late if its delay is larger). See input/pt-delays/README.md.
SOURCES = {
    # VBB website, LeiDis: arrivals at all stations, punctual up to 3:59 min
    "sbahn": dict(file="vbb-sbahn-monthly.csv", year=2024, measured_at="arrival", punctual_max_s=239),
    # Verkehrsvertrag BVG: departures at all stops, punctual from 90 s early to 210 s late
    "bvg": dict(file="bvg-monthly.csv", year=2024, measured_at="departure", punctual_max_s=210),
    # VBB website and Pkt_2025-12: arrivals in the VBB area, punctual up to 4:59 min; only 2025 is available
    "regio": dict(file="vbb-regio-monthly.csv", year=2025, measured_at="arrival", punctual_max_s=299),
}

# Modes of the transit routes (transportMode) that each source covers. Lines are matched by name and these modes, so
# that e.g. the rail replacement bus RE8 does not get the target of the train RE8.
SOURCE_MODES = {"sbahn": {"Suburban Railway"}, "bvg": {"bus", "tram", "subway"}, "regio": {"rail"}}
# The GTFS agency of the BVG lines; buses of other operators with the same number do not get the BVG targets.
BVG_AGENCY = "162"


def load_punctuality() -> pd.DataFrame:
    """All raw values in one table: source, mode, line, year, month (0 = annual value of the source), punctuality."""
    frames = []
    for source, s in SOURCES.items():
        df = pd.read_csv(RAW / s["file"])
        df["source"] = source
        if source == "sbahn":
            df["mode"] = "sbahn"
            df.loc[df.line == "network", "line"] = "Σ S-Bahn"
        df["measured_at"] = s["measured_at"]
        df["punctual_max_s"] = s["punctual_max_s"]
        frames.append(df[["source", "mode", "line", "year", "month", "punctuality_pct", "measured_at", "punctual_max_s"]])
    return pd.concat(frames, ignore_index=True)


def schedule_lines(schedule: Path) -> pd.DataFrame:
    """One row per transit line of the schedule: id, name (part before "---"), modes of its routes, agency, number of
    departures."""
    rows = []
    line = None
    with gzip.open(schedule) as f:
        for event, elem in iterparse(f, events=("start", "end")):
            if event == "start" and elem.tag == "transitLine":
                line = dict(line_id=elem.get("id"), name=elem.get("id").split("---")[0], agency="", modes=set(),
                            departures=0)
            elif event != "end" or line is None:
                continue
            elif elem.tag == "attribute" and elem.get("name") == "gtfs_agency_id" and not line["agency"]:
                line["agency"] = elem.text
            elif elem.tag == "transportMode":
                line["modes"].add(elem.text)
            elif elem.tag == "departure":
                line["departures"] += 1
            elif elem.tag == "transitRoute":
                elem.clear()
            elif elem.tag == "transitLine":
                line["mode"] = "/".join(sorted(line.pop("modes")))
                rows.append(line)
                line = None
                elem.clear()
    return pd.DataFrame(rows)


def targets(schedule: Path) -> None:
    punctuality = load_punctuality()
    punctuality.to_csv(OUT / "punctuality.csv", index=False)

    # target per line: mean over the months of the chosen year; for regio the annual value of the source, which the
    # VBB computes from all arrivals of the year (the monthly mean differs from it by at most a few tenths)
    rows = []
    for source, s in SOURCES.items():
        df = punctuality[(punctuality.source == source) & (punctuality.year == s["year"])]
        for (mode, line), g in df.groupby(["mode", "line"]):
            annual = g[g.month == 0]
            months = g[g.month > 0]
            value = annual.punctuality_pct.iloc[0] if len(annual) else months.punctuality_pct.mean()
            rows.append(dict(source=source, mode=mode, line=line, year=s["year"], months=len(months),
                             punctuality_pct=round(value, 3), late_share=round(1 - value / 100, 5),
                             measured_at=s["measured_at"], punctual_max_s=s["punctual_max_s"]))
    target = pd.DataFrame(rows)

    lines = schedule_lines(schedule)
    match = []
    for source, modes in SOURCE_MODES.items():
        cand = lines[lines["mode"].isin(modes)]
        if source == "bvg":
            cand = cand[cand.agency == BVG_AGENCY]
        t = target[(target.source == source) & ~target.line.str.startswith("Σ")]
        m = t.merge(cand[["line_id", "name", "mode", "departures"]].rename(columns={"mode": "route_mode"}),
                    left_on="line", right_on="name", how="left")
        match.append(m)
    match = pd.concat(match, ignore_index=True)

    ids = match.dropna(subset=["line_id"]).groupby(["source", "line"]).agg(
        schedule_line_ids=("line_id", lambda x: " ".join(sorted(x))), departures=("departures", "sum"))
    target = target.merge(ids, left_on=["source", "line"], right_index=True, how="left")
    target["departures"] = target.departures.fillna(0).astype(int)
    target.to_csv(OUT / "targets.csv", index=False)
    print(f"{len(target)} targets -> {OUT / 'targets.csv'}, all values -> {OUT / 'punctuality.csv'}")

    data_only = target[(target.departures == 0) & ~target.line.str.startswith("Σ")]
    print(f"\nLines with data but not in the schedule ({len(data_only)}):")
    print(data_only.groupby("source").line.apply(lambda x: " ".join(x)).to_string())

    matched = set(match.line_id.dropna())
    rest = lines[~lines.line_id.isin(matched)]
    total = lines.departures.sum()
    print(f"\nDepartures of the schedule: {total}, with a target of their own: "
          f"{lines[lines.line_id.isin(matched)].departures.sum()}")
    print("Departures without a target of their own, by mode and BVG or not:")
    rest = rest.assign(operator=(rest.agency == BVG_AGENCY).map({True: "BVG", False: "other"}))
    print(rest.groupby(["mode", "operator"]).agg(lines=("line_id", "size"), departures=("departures", "sum"))
          .sort_values("departures", ascending=False).to_string())
    rest.sort_values("departures", ascending=False).to_csv(OUT / "schedule-lines-without-target.csv", index=False,
                                                          columns=["line_id", "name", "mode", "agency", "departures"])


# Mean of the exponential delay: from the two network-wide thresholds of the S-Bahn 2024 (Drs. 19/21315), 6.24 % of
# the arrivals at least 4 min and 3.22 % at least 6 min late. For an exponential distribution, the ratio of the shares
# is exp(120 s / mean). The same mean was used for all lines (decision of 2026-12-15); since 2026-12-17 the means per
# mode of --mode-means replace it (input/pt-delays/mean-by-mode-tail.csv, from GTFS-RT).
SBAHN_LATE_4MIN = 1 - 0.9376
SBAHN_LATE_6MIN = 1 - 0.9678
MEAN_S = 120 / np.log(SBAHN_LATE_4MIN / SBAHN_LATE_6MIN)

# Target of the lines without one of their own, by the mode of their routes: the network-wide value of the source of
# that mode. Ferries get no delays.
FALLBACK = {"bus": ("bvg", "Σ Bus"), "tram": ("bvg", "Σ Tram"), "subway": ("bvg", "Σ U-Bahn"),
            "Suburban Railway": ("sbahn", "Σ S-Bahn"), "rail": ("regio", "Σ Regio")}


def seconds(value: str | None) -> float | None:
    if value is None:
        return None
    h, m, s = value.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def schedule_routes(schedule: Path) -> pd.DataFrame:
    """One row per transit route: line id, agency of the line, mode, departures, and the arrival and departure offsets
    of its stops (lists, in seconds; a missing offset takes the other one, as in matsim-rust)."""
    rows = []
    line = agency = None
    route = None
    with gzip.open(schedule) as f:
        for event, elem in iterparse(f, events=("start", "end")):
            tag = elem.tag
            if event == "start":
                if tag == "transitLine":
                    line, agency = elem.get("id"), ""
                elif tag == "transitRoute":
                    route = dict(line_id=line, agency=agency, route_id=elem.get("id"), mode=None, arrivals=[],
                                 departures_offsets=[], departures=0)
                continue
            if tag == "attribute" and elem.get("name") == "gtfs_agency_id" and route is None and not agency:
                agency = elem.text
            elif route is None:
                if tag == "transitLine":
                    elem.clear()
                continue
            elif tag == "transportMode":
                route["mode"] = elem.text
            elif tag == "stop":
                arr, dep = seconds(elem.get("arrivalOffset")), seconds(elem.get("departureOffset"))
                route["arrivals"].append(arr if arr is not None else dep)
                route["departures_offsets"].append(dep if dep is not None else arr)
            elif tag == "departure":
                route["departures"] += 1
            elif tag == "transitRoute":
                rows.append(route)
                route = None
                elem.clear()
    return pd.DataFrame(rows)


def late_share_factor(arrivals: list[float], departures: list[float], measured_at: str, threshold: float,
                      mean: float, shift: float, recovery: bool) -> tuple[float, float]:
    """For one trip of a route: the expected share of late stops if the trip is delayed (late = delay > threshold),
    by the time rules of matsim-rust and, for comparison, by the formula of the paper. Returns (rules, paper).

    `recovery` is transit.delay_recovery of matsim-rust: AtStops (True) or None (False, the default there). Without
    recovery, every slack below is 0: a late vehicle halts as long as scheduled and keeps its delay.

    Arrival offsets are moved `shift` earlier, but not before the departure of the previous stop (shift_stops of
    berlin_iterations_v7). A delay X before stop H (uniform in 1..n-1) delays the arrival at H by X. At every stop j >= H
    the vehicle departs at max(scheduled departure, arrival), so its departure delay is max(0, X - S(H, j)), with S the
    sum of the slacks s_i = departure_i - shifted arrival_i for i = H..j, and the travel time to the next stop is kept.
    The arrival delay at j > H against the original schedule is the departure delay at j - 1 minus the shift sigma_j
    applied to stop j; at H it is X - sigma_H. With X ~ Exp(mean), P(X - c > threshold) = exp(-(threshold + c) / mean).
    Measured: departures at stops 0..n-2 (BVG) or arrivals at stops 1..n-1 (S-Bahn, regional trains), n - 1 stops either
    way. Ignored: vehicles of the same route do not overtake each other, which delays the following trips too."""
    n = len(arrivals)
    if n < 2:
        return 0.0, 0.0
    arr = np.array(arrivals, dtype=float)
    dep = np.array(departures, dtype=float)
    shifted = arr.copy()
    shifted[1:] = np.maximum(arr[1:] - shift, dep[:-1])
    shifted[1:] = np.minimum(shifted[1:], arr[1:])  # never later than the original arrival
    slack = np.maximum(dep - shifted, 0.0) if recovery else np.zeros(n)
    sigma = arr - shifted
    total = 0.0
    for h in range(1, n):
        # cumulative slack S(h, j) for j = h..n-1
        cum = np.cumsum(slack[h:])
        if measured_at == "departure":
            # departures at j = h..n-2 (stops before h are not delayed)
            c = cum[: n - 1 - h]
        else:
            # arrival at h: X - sigma_h; arrival at j > h: X - S(h, j-1) - sigma_j
            c = np.concatenate(([sigma[h]], cum[: n - 1 - h] + sigma[h + 1:]))
        total += np.exp(-(threshold + c) / mean).sum()
    with_recovery = total / ((n - 1) * (n - 1))
    # paper: the delay persists from H to the end, at all n - 1 measured stops after H - 1 on average n/2 of them
    without = (n / (2 * (n - 1))) * np.exp(-threshold / mean)
    return with_recovery, without


def estimate(schedule: Path, mean: float, mode_means: dict[str, float] | None, shift: float, recovery: bool) -> None:
    target = pd.read_csv(OUT / "targets.csv")
    routes = schedule_routes(schedule)
    means = f"per mode {mode_means}" if mode_means else f"{mean:.1f} s"
    print(f"Mean of the delays: {means}, arrival shift {shift:.0f} s, "
          f"recovery at stops: {recovery}, {len(routes)} routes")
    if mode_means:
        missing = set(target["mode"]) - set(mode_means)
        if missing:
            sys.exit(f"--mode-means has no mean for the modes {sorted(missing)}")
    target["mean_s"] = target["mode"].map(mode_means) if mode_means else mean

    # which target each schedule line follows: its own, or the Σ of its mode
    own = {lid: (r.source, r.line) for r in target.dropna(subset=["schedule_line_ids"]).itertuples()
           for lid in r.schedule_line_ids.split()}
    line_mode = routes.groupby("line_id")["mode"].agg(lambda m: m.value_counts().index[0])
    assignment = {}
    for line_id, mode in line_mode.items():
        assignment[line_id] = own.get(line_id) or FALLBACK.get(mode)  # None: no delays (ferries)

    target_of = target.set_index(["source", "line"])
    rows = []
    for route in routes.itertuples():
        key = assignment[route.line_id]
        if key is None or route.departures == 0:
            continue
        t = target_of.loc[key]
        f, f0 = late_share_factor(route.arrivals, route.departures_offsets, t.measured_at, t.punctual_max_s,
                                  t.mean_s, shift, recovery)
        measured = (len(route.arrivals) - 1) * route.departures
        rows.append(dict(source=key[0], line=key[1], line_id=route.line_id, measured=measured,
                         late=f * measured, late_paper=f0 * measured))
    df = pd.DataFrame(rows)

    # one p per target: expected late stops per delayed departure over all trips of the assigned lines
    g = df.groupby(["source", "line"]).agg(measured=("measured", "sum"), late=("late", "sum"),
                                         late_paper=("late_paper", "sum"), schedule_lines=("line_id", "nunique"))
    g["factor"] = g.late / g.measured
    g["factor_paper"] = g.late_paper / g.measured
    g = g.join(target_of[["mode", "late_share", "measured_at", "punctual_max_s", "mean_s"]])
    g["p_raw"] = g.late_share / g.factor
    g["p_paper"] = g.late_share / g.factor_paper
    g["p"] = g.p_raw.clip(upper=1.0)
    g["above_1"] = g.p_raw > 1
    g = g.reset_index()
    g.drop(columns=["late", "late_paper"]).round(5).to_csv(OUT / "estimate.csv", index=False)

    p_of = g.set_index(["source", "line"]).p
    mean_of = g.set_index(["source", "line"]).mean_s
    lines = pd.DataFrame({"line_id": sorted(line_mode.index)})
    lines["probability"] = [round(float(p_of[assignment[l]]), 5) if assignment[l] else 0.0 for l in lines.line_id]
    if mode_means:
        # lines without delays (ferries) leave the cell empty: berlin_iterations_v7 then takes --stop-delay-mean
        lines["mean"] = [float(mean_of[assignment[l]]) if assignment[l] else None for l in lines.line_id]
    lines.to_csv(OUT / "stop-delay-lines.csv", index=False)

    print(f"{len(g)} targets -> {OUT / 'estimate.csv'}; {len(lines)} transit lines -> {OUT / 'stop-delay-lines.csv'}")
    print("\nBy mode (weighted by measured stops):")
    g["w"] = g.measured
    by = g.groupby("mode").apply(lambda x: pd.Series(dict(
        targets=len(x), above_1=int(x.above_1.sum()),
        p_median=x.p_raw.median(), p_paper_median=x.p_paper.median(),
        factor=(x.factor * x.w).sum() / x.w.sum(), factor_paper=(x.factor_paper * x.w).sum() / x.w.sum())),
        include_groups=False)
    print(by.round(3).to_string())
    print("\nTargets with p > 1 (not reachable with this mean):")
    print(g[g.above_1].sort_values("p_raw", ascending=False)[
        ["source", "line", "mode", "late_share", "p_raw", "schedule_lines"]].round(3).to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("extract")
    p.add_argument("pdf_dir", type=Path)
    p = sub.add_parser("targets")
    p.add_argument("schedule", type=Path)
    p = sub.add_parser("estimate")
    p.add_argument("schedule", type=Path)
    means = p.add_mutually_exclusive_group()
    means.add_argument("--mean", type=float, default=MEAN_S, help=f"mean delay in s (default {MEAN_S:.1f})")
    means.add_argument("--mode-means", type=Path,
                       help="CSV with the columns mode and mean_s: the mean delay of each mode, instead of --mean")
    p.add_argument("--arrival-shift", type=float, default=30.0)
    p.add_argument("--recovery", action="store_true",
                   help="delays recover at the stops (transit.delay_recovery AtStops); default: no recovery (None)")
    args = parser.parse_args()
    if args.command == "extract":
        extract(args.pdf_dir)
    elif args.command == "targets":
        targets(args.schedule)
    else:
        mode_means = None
        if args.mode_means:
            mode_means = {m: float(v) for m, v in pd.read_csv(args.mode_means).set_index("mode").mean_s.items()}
        estimate(args.schedule, args.mean, mode_means, args.arrival_shift, args.recovery)


if __name__ == "__main__":
    main()
