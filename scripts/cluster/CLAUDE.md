# Working with the cluster (NHR@ZIB, system "Lise")

Notes for Claude. Facts were checked on 2026-10-15; re-check anything that looks outdated before relying on it.

## Access

- SSH host aliases in `~/.ssh/config`: `hlrn-genoa` (genoa-login.nhr.zib.de, used for this project, partition
  `cpu-genoa`) and `hlrn` (blogin.nhr.zib.de). Remote user `bemheinr`, home `/home/bemheinr`.
- NHR@ZIB requires a passphrase on the key, and I cannot type it. Access works through the user's macOS keychain/agent
  and a shared connection (`ControlMaster auto`, `ControlPersist 8h` for both aliases).
- Always call `ssh -o BatchMode=yes hlrn-genoa '...'` so a missing connection fails instead of hanging. If it fails,
  ask the user to run `ssh hlrn-genoa` once in their terminal. `ssh -O check hlrn-genoa` shows the shared connection.
- Never read, copy or upload private keys. Never store svn or git credentials on the cluster.
- `git push` of this repo over the HTTPS remote fails from my shell (no access to the keychain credentials). Pushing to
  `git@github.com:paulheinr/matsim-rust-berlin.git` over SSH works (outside the sandbox), then `git fetch origin`.

## Layout

| | cluster | local (Mac) |
|---|---|---|
| this repo | `~/scratch/iterations-rust/parallel-qsim-berlin` | `~/git/parallel-qsim-berlin` |
| simulation library, DSim | `~/scratch/iterations-rust/matsim-berlin` (matsim-rust: git dependency, checkout deleted 2026-11-24) | `~/git/parallel_qsim_rust/matsim_rust`, `~/git/matsim-berlin` |
| svn checkouts | `~/scratch/{shared-svn,public-svn,runs-svn}` | `~/{shared-svn,public-svn,runs-svn}` |
| experiments | `<repo>/output/experiments/<name>/` (`out_root`) | `~/runs-svn/matsim-rust/iterations-vs-dsim-2026/<name>/` |

- Relative paths like `../../shared-svn` in `cluster.toml` / `cluster-dsim.toml` resolve to `~/scratch/...` on the
  cluster and to `~/...` locally, so the same settings work on both.
- Cleanup of the repo on 2026-12-17 (the user asked for it; tag `archive/before-cleanup-2026-12-17` has the state
  before): experiments only needed during development are in `experiments/archive/` (scaling to scaling-v5,
  dsim-scaling, mobsim-*, berlin-delays*, routing-example, the partitioning checks), `commits.sh`, `hotpath.sh` and
  `patches/` in `scripts/cluster/archive/`, the raptor benchmark in `scripts/archive/`, `mobsim_investigation.py` and
  `raptor_benchmark.py` in `src/main/python/scripts/archive/`. Archived files are not maintained. Removed: the v6.4
  and mock-routing code (scripts, Python, notebooks, Java analysis, `input/v6.4`), the Rust bins other than
  `berlin_iterations_v7` and `partition_networks`, and the Java classes of the raptor benchmark. Only the toml files
  moved; the experiments on Lise and in runs-svn keep their place and name. The cluster repo needs a `git pull`.
- matsim-rust is a git dependency on main (GitHub), committed by the user in 9406e49 (2026-11-10) together with
  `Cargo.lock`, which pinned fceaa942 (#343: scoring parameters from a MATSim config, `qsim.link_dynamics`); since
  2026-11-12 it pins b9b7618 (#349: `ControllerBuilder::travel_time_mode`, ride and freight routed with the travel
  times of car and truck; not built on the cluster yet). So the
  cluster repo has no local changes any more, and locally it is the same git dependency unless the user switches
  back to the path dependency (commented out in `Cargo.toml`). Before (until 2026-11-10), the cluster had local changes
  there: `branch = "main-mode-neighbors"` with c646f29c (scaling-v6, 2026-10-21), before that main at e20838e. To
  build a newer matsim-rust from main on the cluster: `cargo update -p matsim-rust && cargo build --release` in
  `src/main/rust` (ask first, see Rules). Cargo is in `~/.cargo/env`; the build takes about half a minute.
  Since 2026-12-07 (on `ph/timetable-updates`, cde5b4b), the dependency is the branch `ph/early-requests` of
  matsim-vsp/matsim-rust#368 (open; `Cargo.lock` pins 21f3da26), because the user wanted the runs with early requests
  before the merge. After the merge: remove `branch`, `cargo update -p matsim-rust`, rebuild locally and on the cluster.
  Since 2026-12-11 the dependency is the branch `ph/service-readiness` (on top of `ph/early-requests`, pushed, no PR
  yet; `Cargo.lock` pins 960d35cd): readiness signals instead of the global barrier, see the runs with external
  routers in Workflow. Built on the cluster on 2026-12-11 (binary `db42f1610810`).
  Since 2026-12-14 the dependency is main again (no `branch`; `Cargo.lock` pins 999fe5ea): #368 merged as 57a39d01,
  `ph/service-readiness` merged as matsim-vsp/matsim-rust#369 (999fe5ea), both with the user's go. The tree of
  999fe5ea is identical to 960d35cd. Cluster repo at 539502f, binary `42d7c6742cbd` (built 2026-12-14).
  Since 2026-12-17 `Cargo.lock` pins main 4f18882f: #370 (`transit.delay_recovery`, default `None`: vehicles do not
  recover delays at stops; the local pt-delay runs used its branch `ph/no-delay-recovery`) and #371 (span
  `write_experienced_plans`). Not built on the cluster yet; the binary there is still `7108a8da3ec6`.
  Since 2026-12-19 `Cargo.lock` pins main 65dc1c93: #372 (transit engine with BTreeMaps), #373 (with
  `delay_recovery = None` a vehicle never departs before its arrival; before, the base timetable and deltas of Berlin
  bus routes whose previous stop departs after the arrival, e.g. route 515---9190_6 stop 6, broke the router contract
  and the run hung) and #374 (`InVehicleRerouting::snapshot_interval`: option `--in-vehicle-before-snapshot` of
  `berlin_iterations_v7`, passengers ask at least Δ + g before the transfer stop instead of g). The same commit
  b51a844 makes `shift_stops` never move an arrival later than in the schedule. Cluster repo at b51a844, binary
  `359371f32d12` (built 2026-12-19, the user's go).
  Since 2026-12-19 (later) `Cargo.lock` pins main 57614395: #375 (`InVehicleRerouting::synchronous`, option
  `--synchronous` of `berlin_iterations_v7`).
  Since 2026-12-22 `Cargo.lock` pins main f847c21d: #376 (`output.profiling.routing_level`: TRACE only for the spans of
  the routing requests; TRACE no longer panics with in-vehicle rerouting). Cluster repo at c2f0545, binary
  `a865a1eab0e5` (built 2026-12-22, the user's go).
- matsim-berlin on the cluster (`~/scratch/iterations-rust/matsim-berlin`): branch `ph/v7.1.1-dsim` at bd866a13 since
  2026-11-10, jar `matsim-berlin-7.1-SNAPSHOT-v7.1.1-3-gbd866a1.jar` (MATSim 2027.0-PR5260, `--scoring-config`,
  `TripsAndLegsCsvWriter`), built by the user with `./mvnw clean package -DskipTests`. The older jar of ff27314
  (dsim-scaling, dsim-scaling-minconn) is still there; the settings take the newest match.
- To rerun an experiment with a newer library and keep the old runs, give it a new name (a copy of the experiment file,
  e.g. `scaling-v2.toml`). Reusing the name submits nothing, because all runs are already in `manifest.csv`.
- New experiments get a `comment = """..."""` (since 2026-10-18): what they are for and what changed compared to the
  earlier ones. `submit` writes it with the binaries and commits to `description.md`, `fetch` copies that. Older
  experiments have no `description.md`; their purpose is in the header comments of their toml.
- Experiments on the cluster on 2026-10-16: `example`, `scaling` (29 GB), `scaling-v2` (26 GB) and `dsim-scaling`
  (12 GB), plus `scaling-v3` since 2026-10-18. Almost all of the size is plans, events and `ITERS/`, which stay on
  the cluster and are not fetched.
- Quota: `show-quota` (cached, updated every few minutes). Work (`/scratch/usr/bemheinr`) has a soft limit of 3 TiB
  and 250k inodes (hard 30 TiB, 1.5 M), with a grace period of 7 days. A finished 10pct run takes about 20 GB, mostly
  `ITERS/it.{0,9}` (13G) and `output_plans.binpb` (5G).
- Cleanup on 2026-10-16 (3.02 TiB used, after `scaling-v2`), with the user's approval: deleted
  `experiments/archive/scaling` (470G, the first submission of scaling on 2026-10-14; its results were fetched to
  runs-svn `archive/scaling` first, committed in r6968 on 2026-10-19), `output/v7.1` (342G, manual runs from 2026-10-04)
  and `ITERS/` and `output_plans.binpb` of all finished runs of `scaling` and `scaling-v2` (about 1.2 TB). Afterwards
  about 1.1 TB was used, of which `~/scratch/rust-pt-routing` is 892G (outputs from March 2026). The four pending
  `scaling-v2` runs will write `ITERS/` and plans again.
- `scaling` and `dsim-scaling` both contain pct 0 (empty population: synchronization only), 1, 3 and 10, with
  13 partition counts from 1 to 192. Every run has 10 iterations and there is one repetition per setting. Only rust
  also has `scoring = false`. No runs have `events = true` yet. `scaling` used matsim-rust 6960b40.
- `scaling-v2` is the same grid as `scaling` with the mobsim optimizations of matsim-rust (main at d41dba8, PRs #315
  and #316). Its time limits are twice the times measured in `scaling`. All 91 runs were submitted on 2026-10-16 (jobs
  9577809-9577900). 87 of them are in runs-svn (r6964); the four 10pct runs with 1 and 2 parts finished later
  (queue empty on 2026-10-18) and are not fetched yet.
  The analysis reads `scaling-v2` by default; `python -m iterations --experiments scaling dsim-scaling` gives the old
  figures.
- `scaling-v3` is the same grid and time limits as `scaling-v2` with matsim-rust main at f91a7b2 (PRs #317-#321, see
  its `description.md`). All 91 runs were submitted on 2026-10-18 (jobs 9582645-9582735); the output of `submit` is in
  `output/experiments/submit-scaling-v3.log` on the cluster. In `scaling-v2`, the 87 runs took 7.7 node hours.
  All runs completed (exit 0) and are in runs-svn (r6967).
- `scaling-v3-gsync` is the scaling-v3 grid with scoring on only and `global_sync = true` (optional grid key, rust
  only; run ids end in `_gsync-on_r1`). It is compared with the runs with scoring on of `scaling-v3` and uses the same
  binary (`9374a1fbd8b4`, f91a7b2). Time limits: those of scaling-v3, but at least 1 h. All 52 runs were submitted on
  2026-10-18 (jobs 9584171-9584222, output in `output/experiments/submit-scaling-v3-gsync.log`). All runs completed
  (exit 0) and are in runs-svn (r6967). Results: without agents, the barrier costs about 0.6 us per step at 1 partition
  (RTR 1.19M instead of 4.77M) and about 0.4 ms at 192 (2.53k instead of 42.6k). With agents, 1 partition matches
  scaling-v3, the maximum moves to 16-48 partitions, and from about 64 partitions rust is slower than DSim.
- After scaling-v3 and scaling-v3-gsync (2026-10-19), work used 2.13 TiB of 3 TiB and 217k of 250k inodes. The two
  experiments took about 1.06 TB, mostly `ITERS/` and plans. Cleanup on 2026-10-20, with the user's approval: deleted
  `ITERS/` and `output_plans.binpb` of all runs of both (about 940 GB; `output_experienced_plans.binpb` kept). Now
  scaling-v3 takes 29G and scaling-v3-gsync 25G.
- `scaling-v4` and `scaling-v4-gsync` repeat scaling-v3 and scaling-v3-gsync (same grids and time limits) with
  matsim-rust main at eec3c5f: #323 (spin-then-park barrier for global sync) and #324 (less scoring overhead in the
  mobsim, backpacking subscribes only to the event types it needs). Both use the binary `2e6d98a7a46b`. Submitted on
  2026-10-20: 91 runs of scaling-v4 (jobs 9588840-9588930) and 52 runs of scaling-v4-gsync (jobs 9588931-9588982),
  output in `output/experiments/submit-scaling-v4{,-gsync}.log`. Sums of the time limits are 50.8 and 58.5 node hours;
  scaling-v3 and scaling-v3-gsync used 10.1 and 7.6 node hours. All runs completed (exit 0) in 9.8 and 5.4 node hours
  and are in runs-svn (r6970). On the cluster they took 642G and 350G with `ITERS/` and plans; afterwards work used
  2.18 TiB of 3 TiB and 228k of 250k inodes (2026-10-20). Their `ITERS/` and plans were deleted before scaling-v5,
  see there.
  Results (one repetition per setting): #323 removes most of the cost of the barrier. At 0 %, RTR with global sync is
  4.79M at 1 partition (without 4.83M, scaling-v3-gsync 1.19M) and 36.1k at 192 (42.3k, 2.53k). With agents, global
  sync keeps 50-100 % of the RTR without it (lowest at 10 %, 96-192 partitions), and from 4 partitions on rust with
  global sync is 1.1-3.4 times as fast as DSim. #324 cuts the scoring cost per step at 1-8 partitions by about a third
  (overhead at 10 %: 37-43 % before, 23-29 % now). Without scoring, RTR is within 7 % of scaling-v3 up to 64
  partitions and within -10 %/+18 % at 96-192 (0 % differs as much there, so that is run-to-run noise). Open: with
  scoring on, 1 % and 3 % at 32-192 partitions are often 10-40 % slower than in scaling-v3 (1 % at 96: 40.9k
  instead of 66.2k). At 64-192 partitions, the scoring costs 5-17 us per step there in v4, about as much as at 10 %
  (11-19 us), but 1-6 us in v3. All those 1 % runs ran on genoa1230, the 3 % ones on several nodes. Repetitions
  would show whether #324 added a fixed cost per step. Cause found: commit 3e477073 of #324, see `pr324`, `poll`
  and `revert` below.
- `scaling-v5` and `scaling-v5-gsync` repeat scaling-v4 and scaling-v4-gsync (same grids and time limits) with
  matsim-rust main at e20838e: #326 (revert of 3e477073) and #325 (xml crate 1.4.0, only the XML events writer and a
  test). Both use the binary `a841419d22ae`. Submitted on 2026-10-20: 91 runs of scaling-v5 (jobs 9591312-9591402)
  and 52 runs of scaling-v5-gsync (jobs 9591403-9591454), output in `output/experiments/submit-scaling-v5{,-gsync}.log`.
  All runs completed (exit 0) in 10.0 and 5.6 node hours; fetched on 2026-10-21 and in runs-svn (r6971).
  Results (one repetition per setting; ratios of the median RTR):
  - The revert works: with scoring on at 32-192 partitions, v5 is 1.13-1.90x as fast as v4 at 1 % and 1.04-1.39x at
    3 % (except 3 % at 96, 32.7k, a single run with iterations from 30.9k to 40.6k), and as fast as or faster than
    v3 (1 % at 96: 77.5k, v4 40.9k, v3 66.2k). Scoring overhead in the mobsim at 32-192 partitions: 1 % 4-15 %
    (v3 8-32 %, v4 14-114 %), 10 % 20-26 % (v3 26-35 %).
  - At 1-4 partitions, the smaller backpacks did help: overhead at 10 % 30-36 % in v5, 23-29 % in v4, 37-40 % in v3;
    v5/v4 at 10 % scoring on is 0.90 (P=1), 0.95 (2), 0.91 (4). So the rest of #324 gains little at P=1 on Genoa;
    most of its gain at few partitions came from 3e477073.
  - 0 % and scoring off: unchanged against v3 and v4 (differences within run-to-run noise).
  - Global sync: v5-gsync is 1.11-1.50x as fast as v4-gsync at 1 % from 16 partitions and 1.06-1.26x at 3 %, about
    the same at 10 %. From 8 partitions it keeps 73-92 % of the RTR without global sync at 1 % and 79-105 % at
    3 %; at 10 % only 40-77 % from 64 partitions. Maxima: 1 % 56.7k (without 77.5k), 3 % 33.2k (40.2k), 10 % 11.4k (19.3k); DSim
    13.7k, 9.02k, 5.05k.
- Cleanup before scaling-v5 (2026-10-20, with the user's approval; before it 2.37 TiB and 239.8k inodes): deleted
  `ITERS/` and `output_plans.binpb` of all runs of scaling-v4 and scaling-v4-gsync (941 GB, now 29G and 25G) and of
  `output/commits/{pr324,poll,revert}` (134 GB, now 3.7G, 3.7G and 6.8G), and `output/commits/revert/build` (836
  files). That freed only about 2.4k inodes; each pair of scaling experiments adds about 11.8k (only about 900 of
  them in `ITERS/`), so the inode limit of 250k is close. Most inodes are outside this project.
- Fewer neighbors and better balance (2026-10-21, the user asked for it, see `neighbors_vs_parts` below):
  - matsim-rust branch `main-mode-neighbors` (local worktree `~/git/parallel_qsim_rust_worktrees/main-mode-neighbors`,
    on top of e20838e): 5f87d084 `SimNetworkPartition::find_neighbors` ignores links that allow modes but no main mode
    (pt is teleported), and `MetisOptions::min_conn` sets METIS's MinConn; c646f29c `imbalance_factor` is METIS's
    load imbalance (1.1 = 10 %; before, 1.1 became ufactor 1100, i.e. up to 2.1 times the mean). `metis.yml` now says
    2.1, which reproduces the networks `metis.<P>` with the new code.
  - New networks `berlin-v7.1.network.metis-minconn-const.<P>.xml.zst` (`input/partitioning/metis-minconn-const.yml`:
    MinConn, constant edge weights, imbalance 1.1), created locally with `partition_networks` built against the
    branch (a copy of `src/main/rust` with the path dependency pointing to the worktree; that build reproduces
    `metis.096` exactly). Committed by the user to shared-svn (r40477) on 2026-10-21. On the cluster, only
    `~/scratch/shared-svn/projects/rust-qsim/berlin-v7.1` is a working copy (its `.svn` is there, not in
    `~/scratch/shared-svn`): `svn update ~/scratch/shared-svn/projects/rust-qsim/berlin-v7.1/network`.
  - Compared (main-mode neighbors max at 96 / 192, links of the largest partition / mean, traffic of the busiest
    partition / mean): metis 14 / 13, 1.43 / 1.55, 3.5 / 4.6; MinConn with capacity weights 11 / 13; MinConn with
    constant weights 8 / 9, 1.05 / 1.04, 2.4 / 3.5. Traffic as vertex weight (`PreComputed`, node attribute
    `cmp_weight` = vehicles per day on the in-links from the MATSim 1pct `output_links.csv.gz`, without the pt links,
    which carry half of MATSim's volume) balanced the traffic to 1.08 at 9 / 9 neighbors, but the user rejected it:
    the volumes are not known beforehand and it is too complicated.
  - `scaling-v6` (`experiments/scaling-v6.toml`): only that network, 1pct, scoring on, events off, rust only, 13
    runs, time limits of v5 (30 min at 1-2 partitions, else 15). Binary `64f9c025149c` (matsim-rust c646f29).
    Submitted on 2026-10-21: jobs 9594167-9594179, output in `output/experiments/submit-scaling-v6.log`. All 13
    completed (exit 0, 1-6 min each) and are fetched (svn add, not committed yet).
  - Results against the 1pct runs with scoring of scaling-v5 (one run each, median RTR of iterations 1-9): from 16
    partitions on, v6 is 1.24-1.61 times as fast (96: 96.2k instead of 77.5k, now 7.2 times DSim; 128: 86.2k
    instead of 63.5k; 144: 77.5k instead of 53.9k; 192: 43.4k instead of 33.7k). Time per step at 96: 10.4 us
    (v5 12.9, v5 without agents 9.9); at 128-192 v6 with agents is about as fast as v5 without agents. 1 partition
    unchanged (6.48k). At 2 partitions faster (9.66k instead of 6.91k), at 4 and 8 slower (12.4k instead of 14.8k,
    18.5k instead of 28.4k): there the neighbors hardly matter and the traffic of the busiest partition does (traffic
    max/mean v6 vs v5: 1.20 vs 1.87 at 2, 1.60 vs 1.41 at 4, 2.03 vs 1.75 at 8). No 0pct runs with v6 yet, so the
    sync cost per neighbor with the new networks is not measured directly.
  - PR matsim-vsp/matsim-rust#328 merged on 2026-10-21 as 7fc31259; main also turns MinConn on by default
    (`min_conn` serde default true), so `metis.yml` says `min_conn: false` to keep reproducing `metis.<P>`.
  - Extension of scaling-v6 (2026-10-21, the user asked for it): the grid of scaling-v5 without global sync (pct
    1/3/10 scoring on and off, 0pct scoring on), same binary `64f9c025149c` as the first 13 runs (cluster still on
    the branch build). 78 runs, jobs 9594942-9595019, output in `output/experiments/submit-scaling-v6-rest.log`.
  - `dsim-scaling-minconn` (`experiments/dsim-scaling-minconn.toml`, settings `cluster-dsim.toml`): the grid of
    dsim-scaling on the networks metis-minconn-const, jar of dsim-scaling (`15df90a81a1d`, matsim-berlin ff27314),
    time limits about 2.5 times the elapsed times of dsim-scaling. 52 runs, jobs 9595020-9595071, output in
    `output/experiments/submit-dsim-scaling-minconn.log`.
  - Inodes: on 2026-10-21 work was at 250.55k of 250k inodes (grace period started). With the user's approval, the
    per-rank logs `runs/*/output/logs/log_process_<rank>.txt` (not fetched; `log_process_controller.txt` is kept) of
    scaling, scaling-v2, scaling-v3, scaling-v3-gsync, scaling-v4 and scaling-v4-gsync were deleted (27,324 files).
    A rust run at 192 partitions has 192 such logs, they make most of the inodes of an experiment.
  - Fetched on 2026-10-21 and in runs-svn (r6972): scaling-v6 87 of 91 runs and dsim-scaling-minconn 51 of 52 (all
    exit 0); still pending then: the 10pct runs with 1 and 2 partitions (rust, 4) and with 1 partition (DSim, 1).
    These finished (exit 0) and were fetched on 2026-10-22; all 91 + 52 runs are in runs-svn (r6973). 10pct, scoring on: 1 partition rust 583 (v5 551), DSim 584; 2 partitions rust 778 (v5
    604), DSim 855 (metis 592).
  - Results (median RTR of iterations 1-9, one run per setting, scoring on):
    - 0pct, wall time per step: v6 5.65 us at 96 partitions (v5 9.9), 6.7 at 128, 9.7 at 144, 19.8 at 192 (v5 24.3).
      Up to 96 partitions 0.54-0.73 us per neighbor; beyond, the time per step rises 3.5-fold from 96 to 192 at an
      almost constant maximum of 8-9 neighbors. So the drop at many partitions is not the neighbors but something
      that comes with the second socket and the full node (see the hypotheses in the conversation of 2026-10-21:
      cross-socket communication, no free core / SMT, NUMA, allocator).
    - v6 / v5 from 16 partitions on: 1pct 1.24-1.61, 3pct 1.06-1.74, 10pct 1.02-1.58; at 4 and 8 partitions slower
      (0.72-0.84), where the traffic of the busiest partition decides.
    - Maxima: 1pct 96.2k (96 partitions), 3pct 52.3k (128), 10pct 22.0k (128). Rust / DSim on the same networks: up
      to 7.2 (1pct), 6.0 (3pct), 4.5 (10pct).
    - DSim on metis-minconn-const against metis: mostly within -5 %/+10 % from 4 partitions on; at 2 partitions
      faster with agents (1.26-1.44), 0pct at 2 slower (36k instead of 88k). The new neighbor rule of matsim-rust does
      not apply to DSim.
  - `scaling-v6-gsync` (`experiments/scaling-v6-gsync.toml`, 2026-10-22, the user asked for it): global sync on the
    networks metis-minconn-const with the binary of scaling-v6 (`64f9c025149c`), grid and time limits of
    scaling-v5-gsync (pct 0/1/3/10, scoring on, 52 runs, at most 58.5 node hours). Jobs 9597097-9597148, output in
    `output/experiments/submit-scaling-v6-gsync.log`. All 52 completed (exit 0) in 5.5 node hours; fetched on
    2026-10-23 and in runs-svn (r6974). `GSYNC_EXPERIMENTS` is now scaling-v6-gsync and
    dsim-scaling-minconn.
    Results (scoring on, median RTR of iterations 1-9, one run each):
    - Global sync against scaling-v6: 0pct costs the barrier 0.4 us per step at 2 partitions, 1.1-1.9 at 16-48, 2.3-3.3
      at 64-192 (e.g. 96: 8.7 instead of 5.65 us). With agents, global sync keeps 70-98 % of the RTR at 1pct (70-80 %
      from 48 partitions on), 73-102 % at 3pct, but only 43-73 % at 10pct from 64 partitions on (192: 8.5k instead of
      19.6k): the barrier makes every step wait for the busiest partition of all, whose traffic is 2.4-3.5 times the
      mean there.
    - Against scaling-v5-gsync (networks metis): from 16 partitions on 1.14-1.64 times as fast at 1pct, 0.99-1.54 at
      3pct, 0.96-1.43 at 10pct; at 4 and 8 partitions 0.69-0.83 (traffic balance, as without global sync).
    - Maxima: 1pct 69.6k (96 partitions; v5-gsync 56.7k), 3pct 39.7k (96), 10pct 12.8k (96). Against DSim on the same
      networks: up to 5.2 (1pct), 4.4 (3pct), 2.8 (10pct).
  - Cleanup before scaling-v6-gsync (2026-10-22, with the user's approval; work at 2.93 TiB and 232k inodes): deleted
    `ITERS/` and `output_plans.binpb` of all runs of scaling-v5 and scaling-v5-gsync (in runs-svn r6971), about 940 GB;
    now 29G and 25G. scaling-v6 still has them (614 GB).
- Validation rust vs DSim (since 2026-11-10, see `input/v7.1/README.md` and the README section "Validation inputs"):
  settings `cluster-validation.toml` / `cluster-validation-dsim.toml`, experiments `validation-it0` /
  `dsim-validation-it0` (iteration 0, calibrated plans with pt, traffic x link dynamics, 1/3/10pct, 8 partitions) and
  `validation-it100` / `dsim-validation-it100`. Inputs: shared-svn `rust-qsim/berlin-v7.1` (working copy on the
  cluster at r40529 since 2026-11-10: `scoring.xml`, `plans-nopt*`) and the calibrated outputs in public-svn.
  - First submission by the user on 2026-11-10, only 1pct queue/FIFO (`--only pct=1 --only traffic=queue --only
    link=FIFO`): rust job 9667999 (binary `9d95764ea29b`, matsim-rust fceaa942, 87 s, of which 59 s simulation),
    DSim job 9668005 (jar `28fea3938c97`, bd866a1, 140 s); both exit 0. Deleted on 2026-11-11 with the user's
    approval (on the cluster and the uncommitted copies in runs-svn), because the user wants the it0 grid at 96
    partitions ("alles andere ist zu langsam"; the user wrote 92, there is no such network) and with matsim-rust
    #345 (route distances in experienced plans). The toml files now have `parts = [96]`.
  - matsim-rust #346 (merged 2026-11-11, main 6c7afc96) assigns person vehicles in `prepare_for_sim` by
    `qsim.vehicles_source` (default `modeVehicleTypesFromVehiclesData`, as in the DSim configs; the user wants no
    explicit setting). Before, the loader created one vehicle per person and type and overwrote the `vehicleTypes` of the
    2,777 commercial persons (1pct). With the calibrated `output_vehicles` (all `<person>_<mode>` already there with their
    types), rust now writes exactly the input vehicles. Local runs named `*-vehfix*` predate the merge and are outdated.
  - Resubmitted on 2026-11-11 with the user's go, cluster repo at ef04392 (Cargo.lock 6c7afc96, rebuilt):
    `validation-it0` 12 runs (jobs 9672912-9672923) and `dsim-validation-it0` 12 runs (jobs 9672924-9672935), 1/3/10pct x
    queue/kinematicWaves x FIFO/PassingQ at 96 partitions, limits 30/30/60 min. Output in
    `output/experiments/submit-{,dsim-}validation-it0.log`. All 24 completed (exit 0, rust 1.5-8 min, DSim 2.5-7
    min) and were fetched on 2026-11-12 (about 1 GB, mostly trips; svn add, not committed yet).
  - Plots in runs-svn (layout chosen by the user, 2026-11-12): `iterations-vs-dsim-2026/plots/<a>_vs_<b>/` (e.g.
    `validation-it0_vs_dsim-validation-it0`; first written as `plots/validation-it0/`, moved by the user's wish), one
    directory per pair named after the setting (`1pct_kw_pq`, with `_seed<n>` if seeds vary), plus `agreement.csv`
    (all pairs) and `README.md` (builds, command). Written by
    `uv run --group analysis python -m validation --experiment validation-it0` (pairs by run_id with
    `dsim-<experiment>`), about 16 MB per 12 pairs.
  - it0 results (rust - DSim, rel. mean diff of trav_time): car -2.2 to -3.6 % (median -14 s at 1pct, -40 s at
    10pct), truck/freight -1.5 to -3.9 %, pt +3.5 to +3.7 %, walk/bike/ride +0.2-0.3 %. Before #346 (local 1pct
    queue/FIFO), rust had about +6 % car hours. Trips only in one run: 44/111/~310 only in DSim, up to 760 only in rust
    at 10pct kinematicWaves (not checked why).
  - QSim reference (2026-11-12, the user asked for it): `qsim-validation-it0` (settings `cluster-validation-qsim.toml`,
    `ENGINE=qsim` in run-sim.sh: same jar and config as DSim, `controller.mobsim=qsim`, `qsim.numberOfThreads=12` as in
    the calibrated runs; network `.096` only so that the run ids match). 12 runs, jobs 9674261-9674272, output in
    `output/experiments/submit-qsim-validation-it0.log`. All 12 completed (exit 0, 2.5-10 min; logs confirm 12
    QSimEngineRunners and the qsim.* dynamics) and were fetched on 2026-11-12 (0.5 GB, svn add). Plots:
    `python -m validation --experiment validation-it0 --reference qsim-validation-it0` and the same for
    `dsim-validation-it0`, into `plots/<a>_vs_<b>/`. `plots/index.html` (`python -m validation.report`, also
    rewritten by every `--experiment` run; the user wanted one document to scroll through all figures) shows all
    comparisons side by side per setting, with an agreement matrix on top. QSim is violet
    `#4a3aa7` (blue `#2a78d6` until 2026-12-21, see the engine colors under Analysis), since 2026-12-17 in
    `iterations.plots.ENGINES` (`validation.plots.ENGINES` is the same dict); the
    scaling legends list only the engines in the data (`plots.present`).
  - Results with QSim (2026-11-12, car hours of the it0 runs with PassingQ, 1/3/10pct): calibrated MATSim run 29.1k /
    81.9k / 251k; QSim kinematicWaves 29.2k / 81.8k / 251k (reproduces the calibration), QSim queue 29.0k / 80.9k /
    245k; rust kinematicWaves 32.2k / 110k / 449k, DSim kinematicWaves 33.0k / 113k / 459k; rust queue 29.0k / 81.0k /
    246k, DSim queue 29.8k / 83.8k / 255k. So kinematicWaves of rust and DSim both deviate strongly from QSim, growing
    with the sample size (car +10/+34/+80 % vs. QSim), while with queue rust matches QSim within 0.3 % per mode (car
    median diff +2 s; DSim +3-4 %). The rust-vs-DSim agreement with kinematicWaves only meant both are off in the same
    way. Cause not investigated yet (a guess: the scaling of holes / backward wave with the sample size).
  - The trips of both runs are identical (sorted rows) to the local runs of the same setting
    (`output/validation/{rust,dsim}-1pct-pt-queue-fifo-selected`), so both engines are deterministic across machines.
    rust vs DSim as locally: 183,120 common trips, all with the same main mode; walk/bike/ride same distances and
    +1/+3/+3 s; car median trav_time -4 s (median |diff| 182 s), distance -167 m; pt +29 s.
  - Runs with matsim-rust b9b7618 (2026-11-12, the user asked for queue/PassingQ, 1/3/10pct, it0 and it100 with all
    three engines; whole Genoa nodes, because cpu-genoa is `OverSubscribe=EXCLUSIVE` and the user did not want the
    shared cpu-clx:large). Cluster repo at 775ac95, rust binary `ea40a6cfde35` (built 2026-11-12). The it0 runs of DSim
    and QSim are reused (jar bd866a1 unchanged); it100 of DSim and QSim (seed 1, queue/PassingQ) are new.
    - First submission, by the user: `validation-v2-it0` (jobs 9675272-9675274), `validation-it100` (9675275-9675277),
      `dsim-validation-it100` (9675278-9675280), `qsim-validation-it100` (9675281-9675283). rust it0 1pct and 3pct
      panicked in `transit_engine.rs:139` (bus `pt_N53---32583_0_*` from partition 72 to 77, which share no link,
      received in the tick it is due at stop `463053_bus`; the message recommends the global sync) and hung until the
      30 min limit. 10pct it0 (7.8 min) and it100 1pct (6 min for 101 iterations) completed without global sync; the
      pending it100 3pct/10pct were cancelled.
    - Since then all rust validation runs use global sync, in new experiments `validation-gsync-it0` (jobs
      9676056-9676058) and `validation-gsync-it100` (9676059-9676061), output in
      `output/experiments/submit-validation-gsync-it{0,100}.log`. Run ids end in `_gsync-on`;
      `python -m validation` pairs by run id without it (`pair_id`). For it100, pass the reference explicitly
      (`--experiment validation-gsync-it100 --reference dsim-validation-it100`). The completed runs without global sync
      can check that global sync does not change the results.
    - With global sync, `validation-gsync-it0` 3pct and 10pct panicked the same way (bus `pt_N53---32583_0_{3,12}`, 72 to
      77), and hung until the time limit; 1pct and all of it100 completed. Cause (2026-11-13): the arrival shift
      makes the hop 617893_bus -> 463053_bus 0 s (due in t+1), 72 and 77 are no neighbors, and the barrier of global
      sync was before sending, so a message of a non-neighbor was read one tick late at random. Fixed in
      matsim-vsp/matsim-rust#351 (main a96a8525): send, barrier, receive, and `receive_vehicles` always reads all
      arrived messages; mobsim workers report panics to the controller instead of hanging. Cluster repo at 08df990,
      binary `1b698e43a9d0`. The 3pct and 10pct runs were deleted (only logs) and resubmitted with `--update-binary`
      on 2026-11-13 (jobs 9677463-9677464, output in `output/experiments/submit-validation-gsync-it0-rerun.log`,
      old manifest in `manifest.csv.bak-20261113`); 1pct keeps `ea40a6cfde35` (b9b7618).
      Both completed (exit 0, 2.9 and 7.9 min). Fetched on 2026-11-13 with `validation-gsync-it100`,
      `dsim-validation-it100` and `qsim-validation-it100` (svn add, not committed). Plots written for gsync-it0 and
      gsync-it100 against DSim and QSim and for DSim-it100 against QSim. Results (queue/PassingQ, rel. mean diff of
      trav_time): rust vs QSim car +0.1-0.6 %, truck -0.5-+0.3 %, ride +0.3 % (it0 and it100); DSim vs QSim car
      +2.9-4.0 %, truck +2.1-3.9 %. it100 without global sync (1pct) has identical outputs to gsync-it100 1pct.
  - Renamed on 2026-11-13 (the user found rust with and without global sync confusing, since the results are the
    same), on the cluster, in runs-svn and in `experiments/`: `validation-gsync-it0` -> `validation-it0`,
    `validation-gsync-it100` -> `validation-it100`, run ids without `_gsync-on` (manifest, runs.csv, params.json,
    run.env and the submit logs rewritten; `params.json` still says `global_sync: true`). Global sync is now set in the
    rust configs `input/v7.1/berlin-v7.1.<pct>pct.{pt,nopt}.config.yml` (`global_sync: true`), not in the grid. The
    earlier rust runs moved to `archive/` (cluster `output/experiments/archive/`, runs-svn `archive/`, toml files
    `experiments/archive/`): `validation-it0` (6c7afc96, 12 settings with kinematicWaves; its plots in runs-svn
    `plots/archive/`), and only on the cluster `validation-v2-it0` and `validation-it100` (b9b7618, without global
    sync). So `validation-it0` and `validation-it100` are now the gsync runs; older mentions above refer to the
    archived experiments of the same name. The cluster repo still has the old toml files until a `git pull`.
  - Debugging of kinematicWaves, QSim vs. DSim (2026-11-24, from another session, the one on the DSim fix
    matsim-libs#5307): `qsim-scaled-inflow-it0` (QSim with the inflow capacity scaled by the flow capacity factor,
    jar of `../matsim-berlin-scaled-inflow`), `qsim-scaled-inflow-ptpce0-it0` and `dsim-ptpce0-it0` (transit vehicles
    with pce 0). The user does not want to keep them: with the user's approval, moved on the cluster to
    `output/experiments/archive/` (with their submit logs), and their toml files, settings
    `cluster-validation-qsim-scaled-inflow.toml` and `input/v7.1/berlin-v7.1.output_transitVehicles.pce0.xml.gz` to
    `output/experiments/archive/qsim-scaled-inflow-inputs/`. Still there: `../matsim-berlin-scaled-inflow`,
    `matsim-libs` on `ph/qsim-scaled-inflow` and `2027.0-qsim-scaled-inflow` in `~/.m2`. In runs-svn, also with the
    user's approval, moved to `archive/` and their two comparisons to `plots/archive/` (committed in r7040);
    `plots/index.html` reverted to r7038, without them. The user will run them again once all fixes are merged. The
    untracked local copies of the 5 files were removed on 2026-11-26 (the user asked for it; byte-identical to the
    cluster archive, checked by sha256).
- `scripts/cluster/archive/hotpath.sh [name]` (2026-10-20, written because the user finds rust at many partitions
  unsatisfying): builds with `--features hotpath` into `src/main/rust/target/hotpath` (not `target/release`) and runs
  10 cases in one job on one node: 1 % and 3 % at 32/96/192 partitions with hotpath (scoring on, at 96 also off), and
  the plain binaries of scaling-v4 and scaling-v3 at 1 %, 96 partitions, scoring on. Output in
  `output/hotpath/<name>/` (outside `out_root`, no `manifest.csv`, not fetched by `fetch`; rsync command in the
  script header). `hotpath.json` sums each function over all threads, so it shows no imbalance between partitions;
  waiting for the neighbors is in `message_broker::send_recv`.
- `hotpath-v4b` (job 9590091, 2026-10-20, 28 min on genoa1143, all 10 cases exit 0; 34G on the cluster, fetched
  without plans to the gitignored local `output/hotpath/hotpath-v4b`, not in svn). `hotpath-v4` is the first
  submission (job 9590088, 2G), which ran only its first case: `srun` swallowed the list of cases on stdin (fixed
  in 183d301). Results:
  - Same node, 1 %, 96 partitions, scoring on, plain binaries: v4 RTR 48.9k (45.3k in hotpath-v4), v3 70.9k. So
    the slowdown of scaling-v4 is the code, not genoa1230. Without global sync, #323 only adds the barrier at the
    end of the mobsim, so it comes from #324 (without scoring, scaling-v4 was not slower).
  - hotpath wraps the partition channels, which costs a lot: RTR 2.3x lower at 96 partitions, 3x at 192, 1.25x at
    32; `send_recv` is 90-96 % of `do_sim_step` there and mostly measures that. Do not use these runs for RTR.
  - The work of a partition outside `send_recv` is tiny: 3 µs per step at 1 % and 96 partitions, 5 µs at 3 %
    (move_nodes + move_links about 1.4 and 3.3 µs). Without agents, a step takes 9.9 µs at 96 partitions (scaling-v4,
    0 %). At many partitions the mobsim is bound by the synchronization and the waiting for the slowest neighbor.
  - Scoring as computation is small: at 1 %, 96 partitions, the backpacking functions take 4 s and the scoring
    handlers about 18 s more in `process_event` (190 ns per event, 95M events), summed over all threads and 10
    iterations, i.e. about 25 ms per partition and iteration. Without hotpath, scoring costs 1.2-1.7 s per
    iteration of the mobsim there (scaling-v4: 3.17 s with, 1.48 s without scoring; plain v4 on genoa1143: 2.65 s
    with scoring). So scoring slows the mobsim through waiting, not through its own work. A guess, not checked: partitions poll for 50 µs (`POLL_BEFORE_BLOCKING`) and then block,
    so slightly longer steps of busy partitions cause blocking and slow wake-ups that spread to the neighbors.
  - `process_event` per event gets slower with more partitions at the same number of events (1 %: 289 ns at 32,
    413 at 96, 719 at 192 partitions).
  - The commits of #324 were compared in `pr324`, see below.
- `scripts/cluster/archive/commits.sh [name]` (2026-10-20): builds berlin_iterations_v7 without hotpath for several
  matsim-rust commits (`COMMITS`), from a copy of `src/main/rust` in `output/commits/<name>/build` with matsim-rust
  `{ git, rev }` and its own target dir (`src/main/rust`, its Cargo.toml/Cargo.lock and `target/release` are not
  touched), and runs `CASES` x `REPETITIONS` in one job on one node, the repetitions interleaved. Output in
  `output/commits/<name>/` (outside `out_root`; rsync command in the script header). The build dir (7.3k files,
  3.4G) is not needed once the binaries are in `bin/`; delete it after asking.
- `pr324` (job 9590368, 2026-10-20, 21 min on genoa1244, all 20 runs exit 0; build dir deleted with the user's
  approval, 39G and 2.4k files left on the cluster; fetched without plans to the gitignored local
  `output/commits/pr324`, not in svn): 1 %, 96 partitions, run.env of scaling-v4, two repetitions. RTR (median of
  iterations 1-9) of the two repetitions, scoring on: f91a7b2 63.5k/73.5k (scaling-v3 binary 71.7k/70.6k),
  47cb835c (#323 merged) 67.2k/70.3k, 2c4135cf 69.2k/71.3k, 99a27380 69.1k/70.9k, 3e477073 55.8k/61.0k, f2f49a27
  46.5k/51.9k (= eec3c5f; scaling-v4 binary 54.7k/51.2k). Scoring off: v3 77.1k/82.4k, v4 81.7k/81.0k.
  - The slowdown comes from 3e477073 (smaller backpacks and vehicle occupants). All 5 binaries before it (each with
    its own code layout) reach 66.9-70.9k (medians of 18 iterations), all 3 from it on 47.7-58.3k (3e477073 58.3k,
    f2f49a27 47.7k, v4 binary 52.1k): about -24 % on average. If the layout alone spread the binaries at random, the
    3 slowest would be exactly these 3 with a chance of 1 in 56. #323, 2c4135cf and 99a27380 do not change the RTR.
  - Iteration 0, where all builds start from the same plans, shows the same split (before 3e477073 mostly
    51-58k, from it on 38-48k). So it is the mobsim itself, not other plans through scoring and replanning.
  - f2f49a27 only removes `Backpack::handle_event` and `PartialPlan::handle_event`, which only tests call, so the
    code that runs is that of 3e477073 (in the binaries, only 24 of 5.9k functions differ: TypeId constants, which
    depend on the rev, and unrelated code; 47 of the 242 functions of the mobsim, events and scoring sit at another
    alignment). It was 18 % slower than 3e477073 here, but not in `poll` on another node (59.3k vs. 57.3k), so that
    was run-to-run noise, not the code layout. From 3e477073 on, runs of the same binary spread much more (in
    `poll`, 3e477073: 63.1k and 51.5k) than before (99a27380: 69.1-72.7k in four runs on two nodes).
  - Not understood: from the code, 3e477073 should make backpacking cheaper, and hotpath shows that the backpacking
    work is small. It (a) boxes `pt_description` in `PartialRoute` (one allocation per pt leg) and (b) replaces the
    `IntSet` of the persons per vehicle by `VehicleOccupants` (first person inline, others in a `Vec`; no allocation
    per vehicle). Blocking does not explain it, see `poll`.
- `poll` (job 9590823, 2026-10-20, 23 min on genoa1168, all 20 runs exit 0; target dir deleted by the script,
  outputs on the cluster, fetched without plans to the gitignored local `output/commits/poll`, not in svn): 99a27380,
  3e477073 and f2f49a27 with `POLL_BEFORE_BLOCKING` = 10 ms instead of 50 us (partitions practically never block),
  built from a changed copy of cargo's checkout (path dependency), against the binaries of pr324. Two repetitions,
  RTR as median of the 18 iterations 1-9 of both, 50 us -> 10 ms:
  - 1 %, 96 partitions, scoring on: 99a27380 71.7k -> 60.6k, 3e477073 56.1k -> 50.0k, f2f49a27 58.9k -> 49.5k.
    Scoring off, 99a27380: 78.8k -> 73.7k. 1 %, 192 partitions, scoring on, f2f49a27: 25.5k -> 26.3k.
  - Longer polling does not help: at 96 partitions all builds get 6-16 % slower, at 192 nothing changes. So
    blocking and slow wake-ups are not what limits the mobsim there (the guess from hotpath-v4b is wrong). Why
    polling costs is not checked (maybe lower clock rates of the busy cores, or contention on the channels).
  - With 10 ms, 3e477073 is still 17 % slower than 99a27380. So its slowdown is not amplified by blocking, and the
    gap of 99a27380 to 3e477073 is reproduced on a second node (71.7k vs. 56.1k with 50 us).
- `revert` (job 9591134, 2026-10-20, 36 min on genoa1054, all 28 runs exit 0; outputs on the cluster, fetched
  without plans to the gitignored local `output/commits/revert`, not in svn): eec3c5f (= scaling-v4) with all of
  3e477073 taken back (`patches/revert-3e477073.patch` = `git diff 3e477073 99a27380 -- matsim_rust/src`; the scoring
  unit tests and `test_scoring`, incl. the reference experienced plans of equil, pass), `eec3c5f_copy` built the same
  way without the patch, and binaries of pr324. RTR as median of iterations 1-9 of all repetitions, scoring on:
  - 1 %, 96 partitions, 4 repetitions: revert 70.6k (66.1-74.1k per run), eec3c5f_copy 47.3k (43.3-56.5k),
    f2f49a27 54.2k, 99a27380 73.2k, f91a7b2 68.5k.
  - 3 %, 96 partitions: revert 40.5k, f2f49a27 34.2k (+18 %). 1 %, 192 partitions: revert 34.4k, f2f49a27 26.2k
    (+31 %). For comparison (other nodes, one run): scaling-v3 66.2k / 38.1k / 33.0k, scaling-v4 40.9k / 33.4k /
    27.1k, DSim 13.4k / 8.4k / 11.0k.
  - So 3e477073 causes the slowdown of scaling-v4 with scoring on, and taking it back restores the RTR of
    scaling-v3 (and the small spread between runs). Which of its two changes, (a) or (b), is responsible is not
    known. The revert is matsim-vsp/matsim-rust#326, merged on 2026-10-20 (main e20838e) and measured in
    `scaling-v5`. Not measured here: few partitions (P=1-8), where #324 had measured a gain of the smaller backpacks
    on a laptop.
- Raptor benchmark B6 (2026-11-24, the user asked for it, see `scripts/archive/raptor-benchmark/`): a bundle built on the Mac
  (`bundle.sh`: matsim jars of bd2ff64ce56 and ee6bd3c66a0, classes, 364 lib jars, 243M) copied with the user's
  approval to `output/benchmark/raptor/b6-lise-1/bundle` (outside `out_root`, not fetched by `fetch`) and run by
  `slurm.sh` on one exclusive Genoa node (2 h limit): job 9719053, 5 forks x 4 variants plus TimetableUpdateBenchmark.
  Fetch without the bundle with the rsync command in the header of `slurm.sh`. Completed (exit 0, 50 min on
  genoa1237) and fetched on 2026-11-24 to the gitignored local `output/benchmark/raptor/b6-lise-1` (`summary.md` by
  `src/main/python/scripts/archive/raptor_benchmark.py`); the bundle is still on the cluster. Follow-up `b6-lise-2` (same day,
  the user asked for it, not on the Mac): bundle with the parse encodings, `TransferFilterCount` (removed afterwards
  with the user's approval; its numbers are only in the local `b6-lise-2/summary.md`) and the JFR switch of
  `run.sh`, created on the cluster as `cp -al` of the old bundle plus `rsync -rlpc` of the 5 changed files (the other
  files are hard links, no new space or inodes); job 9719497 (45 min limit) with
  `--export='FORKS=1,JFR=1,TRANSFERS=1,VARIANTS=base/schedule branch/option branch/versioned'`. Completed (exit 0,
  9.4 min on genoa1027; `--export` with spaces in a value works) and fetched to the gitignored local
  `output/benchmark/raptor/b6-lise-2` (JFR files about 10 MB each). `b6-lise-3` (same day, the user asked for it):
  branch jar of matsim-libs d10a5bfbec5 (local commit on `ph/raptor-timetable`, not pushed: the next departure of a
  version is searched from that of the schedule), bundle as `cp -al` of b6-lise-2 plus 5 changed files; job 9719619
  (1:15 limit) with `--export='FORKS=5,UPDATES=0,VARIANTS=base/schedule branch/option branch/versioned'`. Completed
  (exit 0, 39 min on genoa1212), fetched to the gitignored local `output/benchmark/raptor/b6-lise-3` on 2026-11-26.
  Result: no gain (versioned 6364 µs per request, b6-lise-1 6387; versioned / option 1.250 instead of 1.254; base and
  option within 1 % of b6-lise-1 on another node, all 2000 routes identical). In the profile of b6-lise-2, two thirds
  of the samples of the old search are on the read `times[order[mid]][column]`: the cost is the first cache miss on
  the row of a departure (rows of all departures about 14 MB, `data.departures` 0.3 MB), not the number of steps.
  d10a5bfbec5 was removed again from `ph/raptor-timetable` with the user's approval (2026-11-26, branch back at
  ee6bd3c66a0 as on GitHub). The bundles of b6-lise-1 to -3 on the cluster were deleted with the user's approval on
  2026-11-26 (results are on the cluster and in the local `output/benchmark/raptor/`, the bundles also locally).
- `qsim-scaled-inflow-it0` (2026-11-24, the user asked for it): why DSim (and rust) are much slower than QSim with
  kinematicWaves (car +13/+38/+85 % at 1/3/10pct, queue +3-4 %). QSim scales flow and storage capacities with
  `flowCapacityFactor` but not the inflow capacity from the fundamental diagram; DSim scales the vehicles' pce instead,
  so its inflow capacity is effectively scaled. In the Berlin network the fundamental diagram (1455-1739 veh/h per
  lane) is below the capacity (about 2040) on practically all roads from 40 km/h on. Check: QSim with the scaled
  inflow capacity (matsim-libs `ph/qsim-scaled-inflow` fc8e73e6ef5, on top of the #5239 fix 219c858240f).
  - Build, with the user's approval: `~/scratch/iterations-rust/matsim-libs` (new; 99da89af from GitHub with depth 1 plus
    the branch from a git bundle; POMs set to `2027.0-qsim-scaled-inflow`, uncommitted), only the core installed into
    `~/.m2` (`install -DskipTests -pl matsim -am`, Maven 3.9.5 of the matsim-berlin wrapper in `~/.m2/wrapper`).
    matsim-berlin branch `ph/v7.1.1-dsim-scaled-inflow` (769d2e49, only org.matsim:matsim at that version; parent and
    contribs stay 2027.0-PR5308, built from the same base 99da89af) in the local clone
    `~/scratch/iterations-rust/matsim-berlin-scaled-inflow`, jar `...-v7.1.1-5-g769d2e4.jar` (sha256 2e740df6ad07).
    Not a worktree: git-commit-id-maven-plugin then takes the describe and SCM-Revision of the main checkout (also with
    native git). Settings `cluster-validation-qsim-scaled-inflow.toml` point to that clone, so the other experiments
    keep the newest jar of `../matsim-berlin`.
  - 6 runs (kw and queue, PassingQ, 1/3/10pct), jobs 9719094-9719099, all exit 0 in 2.5-10 min, fetched (svn add, not
    committed). `python -m validation` refuses two QSim experiments; QSim new vs old was computed with
    `validation.plots.agreement` directly.
  - Results (rel. mean diff of trav_time): DSim vs scaled QSim car +2.7/+2.4/+2.1 % (before +13/+38/+85 %), truck
    +2.5/+2.6/+2.1 %; queue identical to qsim-validation-it0 (trips and times), so nothing else changed in the QSim.
    Scaled vs old QSim, kw: car +10/+35/+82 %. pt: +14.3/+1.7/+0.1 % (DSim vs scaled QSim -12.3 % at 1pct): the
    transit vehicles have pce 1 in every sample (pt is not sampled), so in QSim with scaled capacities a bus counts as
    1/f cars, and the fundamental diagram ignores the large capacity of the pt links. DSim does not scale transit
    vehicles (TransitQVehicle), so a bus is one real vehicle there.
  - All 19,098 transit routes run on pt links only (none allows car, all 100000 veh/h). Follow-up (2026-11-24, the user
    asked for it): `qsim-scaled-inflow-ptpce0-it0` (same jar) and the control `dsim-ptpce0-it0` (jar of
    dsim-validation-it0), kw/PassingQ, 1/3/10pct, with `input/v7.1/berlin-v7.1.output_transitVehicles.pce0.xml.gz`
    (the calibrated output_transitVehicles, identical for all pct, with the 7 `pce="1.0"` set to 0.0; sha256
    8c0174ee6289; untracked here and on the cluster), passed by `extra_args = ["--config:transit.vehiclesFile=..."]`
    (relative to the config). Jobs 9719442-9719444 and 9719446-9719448, all exit 0 in 2.3-9.8 min, fetched (svn add,
    not committed); the written output_transitVehicles have pce 0.0.
  - Results: DSim vs QSim, both pce 0: car +2.7/+2.4/+2.7 %, truck +2.3/+2.5/+2.5 %, pt +0.2/+0.1/+0.2 %, i.e. as the
    +3-4 % of queue (fractional link travel times of DSim). QSim pce 0 vs qsim-validation-it0: pt +0.1/0.0/+0.1 %, so the
    pt slowdown of the scaled inflow is gone; car still +10/+35/+81 %. DSim pce 0 vs pce 1: identical trips and times.
- Cleanup of `~/scratch/iterations-rust` on 2026-11-24, with the user's approval (before 562 GB and 87k inodes, after
  146 GB and 45k; the user quota was at 713 GiB and 200k inodes): deleted `ITERS/` and `output_plans.binpb` of all 52
  runs of scaling-v6-gsync (327 GB; `output_experienced_plans.binpb` kept, now 25G), `output/hotpath` (37 GB; v4b
  without plans in the local gitignored `output/hotpath`), the checkout `matsim-rust` (26 GB; branch
  `claude/magical-allen-jqkeh8` is on GitHub), `output/experiments/example` (16 GB, the first test of 2026-10-13, never
  fetched), `archive/validation-v2-it0` and `archive/validation-it100` with their submit logs (only on the cluster,
  superseded), the build of the scaled inflow capacity (`matsim-libs` on `ph/qsim-scaled-inflow`, which is on GitHub,
  `matsim-berlin-scaled-inflow`, its logs and bundle, and `2027.0-qsim-scaled-inflow` of matsim, matsim-examples and
  matsim-all in `~/.m2`; the archived qsim-scaled-inflow runs keep their jar in `bin/`) and `pqb-integration` (a second
  checkout on `ph/run-routing`, merged). Left for the user to decide: `archive/validation-it0` (14.8 GB),
  `archive/dsim-validation-it0` (7.7 GB) and `routing-example` (1 GB, not fetched).
- Exogenous pt delays on Berlin (2026-12-03, the user asked for it; design in `docs/exogenous-pt-delays.md`, local runs
  by `integration/berlin-delays/run.sh`):
  - Settings `cluster-delays.toml`: `run-routing.sh` with `routers = 8`, `ROUTER_THREADS = 24`,
    `ROUTER_ARGS = "--request-log"` and the router config `integration/berlin-delays/router-config.xml`. `[fetch]`
    `target = "output/cluster"` (local, not versioned, so `fetch` adds nothing to svn), extra files: trips, legs, the
    request logs of all routers and the events of delays-invehicle.
  - The runs differ only in arguments of the simulation, so cluster.py has the optional grid key `variant` (664c924):
    `[variants]` in the experiment maps a name to a list of arguments, which come after `extra_args`; run ids end in
    `_variant-<name>`.
  - Cluster repo switched with the user's approval from main (ccbbe97) to `ph/timetable-updates` (d543a92); binary
    `ac193e6ee0e5` (matsim-rust c7a5f223, built 2026-12-03). `./mvnw package` fails on the cluster: the parent POM
    `org.matsim:matsim-all:2027.0-SNAPSHOT` (matsim-libs with timetable updates) exists only in the local `~/.m2`. So the
    router jar `parallel-qsim-berlin-1.0-c36ad13.jar` was built locally and copied with rsync into the cluster repo root
    (sha256 cee1e47617ff). A newer router jar has to go the same way.
  - `berlin-delays`: 1pct, 128 partitions (metis-minconn-const), 8 routers with 24 threads each, every router on its own
    node (9 nodes per job), Δ = 60 s, g = 120 s, variants base, base-pretrip, delays, delays-pretrip and
    delays-invehicle (delays D01: p 0.446, mean 180 s, seed 1; horizon 600 s). Jobs 9733498-9733506 (even numbers).
    `berlin-delays-g0`: the same with `--information-delay 0`, only base-pretrip, delays-pretrip and delays-invehicle
    (without requests g changes nothing), jobs 9733508-9733512. Submitted on 2026-12-03, output in
    `output/experiments/submit-berlin-delays{,-g0}.log`. All 8 completed (exit 0, 2.5-3.4 min), each with 8 request
    logs and "Timetable stream ended" from all 8 routers, no failed request. 3.3G and 2.2G on the cluster; fetched on
    2026-12-04 (283 and 236 MB); `berlin_delays.py --experiment` wrote `summary.md` next to the runs.
  - Results: with g = 120, the trips (trip_id, main mode, departure, travel time) of all 5 variants are identical to the
    local runs with 8 partitions and one router. g = 0 against g = 120: 0.3 % of the pt trips differ; delays-pretrip
    -8.7 h (-0.77 s per pt trip) of the +610 h that the delays cost, delays-invehicle the same (-8.3 h); the gain of
    in-vehicle rerouting is the same (-243 h).
  - Wall time: `run_mobsim_phase` includes the wait at the initial barrier until all routers are up (27.7 s in base,
    26-40 s in all runs), so compare `simulation::run` of rank 0 (the column "sim loop [s]" of `berlin_delays.py`,
    since 2026-12-04; before it was "mobsim [s]", `run_mobsim_phase`). `simulation::run` with g = 120: base 15.3 s
    (local, 8 partitions: 16.8), delays 14.5 (17.2), base-pretrip 36.7 (61.2), delays-pretrip 46.9 (64.4),
    delays-invehicle 43.8 (61.8); with g = 0 83.1, 71.4 and 71.0. Routing per request 6.4 ms on average (local 3.0),
    wait for the snapshot 244-320 ms with g = 120 (local 491-526) and 591-757 ms with g = 0. One run per setting.
- Mobsim investigation (2026-12-04 to 2026-12-07, the user asked for it: why the mobsim with routers is slower than in
  the HEART paper). All runs: 1pct, 128 partitions (metis-minconn-const), scoring on, events off unless said, one
  iteration, binary `ac193e6ee0e5` (matsim-rust c7a5f223), pt config with global sync. Fetched to the gitignored local
  `output/cluster/<name>`. Evaluation: `uv run --group analysis python scripts/archive/mobsim_investigation.py <dir> ...` in
  `src/main/python` writes `investigation.md` next to the runs (loop = `simulation::run` of rank 0).
  - Settings: `cluster-mobsim.toml` (`run-sim.sh`, no routers) for A, `cluster-delays.toml` for B and C; `[run_env]` in
    an experiment overrides the settings (e.g. `ROUTER_ARGS`). The TRACE config
    `input/v7.1/berlin-v7.1.1pct.pt.trace.config.yml` writes the spans per routing request (`blocking_recv` etc.) to
    `output/instrument/routing_process_<rank>.parquet`, but also profiles of all ranks (about 2 GB per run). Do not
    `fetch` TRACE experiments: `collect`, then `rsync --files-from` with the files of `[fetch]` plus
    `instrument_process_{0,controller}.parquet` and `routing_process_*.parquet` (11 MB per run).
  - `mobsim-a0` (jobs 9734931-9734934, scaling config with and without global sync): all 4 failed with the panic "No
    scoring parameters configured for network mode truck"; `berlin-v7.1.1pct.config.yml` has no scoring section, which
    matsim-rust needs since #343. Not fixed, still on the cluster (19M); A1 replaces it.
  - `mobsim-a` (jobs 9734935-9734944, 10 runs, no routers): loop A1 (pt teleported, no global sync) 1.98 s, A2 (+ global
    sync) 3.43, A3 (+ transit vehicles, queue/FIFO) 4.17, A4 (kinematicWaves/PassingQ as in the config) 3.75, A5 (+
    events) 9.19. scaling-v6 at 128 partitions (iteration 0): 1.78 s, with global sync 2.67 s, so the binary has hardly
    regressed. Events cost 5.4 s; berlin-delays ran with events on.
  - `mobsim-b` (jobs 9735082-9735112, 16 runs, router jar cee1e47617ff), `mobsim-b-sync` (9735114-9735124, 6 runs,
    horizon 0) and `mobsim-b-trace` (9735126-9735132, 4 runs, TRACE), submitted on 2026-12-04, all exit 0. Loop (median
    of the repetitions): adapter 5.4 s, snapshots (interval 60, g = 120, no requests) 5.6, pretrip (horizon 600, no
    versions) 21.4, pretrip-g600 25.2, -g300 27.1, -g120 31.7, -g60 39.4, -g0 67.9; delays-pretrip-g120 33.7, -g600
    26.4, delays-invehicle-g120 33.1; synchronous (horizon 0) sync 258, sync-g120 303, sync-g0 316. Speedup of pretrip
    over sync: 12.0 without versions, 9.6 at g = 120, 4.7 at g = 0 (HEART paper: 19.5 and 15.5). At g = 120 against
    snapshots: the requests cost 16 s, the versions 3.7 s (g600 - pretrip), the smaller slack 6.5 s (g120 - g600).
    TRACE costs a lot (pretrip 46.8 s, sync 278 s): use the TRACE runs only for the spans.
  - Part C, timestamps of the routers (8d21367): `--request-log` also writes the unix ns `arrival_ns` (gRPC transport,
    `ArrivalTracer`), `start_ns`, `ready_ns` (version available, only requests that waited), `routing_start_ns` and
    `sent_ns`; `--timetable-log` writes `timetable.csv.gz`, one line per iteration start and delta (received, locked,
    applied, settled, done). Router jar `parallel-qsim-berlin-1.0-9f5bec7.jar` (sha256 cc4a7c682cb7), built locally on
    2026-12-07 and copied to the cluster repo root; cluster repo at 9f5bec7.
  - `mobsim-c` (jobs 9743675-9743689, odd numbers; pretrip, -g0, -g120, -g600, two repetitions) and `mobsim-c-trace`
    (job 9743691, pretrip-g120 with TRACE), submitted on 2026-12-07, all exit 0 in 2.2-3.1 min; fetched (244M and 58M,
    the trace run by `rsync --files-from`). Loop as in mobsim-b (20.2, 25.5, 32.0, 68.2 s), so the logs cost nothing.
  - Results of C:
    - The routers are not the bottleneck: queue before `getRoute` p95 <= 0.25 ms (> 1 ms for 0.1-0.5 % of the
      requests), requeue after the version p95 <= 0.3 ms, lock, apply and settle of a delta p95 <= 0.06 ms. A delta
      arrives p50 0.3-4 ms after the simulation reached 60 k. The p95 over all deltas (20-32 ms) is an artifact of
      sim hours 0-3: there are few requests, so the estimate of the wall time is poor (p95 80-400 ms, also negative
      values). From hour 5 on, p95 is 4-17 ms (checked in mobsim-e on 2026-12-14). Routing p50 1.6-2.3 ms, p95
      20-26 ms. That gRPC and the routing share one executor does not matter.
    - The lateness estimate from the router logs alone (wall clock of the router against `now` of the requests) holds:
      in mobsim-c-trace, 98 % of the 2,702 requests that blocked more than 1 ms (`blocking_recv`, joined by
      `request_uuid`) are estimated late, 0.3 % of the others; estimate - blocking median -0.23 ms; router clocks within
      0.2 ms of the simulation node (genoa1022: 1 ms). The union of the estimate is 78 % of the real one (15.1 of
      19.4 s).
    - Main finding: 2,570 requests per run (4.3 %) have `now == departure_time` (slack 0): trips after an activity of
      duration 0 (the agent arrives after the planned end of the activity and leaves at once; previous trip mostly pt).
      The horizon cannot send them earlier, 94 % of them block, and with global sync each one stalls all partitions
      (p50 1.8 ms, p95 23 ms). Estimated late union with slack 0 / > 0: pretrip 10.4 / 0.35 s, g600 12.8 / 0.85, g120
      12.4 / 3.4, g0 13.4 / 24.3 (real blocking in mobsim-c-trace 15.3 / 4.1). So of the about 15 s that the requests
      add in pretrip, at least 10.4 s (about 13 s with the underestimate) are these requests. Not decided how to handle
      them (ideas: ask earlier when the agent will be late, or a minimum slack before the departure). Tables: sections
      "Lateness by slack" and "Check of the lateness estimate (TRACE)" of `mobsim_investigation.py`.
    - Open: sim hour 0 takes 1.7-1.9 s with versions instead of 0.4 s; the first request (t = 0) blocks 1.5 s.
  - Part D, early requests (matsim-vsp/matsim-rust#368, branch `ph/early-requests`, 2026-12-07, the user asked for it
    and wanted the runs before the merge): an agent whose predicted arrival at the next main activity is after its
    wake-up (planned end minus the horizon) asks for the trip after it already when it leaves the activity before,
    with the predicted departure D; at the activity it takes the answer if it departs at most `tolerance` after D,
    otherwise it asks again. Option `--early-requests <tolerance_s>` of `berlin_iterations_v7` (needs `--horizon`).
    The same PR makes teleportation take the travel time of the route first, as MATSim does; Berlin does not change
    (the five local berlin-delays runs give the same trips as with c7a5f223).
  - Local check (`integration/berlin-delays/run.sh base-pretrip-early delays-pretrip-early`, 8 partitions, 1 router,
    g = 120, tolerance 5 s; old runs moved to the gitignored `output/integration/berlin-delays/c7a5f223/`): slack-0
    requests 2,570 -> 452 (423 of them asked again after a dropped answer), 5,406 early requests of which 815 asked
    again, loop 59.9 -> 53.5 s; with delays 2,583 -> 560, 1,001 asked again, 59.2 -> 52.8 s. Trips: 17 and 20 of 183k
    differ (+2.2 h, +2.7 h).
  - `mobsim-d` (settings `cluster-delays.toml`, binary `ac70ea01ce54` of matsim-rust 21f3da26 built on 2026-12-08,
    cluster repo at 8ef719a, router jar 9f5bec7): pretrip-e5, pretrip-g0/-g120/-g600-e5, pretrip-g120-e60, the control
    pretrip-g120 (the new binary without the option), delays-pretrip-g120-e5 and its control delays-pretrip-g120, two
    repetitions, 20 min limit. 16 jobs (9 nodes each), 9747368-9747398 (even numbers), submitted on 2026-12-08, output
    in `output/experiments/submit-mobsim-d.log`. Evaluation: `mobsim_investigation.py` (columns "early" and
    "re-asked" of "Lateness by slack", section "Trips against the control").
    All 16 completed (exit 0, 2.1-3.0 min) and were fetched on 2026-12-09 (467M, `investigation.md` next to the runs).
    The fetch only works while the Mac is awake: on battery with the lid closed, the shared ssh connection breaks
    ("mux_client_request_session: read from master failed: Broken pipe") and `collect` hangs.
  - Results of D (median loop of two repetitions, union of the estimated late intervals as mean of both):
    - Loop: control pretrip-g120 33.1 s (mobsim-c 32.0), e5 26.8 (-19 %), e60 24.2 (-27 %); with delays 33.7 -> 28.0.
      Against mobsim-c (other binary, but the control matches it): pretrip 20.2 -> 14.8 (e5), g600 25.5 -> 16.2, g0
      68.2 -> 59.4. Speedup over sync (mobsim-b): 17.4 without versions (HEART paper 19.5), 11.3 at g = 120 (before
      9.6), 12.5 with e60.
    - Requests with slack 0 at g120: 2,570 -> 452 (e5) -> 138 (e60); early 5,406 / 5,395, of which re-asked 815 / 193.
      Without versions (pretrip-e5) 1,163 slack 0 and 2,401 re-asked: there the routed arrival is often later than the
      real one, and D' < D is always dropped.
    - Late union at g120, split ad hoc by class of request (first repetitions, not in the script): control
      slack 0 13.5 s, other 4.0 s; e5: re-asks with slack 0 (407) 3.4 s, early requests 0.7 s (1.6 % late), the
      other requests 7.3 s (2.0 % late instead of 1.1 %). So the gain on slack 0 (about 9.8 s) is partly eaten by the
      normal requests, which are more often late because the faster loop leaves less wall time between the version
      (at D - g) and the departure. At g600 and without versions only 0.1 % of them are late.
    - Trips against the control (pt trips, first repetitions): e5 differs in 0.0 % (+2.2 h, with delays +2.7 h), e60
      in 0.1 % (+14.3 h, mean +1.3 s per pt trip).
    - Still open: sim hour 0 takes 1.5-2.1 s with versions (pretrip-e5 0.34 s).
  - Part E (2026-12-10, the user asked for it):
    - **Horizon:** `--horizon` is gone. `--pretrip` sets interval + g, and `--router-ip` needs `--interval` and
      `--information-delay`. `--no-versions` routes without snapshots.
    - **Early requests:** the tolerance holds in both directions, before D at most g (matsim-rust e3e8fbcb on
      `ph/early-requests`, pushed).
    - **Router:** `--warmup-requests <n>`, and `matsim.preferLocalDtds` is set by default.
    - **Prediction:** not changed. It is 5 s early per transfer (`transferWalkMargin`); tolerance 60 s instead.
  - Cluster repo at 34cc922, binary `39ee0de69717`, router jar `parallel-qsim-berlin-1.0-4dfdb6c.jar` (sha256
    52d0c49260ea, built locally and copied).
  - `mobsim-e` (`ROUTER_ARGS` with `--warmup-requests 10000`): 9 variants x 2 repetitions, 18 jobs
    9753393-9753427 (odd numbers).
    - pretrip-g120-e60 and its control pretrip-g120, pretrip-g600-e60, pretrip-g0-e60, nov-g120-e60.
    - With the delays D01: delays-pretrip-g120-e60 and delays-invehicle-g120-e60, each with its control without
      `-e60`.
  - `mobsim-e-cold`: pretrip-g120-e60 without warm-up, jobs 9753429 and 9753431.
  - Submitted on 2026-12-10, 20 min limit, output in `output/experiments/submit-mobsim-e{,-cold}.log`.
  - Local: warm-up with 4 threads, 10,000 requests in 40.6 s and 1,000 in 4.3 s, all without failures. The user wants
    local checks of at most 3 min, so only one run each:
    - base-pretrip-early (h 180, e60): 108 requests with slack 0 (h600-e5: 452), 97 re-asked (815), version wait
      mean 67 ms (546), loop 45.7 s (53.5).
    - delays-invehicle-early (in-vehicle rerouting with early requests): 61,905 requests, none failed.
    - The older local runs are in the gitignored `output/integration/berlin-delays/21f3da26/`.
  - All 20 completed (exit 0, 1.9-2.7 min) and were fetched on 2026-12-11 (534M and 60M, `investigation.md` next to
    the runs). Plots A and E of warm vs. cold (routing and send): gitignored
    `output/cluster/plots-explore/10_warmup_{routing,send}_mobsim_e.png`, from a scratchpad script.
  - Results of E (median loop of two repetitions):
    - **Loop:** pretrip-g120 (control) 33.0 s, g120-e60 25.3 (-23 %; mobsim-d with h 600 and the one-sided tolerance
      24.2), g600-e60 12.8 (11.1 and 14.4; mobsim-d g600-e5 16.2), g0-e60 59.3 (59.4), nov-g120-e60 15.2 (mobsim-d
      without versions, h 600: 14.8). With delays: delays-pretrip 33.9 -> 26.6 (-21 %), delays-invehicle 35.7 -> 27.4
      (-23 %). Speedup over sync-g120 (mobsim-b, 303 s) 12.0; without versions over sync (258 s) 17.0.
    - **Lateness at g120-e60:** slack 0 108 (mobsim-d e60 138), early 2,910 (5,395, fewer because h = 180), re-asked
      97 (193). Late union 9.3 s, of which slack 0 only 0.5-0.8 s (control 13-14 s). The rest are normal requests
      (2.2 % late): their wall-time budget is (D - kΔ) / RTR with D - kΔ in [g, g + Δ), about 30 ms at RTR 5,000,
      against routing p95 27 ms. So at g = 120 the faster loop limits itself; at g = 600 0.4-0.6 % are late (union
      1.8-2.7 s), at g = 0 (h = 60) 8 % (28 s).
    - **What makes the normal requests late** (2026-12-14, the user asked; computed ad hoc, not in
      `mobsim_investigation.py`):
      - **Routing:** the late requests of g120-e60 take p50 32-33 ms to route (all requests 2.3 ms). Waiting for the
        version beyond the snapshot boundary takes p50 4 ms.
      - **Counterfactual:** a first-order estimate, the speed of the loop held fixed. At g120-e60, the late union
        drops from 9.2-9.3 s to 0.6-0.7 s if routing took no time, and to 5.4-5.5 s if the delta came at once. At
        g600-e60, it drops from 1.8-2.7 s to 0.55-0.6 s and to 1.0-1.6 s.
      - **Slow routing is a property of the request:** the same requests in both repetitions have Spearman 0.95.
        The slowest 1 % of r1 take p50 47-48 ms in r2 too, and none of them is below 5 ms. p99 is 46-49 ms with
        versions and 37 ms without.
      - **Delta delay:** the median is about 4 ms at g120 and g600 but about 0 at g0. It is not known whether that
        is the estimate or real.
    - **Trips against the control** (pt trips): g120-e60 20 differ (+11 h), delays-pretrip 59 (+2.8 h),
      delays-invehicle 0.2 % (+1.6 h). Most of the +11 h is one trip, berlin_626a227f_4 (+8.3 h, the same in the
      run with delays). It departs 12 s after D, but the route for D boards right after the walk to the stop, so the
      agent misses the planned bus. It then takes the next one 20 min later and misses the last connection of the
      evening. An answer adopted after D can always miss the first vehicle this way.
    - **Warm-up:** no gain. Loop warm 25.4 / 25.2 s, cold 25.2 / 30.6 s. The slow cold run is slower already in the
      almost empty sim hours 1-3, so that is the simulation node, not the routers. Routing times over wall time and
      over the answer number are the same with and without warm-up. The slow routing in the first ~6 s are the
      morning hours 4-6 (median 10-18 ms), not the JIT. Only the first answers of a router change: send p95 in the
      first 2 s is 5-7 ms instead of 52 ms. The warm-up (10,000 requests) takes 16-19 s per router before it listens,
      and the simulation waits about 17 s for it at the barrier.
    - **Local DTDs:** routers listen 16 s after the start (mobsim-d 46 s), before the simulation reaches the barrier
      (23 s).
    - **Sim hour 0** (1.6-2.3 s with versions, 0.2 s without) is the base timetable: `IterationStart` (19,098 routes)
      reaches six routers 1.65 s after the loop starts and the other two after 1.97 and 2.29 s; the requests of t = 0
      arrive at the same time. That is point 4 (base timetable before the loop).
  - Part F (2026-12-11, the user asked for it):
    - **Warm-up:** removed again from the router (`--warmup-requests`); `matsim.preferLocalDtds` stays.
    - **Readiness signals:** they replace the global barrier (matsim-rust `ph/service-readiness`, see the runs with
      external routers in Workflow), so the base timetable is at the routers before the loop.
    - **Local check:** `integration/berlin-delays/run.sh base-pretrip-early`; the old run of e3e8fbcb is in the
      gitignored `output/integration/berlin-delays/e3e8fbcb/`.
      - "Snapshot 0 complete" comes 0.18 s before "Starting #0" (before: 0.40 s after).
      - Sim hour 0 takes 0.08 s instead of 0.46 s, and the trips are identical (sha256 of the sorted trips).
      - The loop took 49.5 s instead of 45.7 s, but routing (mean 3.03 instead of 2.76 ms) and hour 5 were 8-10 %
        slower too, so the Mac was slower in that run (one run each).
      - The three integration scenarios give the same events.
    - **Cluster (2026-12-11):**
      - Cluster repo at 693c13b, binary `db42f1610810` (matsim-rust 960d35cd).
      - Router jar `parallel-qsim-berlin-1.0-693c13b.jar` (sha256 ff595e00e9f8), built locally and copied.
      - The router no longer knows `--warmup-requests`, so a copy of `mobsim-e.toml` must drop it from
        `ROUTER_ARGS`.
      - Not measured there yet.
- Final experiments of the paper (planned on 2026-12-14 with the user), in phases, because the partitioning decides
  the network of all later runs:
  - **Phase 0, preparation:** matsim-rust main (above); a stub router with a fixed answer time; the bisection
    networks; configs for "no pt" and "pt teleported" for DSim and QSim; grid keys in `cluster.py`.
  - **Phase 1, events check:** `experiments/events-check{,-shm}.toml` (settings `cluster-mobsim.toml`, no routers):
    1pct and 10pct, 128 partitions, events off/on, queue/FIFO, pt config with global sync, two repetitions, 16 jobs
    of one node, limits 15/30 min. `-shm` sets `NODE_LOCAL_OUTPUT=1`: `run-sim.sh` then writes the rust output to
    `/dev/shm` (about 378 GB on Lise) and moves it to the run directory afterwards (works: same files as on Lustre).
    Submitted on 2026-12-14 with the user's go (binary `42d7c6742cbd`): events-check jobs 9763124-9763131,
    events-check-shm 9763132-9763139, output in `output/experiments/submit-events-check{,-shm}.log`. All 16 completed
    (exit 0, 1pct about 1 min, 10pct 6-7 min) and were fetched to the gitignored local `output/cluster/`.
    - Events are XML with zstd (`events.<rank>.xml.zst`), not protobuf: `berlin_iterations_v7.rs` sets
      `compression_type = Zst` after reading the config, so `--set output.compression_type` has no effect. The XML
      writer formats every event with `format!` and writes it through a `ZstdEncoder` (level 0 = zstd default) per
      partition, synchronously in the step. 10pct: 1.2 GB of events per iteration in `ITERS/`, and again in
      `output_events/`.
    - Loop (`simulation::run` of rank 0, two repetitions): 1pct off 3.9-4.0 s (RTR 32-33k), on 9.0-9.6 s (13.5-14.4k),
      +5.3 s (+133 %); 10pct off 12.5-12.9 s (10.1-10.3k), on 33.5-34.2 s (3.8-3.9k), +21.2 s (+167 %). With
      `/dev/shm` the same (1pct +5.6 s, 10pct +21.4 s), so the shared file system is not the cost; the writing in the
      step is. Local (Mac, 1pct, 8 partitions, gitignored `output/events-local/`): 11.0 s without, 14.4 s with events
      (+3.4 s), so the cost grows with the number of partitions (not explained; ideas: global sync waits for the
      partition with the most events in every step, 128 zstd contexts compete for the caches).
    - Not related to events: `run_scoring_phase` of iteration 0 takes 104-114 s at 10pct (1pct 10-11 s). That is
      the writing of the experienced plans, see "Scoring in phase 2" below.
    - `events-format` (2026-12-14, the user asked for it): since 49be0d8, `--set output.compression_type=<proto|none|
      gz|zst>` overrides the default zst of `berlin_iterations_v7` (for all output files). zst (control), proto and
      xml (none), events on, 1pct and 10pct, 128 partitions, two repetitions; binary `7108a8da3ec6`, cluster repo at
      19d46f0. 12 jobs 9763248-9763259, output in `output/experiments/submit-events-format.log`. Local (Mac, 1pct, 8
      partitions, one run each): loop off 11.0 s, zst 14.4 s (158 MB), proto 13.7 s (1.36 GB), xml 12.8 s (1.58 GB).
      proto and xml write about 30 GB per 10pct run (`ITERS/` and `output_events/`). All 12 completed (exit 0, 1pct about
      1 min, 10pct 4-7 min) and were fetched to the gitignored local `output/cluster/`; 182 GB on the cluster.
      Loop (two repetitions, mean) and cost against events off of events-check:
      - 1pct: off 3.98 s (RTR 32.6k); zst 11.04/11.34 s, +7.2 s (11.6k); proto 5.97/6.39 s, +2.2 s (21.0k); xml
        5.24/8.25 s, +2.8 s (19.2k).
      - 10pct: off 12.69 s (10.2k); zst 37.36/35.81 s, +23.9 s (3.5k); proto 20.51/18.78 s, +7.0 s (6.6k); xml
        19.21/18.68 s, +6.3 s (6.8k).
      - So zstd compression in the step is about two thirds of the cost of events at 128 partitions; proto and plain
        XML cost about the same. zst here was 10-20 % slower than in events-check (9.3 and 33.9 s; other nodes, same
        code path).
      - `ITERS/` and `output_events/` of all 12 runs deleted on Lise with the user's approval (2026-12-14); 36G left.
    - Decided (2026-12-14): the final experiments write no events by default; where events are measured, as
      uncompressed protobuf (`--set output.compression_type=proto`, about 14 GB per iteration at 10pct). The cost of
      events is a limitation in the paper. matsim-rust has no compressed protobuf events (`.binpb` only); zstd could
      compress in its own worker threads (`zstd` feature `zstdmt`, `Encoder::multithread`), not tried.
  - **Phase 2, partitioning:** rust and DSim on the same networks, metis-minconn-const against
    `bisect-x` and `bisect-alternating` (`input/partitioning/bisect-*.yml`, vertex weight InLinkCount), global sync
    on/off with pt teleported (with transit vehicles global sync is required), pct 0/1/3/10. Networks for the 13
    partition counts made locally on 2026-12-14 (513 MB), committed with the user's go to shared-svn (r40562) and
    updated on the cluster (`svn update` of `berlin-v7.1/network`).
    Main-mode neighbors mean/max at 192: metis-minconn-const 5.4/9 (8k cut links), bisect-x 10.4/18 (72k),
    bisect-alternating 5.4/10 (18k); all three balance the links within 1.07.
    - Prepared on 2026-12-14 (not submitted yet): settings `cluster-pt.toml` / `cluster-pt-dsim.toml` (pt configs
      with a 0pct block, fetch to runs-svn; the user did not want "final" in names, runs may be repeated later),
      experiments `partitioning.toml` (rust, 484 runs, sum of limits 147 node-h) and `dsim-partitioning.toml` (176
      runs, 70 node-h), estimated about 40 node-h in all, and the checks `{,dsim-}partitioning-check.toml` (10 + 4
      runs, rust with `TRIPS_JAR` to compare pt teleported with DSim by `python -m validation`).
    - Decided with the user: 3 iterations without replanning (rust `--set
      replanning.fraction_of_iterations_to_disable_innovation=0`, DSim
      `--config:replanning.fractionOfIterationsToDisableInnovation=0`), RTR = median of iterations 1-2, because
      iteration 0 is 10-30 % slower at many partitions (scaling-v6, 1pct, 128: rust 72.6k instead of 86.0k, DSim
      11.4k instead of 12.4k); partitions 1, 4, 16, 32, 64, 96, 128, 192 (1 only on metis-minconn-const); two
      repetitions; queue/FIFO, scoring on, events off.
    - pt teleported: rust `--set transit.simulation=Teleported`, DSim `--config:transit.useTransit=false` (variant
      `teleported`); pt with transit vehicles is rust only here (variant `schedule`, global sync on), DSim simulates
      them on the network, which follows in phase 3.
    - `cluster.py` (since then): the grid key `global_sync` is None when not set (the config's value applies, as
      before) and passed to rust explicitly when set, also `false` (the pt configs have `global_sync: true`). Run ids
      and `params.json` as before.
    - Local check (Mac, 1pct, bisect-x, 8 partitions, pt teleported, global sync off, 3 iterations): loop 2.13-2.16 s
      per iteration, replanning 0 s, plans of iterations 0 and 2 identical apart from the scores; 0pct with the empty
      plans file works.
    - Checks submitted on 2026-12-14 with the user's go (cluster repo at f3c40b2, binary `7108a8da3ec6`, jar
      c23368b): partitioning-check jobs 9763389-9763398, dsim-partitioning-check 9763399-9763402, output in
      `output/experiments/submit-{,dsim-}partitioning-check.log`.
      - rust: all 10 exit 0 (0.75-2 min). `output_config.yml` has global_sync, `transit.simulation` and the network
        as in the grid, `fraction_of_iterations_to_disable_innovation: 0.0`; replanning 0.03-0.12 s, plans of
        iterations 0 and 2 identical apart from the scores. Loop (it0/it1/it2) at 1pct, 16 partitions: teleported
        without global sync 2.0-3.1 s, with 2.1-3.6 s, schedule 6.1-8.9 s; 0pct 0.52 s. The trips (183,168, trip id,
        departure, travel time, mode, distance) of the six runs with pt teleported are identical: neither the method
        nor global sync changes the results of rust. Trips of these six runs fetched to the gitignored local
        `output/cluster/partitioning-check` (rsync `--files-from`, 140 MB).
      - DSim: 0pct exit 0, the three 1pct runs failed at 10,063 s with "No route builder registered for mode pt":
        `BackpackScoringModule` (matsim-libs `dsim/scoring`) binds a route provider for the transit modes only if
        `useTransit` is true and excludes them from the generic (teleported) providers. `--config:` cannot create the
        missing parameter sets. DSim teleports with the expected travel time of the leg, as rust's `Teleported`.
      - Decided with the user: configs `input/v7.1/berlin-v7.1-<pct>pct.pt-teleported.dsim.config.xml` (no transit,
        pt a teleported mode and no transit mode, see `input/v7.1/README.md`); `dsim-partitioning` uses them. Second
        check `dsim-partitioning-check-v2` (cluster repo at d18a8d9), jobs 9764069-9764072, submitted after rust phase 2,
        so it waits behind it.
      - `dsim-partitioning-check-v2`: all 4 exit 0 (1.6-2.2 min). The output config has `useTransit` false,
        `transitModes` unused_transit_mode and the network of the grid. Trips of the 1pct runs fetched (with
        `ITERS/it.*/*.trips.csv.zst` of the metis run) to the gitignored local `output/cluster/dsim-partitioning-check-v2`.
        - DSim gives identical trips on all three networks.
        - rust (metis, without global sync) against DSim, all 1pct runs, 183,166 common trips, same main modes and
          distances: pt +3/+5/+7/... s per trip (min 3, max 13; the known offsets, as walk +1, bike and ride +3). Car
          -2.5 % (median -16 s), truck -2.1 %, freight -2.8 %, as in the validation. So DSim teleports pt with the
          travel time of the route, like rust. 2 trips are only in rust: DSim's iteration 2 lacks one trip that its
          iterations 0 and 1 have.
        - DSim without replanning: plans, modes and distances of iterations 0-2 are the same, but car travel times and
          departures differ between iterations (37.8k trips, -40 h of car time from it0 to it1). Most likely the random
          seed per iteration (MATSim resets it each iteration). rust gives the same plans in all iterations.
        - DSim RTR at 1pct, 16 partitions: 11.9-13.1k per iteration (rust teleported about 50k).
    - rust phase 2 `partitioning` submitted on 2026-12-14 with the user's go (before the DSim check, the user wanted
      it): 484 runs, jobs 9763585-9764068, output in `output/experiments/submit-partitioning.log`. Lise allows 500
      submitted jobs per user, so `dsim-partitioning` (176) can only be submitted once at most 324 jobs are queued.
      - All 484 completed (exit 0) by 2026-12-15 in 33.4 node hours (sum of the limits 146.7). Tightest limit: 1pct,
        1 partition, schedule 977 s of 20 min. 642 GB and 45.8k files on the cluster, 34,650 of them per-rank logs.
      - Fetched on 2026-12-15 to runs-svn `partitioning` (88 MB, 6,783 files), committed with dsim-partitioning in r7060 (2026-12-16).
      - Cleanup on Lise on 2026-12-15, with the user's approval: deleted `ITERS/`, `output_plans.xml.zst` (the pt
        configs write zst XML, not `.binpb`; `output_experienced_plans.xml.zst` kept) and the per-rank logs except
        `controller` and `0` of all 484 runs. Now 115 GB and 8.7k files (before 642 GB and 45.8k).
    - DSim phase 2 `dsim-partitioning` submitted on 2026-12-15 with the user's go (cluster repo at d18a8d9, jar
      c23368b, configs pt-teleported): 176 runs, jobs 9765937-9766112, sum of the limits 70.3 node hours, output in
      `output/experiments/submit-dsim-partitioning.log`.
      - All 176 completed (exit 0) on 2026-12-15 (10:10-17:13) in 13.7 node hours. Fetched to runs-svn
        `dsim-partitioning` (60 MB, 4,011 files). Without the trips (5.6 GB): `extra_files`
        was removed from `cluster-pt-dsim.toml`, as rust fetches none; the trips stay on the cluster.
      - Disturbed: the last 9 runs to start (16:15-16:59), all 10pct on metis-minconn-const with 32-192 partitions
        (except 32 r1), took 1.3-2.3 times as long as their peers. Everything was slower, not only the mobsim (RTR
        2.3-3.5k with large jumps between iterations): iteration end (TravelDistanceStats, writers) 2.5 times, setup
        too. Several nodes (genoa1063, 1117, 1166, 1176, 1217, 1243). dsim-scaling-minconn on the same networks reached
        4.6-5.0k at 96-128, so the network is unlikely to be the cause; more likely something on the cluster in that hour
        (not checked). Do not use them.
      - Rerun on 2026-12-16 with the user's go: the 9 run directories moved on Lise to
        `output/experiments/archive/dsim-partitioning-disturbed/runs/` (with their 9 manifest lines in `manifest.csv`
        there; backups `manifest.csv.bak-20261216` and `runs.csv.bak-20261216` in `dsim-partitioning`), their lines
        removed from the manifest and resubmitted (same jar c23368b, 30 min each): jobs 9768712-9768720, output in
        `output/experiments/submit-dsim-partitioning-rerun.log`. All 9 completed (exit 0) in 8.2-8.7 min, like their
        peers, on nine other nodes (genoa1016-1058). RTR from the logfiles (median of iterations 1-2, mean of both
        repetitions): 32 partitions 3.33k, 64 4.12k, 96 4.70k, 128 5.02k, 192 4.97k (disturbed 2.4-4.8k), as
        dsim-scaling-minconn. The user removed the 9 old copies in runs-svn (svn add only; my `rm -rf` was blocked), then
        all 176 were fetched again (4,012 files) and committed in r7060; `iterations.load` gives the same values.
      - RTR (median of iterations 1-2, mean of both repetitions; 10pct metis-minconn-const from 32 partitions on from
        the reruns):
        - P = 1: 0pct 1,007k, 1pct 7.6k, 3pct 2.1k, 10pct 0.55k; rust teleported without global sync is as fast
          there (ratio 0.97-1.06).
        - Maxima: 1pct 13.8-14.2k at 32 partitions (all three methods within 3 %), 3pct 9.1-9.3k at 64-96, 10pct
          5.3k (bisect-x, 128), 5.0k (metis-minconn-const, 128) and 5.0k (bisect-alternating, 128). 0pct falls from 1 partition on (192: 13-14k).
        - The method matters little for DSim; at 10pct bisect-x is 2-15 % ahead of bisect-alternating from 32
          partitions on and 6-21 % ahead of metis-minconn-const at 32-128 (equal at 192). At 4 partitions, 10pct:
          metis-minconn-const 1.22k, bisect-x 1.61k, bisect-alternating 1.97k.
        - rust (teleported, without global sync) / DSim on the same network: up to 5.1 at 1pct, 4.5 at 3pct, 3.9 at
          10pct; at 4 partitions 1.2-2.5. Maxima against maxima: 70.0k / 14.2k = 4.9, 41.0k / 9.3k = 4.4,
          19.4k / 5.3k = 3.7.
      - RTR (median of iterations 1-2, mean of both repetitions), maxima of pt teleported without / with global
        sync:

        | pct | metis-minconn-const | bisect-x | bisect-alternating |
        |---|---|---|---|
        | 1 | 67.3k (64) / 46.1k (96) | 70.0k (32) / 58.6k (32) | 60.6k (96) / 53.1k (32) |
        | 3 | 41.0k (96) / 31.9k (96) | 37.6k (96) / 28.4k (96) | 40.5k (96) / 31.5k (96) |
        | 10 | 19.4k (128) / 13.5k (96) | 16.8k (96) / 13.0k (64) | 19.2k (128) / 13.4k (96) |

        - bisect-x is the fastest at 16-32 partitions and the slowest from 96 on.
        - metis-minconn-const and bisect-alternating are mostly within 10 % of each other from 32 partitions on
          (exception 1pct at 64: 67.3k against 54.9k).
        - With agents, global sync costs 0-10 % up to 16 partitions and 22-62 % at 96-192.
        - pt with schedule: maxima 1pct 43.3k (bisect-alternating, 64-96), 3pct 29.0k (bisect-alternating, 96),
          10pct 12.9k (bisect-alternating, 96); metis-minconn-const within 4 % of them.
        - Not explained: pt with schedule at 1 partition is very slow, 0.4k at 1pct and 3pct, 0.2k at 10pct, against
          7.4k / 2.2k / 0.6k teleported. That is 2-3 ms more per step at every sample size, so probably a cost of the
          transit engine per step (at 4 partitions still 2.5k against 15.4k at 1pct).
        - Spread of the two repetitions: median 3 %, p90 13 %. The large ones are at 192 partitions and at 0pct (1pct,
          metis, global sync, 192: 12.4k and 28.9k).
      - **Scoring in phase 2** (2026-12-16, the user asked why plot 2 shows rust scoring about 50 times as slow as in
        scaling-v6):
        - **The scoring itself:** It is not slower. Iteration 1 takes 0.11-0.13 s at 1pct and 0.9-1.1 s at 10pct
          (scaling-v6 0.07 s and 0.6-1.1 s), with twice as many persons (52,301 instead of 25,351 at 1pct; the plans
          of scaling-v6 have no pt users).
        - **The writing:** `run_scoring_phase` also writes the experienced plans, in iteration 0 and in the last one
          (there twice, `ITERS/` and `output/`). At 10pct that takes 55-64 s and 109-112 s (scaling-v6: 11-15 s and
          17-18 s). It is about 6 times as costly as before: twice the persons with longer plans, and XML with zstd
          instead of protobuf (zst by default of `berlin_iterations_v7` since e87cba7).
        - **The evaluation:** `steady` took iterations 1-8, which with 3 iterations includes the last one. The median
          of two values is their mean, so about half of the writing time.
        - **DSim:** Its scoring grew about 5-fold in every iteration (1pct 0.05 -> 0.22 s, 10pct 0.48 -> 2.5 s), with
          no peak in the last iteration (`writeExperiencedPlans` false). The old benchmark config of matsim-berlin
          removed the pt users and scored travel time only; dsim-partitioning scores all persons with `scoring.xml`.
        - **Changed:**
          - `steady` drops iteration 0 and the last iteration of each run.
          - rust runs without `TRIPS_JAR` write no experienced plans (`run-sim.sh`, `run-routing.sh`).
          - matsim-rust writes them in a span of its own, `write_experienced_plans` (matsim-vsp/matsim-rust#371,
            main 4f18882f).
      - **Partitioning method decided (2026-12-17, with the user): metis-minconn-const for all later runs.**
        - **Speed:** RTR of bisect-alternating / metis-minconn-const, geometric mean over 1/3/10pct and 16-192
          partitions: rust teleported 1.005, with global sync 1.024, schedule 1.017; DSim teleported 1.009.
          Single points differ by up to ±20 %, but only at 1pct, and the repetitions spread by 3 % (median) and
          13 % (p90). So speed does not decide.
        - **Why METIS:** 8k instead of 18k cut links at 192 partitions (neighbors about the same), and it is the
          standard in the literature and the default of matsim-rust. bisect-x is the slowest from 96 partitions on.
          DSim's own default is `dsim.partitioning = bisect` (its own bisection, not ours).
      - **Phase comparison of rust and DSim (2026-12-17, the user asked whether it is fair):**
        - **Mobsim:** comparable, the loop in both (the DSim log time matches 129,600 / RTR).
        - **Scoring:** comparable work: rust scores the experienced plans in parallel, DSim collects the backpacks
          (`exchangePlansForScoring`) and scores them in one thread. rust collects its backpacks after the loop, in
          `other`.
        - **Replanning: not comparable without innovation.**
          - **What DSim does:** In every iteration, it initializes all strategies, also ReRoute with weight 0 (each
            subpopulation has ReRoute 0.2 and SelectExpBeta 0.8). That builds a trip router per thread and then
            starts the threads for 0 plans.
          - **How long:** at 0 % it takes 0.01 s at 1 partition up to 1.8 s at 192. The time between the start of
            the replanning and the first `[PlanRouter] starting` is 1.6 s of that.
          - **Can it be subtracted?** Not reliably. The replanning at 0 % minus that at 1/3/10pct is mostly negative
            from 16 partitions on, because the setup varies between runs by up to 0.75 s. The selection itself costs
            at most 0.25 s, at 10pct with 1 partition.
          - **rust:** builds its router once at the start; its replanning is the selection only (1pct 0.05-0.09 s).
          - **Fix for new DSim runs:** five `--config:replanning.strategysettings[subpopulation=<s>].strategyName=
            SelectExpBeta` (person, freight, goodsTraffic, commercialPersonTraffic, commercialPersonTraffic_service;
            the selector changes the first matching set, which is ReRoute in the pt and pt-teleported configs). Tested
            locally on 2026-12-17 (jar c23368b, 8 partitions, 2 iterations, the user asked for it): output_config
            has only SelectExpBeta, no `[PlanRouter] starting`; 1pct trips, legs and scorestats identical to the
            control; replanning of iteration 1 24 ms instead of 64 ms (0pct: under 1 ms). Used in
            `dsim-partitioning-v2` and `dsim-partitioning-schedule`, and to be used in all later DSim runs.
      - **New DSim experiments (2026-12-17, the user asked for them):**
        - `dsim-partitioning-v2`: the metis-minconn-const runs of dsim-partitioning again (pt teleported, pct
          0/1/3/10, partitions 1-192, two repetitions, same jar c23368b and limits) with ReRoute replaced by
          SelectExpBeta. 64 runs, sum of the limits 27.3 node hours. **Its runs replace the metis-minconn-const runs
          of dsim-partitioning** (the user wants the old data replaced; evaluate dsim-partitioning-v2 for METIS). The
          bisect runs of dsim-partitioning stay, since bisect is not used later.
        - `dsim-partitioning-schedule`: DSim with transit vehicles on the network (pt configs, `useTransit` true),
          the counterpart of rust's variant schedule (ScheduleBasedTeleportation, a different model).
          metis-minconn-const only, pct 1/3/10, partitions 1-192, two repetitions, ReRoute replaced by SelectExpBeta.
          48 runs, limits of dsim-partitioning (sum 23.3 node hours).
        - Submitted on 2026-12-17 with the user's go (cluster repo at b661e9b, jar c23368b): dsim-partitioning-v2
          jobs 9771729-9771792, dsim-partitioning-schedule jobs 9771793-9771840, output in
          `output/experiments/submit-dsim-partitioning-{v2,schedule}.log`.
        - All 112 completed (exit 0) in 4.8 and 5.2 node hours (longest runs 18.5 and 21.7 min). Fetched to runs-svn
          on 2026-12-17 (21 MB each) and committed in r7061.
        - **Figures:** `uv run --group analysis python -m iterations.phase2` in `src/main/python` writes the phase-2
          figures on metis-minconn-const (rust from partitioning, DSim from these two) to
          `plots/iterations-vs-dsim/phase2/metis-minconn-const/`, also `rtr_vs_parts_schedule` with DSim.
        - **Replanning fixed:** no `[PlanRouter] starting` in any log. DSim's replanning no longer grows with the
          partitions: 0pct 1-2 ms, 1pct 0.04-0.05 s, 3pct 0.09-0.12 s, 10pct 0.24-0.30 s (before up to 1.9, 1.7 and
          2.5 s at 192). rust: 1pct 0.04-0.09 s, 3pct 0.09-0.15 s, 10pct 0.27-0.79 s.
        - **RTR of v2 against the old metis runs:** 0.97-1.06 mostly, 0.84 and 0.90 at 1pct with 4 and 64
          partitions, so the switch does not change the mobsim (run-to-run noise).
        - **DSim with transit vehicles on the network:** RTR 0.62-0.86 of pt teleported from 4 partitions on (1pct
          with 1 partition 0.46). Maxima 10.8k (1pct, 96), 7.20k (3pct, 96), 4.17k (10pct, 96-192).
        - **rust schedule against DSim with transit vehicles:**
          - From 16 partitions on, rust is 1.7-4.3 times as fast. Maxima against maxima: 41.6k / 10.8k = 3.9,
            28.6k / 7.20k = 4.0, 12.9k / 4.17k = 3.1.
          - Below about 6 partitions, DSim is faster: rust / DSim is 0.13 / 0.26 / 0.55 at 1 partition and
            0.46 / 0.67 / 1.01 at 4 (1/3/10pct).
          - The cause is the known slowness of rust schedule at few partitions (1 partition: 430 against 7.4k
            teleported at 1pct, about 2-3 ms more per step), not explained yet.
        - **rust teleported (without global sync) against DSim v2:** 1.0 at 1 partition, up to 5.6 (1pct, 64), 4.5
          (3pct, 96) and 3.9 (10pct, 128).
      - **rust schedule with #372 (2026-12-17/18, the user asked for it):**
        - **Why:** matsim-vsp/matsim-rust#372 (transit engine: arrivals and blocked vehicles in BTreeMaps instead of
          IntMaps, merged as 970c8f74) was expected to fix the slow schedule runs at 1 partition.
        - **0pct with schedule:** 0pct was added to `partitioning` and `dsim-partitioning-schedule` (16 runs each,
          jobs 9772697-9772728, rust binary `0e9747231f22` = 970c8f74, `Cargo.lock` at 970c8f74, built on Lise
          on 2026-12-17; the user committed it and the tomls afterwards, e2c6a56 and d2a7d1f). Fetched and committed
          in r7063. rust 0pct schedule: 65k at 1 partition,
          maximum 99k at 4, 36k at 192; DSim 11-14k.
        - **`partitioning-schedule-v2`:** schedule, global sync, metis-minconn-const only, pct 0/1/3/10, partitions
          1-192, two repetitions, 64 runs (sum of the limits 20.7 node hours), jobs 9775028-9775091, all exit 0.
          Fetched to runs-svn (not committed). `phase2.py` takes the rust schedule slice from it (`REPLACED`) instead
          of `partitioning`, which keeps its old schedule runs (999fe5ea).
        - **Result (RTR v2 / old, median of iterations 1-2, mean of both repetitions):** at 1 partition 13.3 times
          at 1pct (430 -> 5.72k), 5.5 at 3pct (368 -> 2.01k), 2.3 at 10pct (247 -> 565); at 4 partitions 5.2 / 2.4 /
          1.4; at 16 partitions 2.2 / 1.4 / 1.2; from 96 partitions on about 1 (1pct 192: 0.73, 16.5k -> 12.1k, a
          point with a large spread, not checked). Maxima: 1pct 49.0k (96; before 41.6k), 3pct 31.0k (96; 28.6k),
          10pct 12.8k (96-128; 12.9k). 0pct: no change (the old binary had no 0pct schedule runs).
        - **So** the cost at few partitions was the transit engine with agents, not the vehicles alone. With #372 rust
          is faster than DSim with transit vehicles also at 1 partition (5.72k / 2.01k / 565 against 3.38k / 1.41k /
          448).
      - **QSim with transit vehicles on the network (prepared 2026-12-17, the user asked for it):**
        - Submitted on 2026-12-18 with the user's go (cluster repo at 071ad4c, jar c23368b): jobs 9774932-9774987,
          output in `output/experiments/submit-qsim-partitioning-schedule.log`. Before the pull, the cluster repo had
          uncommitted copies of the 0pct grids and of `Cargo.lock` (970c8f74), identical to the pushed state; they
          were checked out before `git pull`.
        - Settings `cluster-pt-qsim.toml` (jar and configs of `cluster-pt-dsim.toml`, `ENGINE = "qsim"`, 0pct block),
          experiment `qsim-partitioning-schedule.toml`: the arguments of dsim-partitioning-schedule plus
          `qsim.simEndtimeInterpretation=onlyUseEndtime` (otherwise QSim stops when no agent is left, at 0pct after
          the last bus). Threads 1, 2, 4, 8, 16, 32, 64 (no network for 12), pct 0/1/3/10, two repetitions: 56 runs,
          sum of the limits about 41 node hours.
        - `run-sim.sh`: without `QSIM_THREADS`, `qsim.numberOfThreads` = NUM_PARTS (before: the value of the config).
        - `load.qsim_phases`: loop from the first to the last hourly line "SIMULATION (NEW QSim) AT", RTR = simT of the
          last line / that time; the controller markers as for DSim. On qsim-validation-it0 (12 threads, queue/FIFO):
          RTR 3.90k / 1.89k / 726 at 1/3/10pct.
        - `phase2.py` adds QSim to `rtr_vs_parts_schedule` and `phase_lines_schedule` once it is fetched (x axis
          "Partitions (QSim: threads)").
        - 54 of 56 completed (exit 0, 2.5-18.5 min, at most a third of the limits) and were fetched on 2026-12-18
          to runs-svn. The last two, 10pct with 1 thread (jobs 9774974-9774975), ended later that day (exit 0, 20 min
          each) and were fetched on 2026-12-22; all 56 are committed in r7071. Every iteration of every run reaches
          36:00, also at 0pct, and the logs show `qsim.numberOfThreads` as in the grid.
        - RTR (median of iterations 1-2, mean of both repetitions): 1 thread 6.54k / 3.10k / 1.56k / 513 at
          0/1/3/10pct.
          Maxima 7.10k (0pct, 4 threads), 3.79k (1pct, 8), 1.93k (3pct, 8-16), 833 (10pct, 32; 2 threads 594).
          QSim hardly scales: at most 1.1-1.6 times its value at 1 thread, and slower again from 32 threads on
          (0pct at 64: 3.8k).
        - Against DSim with transit vehicles on the network: at 1 partition / thread, QSim is about as fast at
          1/3/10pct (3.10k against 3.38k, 1.56k against 1.41k, 513 against 448). DSim's maximum is 2.9 / 3.7 / 5.0 times
          QSim's at 1/3/10pct. rust schedule (v2) against QSim, maxima: 13 / 16 / 15.
        - Scoring of QSim: 0.05 / 0.14 / 0.45 s at 1/3/10pct, a fifth of DSim's (0.24 / 0.75 / 2.5 s).
    - Inodes before phase 2 (2026-12-14, with the user's approval; before 192.8k of 250k): deleted the per-rank logs
      `log_process_<rank>.txt` (except `controller` and `0`) of all 19 finished experiments in `output/experiments`
      (23,730 files; scaling-v6 5,222, scaling-v6-gsync 2,984, mobsim-e 2,286, ...). Phase 2 adds about 35k of them
      (rust alone); delete them after the fetch.
  - **Phase 3:** engines rust/DSim/QSim (scaling, decomposition no pt / pt teleported / transit vehicles, scoring,
    events). **Phase 4:** runs with routers, first the stub with L × g.
  - Decided: no reference without early requests; Δ stays at 60 (no Δ = 30); router threads 1 = 1 node x 1, 24 =
    1 x 24, 192 = 8 x 24, 288 = 12 x 24; 192 threads on one node later (noted in the outlook of the paper).
  - **Phase 4, planned on 2026-12-19 with the user** (phase 3 and research question 4 set aside, the stub router
    later):
    - **Common to all runs:**
      - No events, no tracing, trips written (`TRIPS_JAR`).
      - Rerouting in the vehicle on, with the lead Δ + g (`--in-vehicle-before-snapshot`, matsim-rust #374).
      - Δ = 60, g = 120, e = 60.
      - Stop delays of `input/pt-delays/stop-delay-lines.csv` (means per mode from the tail, p capped at 1), seed 1.
      - Otherwise as phase 2: 3 iterations without innovation, queue/FIFO, metis-minconn-const.
    - **The experiments:**
      - 4.A: pct 1/10 × partitions 16/64/128/192 × routers 1x1/1x24/8x24/12x24, g = 120.
      - 4.A′: rerouting in the vehicle off.
      - 4.B: synchronous; needs variant A in matsim-rust, not implemented yet.
      - 4.C: g = 0/300/600, plus lead g against Δ + g.
      - 4.D: routers with snapshots only, versions without delays, `--no-versions` (which cannot have delays), and
        no routers with delays.
      - 4.T: tracing at the best settings.
    - **Settings and scripts** (since 2026-12-19):
      - `cluster-pt-routers.toml` and the grid key `routers` (`"<nodes>x<threads>"`) in `cluster.py`.
      - `STOP_DELAY_LINES` in `run-sim.sh` and `run-routing.sh`; the file is copied into the experiment like the
        binary.
      - Router jar 693c13b is still current; since then only a comment in `RoutingServer` changed.
      - One router config serves both 1pct and 10pct: the schedule and transit vehicles of the two are identical, and
        the networks differ only in the QSim attribute `storageCapacityUsedInQsim`.
    - **Local check** (2026-12-19, gitignored `output/integration/berlin-delays/phase4-check`):
      - Setup: 1pct, 8 partitions, 1 router with 4 threads, 2 iterations, the arguments of phase 4.
      - Result: exit 0 in 2.6 min, no contract violation, "Timetable stream ended".
      - Requests: 63,916 per iteration, all ok.
      - Timetable log: one `iteration_start` per iteration and 4,322 deltas.
      - Delays drawn for 33,943 of 78,106 departures.
      - Loop: 54.3 s in both iterations.
    - **Pilot `routers-pilot`:** 1pct and 10pct with 8x24, 1pct with 1x1 and 10pct with 1x24, at 128 partitions,
      limit 1 h each (22 nodes). Submitted on 2026-12-19 with the user's go (cluster repo at 61e0219, binary
      `359371f32d12`, router jar 693c13b): jobs 9777019-9777025 (odd numbers), output in
      `output/experiments/submit-routers-pilot.log`. All 4 completed (exit 0); no contract violation and no panic,
      and all routers logged "Timetable stream ended". Evaluation files were fetched to the gitignored
      `output/cluster/routers-pilot` (395 MB), not to runs-svn.
      - **Loop per iteration (iterations 0/1/2) and RTR of iterations 1-2:**

        | pct | routers | loop [s] | RTR |
        |---|---|---|---|
        | 1 | 8x24 | 24.4/23.1/23.2 | 5.6k |
        | 1 | 1x1 | 312/313/388 | 0.33-0.41k |
        | 10 | 8x24 | 62.0/56.7/57.0 | 2.28k |
        | 10 | 1x24 | 182/178/176 | 0.73k |

        For reference, without routers and delays (partitioning-schedule-v2, 128 partitions) 10pct reaches 12.8k.
      - **Requests and routing:**
        - Per iteration about 64k requests at 1pct and 649k at 10pct, none failed.
        - Routing takes 5.2-5.9 ms on average (p50 1.4-2.3, p95 22-26).
        - With 1x1 and 1x24 the loop is about requests × routing mean / threads, so it is bound by routing.
        - With 8x24, the queue of the routing threads stays empty at 1pct (> 1 ms for 0.1 %), but at 10pct it is
          > 1 ms for 20 %.
      - **Fixed time per run:**
        - 10pct, about 11 min: loading 134 s; writing the plans in iterations 0 and 2 about 140 and 180 s; the final
          output about 55 s; the trips writer 90 s.
        - 1pct, about 1-1.5 min.
      - **Elapsed time of the jobs:** 1pct 8x24 166 s, 1pct 1x1 1114 s, 10pct 8x24 817 s, 10pct 1x24 1143 s.
      - **`scripts/archive/mobsim_investigation.py`** assumes one iteration: its loop column sums the iterations, and
        its lateness estimate mixes them (`now` repeats). Its other tables are usable.
    - **`routers-scaling` (4.A and 4.A′):**
      - **Grid:**
        - Variant `inveh`: 1pct with 1x1/1x24/8x24/12x24, 10pct with 1x24/8x24/12x24. 10pct with 1x1 was left out,
          as the user decided: it is bound by routing, takes about 3.3 h per run, and the partitions do not matter
          there.
        - Variant `no-inveh`: 1pct with 8x24 and 10pct with 12x24.
        - Both at partitions 16/64/128/192, two repetitions, 72 runs in all.
      - **Limits:** 45 min at 1pct and 40 min at 10pct, the sum is 407 node-h; expected about 90 node-h.
      - **Submitted** on 2026-12-19 with the user's go (cluster repo at c11822d): jobs 9777098-9777240 (even
        numbers), output in `output/experiments/submit-routers-scaling.log`.
    - **`routers-infodelay` (4.C):**
      - **Grid:** 128 partitions, 1pct with 8x24 and 10pct with 12x24.
      - **Variants:**
        - `g0-inveh`, `g300-inveh`, `g600-inveh`: g = 0, 300 and 600 with the lead Δ + g.
        - `g120-lead-g`: g = 120 with the old lead g.
        - Controls: variant `inveh` of routers-scaling at 128 partitions.
      - **Size:** two repetitions, 16 runs; limits 30 min at 1pct and 45 min at 10pct.
      - **Submitted** on 2026-12-19 with the user's go (cluster repo at ae259cf): jobs 9777249-9777279 (odd
        numbers), output in `output/experiments/submit-routers-infodelay.log`.
      - **Extension** (2026-12-21, the user asked for it, so that `rtr_vs_infodelay` shows 8x24 at both pct): a third
        grid block, 10pct with 8x24 and the variants g0/g300/g600-inveh, 6 runs (limit 45 min). The binary on Lise
        (`cedd8245da40`, matsim-rust 57614395) is newer than the one of the first submission (`359371f32d12`,
        65dc1c93); they differ only by #375 (synchronous rerouting, not used here), so submit with `--update-binary`.
        `phase4.py` takes 10pct 8x24 once these runs are fetched (`INFODELAY_ROUTERS`), else 12x24.
        Submitted on 2026-12-21 with the user's go (cluster repo at 41d2e11, binary `cedd8245da40`): jobs
        9784225-9784235 (odd numbers), output in `output/experiments/submit-routers-infodelay-8x24.log`.
        All 6 completed (exit 0, 13-17 min), no panic; fetched on 2026-12-22 (svn add, not committed). RTR at g =
        0/300/600: 1.03k / 2.56k / 2.50k (12x24: 1.09k / 2.72k / 2.77k), g = 120 2.25k.
    - **`routers-interval`** (prepared 2026-12-21, the user asked for it; Δ was 60 in all runs before):
      - **Grid:** 1pct and 10pct, 128 partitions, routers 8x24, g = 120, variants d30, d120 and d600 (`--interval`);
        otherwise the arguments of routers-scaling inveh, whose runs at 128 partitions with 8x24 are the controls
        (Δ = 60). Two repetitions, 12 runs, limits 30 min (1pct) and 45 min (10pct).
      - **What Δ changes:** only the simulation knows it (the routers take every snapshot they get). It sets how
        often snapshots go out, the horizon of `--pretrip` (Δ + g) and the lead of `--in-vehicle-before-snapshot`
        (Δ + g); a request uses the snapshot of (departure - g) / Δ rounded down.
      - **Local check** (1pct, 8 partitions, 1 router with 4 threads, iteration 0 until 10:00, gitignored
        `output/integration/berlin-delays/interval-check-d{600,30}`): both exit 0 in 48-49 s, no contract violation,
        "Timetable stream ended". Lead median 720 s and 150 s; snapshots 0-79 and 0-1593. Requests 18,542 and 17,890,
        failed only 41 and 25 for departures after the end of the run (from 37,336 s and 36,182 s on).
      - **Submitted** on 2026-12-21 with the user's go (cluster repo at ffbe105, binary `cedd8245da40`): jobs
        9784282-9784304 (even numbers), output in `output/experiments/submit-routers-interval.log`.
      - **Results** (all 12 exit 0, 2.5-3 min at 1pct and 14 min at 10pct, no panic; fetched on 2026-12-22, svn add,
        not committed; figure `rtr_vs_interval` in `phase4.py`; request logs of r1 in the gitignored
        `output/cluster/phase4`, statistics from a scratchpad script):
        - **RTR at Δ = 30/60/120/600:** 1pct 4.81k / 5.24k / 6.03k / 7.95k, 10pct 2.29k / 2.25k / 2.18k / 2.01k.
        - **1pct, faster with Δ:** a larger Δ gives the requests more slack, so fewer answers are late (slack > 0:
          1,434 / 1,322 / 1,206 / 686 per iteration).
        - **10pct, slower with Δ:** the late answers with slack > 0 also fall (1,428 -> 575), but all requests of one
          interval wait for the same snapshot and are then routed at once. The queue of the routers grows (mean 2.5 /
          6.4 / 17 / 121 ms), and the about 3,000 requests with slack 0 get their answers later: their estimated
          blocking grows from 24 to 40 s per iteration, the loop from 56.6 to 64.6 s.
    - **`routers-sync` (4.B):**
      - **Code:** `InVehicleRerouting::synchronous` (matsim-vsp/matsim-rust#375, merged as 57614395) and
        `berlin_iterations_v7 --synchronous` (horizon 0 for all pt trips; passengers decide at the same departure as
        asynchronously and send the request when they alight). Every request names `now` as its departure.
      - **First try with t_w:** naming the expected arrival t_w failed locally. A feeder delayed after the decision
        arrived 23 min later, the router refused the old snapshot (FAILED_PRECONDITION) and the agent panicked.
      - **Local check** (1pct, 8 partitions, 1 router with 4 threads, until 10:00, gitignored
        `output/integration/berlin-delays/sync-check`): 17,698 requests, all ok, no panic.
      - **Grid:** pct 1/10 × partitions 16/128, routers 1x24, two repetitions, 8 runs; limits 45 min (1pct) and 5 h
        (10pct).
      - **Submitted** on 2026-12-19 with the user's go (cluster repo at 0aaaef6, binary `cedd8245da40`, matsim-rust
        57614395): jobs 9778294-9778308 (even numbers), output in `output/experiments/submit-routers-sync.log`.
    - **`routers-costs` (4.D) and the references without routers** (2026-12-19, the user asked for them):
      - **Grid:** pct 1/10 × partitions 16/128 (thinned from 16/64/128/192 at the user's wish), two repetitions.
      - **`routers-costs`:** no stop delays (`[run_env] STOP_DELAY_LINES = ""`), routers 8x24 (1pct) / 12x24
        (10pct); variants `snapshots` (no `--pretrip`, no requests), `no-versions` (`--pretrip --no-versions
        --early-requests 60`) and `versions` (as `inveh` of routers-scaling). 24 runs, limits 30/40 min.
      - **`norouters-delays` / `norouters`:** settings `cluster-pt-norouters.toml` (`run-sim.sh`, one node, trips
        writer), with and without the stop delays of routers-scaling. 8 runs each, limits 20/30 min.
      - **Steps per partition count:** norouters, snapshots, no-versions, versions, routers-scaling inveh (with
        delays); norouters-delays is the counterpart of the last without routers.
      - **Submitted** with the user's go (cluster repo at 02027d1, binary `cedd8245da40`): routers-costs jobs
        9778345-9778391 (odd numbers), norouters-delays 9778393-9778400, norouters 9778401-9778408, output in
        `output/experiments/submit-{routers-costs,norouters-delays,norouters}.log`.
    - **Results of phase 4** (2026-12-21, the user asked for them):
      - **State:** all 136 runs exit 0, no panic, every router logged "Timetable stream ended" (no-versions has no
        stream). Fetched to runs-svn (svn add, not committed). Request and timetable logs of repetition 1 at 128
        partitions (and of routers-sync, routers-infodelay, routers-costs) in the gitignored `output/cluster/phase4`
        (1.7 GB). The numbers below are from scratchpad scripts (`load.rust_phases`; RTR = median of iterations 1-2,
        mean of the two repetitions; the request statistics from the router logs are not in a module).
      - **Figures** (2026-12-21, the user asked for them): `uv run --group analysis python -m iterations.phase4` in
        `src/main/python` writes `rtr_vs_parts_routers` (4.A, 4.A', 4.B), `rtr_steps` (4.D) and `rtr_vs_infodelay`
        (4.C) to `plots/iterations-vs-dsim/phase4/`. The repetitions are pooled as in phase2.py (median of the four
        values of iterations 1-2), so the labels differ by up to 1 % from the numbers below. Router configurations are
        an ordinal blue ramp (validated), pct the usual blue and aqua; blue, because rust is blue in the engine
        comparisons since 2026-12-21 (the user tried all lines in rust red and preferred the blue ones). Wishes of the
        user (2026-12-21): `rtr_steps` in one panel with points joined by lines, log y (pct hue, light at 16 and dark
        at 128 partitions, slanted x labels,
        only the first and last point of each line labeled, in one column left and one right of the lines, no
        ranges, no point for norouters-delays); a bar chart was less expressive, and the user also saw sketches of a
        dot plot, stacked wall time, factors per step and a dumbbell chart and chose the lines. No changes from step to
        step at the segments: tried with and without frames, the user found it too much. `rtr_vs_infodelay`
        without the variant g120-lead-g (the user did not find it understandable). `rtr_vs_parts_routers` only with
        1x1 (1 % only; first left out as as slow as synchronous, then added back by the user), 1x24 and 8x24 at 16-128
        partitions (the user's choice: 192 partitions add nothing, 12x24 is about as fast as 8x24 and is a `\pauli{}` note in the paper under "Results Async
        Replanning"), and without the variant no-inveh (4.A', also the user's choice); labels in one column right of
        128 partitions, and double arrows with the factors synchronous -> 8x24 -> no routers. The key message for the
        user: asynchronous routing clearly beats synchronous. `rtr_per_hour_routers` (2026-12-21, the user asked for
        it, after the plot `3_rtr_per_hour_mobsim_d.png` in the gitignored `output/cluster/plots-explore/`): the RTR of
        every simulated hour at 10 % (only, the user's choice) and 128 partitions for the lines of
        `rtr_vs_parts_routers`, from the hourly lines "#0 of Qsim at HH:00" of rank 0 in the fetched Slurm logs
        (`log_process_0.txt` is not fetched). In a flat panel below (2026-12-21, the user asked for it; a second y
        axis over the lines was hard to read): the routing requests sent per simulated hour (`now` in the request
        logs, iteration 1) of routers-scaling inveh 8x24 r1, read from the gitignored `output/cluster/phase4`
        (`--requests`; its request and timetable logs fetched by rsync on 2026-12-21, 179 MB). 648,901 requests per
        iteration, the same in every hour as with 12x24.
      - **When the simulation waits** (2026-12-21, the user asked for plots on it; drafts A-F in the gitignored
        `output/cluster/plots-explore/waiting/`, scripts in a scratchpad). The user chose A and C:
        - **Data:** request logs of routers-scaling inveh r1 with 8x24 and 1x24 at 16/64/128/192 partitions fetched
          by rsync to the gitignored `output/cluster/phase4` (1.9 GB).
        - **Estimate:** on the clock of each router, wall_at(t) = earliest arrival of a request with `now` = t (global
          sync: all partitions at the same sim time). A request is late if sent_ns > wall_at(departure_time); waiting =
          union of these intervals over all routers (iteration 1). TRACE check in mobsim-c-trace: 78 % of the measured
          blocking.
        - **A (loop per partitions, stacked, 8x24):** loop of iteration 1 r1 = simulation without routers
          (partitioning-schedule-v2, median of iterations 1-2 of both repetitions) + waiting for slack-0 requests +
          waiting for other late answers + rest. 10pct: loop 58-71 s, waiting about 31 s at every partition count (22-24 s
          of it slack 0, 2,916 requests), simulation 28 s at 16 and 10 s at 128 partitions; 1pct: loop 23-25 s, waiting
          about 9.5 s. Rest at 128 partitions grows with the steps of routers-costs: 1pct 1.1 s (snapshots only, no
          requests) / 6.9 (no-versions) / 10.3 (versions) / 11.9 (inveh with delays), 10pct 3.6 / 10.7 / 13.6 / 16.7 s;
          what is in it beyond the snapshots (work of the simulation for the requests, waiting the estimate misses) is
          not known. 1pct at 192: the reference without routers is 10.8 s (6.6-13.1 s per iteration), real, not an
          error. Not in `phase4.py` yet; waits for `routers-trace`.
        - **C = `budget_vs_response` in `phase4.py`** (for the paper): 2D histogram of the budget (x, "Wall-clock
          slack") against the response time (y, "Routing duration"; names chosen by the user), slack 0 in a column left
          of an axis break, the counts in small print below the x label. 10pct, 128 partitions, 8x24: 4,041 of 648,895 answers late, 2,916
          of them with slack 0.
        - **`routers-trace` (4.T, 2026-12-22):** the arguments of variant inveh in
          `extra_args` (no variant key), settings `cluster-pt-routers.toml`, routers 8x24, pct 1/10 x partitions 16/64/128,
          one repetition, two iterations; 6 jobs of 9 nodes, limits 30 min (1pct) and 1 h (10pct), sum of the limits
          40.5 node hours.
          - **Routing-only TRACE** (the user wanted it first): `config` =
            `input/v7.1/berlin-v7.1.<pct>pct.pt.routing-trace.config.yml` with `!CSV`, `level: INFO`,
            `routing_level: TRACE`. `routing_level` is new in matsim-rust (#376, main f847c21d
            since 2026-12-22). Full TRACE
            (`pt.trace.config.yml`) writes about 2 GB per iteration at 1pct and doubles the loop.
          - **Panic with `--in-vehicle-rerouting`:** "Span should be there!" (`profiling/routing.rs`), because
            `wants_to_alight` receives the answer outside a routing span. Fixed in the same PR: `on_event` skips spans the layer does not record, and a span
            `blocking_recv_transfer` measures the waiting for these answers.
          - **Local check with the fix** (1pct, 8 partitions, 1 router with 4 threads, until 10:00, one run each,
            gitignored `output/integration/berlin-delays/routing-trace-check-v2`): loop 17.3 s instead of 16.1 s, 28 MB of
            profiles, requests and plans identical to the control. All 17,703 blocking spans are in the request logs:
            `request_uuid` is the `request_id` as a decimal number. `sim_time` is always -1; take `now` from the log.
          - **Submitted** on 2026-12-22 with the user's go (cluster repo at c2f0545, binary `a865a1eab0e5`): jobs
            9787214-9787224 (even numbers), output in `output/experiments/submit-routers-trace.log`. Do not `fetch` it (see
            the header of the toml).
      - **RTR, 1pct / 10pct at 128 partitions:** norouters 41.2k / 12.7k, norouters-delays 44.6k / 12.3k (delays
        without routers cost nothing), snapshots 32.6k / 9.63k, no-versions 8.91k / 4.70k, versions 6.01k / 3.30k,
        routers-scaling inveh with delays 5.24k (8x24) / 2.39k (12x24). At 16 partitions: 35.7k / 4.67k, 27.7k /
        3.76k, 8.34k / 3.18k, 6.20k / 2.72k, 5.32k / 1.86k. partitioning-schedule-v2 (older binary) matches norouters.
      - **Routers:** 1pct 1x1 0.41-0.43k, 1x24 4.5-4.9k, 8x24 5.1-5.5k, 12x24 5.1-5.6k; 10pct 1x24 0.69-0.74k,
        8x24 1.8-2.25k, 12x24 1.86-2.39k. With routers the RTR hardly depends on the partitions (10pct at 16 lower,
        where the loop itself is slow).
      - **Rerouting in the vehicle:** +5 % requests (1pct 63.9k instead of 60.7k per iteration, 10pct 649k instead of
        622k); RTR 2-8 % lower at 1pct, the same at 10pct.
      - **Synchronous (1x24):** 1pct 0.40-0.42k, 10pct 82-84 (5,200 s per run). Async with 1x24 is 11-12 (1pct) and
        8-9 (10pct) times as fast; the best async runs 13 and 29 times.
      - **Information delay (128):** 1pct g0 2.20k, g120 5.24k, g300 8.64k, g600 11.1k; 10pct 1.09k, 2.39k, 2.71k,
        2.78k (at 10pct the routers saturate from g300 on: routing queue > 1 ms for 17-18 % of the requests). Lead g
        instead of Δ + g: 5.44k against 5.24k, 2.44k against 2.39k (within the spread).
      - **Why delays slow the routed runs** (versions 3.30k -> no-inveh with delays 2.40k at 10pct): the deltas are
        cheap (one per snapshot either way; applying one with delays 0.11-0.14 ms), requests and routing times are the
        same, but requests with slack 0 rise from 0.12 % to 0.50 % (10pct, 0.16 % to 0.60 % at 1pct). About 2.4k
        more blocking requests at about 6 ms explain the +14.7 s of the loop (1pct: +270, +1.5 s).
      - **Routing:** mean 6.0-6.6 ms (p95 25-26), no-versions 4.5-5.0 ms. Routing per iteration summed over the
        threads: 1pct 0.4k s, 10pct 3.9-4.1k s, i.e. 2.2 s and 13.7 s per thread against loops of 24 s and 55 s: the
        routers are not busy, the simulation waits for single late answers. Requests that failed: only early requests
        for departures after the end of the simulation (e.g. 131,998 s), whose snapshot never comes; nobody waits.
- **Effects of the pt delays on the passengers** (since 2026-12-22, the user asked for it):
  - **Evaluation:** `uv run --group analysis python -m iterations.phase4_traffic` in `src/main/python`: travel times,
    transfers and pt modes of norouters-delays (no information), routers-scaling no-inveh and inveh, each against the
    run without delays that routes the same way (norouters, routers-costs versions). Trips and legs of these runs (128
    partitions, r1, 1pct and 10pct, 1.3 GB) were fetched by rsync to the gitignored `output/cluster/phase4`. Writes
    `summary.md` and three figures to `plots/iterations-vs-dsim/phase4/traffic/`.
  - **Results (10pct, seed 1):** mean additional travel time per pt trip 236 / 177 / 124 s, in all 26.1k / 20.0k / 14.0k
    h; stranded persons (still under way at 36:00, their later trips are missing in the trips file) 755 / 376 / 41.
    Pt modes shift by at most 2 % (regional trains -1.9 % boardings).
  - **Independent of partitions and routers:** the sorted trips and legs at 1pct are identical (sha256) at 16 and 128
    partitions and with 1x24 and 8x24 routers; the requests of iterations 0, 1 and 2 are identical.
  - **`delay-effects`, `delay-effects-base`, `delay-effects-noinfo`, `delay-effects-noinfo-base`** (prepared
    2026-12-22, not submitted): 1pct with events, one iteration, 32 partitions, routers 1x24, five seeds of the stop
    delays, for missed connections, waiting times and the spread between draws. 11 runs on 2 nodes (limit 15 min) and 6
    on one node (limit 10 min), sum of the limits 6.5 node hours. The runs with seed 1 and the two bases must give the
    trips of routers-scaling, norouters-delays, routers-costs and norouters.
  - **Local check** (Mac, 8 partitions, one iteration, seed 1; gitignored
    `output/integration/berlin-delays/delay-effects-check-{noinfo,inveh}`): 30 s and 87 s, no panic; the sorted trips and
    legs are identical to those of norouters-delays and routers-scaling inveh on Lise.
  - **Planned against actual boarding:** `boardingTime` in the experienced plans is the actual boarding time.
    `output_plans` keeps the calibrated plan, also with routers, so it is the plan only without requests. With routers,
    the adopted route is only in the answers. Since 2026-12-22 the last column `pt_legs` of `requests.csv.gz` has all
    their pt legs (format in `RequestLog.ptLegs`), on by default and switched off by `--no-request-log-pt-legs` in
    `ROUTER_ARGS` (then empty; it makes the gzipped file 29 % larger at 1pct, 7.1 instead of 5.5 MB). Router jar
    `parallel-qsim-berlin-1.0-a83d615.jar` (sha256 13499a1938a1, built locally from a clean clone on 2026-12-22, because
    uncommitted changes add `-dirty` to the name; not on the cluster yet).
  - **Local check of `pt_legs`** (1pct, seed 1, inveh; gitignored
    `output/integration/berlin-delays/delay-effects-check-ptlegs`): the planned route of a trip is the last answer
    before its departure, and an in-vehicle answer replaces the legs after the transfer stop. Lines and stops match the
    experienced plans for all 60,434 trips with a request (820 legs use another route of the same line).
  - **Missed vehicles:** compare the planned boarding time with the scheduled *arrival* of the boarded vehicle (time -
    delay of `VehicleArrivesAtFacility`); against the departure, the dwell time looks like a later vehicle. Later than
    planned = missed: 0.7 % of the first legs, 3.7 % of the transfers, 1.8 % after an in-vehicle answer. A lower
    bound: if the router expected a delay, a later vehicle can stay unnoticed.
- `cpu-genoa:test` (checked 2026-12-14): 10 nodes (genoa1001-1010), at most 8 nodes and 1 h per job, QoS
  `testpartqos` with at most 1 running job per user. `normal` (cpu-genoa) allows 32 running and 500 submitted jobs per
  user.
- `~/scratch/rust-pt-routing` holds the older async-routing project. Its results are in
  `runs-svn/matsim-rust/async-routing-2026`.
- Tools on the cluster: `uv` and `python3` (`~/scratch/miniforge3/bin`), `svn`, `rsync` 3.2.7, Slurm. Locally, `rsync`
  is macOS openrsync (protocol 29). `--files-from` works with it, but avoid unusual filter syntax.

## Workflow

The details are in [README.md](README.md).

1. **Submit (on the cluster):** `uv run scripts/cluster/cluster.py [--settings scripts/cluster/cluster-dsim.toml] submit experiments/<x>.toml`.
   Always run `--dry-run` first and show the output.
2. **Monitor:** `squeue --me --name <name>`, `collect <name>`, logs in `runs/<run_id>/slurm-<jobid>.log`.
3. **Fetch (locally):** `uv run scripts/cluster/cluster.py [--settings ...] fetch <name>` runs `collect` on the
   cluster. It then copies the files listed in `FETCH_FILES` (in `cluster.py`) into runs-svn and runs `svn add`, but
   it does not commit. For experiments outside `out_root`, pass the path relative to the cluster repo, e.g.
   `fetch output/experiments/archive/scaling`. Check with `fetch --dry-run` first.
4. **Commit runs-svn:** only from the Mac, and only after the user agrees. Commit the target directory
   (`.../iterations-vs-dsim-2026`), not a single experiment, while the parent is still only scheduled for addition.
5. **Analyse** locally from the runs-svn copy, with the package `src/main/python/iterations` (see Analysis below).

- `fetch` runs the `cluster.py` that is checked out on the cluster. After changing `cluster.py`, the cluster repo
  needs a `git pull`; ask the user first.
- Use the settings file that matches the experiment: rust experiments use the default `cluster.toml`,
  DSim experiments use `cluster-dsim.toml`.
- Runs with external pt routers (since 2026-11-17): own job script `run-routing.sh` and settings
  `cluster-routing.toml` (`[slurm] script = "run-routing.sh"`, `routers = R`). Since 2026-11-19 a heterogeneous job
  (the user wants to scale the routers differently from the simulation later): cluster.py passes
  `--nodes=1 --ntasks=1 : --partition --time --nodes=R --ntasks=R`, component 0 the simulation, component 1 one
  router per node; `sacct` lines `<id>+<k>` are mapped to the job id in `collect`. Before, it was one
  `srun --multi-prog` with `tasks.conf` (`nodes = N`); no runs were made with that. `run-sim.sh` has no router code
  (the user found it too cluttered; no shared file between the two scripts, the rust command and `result.json` are
  copied). `[run_env]`: `ROUTER_JAR` (or `ROUTER_CLASSPATH` + `ROUTER_CLASS`), `ROUTER_CONFIG`, optional
  `ROUTER_THREADS` (default CPUs of a router node), `ROUTER_MEMORY`, `ROUTER_DOMAIN` (default `ib.hlrn.de`, may be
  empty), `HORIZON`, `WORKER_THREADS` (`computational_setup.adapter_worker_threads`, from the old
  `scripts/run-routing.sh`, which was deleted), `ROUTER_ARGS` (extra arguments of every router, e.g. `--request-log`).
  The script runs one heterogeneous step
  `srun --kill-on-bad-exit=1 --label sim : router` with `--cpus-per-task` = CPUs of a node per component, without
  `--wait` (the user did not want it): the step ends with its last task. Runs on Lise: `routing-example` (job 9701296,
  exit 0) and `berlin-delays` with 8 router nodes (2026-12-03, see above); a task that fails, which
  `--kill-on-bad-exit` is for, has not happened yet. Rust retries
  connections for `computational_setup.retry_time_seconds` (default 600 s). Shutdown: matsim-rust up to faa369b0
  sends it before writing the output (`Controller::run`), so the routers end first; matsim-vsp/matsim-rust#356
  moves it to the end of `run` (open on 2026-11-17; after the merge `cargo update -p matsim-rust`). Router output in
  `routers/<node>/`, console output of all tasks in the Slurm log. No Python launcher (removed, the user found it too
  complicated). Locally: two processes by hand, or the integration scenarios in `integration/` (since
  2026-11-18; process-compose with router, matsim-rust's `local_qsim_routing` and `compare_events`, also run in CI,
  see `integration/README.md`; they replace `src/main/rust/tests/pt_adaptive.rs`). `plans_1-access_egress.xml` is
  kept there but not run (it failed in `prepare_for_mobsim`: "No routing module found for mode pt", not
  investigated). `integration/pt-tutorial-dummy/slurm.sh` runs that scenario as a hetjob on Lise (needs `sbatch
  --export=...`, since Lise sets `SBATCH_EXPORT=none`).
  - Waiting for the routers must not be part of the measured mobsim time (the user wants that).
    - **Up to mobsim-e:** a global barrier of the controller with `num_parts + 1` (one adapter) did this. The adapter
      read its channel only after the barrier, so the base timetable went out when the loop started. If the adapter
      could not connect, the workers waited until the time limit.
    - **Since matsim-rust `ph/service-readiness` (2026-12-11):**
      - The adapter signals readiness once it is connected and reads its channel at once.
      - `Controller::run` waits for all adapters before the first iteration, so this wait is in no phase.
      - The barrier is only between the workers, created by the controller.
      - At `IterationStart`, `send_timetable_fn` returns only once the gRPC streams of all routers have taken it.
      - If the adapter cannot connect within `retry_time_seconds`, the run fails with "adapter router stopped before
        it was ready".
    - `retry_time_seconds` can only be set in the config file; `--set` has no handler for it.
- rust without `TRIPS_JAR` (since 2026-12-16): `run-sim.sh` and `run-routing.sh` pass
  `--set scoring.write_experienced_plans=false` before `EXTRA_ARGS`, because only the trips writer reads the
  experienced plans. An experiment that needs them sets `scoring.write_experienced_plans=true` in its `extra_args`.
  On Lise since 2026-12-17 (cluster repo pulled to 501c977 with the user's go; binary still `7108a8da3ec6`, whose
  matsim-rust 999fe5ea knows the override).
- DSim `runtimes-*/tasks.csv` (about 23 MB per run) is not fetched by default. Add it with `extra_files` in `[fetch]`
  only if the user wants it in svn.

## Rules

Fine without asking:
- Read-only commands: `ls`, `du`/`find` limited to the experiment directories, reading logs, `squeue`, `sacct`,
  `sinfo`.
- `submit --dry-run`, `collect` (rewrites only `runs.csv`), `fetch --dry-run` and `fetch` (copies into the local
  runs-svn and runs `svn add`, which `svn revert` undoes).

Ask first, every time:
- `submit` without `--dry-run` or plain `sbatch`, since it uses compute time. Every job takes a full `cpu-genoa`
  node (192 cores, `--exclusive`), so give the number of runs and the time limits.
- `scancel`.
- Deleting, moving or editing anything on the cluster.
- Git or svn operations that change something (pull, checkout, commit) on the cluster or in svn.
- Building (`cargo build --release`, `./mvnw package`), because it changes the binary that the next submissions use.
- Changing `out_root`. `submit` would no longer find the existing `manifest.csv` and would submit all runs again.

Always:
- Nothing heavy on login nodes: no simulations, no large analyses, no long parallel loops. Use `sbatch`, or
  `salloc -p cpu-genoa:test` for interactive work. Do not repeatedly `find` or `du` across all of `~/scratch` (shared
  Lustre file system).
- Stay in this project's directories. Do not read other users' or other projects' data, or secrets (`~/.ssh`, tokens).
  Everything I read is sent to the model provider.
- Pull data with `fetch`/rsync and analyse it locally, instead of mounting the cluster with sshfs.

## Known quirks

- **Memory accounting:** `sacct` does not report memory usefully on Lise (`jobacct_gather/linux`). The batch step
  shows `MaxRSS` 0 and step `.0` a few MB, so `max_rss_mb` in `runs.csv` is meaningless. Peak memory has to be
  measured in the job itself.
- **Absolute paths in older `runs.csv`:** `runs.csv` from older versions of `collect` has absolute cluster paths in
  `run_dir`. `fetch` rewrites them to `runs/<run_id>`.
- **DSim and scoring:** DSim always scores, so `scoring = false` is not supported.
- **Resubmitting:** `submit` only submits runs that are missing from `manifest.csv`. To resubmit a run, delete its
  line from `manifest.csv`.
- **Library version in `build_info.json`:** before 2026-10-15, `build_info.json` recorded this repository twice and not
  matsim-rust. For those runs, the matsim-rust commit is only known from the `Cargo.lock` on the cluster (`6960b40` on
  2026-10-15).

## Analysis

- `src/main/python/iterations/`:
  - `load.py` reads both experiments into the tables `runs` and `phases` (run x iteration x phase, plus the real-time
    ratio). Its docstring defines the phases and the real-time ratio.
  - `plots.py` holds the paper figures and their style.
  - `python -m iterations` writes all figures as PDF and PNG to
    `src/main/python/jupyter-notebooks/plots/iterations-vs-dsim/` (gitignored).
- Notebook: `src/main/python/jupyter-notebooks/iterations-vs-dsim.ipynb`.
- Commands, run in `src/main/python`: `uv run --group analysis python -m iterations` and
  `uv run --group analysis jupyter lab`. The `analysis` dependency group is in `pyproject.toml`.
- Definitions:
  - Real-time ratio = simulated seconds (36 h) / wall time of the simulation loop. rust: span `simulation::run` of
    rank 0. DSim: the ratio it logs per iteration, measured over the same loop.
  - The real-time ratio is the median over iterations 1-9.
  - The phases are the median over the iterations from 1 to the second to last of each run (`load.steady`, since
    2026-12-16): 1-8 of 10 iterations, only 1 of 3. Iteration 0 includes the setup, and iteration 0 and the last
    write the plans; rust up to matsim-rust 1746d6af does that within `run_scoring_phase`.
  - The 1-second stopwatch of DSim is not needed: the logfile timestamps have millisecond resolution.
- Colors: pct 1/3/10 use categorical blue, orange and aqua (validated for all pairs), and 0 % is gray. The axis
  label is "RTR"; the paper explains the details.
- Plot 1 is split into two figures:
  - 1a `rtr_no_agents`: only 0 %, with its own y axis. The maxima and the last values (192 partitions) are marked
    with rings and labeled.
  - 1b `rtr_vs_parts`: three panels side by side for 1/3/10 %, on the same y scale (the user explicitly wants that).
    The maxima and the values at 1 partition are marked with rings and labeled. Each panel also shows the 0 % lines
    of rust and DSim muted (engine color, alpha 0.4, thinner, no markers or labels, legend "Rust, 0 %"), as the upper
    limit of the runs with agents (the user wants that, 2026-10-21). They must not change the y scale, which comes
    from the data with agents; above it they are clipped (rust 0 % enters at about 16 partitions).
- Every figure has the experiments and their library versions in small print below its lower right corner (the user
  wants that, 2026-10-20): `setting` in `load.py` (from `build_info.json`, for DSim from the jar name), `SETTING_NOTE`
  in `plots.py`. Turn it off for the paper.
- `neighbors_vs_parts` (2026-10-21, the user asked for it): neighbors per partition of the 13 networks of the runs
  (`berlin-v7.1.network.metis.<P>.xml.zst` in shared-svn, the same for rust and DSim), computed by
  `iterations/partitions.py` from the local checkout (all 13 in about 10 s; `neighbors_of` for any set of networks,
  optionally with `link_volumes` for the traffic per partition). One dot per partition, rows of dots side by side
  (width = count), lines for mean and maximum, and muted lines for other maxima (`references`); equally spaced
  partition counts (128/144/192 too close on a log axis). `column`: `neighbors` (any link, matsim-rust up to e20838e)
  or `neighbors_main_modes` (as on the branch main-mode-neighbors).
  - Mean about 7 from 16 partitions on, but the maximum grows: 11 (16), 16 (24), 20 (96, 128), 25 (144), 26 (192).
    pt links (mode pt only, a quarter of the 284k links) make a fifth of the neighbor pairs (136 of 665 at 192);
    without them the maximum is 13-15. METIS balances the number of links (InLinkCount), not the traffic, and
    nothing limits the neighbors of a partition (matsim-rust sets UFactor, Seed and Contig, not MinConn).
  - Without agents, the wall time per step of rust (1/RTR) is about 0.5 us per neighbor of the partition with the
    most neighbors up to 96 partitions (0.41-0.61; correlation 0.97 with the maximum, 0.89 with the mean), and rises
    to 0.62 (128), 0.66 (144) and 0.94 us (192) beyond one socket. DSim: 2.0-3.0 us per neighbor. So the slowest
    partition sets the pace (every partition waits for all of its neighbors in every step), and 1 % is bound by
    this from about 64 partitions on (step 12.9 us at 96 and 29.7 at 192, of which 9.9 and 24.3 at 0 %).
- Rust is blue `#2a78d6`, DSim red `#e34948` and QSim violet `#4a3aa7` (since 2026-12-21, the user wanted rust
  blue as in phase 4; before, rust was red, DSim violet and QSim blue; the three pass the dataviz validator for all pairs, worst CVD
  ΔE 13.0). The maximum of each line is marked with a ring and labeled (`compact`, e.g. 32.5k).
  Labels are in a white box framed in the line color. `label_points` picks the label position automatically; the
  x axes extend beyond 192 partitions so that labels of points there can sit centered next to them (the user found
  labels shifted to the left odd). The user found a single panel with all pct values too cluttered.
- Panel titles are bold, lines are 1 pt thin, and the y-grids of the RTR axes have major lines only. The user does not
  want pct labels written next to the lines; the legend identifies the pct.
- Plot 2 is `phase_lines` (chosen 2026-10-16): median seconds per iteration over iterations 1-8 of mobsim, scoring
  and replanning (`TIMED_PHASES`, the user wants `other` left out), one row of panels (one per pct) with one fixed log
  y axis for all, color = phase, rust solid with circles and DSim dashed with squares as in plot 1, lines 1 pt as in
  plot 1, values below 1 ms left out. The user rejected the phase shares (no absolute reference), stacked bars in
  seconds, and separate rows for rust and DSim; those functions are removed.
- Phases of rust: the mobsim is the loop, `simulation::run` of rank 0 (`instrument_process_0.csv`), as in the RTR;
  scoring and replanning are `run_scoring_phase` and `run_replanning_phase` of `instrument_process_controller.csv`.
  - **Before 2026-12-17:** The mobsim was `run_mobsim_phase` (since matsim-rust d41dba8). That span also includes
    `prepare_for_mobsim`, `split_for_mobsim`, building the partitions and collecting the agents: 0.3-0.45 s more than
    the loop at 0 % and up to 1.6 s with agents.
  - **Why changed:** With it, plot 2 showed rust slower than DSim at 0 % and one partition (0.45 s against 0.14 s),
    although its loop is four times as fast (0.034 s, RTR 3.84M against 0.93M). The user wants the loop for both
    engines.
  - **`other` of rust:** that setup, and from matsim-rust 4f18882f (#371) on also
    `write_experienced_plans`.
- `other` of DSim (from the logfile timestamps): setup of the mobsim before the loop (PersonPrepareForSim, one LP per
  partition created anew every iteration) and teardown plus after-mobsim listeners, growing with the partitions (about
  6 s at 192 partitions, also at 0 %), and the analyses at the end of the iteration (ModeStats, ScoreStats, ...,
  about 1.2 s at 10 %). So in plot 2 the mobsim of both engines is only the loop.
- Do not put the engine colors next to the pct or phase colors: the rust blue is the blue of 1 % and of the mobsim,
  and the DSim red and the orange of 3 % or scoring cannot be told apart (validator FAIL).
- Plot 3 has one panel with all pct values (the user wants it that way, unlike plot 1). On the left are the RTR lines
  with scoring on and off. On the right is only the overhead in the mobsim (RTR off / RTR on - 1, iterations 1-9),
  not the whole iteration.
- Status (2026-10-21, later): the analysis uses `scaling-v6` and `dsim-scaling-minconn` (`EXPERIMENTS` in `load.py`),
  both on the networks metis-minconn-const; `neighbors_vs_parts` counts neighbors as matsim-rust does since PR #328
  (`--neighbors all` for older experiments). The gsync figures use scaling-v6-gsync and dsim-scaling-minconn (since
  2026-10-23; before scaling-v5-gsync and dsim-scaling on the networks metis). `load.setting` names DSim experiments by the matsim-berlin commit of the jar (build_info.json also lists the
  cluster's matsim-rust for them) and strips `?branch=...` from repo URLs. Before: the analysis used `scaling-v5`. `python -m iterations` also
  writes plots 1a and 1b with global sync as `rtr_no_agents_gsync` and `rtr_vs_parts_gsync` (`GSYNC_EXPERIMENTS`:
  `scaling-v5-gsync` and `dsim-scaling`, legend "Rust, global sync"), if these experiments are fetched. Do not load
  `scaling-v5` and `scaling-v5-gsync` (or v4 with v4-gsync, v3 with v3-gsync) together into the plots: both have rust
  runs with the same pct/parts/scoring, and the plot functions do not separate them by `global_sync`. Older figures:
  `--experiments scaling-v4 dsim-scaling --gsync-experiments scaling-v4-gsync dsim-scaling` (same for v3). Plot 4 (events on/off)
  still needs runs.

## Rules of the computing center on LLM use

The NHR@ZIB user wiki (checked 2026-10-15) does not prohibit using LLMs or coding agents. Its VS Code page even
recommends GitHub Copilot on the cluster. I have not checked the binding terms of use that were accepted in the portal.
What applies: keys must have a passphrase, must be used only for Lise, and must never be shared or uploaded. No heavy
work on login nodes.
