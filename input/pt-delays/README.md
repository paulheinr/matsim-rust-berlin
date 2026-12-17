# Punctuality of public transport in Berlin: targets for the exogenous pt delays

Targets per line for the delay model D01 (`docs/exogenous-pt-delays.md`, appendix "Delay Model" of the paper).
Collected on 2026-12-15. None of the sources reports a delay distribution or a mean delay, only the share of
punctual stops below a threshold, per line and month.

## Files

| File | Content |
| --- | --- |
| `raw/vbb-sbahn-monthly.csv` | S-Bahn, punctuality and reliability per line and month 2023-2025, plus `network` |
| `raw/bvg-monthly.csv` | BVG, punctuality per line (U-Bahn, tram, bus) and month 2024, plus `Σ U-Bahn`, `Σ Tram`, `Σ Bus` |
| `raw/vbb-regio-monthly.csv` | Regional trains (RE, RB, FEX), punctuality per line and month 2025; month 0 = annual value of the source, plus `Σ Regio` |
| `punctuality.csv` | All raw values in one table, with where the delay is measured and the threshold |
| `targets.csv` | One target per line: late share = 1 - punctuality, mean over the months of the chosen year, and the matching transit lines of the schedule |
| `schedule-lines-without-target.csv` | Transit lines of the schedule without a target of their own |
| `estimate.csv` | Per target: measured stops, the expected late share per delayed departure (`factor`, by the time rules of matsim-rust; `factor_paper` by the formula of the paper), the mean delay `mean_s`, p̂ (`p_raw`, `p` capped at 1) and whether p̂ > 1 |
| `stop-delay-lines.csv` | p and μ per transit line of the schedule (`line_id,probability,mean`), the input of `--stop-delay-lines` |

Written by `src/main/python/scripts/pt_punctuality.py` (`extract` from the PDFs, `targets` against the transit schedule
of the calibrated 1pct run, `berlin-v7.1-1pct.output_transitSchedule.xml.gz`, `estimate` for p per line).
`src/main/python/scripts/pt_delay_calibration.py evaluate` compares a simulated run with the targets.

## Delay means by mode (2026-12-17)

[mean-by-mode.csv](mean-by-mode.csv) gives candidate exponential means for D01 near the punctuality thresholds.
For each mode, `n` counts all observed stops and `share_ge_t1` and `share_ge_t2` are the fractions delayed by at
least `t1_s` and `t2_s` seconds. We round `mean_s = (t2_s - t1_s) / ln(share_ge_t1 / share_ge_t2)` to whole seconds.

[mean-by-mode-tail.csv](mean-by-mode-tail.csv) fits the full tail. Of the `n` stops, `n_tail` have delays of
at least `t1_s` (240 s, or 300 s for Regio). Let k be the mean excess above this threshold in whole-minute
units. The geometric fit gives `mean_s = 60 / ln(1 + 1/k)`, rounded to seconds. Large delays carry more
weight here, raising the fitted mean for all five modes. Used since 2026-12-17, see "Means per mode" below.

Both tables use `berlin-realtime-transit/analysis/delay_distribution/results/summary.csv` (Aug–Dec 2026),
with `local_s` for the two-threshold estimate and `mu_s` for the full tail.
VBB GTFS-RT covers bus, tram and subway departures and S-Bahn arrivals at four Berlin hubs. Regional arrivals
come from the DB archive at Hauptbahnhof tief only (Aug–Nov). The fitted mean depends on the thresholds.
The calibration used a common mean of about 181 s until 2026-12-16.

## Sources and definitions

| Operator, lines | Source | Measured at | Punctual if | Used for targets |
| --- | --- | --- | --- | --- |
| S-Bahn Berlin, 16 lines | [VBB, Qualität Berliner S-Bahn](https://unternehmen.vbb.de/qualitaet-im-oepnv/qualitaet-berliner-s-bahn/) (monthly per line, read through the page's filter on 2026-12-15); 2023 also in Drs. 19/17911 (identical values) | arrivals at all intermediate and terminal stations (LeiDis) | delay ≤ 3:59 min | 2024 |
| S-Bahn, whole network | Drs. 19/21315 (annual 2024): 93.76 % at 4 min, 96.78 % at 6 min | as above | ≤ 3:59 or ≤ 5:59 min | estimate of μ |
| BVG, U-Bahn, tram, bus (239 lines) | Drs. 19/21316, Anlage 1 (monthly per line, 2024) | departures at all stops | 90 s early to 210 s late (from 2025: 60 s early) | 2024 |
| BVG, definition | [Bericht zum Verkehrsvertrag, Kap. 5.4, p. 19](https://www.parlament-berlin.de/adosservice/19/Haupt/vorgang/h19-1891.C-v.pdf#page=19) | | early departures are left out of the quota | |
| U-Bahn per line | Drs. 19/22518 (Nov 2023 - Apr 2025, rounded to whole percent) | as BVG | as BVG | not used (Anlage 1 is more precise) |
| U-Bahn, tram, bus per mode | Drs. 19/17911 (monthly 2023) | as BVG | as BVG | not used |
| Regional trains RE, RB, FEX (44 lines) | VBB, Pkt_2025-12.pdf, [VBB Regionalverkehr](https://unternehmen.vbb.de/qualitaet-im-oepnv/regionalverkehr/) | arrivals in the VBB area | delay ≤ 4:59 min | 2025 (only year available) |

Notes:

- In the simulation a stop is late if its delay is larger than `punctual_max_s` (239, 210 or 299 s). Vehicles never
  depart early there, so the early tolerance of the BVG does not matter.
- The S-Bahn and regional values are arrivals. In the simulation, the arrival offsets are moved 30 s earlier
  (`--pt-arrival-shift`), so arrival delays have to be measured against the original arrival offsets of the schedule.
- The published BVG quotas count all stops. For its bonus-malus system, the BVG counts only the first stop of lines
  that are declared disturbed ("störungsbereinigt", tram 92.9 %, bus 90.8 % in 2024); these values are not used.
- The mean of the monthly values reproduces the annual values of the sources: S-Bahn network 93.78 % (Drs. 19/21315:
  93.76 %), BVG tram 86.76 % (86.8 %), bus 87.97 % (88.0 %), U-Bahn 98.26 % (98.3 %).
- Reliability (cancelled trips) is collected but not used: the model does not cancel trips.

## Links

Documents used above:

- BVG 2024 (Drs. 19/21316): https://pardok.parlament-berlin.de/starweb/adis/citat/VT/19/SchrAnfr/S19-21316.pdf
- BVG and S-Bahn 2023 (Drs. 19/17911): https://pardok.parlament-berlin.de/starweb/adis/citat/VT/19/SchrAnfr/S19-17911.pdf
- S-Bahn 2024 (Drs. 19/21315): https://pardok.parlament-berlin.de/starweb/adis/citat/VT/19/SchrAnfr/S19-21315.pdf
- U-Bahn Nov 2023 - Apr 2025 (Drs. 19/22518): https://pardok.parlament-berlin.de/starweb/adis/citat/VT/19/SchrAnfr/S19-22518.pdf
- VBB regional trains 2025: https://unternehmen.vbb.de/qualitaet-im-oepnv/regionalverkehr/

Not used yet:

- VBB, defects in the rail network: https://unternehmen.vbb.de/qualitaet-im-oepnv/qualitaet-im-netz/
- BVG API: https://github.com/derhuerst/bvg-rest; playground:
  https://petstore.swagger.io/?url=https%3A%2F%2Fv6.bvg.transport.rest%2F.well-known%2Fservice-desc%0A
- VBB GTFS Realtime: https://production.gtfsrt.vbb.de/, https://github.com/OpenDataVBB/gtfs-rt-feed,
  https://vbb-gtfs.jannisr.de/

Licence: none of the documents states one. The answers of the Senate are official works (§ 5 (2) UrhG, cite the
source); the values taken from them are facts. The PDFs are not in the repository, only linked.

## Targets (late share, 2024; regional trains 2025)

| Mode | Lines with target | Departures in the schedule | Late share: min / median / max | Weighted by departures | Σ of the source |
| --- | ---: | ---: | --- | ---: | ---: |
| S-Bahn | 16 | 3,254 | 2.9 / 5.5 / 9.1 % | 6.0 % | 6.2 % |
| U-Bahn | 9 | 5,271 | 0.2 / 1.3 / 5.4 % | 1.7 % | 1.7 % |
| Tram (BVG) | 21 | 6,466 | 2.9 / 14.7 / 20.5 % | 12.7 % | 13.2 % |
| Bus (BVG) | 199 | 28,380 | 0.6 / 9.4 / 30.3 % | 11.6 % | 12.0 % |
| Regional trains | 43 | 2,062 | 1.9 / 11.2 / 35.8 % | 14.2 % | 15.6 % |

Matching: by the part of the line id before `---` and the mode of the routes (S-Bahn: `Suburban Railway`, BVG: `bus`,
`tram`, `subway` with GTFS agency 162, regional trains: `rail`). So rail replacement buses (e.g. a bus `RE8`) and buses
of other operators with a BVG number get no BVG target.

- BVG lines with data but not in the schedule: 312, 334, 358, 638, 893, N63 (bus) and 50 (tram).
- Of the 78,106 departures of the schedule, 45,433 have a target of their own. Without one: 28,899 departures of buses
  of other operators (Brandenburg), 2,622 trams of other operators (Potsdam, Brandenburg an der Havel, Cottbus,
  Frankfurt (Oder), ...), 574 other rail (long distance and lines outside the VBB data), 357 ferries, 200 BVG buses,
  21 of another S-Bahn line.

## Decisions (2026-12-15)

- All modes: S-Bahn, U-Bahn, tram, bus and regional trains.
- One μ for all lines, ≈ 181 s, from the ratio of the S-Bahn values 2024 at 4 and 6 min. Only p_L is calibrated per
  line. Lines that would need p_L > 1 are only flagged for now. In the paper, the transfer of μ from the S-Bahn to the
  other modes is stated as an assumption.
- The arrival shift of 30 s stays on for the calibration.
- The delays per line are drawn in Rust, by `berlin_iterations_v7 --stop-delay-lines <CSV>` (columns `line_id`, the
  `transitLine` id of the schedule, and `probability`). Lines not in the file get `--stop-delay-probability`, or 0
  without it; an unknown line, a line listed twice or a probability outside [0, 1] aborts the run. The draws of a
  departure depend only on the seed and its id, so one p for all lines gives the same delays as
  `--stop-delay-probability` alone, and a higher p_L only adds delayed departures. Without routers, the drivers carry
  out the delays on their own, so calibration runs (0pct) need no `--router-ip` and no `--interval`.
- An optional column `mean` of the line file gives a line its own μ_L in seconds (2026-12-16); without the column or
  with an empty cell, the line gets `--stop-delay-mean`, and a mean that is no finite number > 0 aborts the run. The
  draws stay the same, only scaled by μ_L: a larger μ_L keeps the delayed stop and only lengthens the delay. Intended
  use: μ stays 181 s, and only lines that would need p_L > 1 get p_L = 1 and a larger μ_L that reaches their target
  (not computed yet in `pt_punctuality.py`). Replaced on 2026-12-17 by the means per mode, see below.

- Departures without a target of their own get the Σ of their mode (other operators' buses and BVG buses without data:
  Σ Bus, trams: Σ Tram, `rail`: Σ Regio, S-Bahn of other agencies: Σ S-Bahn); ferries get no delays.
- Vehicles do not recover delays at their stops (2026-12-16, after the estimate below): matsim-rust
  `transit.delay_recovery` (`AtStops` | `None`, default `None`; matsim-vsp/matsim-rust#370, main 1746d6af), so the
  simulation follows the assumption of the paper. With recovery, the halts absorbed 30 s per stop (arrival shift)
  plus the dwell times of S-Bahn and regional trains, and 93 % of the bus stops would have needed p > 1.

## Estimate and check (2026-12-16)

`pt_punctuality.py estimate` computes p̂_L = target / factor_L, where factor_L is the expected share of late stops of
a delayed departure of the line, by the time rules of matsim-rust (arrival shift 30 s, no recovery; `--recovery` for
`AtStops`). Without recovery, it is close to the formula of the paper (factor bus 0.150 instead of 0.165): the
arrival shift makes arrivals 30 s less late against the original schedule.

p̂ > 1 (capped at 1): bus 44 of 200 targets, tram 10 of 22, regional trains 30 of 44 (RB54 3.4, RE7 3.1, RE4 3.0), none
of S-Bahn and U-Bahn. These lines stay below their target with one delay per departure and μ = 181 s.

Check: three local 0pct runs (8 partitions, events, seeds 1-3, `output/pt-delay-calibration/r0-seed<s>`, 17 s each)
with `stop-delay-lines.csv`, `--stop-delay-mean 181.4`. Simulated / target late share, weighted by measured stops:

| | targets | p̂ ≤ 1 (seeds 1/2/3) | p̂ > 1 (seed 1) | all (seed 1) |
| --- | ---: | --- | ---: | ---: |
| Bus | 200 | 0.99 / 1.00 / 1.01 | 0.83 | 11.5 % vs 12.2 % |
| Tram | 22 | 0.98 / 1.03 / 1.01 | 0.86 | 12.2 % vs 13.3 % |
| S-Bahn | 17 | 0.95 / 0.96 / 1.16 | – | 5.9 % vs 6.2 % |
| U-Bahn | 9 | 0.96 / 1.08 / 1.21 | – | 1.6 % vs 1.7 % |
| Regional trains | 44 | 0.77 / 1.22 / 0.79 | 0.47 | 7.6 % vs 15.9 % |

- The estimate is unbiased: the ratios of single lines scatter (median of three seeds 0.99, p10-p90 0.68-1.29 for
  bus), but they do not correlate between the seeds (r = -0.07 to 0.10), so the scatter is noise of the draws, not
  a systematic error. An iterative calibration per line would only fit that noise, so p̂ is used as it is.
- S-Bahn late shares at 4 and 6 min: 5.9 % and 3.1 % (ratio 1.9; data 6.24 % and 3.22 %, ratio 1.94), so μ holds.
- Delays from non-overtaking within a route are in the simulation but not in the formula; they show no bias.

## Means per mode (2026-12-17)

Decided: μ per mode from the tail fit of GTFS-RT ([mean-by-mode-tail.csv](mean-by-mode-tail.csv)): bus 336 s, tram
364 s, U-Bahn 168 s, S-Bahn 251 s, regional trains 495 s. Every line gets the mean of the mode of its target (column
`mean` of `stop-delay-lines.csv`; ferries p = 0 and an empty mean). Written by

    uv run --group analysis python src/main/python/scripts/pt_punctuality.py estimate \
        ../../public-svn/matsim/scenarios/countries/de/berlin/berlin-v7.1/calibrated-1pct/output/berlin-v7.1-1pct.output_transitSchedule.xml.gz \
        --mode-means input/pt-delays/mean-by-mode-tail.csv

p̂ > 1 remains for two targets only: bus 147 (1.18) and RB54 (1.08). They are capped at p = 1 and stay below their
target (they would need μ_L ≈ 455 s and 562 s). With the two-threshold means of `mean-by-mode.csv` (bus 227, tram 212,
U-Bahn 147, S-Bahn 178, regio 334 s), 26 targets would have p̂ > 1 (bus 15, tram 6, regio 5); with 181 s for all, 84.
Median p̂: bus 0.37, tram 0.54, regio 0.37, S-Bahn 0.30, U-Bahn 0.10. So fewer departures are delayed than with 181 s
(34.0k instead of 55.5k of 78.1k), by more (mean drawn delay 338-342 s instead of 181 s).

Check: three local 0pct runs as above (`output/pt-delay-calibration/r1-tail-seed<s>`, matsim-rust 4f18882f,
`--stop-delay-lines input/pt-delays/stop-delay-lines.csv --stop-delay-mean 181.4 --stop-delay-seed <s>`; the mean only
applies to the empty cells). Simulated / target late share, weighted by measured stops (seeds 1/2/3):

| | targets | simulated / target | late share seed 1 |
| --- | ---: | --- | ---: |
| Bus | 200 | 1.04 / 1.03 / 1.02 | 12.7 % vs 12.2 % |
| Tram | 22 | 1.05 / 1.08 / 1.09 | 14.0 % vs 13.3 % |
| S-Bahn | 17 | 0.95 / 1.01 / 1.21 | 5.9 % vs 6.2 % |
| U-Bahn | 9 | 0.91 / 1.12 / 1.16 | 1.6 % vs 1.7 % |
| Regional trains | 44 | 0.93 / 1.04 / 0.92 | 14.8 % vs 15.9 % |

- Regional trains now reach their target (before 7.6 % vs 15.9 %). bus 147: 26.5-31.7 % vs 30.3 %, RB54 23.8-47.6 % vs
  35.8 % (one line, few stops).
- The ratios of single lines scatter as before (median of three seeds 1.01, p10-p90 0.71-1.25) and do not correlate
  between the seeds (Spearman 0.08-0.21), so the scatter is noise of the draws.
- Tram is 5-9 % and bus 2-4 % above the target in all three seeds. A guess, not checked: the delays from
  non-overtaking within a route, which the estimate ignores, grow with the longer delays.
- The exponential with the tail mean is too flat near the threshold: S-Bahn late shares at 4 and 6 min have the ratio
  1.55-1.87 (data 1.94, two-threshold GTFS-RT 1.96). With μ = 251 s, about 3.9 % of the S-Bahn arrivals would be at
  least 6 min late instead of 3.2 %. The real distribution has a heavier tail than an exponential; a limitation of D01.
