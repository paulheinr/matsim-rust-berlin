use clap::{ArgGroup, Parser};
use matsim_rust::external_services::routing::RoutingServiceAdapterFactory;
use matsim_rust::external_services::routing::timetable_adapter::TimetableRoutingAdapterFactory;
use matsim_rust::external_services::{AsyncExecutor, ExternalServiceType};
use matsim_rust::simulation::agents::agent_logic::{EarlyRequests, InVehicleRerouting};
use matsim_rust::simulation::config::{
    CommandLineArgs, CompressionType, Config, OverwriteFiles, StrategySetting,
};
use matsim_rust::simulation::controller::ExternalServices;
use matsim_rust::simulation::controller::controller::ControllerBuilder;
use matsim_rust::simulation::logging::init_std_out_logging_thread_local;
use matsim_rust::simulation::population::agent_source::PreplanningHorizonAgentSource;
use matsim_rust::simulation::pt::snapshot_thread::{SnapshotThread, timetable_snapshots};
use matsim_rust::simulation::pt::stop_delays::{STOP_DELAYS_ATTRIBUTE, StopDelayDriverAgentSource};
use matsim_rust::simulation::random::get_rng;
use matsim_rust::simulation::replanning::DefaultStrategy;
use matsim_rust::simulation::replanning::selectors::DefaultSelector;
use matsim_rust::simulation::scenario::Scenario;
use matsim_rust::simulation::scenario::population::PREPLANNING_HORIZON;
use matsim_rust::simulation::scenario::transit::{TransitRouteStop, TransitSchedule};
use matsim_rust::simulation::scenario::trip_structure_utils::{
    get_trip_spans_default, identify_main_mode,
};
use rand::RngExt;
use std::collections::{BTreeMap, HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Duration;
use tracing::info;

#[derive(Parser, Debug, Clone)]
#[command(author, version, about, long_about = None)]
#[command(group(ArgGroup::new("stop_delays").args(["stop_delay_probability", "stop_delay_lines"]).multiple(true)))]
struct Args {
    #[clap(flatten)]
    delegate: CommandLineArgs,
    num_parts: usize,
    /// Seconds by which the arrival offset of every stop but the first of each transit route is moved earlier,
    /// at most to the departure offset of the previous stop. The default of 30 reproduces MATSim's QSim on the
    /// Berlin pt network, whose link speeds (CreateTransitScheduleFromGtfs, minStopTime) make vehicles reach each
    /// stop about 30 s early; passengers alight then, and vehicles wait for the scheduled departure. 0 keeps the
    /// schedule as it is.
    #[arg(long, default_value_t = 30)]
    pt_arrival_shift: u64,
    /// Addresses of external pt routers (e.g. "http://host:50051"), separated by spaces. With them, pt trips marked
    /// with a preplanning horizon (see --pretrip) are routed by these routers during the simulation (routing mode
    /// ad-hoc). Without them, the run is the same as before. Started directly or by scripts/cluster/run-sim.sh.
    /// Needs --interval and --information-delay.
    #[arg(long, num_args = 1.., value_delimiter = ' ', requires_all = ["interval", "information_delay"])]
    router_ip: Vec<String>,
    /// Every pt trip of the selected plans gets the preplanning horizon --interval + --information-delay: the agent
    /// asks the router for the trip this long before it departs. The router cannot start earlier anyway: it routes on
    /// the snapshot of the departure minus the information delay, which ends at most one interval before that. Without
    /// it, no agent asks before its trips. Only with --router-ip.
    #[arg(long, requires = "router_ip")]
    pretrip: bool,
    /// Synchronous routing, the reference for --pretrip: every pt trip gets the preplanning horizon 0, so the agent
    /// asks the router when it departs and waits for the answer. With --in-vehicle-rerouting, passengers decide at the
    /// same departure of their vehicle as without this option, but send the request when they alight at the transfer
    /// stop and wait there (`InVehicleRerouting::synchronous` of matsim-rust). Every request names the time at which
    /// it is sent as its departure. Only with --router-ip; not with --pretrip, --early-requests or --no-versions.
    #[arg(long, requires = "router_ip", conflicts_with_all = ["pretrip", "early_requests", "no_versions"])]
    synchronous: bool,
    /// Interval of the timetable snapshots in seconds. The simulation streams snapshots of the timetable to the
    /// routers, pt trips are routed with a timetable version, and the departures carry out their stop delays. With
    /// --no-versions, it only sets the preplanning horizon (see --pretrip). Needs --router-ip and --information-delay.
    #[arg(long, requires_all = ["router_ip", "information_delay"])]
    interval: Option<u64>,
    /// Time in seconds by which information about the timetable reaches the router. Needs --interval.
    #[arg(long, requires = "interval")]
    information_delay: Option<u64>,
    /// The routers route on their own timetable, without snapshots of the simulation (for comparisons). --interval and
    /// --information-delay then only set the preplanning horizon (see --pretrip).
    #[arg(long, requires = "router_ip")]
    no_versions: bool,
    /// pt passengers ask the routers in their vehicle for the rest of their trip when they will likely miss a planned
    /// transfer, with the information delay of --information-delay. Not with --no-versions.
    #[arg(long, requires = "interval", conflicts_with = "no_versions")]
    in_vehicle_rerouting: bool,
    /// With --in-vehicle-rerouting: passengers ask at least --interval + --information-delay before their arrival at
    /// the transfer stop, i.e. before the snapshot of their request exists, instead of at least --information-delay.
    #[arg(long, requires = "in_vehicle_rerouting")]
    in_vehicle_before_snapshot: bool,
    /// Agents who will arrive at their next activity only after its wake-up (planned end minus the horizon) ask for
    /// the trip after it already when they leave the activity before. They take the answer if they actually depart
    /// at most this many seconds after or before the predicted departure (before it at most --information-delay,
    /// except with --no-versions), otherwise they ask again (`EarlyRequests` of matsim-rust). Needs --pretrip.
    #[arg(long, requires = "pretrip")]
    early_requests: Option<u64>,
    /// Probability that a departure of the schedule is delayed at one stop (see --stop-delay-mean), for all lines
    /// that --stop-delay-lines does not list. Without routers, the drivers carry out the delays on their own; with
    /// them, together with the timetable snapshots, so not with --no-versions. Needs --stop-delay-mean and
    /// --stop-delay-seed.
    #[arg(long, requires_all = ["stop_delay_mean", "stop_delay_seed"], conflicts_with = "no_versions")]
    stop_delay_probability: Option<f64>,
    /// CSV file with the columns `line_id` (id of a transitLine of the schedule) and `probability` (in [0, 1]): the
    /// probability that a departure of this line is delayed. Lines not in the file get --stop-delay-probability, or 0
    /// without it. An optional column `mean` gives the line its own mean delay in seconds (> 0); without the column
    /// or with an empty cell, the line gets --stop-delay-mean. An unknown line, a line listed twice, a probability
    /// outside [0, 1] or an invalid mean aborts the run. As --stop-delay-probability, not with --no-versions; needs
    /// --stop-delay-mean and --stop-delay-seed.
    #[arg(long, requires_all = ["stop_delay_mean", "stop_delay_seed"], conflicts_with = "no_versions")]
    stop_delay_lines: Option<PathBuf>,
    /// Mean in seconds of the exponentially distributed extra travel time on the section before the delayed stop,
    /// for all lines without their own mean in --stop-delay-lines. Needs --stop-delay-probability or
    /// --stop-delay-lines.
    #[arg(long, requires_all = ["stop_delays", "stop_delay_seed"])]
    stop_delay_mean: Option<f64>,
    /// Seed of the drawn stop delays; with it and the departure id, they are reproducible. Needs
    /// --stop-delay-probability or --stop-delay-lines.
    #[arg(long, requires_all = ["stop_delays", "stop_delay_mean"])]
    stop_delay_seed: Option<u64>,
}

// All subpopulations of Berlin v7.1 get the same strategies, as in the DSim runs (OpenBerlinDSimBenchmark).
const SUBPOPULATIONS: [&str; 5] = [
    "person",
    "freight",
    "goodsTraffic",
    "commercialPersonTraffic",
    "commercialPersonTraffic_service",
];

#[hotpath::main]
fn main() {
    let _g = init_std_out_logging_thread_local();

    let args = Args::parse();
    let delegate = args.delegate;

    info!("Starting Berlin example with args: {:?}", delegate);
    let last_iteration_set = delegate
        .overrides
        .iter()
        .any(|(key, _)| key == "controller.last_iteration");
    let compression_type_set = delegate
        .overrides
        .iter()
        .any(|(key, _)| key == "output.compression_type");

    // load config
    let mut config = Config::from_args(delegate);
    // output files (events, plans, network, ...) as xml.zst by default, another format with
    // --set output.compression_type=<proto|none|gz|zst>
    if !compression_type_set {
        config.output_mut().compression_type = CompressionType::Zst;
    }
    // set directly instead of the partitioning.num_parts override, which appends "-<num_parts>" to the output dir
    config.partitioning_mut().num_parts = args.num_parts as u32;
    // one iteration by default, more with --set controller.last_iteration=<n> (inclusive)
    if !last_iteration_set {
        config.controller_mut().last_iteration = 0;
    }

    config.replanning_mut().strategy_settings.clear();
    for subpopulation in SUBPOPULATIONS {
        config
            .replanning_mut()
            .strategy_settings
            .push(StrategySetting::new(
                DefaultStrategy::ReRoute.to_string(),
                0.2,
                subpopulation.to_string(),
            ));
        config
            .replanning_mut()
            .strategy_settings
            .push(StrategySetting::new(
                DefaultSelector::SelectExpBeta.to_string(),
                0.8,
                subpopulation.to_string(),
            ));
    }
    config.computational_setup_mut().replanning_threads = args.num_parts as u32;
    config.computational_setup_mut().scoring_threads = args.num_parts as u32;

    config.routing_mut().network_modes.append(
        &mut vec!["bike", "car", "truck", "ride", "freight"]
            .iter()
            .map(|s| s.to_string())
            .collect(),
    );
    if !args.router_ip.is_empty() {
        // config.routing_mut().mode = RoutingMode::AdHoc;
    }

    // config.computational_setup_mut().global_sync = true;
    config.output_mut().overwrite_files = OverwriteFiles::DeleteDirectoryIfExists;
    let config = Arc::new(config);

    // load scenario, the scoring parameters come from scoring.scoring_parameters_path of the config
    let mut scenario = Scenario::load(config.clone());
    // only the selected plans are kept, as in OpenBerlinDSimBenchmark
    for person in scenario.population.persons.values_mut() {
        person.plans_mut().retain(|plan| plan.selected);
    }
    if args.pt_arrival_shift > 0 && !scenario.transit_schedule.is_empty() {
        shift_arrival_offsets(
            &mut scenario.transit_schedule,
            Duration::from_secs(args.pt_arrival_shift),
        );
    }
    // clap: --stop-delay-mean and --stop-delay-seed need --stop-delay-probability or --stop-delay-lines, and those
    // need both
    let stop_delays_drawn =
        if let (Some(mean), Some(seed)) = (args.stop_delay_mean, args.stop_delay_seed) {
            let lines = match &args.stop_delay_lines {
                Some(path) => read_line_delays(path, &scenario.transit_schedule)
                    .unwrap_or_else(|e| panic!("--stop-delay-lines {}: {e}", path.display())),
                None => HashMap::new(),
            };
            let parameters = DelayParameters {
                default_probability: args.stop_delay_probability.unwrap_or(0.0),
                default_mean: mean,
                lines,
            };
            draw_stop_delays(&mut scenario.transit_schedule, &parameters, seed);
            true
        } else {
            false
        };
    if args.pretrip {
        // clap: --pretrip needs --router-ip, which needs --interval and --information-delay
        let horizon = args.interval.unwrap() + args.information_delay.unwrap();
        add_preplanning_horizon(
            &mut scenario,
            u32::try_from(horizon).expect("horizon too large"),
        );
    } else if args.synchronous {
        add_preplanning_horizon(&mut scenario, 0);
    }

    // create controller
    // ride is teleported along its network route and freight drives on the network as its own mode, so the routers use
    // the travel times of car and truck, as OpenBerlinScenario binds them in Java. bike keeps its free speed travel
    // times (bounded by the maximum speed of the bike vehicle).
    let mut controller = ControllerBuilder::default_with_scenario(scenario)
        .travel_time_mode("ride", "car")
        .travel_time_mode("freight", "truck");
    let mut snapshots = None;
    if !args.router_ip.is_empty() {
        // clap: --router-ip needs --interval and --information-delay
        let timing = (!args.no_versions).then(|| TimetableTiming {
            interval: Duration::from_secs(args.interval.unwrap()),
            information_delay: Duration::from_secs(args.information_delay.unwrap()),
            in_vehicle_rerouting: args.in_vehicle_rerouting,
            in_vehicle_before_snapshot: args.in_vehicle_before_snapshot,
            synchronous: args.synchronous,
        });
        let early_requests = args.early_requests.map(|tolerance| EarlyRequests {
            tolerance: Duration::from_secs(tolerance),
            information_delay: timing.as_ref().map(|timing| timing.information_delay),
        });
        let (c, s) =
            with_external_routers(controller, args.router_ip, config, timing, early_requests);
        controller = c;
        snapshots = s;
    } else if stop_delays_drawn {
        // without routers, only the drivers that carry out the stop delays are added to the default agent sources
        controller = controller.add_agent_source(StopDelayDriverAgentSource);
    }
    controller.build().unwrap().run();
    if let Some(snapshots) = snapshots {
        snapshots.join();
    }

    // matsim_rust::simulation::events::utils::convert_proto_to_xml_events(
    //     config.output().output_dir.join("events"),
    //     config.partitioning().num_parts,
    //     config.output().output_dir.join("output_events.xml.zst"),
    // )
    //     .unwrap()
}

/// Timetable snapshots for the routers and what depends on them, see `--interval`.
struct TimetableTiming {
    interval: Duration,
    information_delay: Duration,
    in_vehicle_rerouting: bool,
    in_vehicle_before_snapshot: bool,
    /// passengers send their request when they alight at the transfer stop, see `--synchronous`
    synchronous: bool,
}

/// Connects the controller to the external pt routers at `addresses`, as matsim-rust's `local_qsim_routing` does: one
/// routing adapter thread with its own async runtime, which the mobsim threads send their requests to. With `timing`,
/// as `local_qsim_timetable_routing` does: the adapter and the snapshots of the timetable share the interval, the
/// drivers carry out stop delays, and passengers may reroute in their vehicle. With `early_requests`, agents ask early
/// for the trip after a late arrival, with or without `timing`. Returns the snapshot thread, which the caller joins
/// after the run.
fn with_external_routers(
    controller: ControllerBuilder,
    addresses: Vec<String>,
    config: Arc<Config>,
    timing: Option<TimetableTiming>,
    early_requests: Option<EarlyRequests>,
) -> (ControllerBuilder, Option<SnapshotThread>) {
    info!("Routing pt trips with the external routers at {addresses:?}.");
    let executor = AsyncExecutor::from_config(&config);
    let mut services = ExternalServices::default();
    let (handle, controller, snapshots) = match timing {
        None => {
            let factory = RoutingServiceAdapterFactory::new(
                addresses,
                config.clone(),
                executor.shutdown_handles(),
            );
            let (handle, send) = executor.spawn_thread("router", factory);
            services.insert(ExternalServiceType::Routing("pt".into()), send.into());
            let agent_source = PreplanningHorizonAgentSource {
                in_vehicle_rerouting: None,
                early_requests,
            };
            let controller = controller.agent_sources(vec![Arc::new(agent_source)]);
            (handle, controller, None)
        }
        Some(timing) => {
            let factory = TimetableRoutingAdapterFactory::new(
                addresses,
                config.clone(),
                executor.shutdown_handles(),
                timing.interval,
                timing.information_delay,
            );
            let (handle, send) = executor.spawn_thread("router", factory);
            services.insert(
                ExternalServiceType::Routing("pt".into()),
                send.clone().into(),
            );
            let (extension, snapshots) = timetable_snapshots(timing.interval, send);
            let agent_source = PreplanningHorizonAgentSource {
                in_vehicle_rerouting: timing.in_vehicle_rerouting.then_some(InVehicleRerouting {
                    information_delay: timing.information_delay,
                    snapshot_interval: timing.in_vehicle_before_snapshot.then_some(timing.interval),
                    synchronous: timing.synchronous,
                }),
                early_requests,
            };
            let controller = controller
                .agent_sources(vec![Arc::new(agent_source)])
                .add_agent_source(StopDelayDriverAgentSource)
                .extension(extension);
            (handle, controller, Some(snapshots))
        }
    };
    let controller = controller
        .external_services(services)
        .adapter_handles(vec![handle]);
    (controller, snapshots)
}

/// Result of [`draw_stop_delays`].
struct DrawnDelays {
    departures: usize,
    delayed: usize,
    mean_seconds: f64,
    max_seconds: u64,
}

/// Probability that a departure is delayed and mean of its delay, per transit line (see `--stop-delay-lines`).
struct DelayParameters {
    /// Probability for the lines that are not in `lines`.
    default_probability: f64,
    /// Mean delay in seconds for the lines without their own mean.
    default_mean: f64,
    /// By the external id of the line.
    lines: HashMap<String, LineDelay>,
}

/// A row of `--stop-delay-lines`.
struct LineDelay {
    probability: f64,
    /// Mean delay in seconds; `None` takes [`DelayParameters::default_mean`].
    mean: Option<f64>,
}

impl DelayParameters {
    /// The same probability and mean for all lines.
    #[cfg(test)]
    fn all(probability: f64, mean: f64) -> Self {
        Self {
            default_probability: probability,
            default_mean: mean,
            lines: HashMap::new(),
        }
    }

    /// Probability and mean delay in seconds of `line`.
    fn of(&self, line: &str) -> (f64, f64) {
        match self.lines.get(line) {
            Some(delay) => (delay.probability, delay.mean.unwrap_or(self.default_mean)),
            None => (self.default_probability, self.default_mean),
        }
    }
}

/// Reads the delays per line of `--stop-delay-lines` from the CSV file at `path` (columns `line_id`, `probability`
/// and optionally `mean`, whose cells may be empty). Fails on a line that `schedule` does not have, a line listed
/// twice, a probability outside [0, 1], or a mean that is no finite number > 0.
fn read_line_delays(
    path: &Path,
    schedule: &TransitSchedule,
) -> Result<HashMap<String, LineDelay>, String> {
    let known: HashSet<&str> = schedule.lines().map(|line| line.id.external()).collect();
    let mut reader = csv::Reader::from_path(path).map_err(|e| e.to_string())?;
    let headers = reader.headers().map_err(|e| e.to_string())?.clone();
    let column = |name: &str| headers.iter().position(|h| h == name);
    let required = |name: &str| column(name).ok_or_else(|| format!("no column {name}"));
    let (line_column, probability_column) = (required("line_id")?, required("probability")?);
    let mean_column = column("mean");
    let mut lines = HashMap::new();
    for record in reader.records() {
        let record = record.map_err(|e| e.to_string())?;
        let row = record.position().map_or(0, |p| p.line());
        let line = &record[line_column];
        let value = &record[probability_column];
        let probability: f64 = value
            .trim()
            .parse()
            .map_err(|_| format!("row {row}: probability {value:?} of line {line} is no number"))?;
        if !(0.0..=1.0).contains(&probability) {
            return Err(format!(
                "row {row}: probability {probability} of line {line} is not in [0, 1]"
            ));
        }
        let mean = match mean_column.map(|c| record[c].trim()) {
            None | Some("") => None,
            Some(value) => {
                let mean: f64 = value.parse().map_err(|_| {
                    format!("row {row}: mean {value:?} of line {line} is no number")
                })?;
                if !(mean.is_finite() && mean > 0.0) {
                    return Err(format!(
                        "row {row}: mean {mean} of line {line} is not a finite number > 0"
                    ));
                }
                Some(mean)
            }
        };
        if !known.contains(line) {
            return Err(format!(
                "row {row}: line {line} is not in the transit schedule"
            ));
        }
        if lines
            .insert(line.to_string(), LineDelay { probability, mean })
            .is_some()
        {
            return Err(format!("row {row}: line {line} is listed twice"));
        }
    }
    info!(
        "Read the stop delay probabilities of {} lines, {} of them with their own mean, from {}.",
        lines.len(),
        lines.values().filter(|delay| delay.mean.is_some()).count(),
        path.display()
    );
    Ok(lines)
}

/// Draws exogenous stop delays for the departures of `schedule`, the model of D01 in `docs/exogenous-pt-delays.md`: with
/// the probability of its line in `parameters`, a departure is delayed at one stop (uniform among all stops but the
/// first) by an exponentially distributed extra travel time with the mean of its line on the section before it, rounded
/// to whole seconds. The draws of a departure depend only on `seed` and its id, and the Bernoulli draw comes first: so
/// one probability and mean for all lines gives the same delays as before there were parameters per line, a higher
/// probability of a line only adds delayed departures, and a higher mean of a line only lengthens its delays (the
/// same uniform number is scaled by the mean). The delay is set as the attribute `delays`, which
/// `StopDelayDriverAgentSource` carries out.
fn draw_stop_delays(
    schedule: &mut TransitSchedule,
    parameters: &DelayParameters,
    seed: u64,
) -> DrawnDelays {
    let mut result = DrawnDelays {
        departures: 0,
        delayed: 0,
        mean_seconds: 0.0,
        max_seconds: 0,
    };
    let mut sum = 0u64;
    // departures, delayed departures and the sum of their delays per transport mode, for the log
    let mut by_mode: BTreeMap<String, (usize, usize, u64)> = BTreeMap::new();
    let indices: Vec<_> = schedule
        .indexed_departures()
        .map(|(index, departure)| (index, departure.id.external().to_string()))
        .collect();
    for (index, id) in indices {
        result.departures += 1;
        let route = schedule.route(schedule.departure_route(index));
        let (probability, mean_seconds) = parameters.of(route.line.external());
        let mode = by_mode
            .entry(route.transport_mode.external().to_string())
            .or_default();
        mode.0 += 1;
        let mut rng = get_rng(seed, "stop_delays", &id);
        if rng.random::<f64>() >= probability {
            continue;
        }
        let stops = route.stops.len();
        if stops < 2 {
            continue;
        }
        let stop = rng.random_range(1..stops);
        let u = rng.random::<f64>();
        let delay = (-mean_seconds * (1.0 - u).ln()).round() as u64;
        if delay == 0 {
            continue;
        }
        schedule.departure_mut(index).attributes.insert(
            STOP_DELAYS_ATTRIBUTE,
            format!("[{{\"stopIndex\":{stop},\"arrivalDelayOffset\":{delay}}}]"),
        );
        result.delayed += 1;
        mode.1 += 1;
        mode.2 += delay;
        sum += delay;
        result.max_seconds = result.max_seconds.max(delay);
    }
    if result.delayed > 0 {
        result.mean_seconds = sum as f64 / result.delayed as f64;
    }
    info!(
        "Drew stop delays for {} of {} departures, mean {:.1} s, max {} s.",
        result.delayed, result.departures, result.mean_seconds, result.max_seconds
    );
    for (mode, (departures, delayed, sum)) in &by_mode {
        let mean = if *delayed > 0 {
            *sum as f64 / *delayed as f64
        } else {
            0.0
        };
        info!(
            "Stop delays of mode {mode}: {delayed} of {departures} departures, mean {mean:.1} s."
        );
    }
    result
}

/// Marks the origin activity of every pt trip of the selected plans with a preplanning horizon of `horizon` seconds, so
/// that the agent asks the external router for the trip (see `PreplanningHorizonAgentSource`).
fn add_preplanning_horizon(scenario: &mut Scenario, horizon: u32) {
    let mut marked = 0usize;
    for person in scenario.population.persons.values_mut() {
        let plan = person.selected_plan_mut();
        for span in get_trip_spans_default(&plan.elements) {
            if identify_main_mode(span.trip_elements(&plan.elements))
                .is_some_and(|mode| mode == "pt")
            {
                span.origin_mut(&mut plan.elements)
                    .attributes
                    .insert(PREPLANNING_HORIZON, horizon);
                marked += 1;
            }
        }
    }
    info!("Marked {marked} pt trips with a preplanning horizon of {horizon} s.");
}

/// Moves the arrival offset of every stop but the first of each route of `schedule` `shift` earlier, but not earlier
/// than the departure offset of the previous stop (as given in the schedule) and never later than it was. A stop
/// without arrival offset gets one, shifted from its departure offset. The router of later iterations sees the shifted
/// arrivals too (Java's SwissRailRaptor routes on the original schedule).
fn shift_arrival_offsets(schedule: &mut TransitSchedule, shift: Duration) {
    let (mut shifted, mut clamped) = (0usize, 0usize);
    for stops in schedule.route_stops_mut() {
        let (s, c) = shift_stops(stops, shift);
        shifted += s;
        clamped += c;
    }
    info!(
        "Moved the arrival offsets of {shifted} transit route stops {} s earlier, {clamped} of them only to the departure \
         offset of the previous stop.",
        shift.as_secs()
    );
}

/// Shifts the arrival offsets of `stops` (one route) as described in [`shift_arrival_offsets`]. Returns the number of
/// shifted stops and how many of them were limited by the previous departure.
fn shift_stops(stops: &mut [TransitRouteStop], shift: Duration) -> (usize, usize) {
    let (mut shifted, mut clamped) = (0, 0);
    let mut previous_departure: Option<Duration> = None;
    for stop in stops.iter_mut() {
        let Some(arrival) = stop.arrival() else {
            previous_departure = None;
            continue;
        };
        let departure = stop.departure().unwrap_or(arrival);
        if let Some(previous) = previous_departure {
            let mut new_arrival = arrival.saturating_sub(shift);
            if new_arrival < previous {
                // Never later than in the schedule: in a schedule whose previous stop departs after
                // the arrival here (bus routes of Berlin v7.1 after a long halt), the previous
                // departure would put the arrival after the departure here.
                new_arrival = previous.min(arrival);
                clamped += 1;
            }
            stop.arrival_offset = Some(new_arrival);
            shifted += 1;
        }
        previous_departure = Some(departure);
    }
    (shifted, clamped)
}

#[cfg(test)]
mod tests {
    use super::*;
    use matsim_rust::simulation::InternalAttributes;

    fn stop(arrival: Option<u64>, departure: Option<u64>) -> TransitRouteStop {
        TransitRouteStop {
            arrival_offset: arrival.map(Duration::from_secs),
            departure_offset: departure.map(Duration::from_secs),
            await_departure: Some(true),
            allow_boarding: true,
            allow_alighting: true,
            minimum_stop_duration: Duration::ZERO,
            attributes: InternalAttributes::default(),
        }
    }

    #[test]
    fn shifts_arrivals_but_not_the_first_stop_and_not_before_the_previous_departure() {
        let mut stops = vec![
            stop(Some(0), Some(0)),
            stop(Some(300), Some(300)),
            stop(Some(320), Some(360)),
            stop(None, Some(480)),
            stop(Some(600), None),
        ];
        assert_eq!(shift_stops(&mut stops, Duration::from_secs(30)), (4, 1));
        let arrivals: Vec<_> = stops
            .iter()
            .map(|s| s.arrival_offset.map(|d| d.as_secs()))
            .collect();
        assert_eq!(
            arrivals,
            vec![Some(0), Some(270), Some(300), Some(450), Some(570)]
        );
        let departures: Vec<_> = stops
            .iter()
            .map(|s| s.departure_offset.map(|d| d.as_secs()))
            .collect();
        assert_eq!(
            departures,
            vec![Some(0), Some(300), Some(360), Some(480), None]
        );
    }

    /// The schedule arrives at the third stop before it departs from the second: the arrival is not moved, since the
    /// previous departure would put it after the departure there.
    #[test]
    fn does_not_move_an_arrival_later() {
        let mut stops = vec![
            stop(Some(0), Some(0)),
            stop(Some(510), Some(630)),
            stop(Some(600), Some(600)),
        ];
        assert_eq!(shift_stops(&mut stops, Duration::from_secs(30)), (2, 1));
        let offsets: Vec<_> = stops
            .iter()
            .map(|s| {
                (
                    s.arrival_offset.unwrap().as_secs(),
                    s.departure_offset.unwrap().as_secs(),
                )
            })
            .collect();
        assert_eq!(offsets, vec![(0, 0), (480, 630), (600, 600)]);
    }

    #[test]
    fn stop_delays_depend_only_on_the_seed() {
        let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../../integration/pt-delays/input/transit_schedule.xml");
        let mut a = TransitSchedule::from_file(&path);
        let mut b = TransitSchedule::from_file(&path);
        let mut none = TransitSchedule::from_file(&path);
        let delays = |s: &TransitSchedule| -> Vec<Option<String>> {
            s.indexed_departures()
                .map(|(_, d)| {
                    d.attributes
                        .get::<String>(STOP_DELAYS_ATTRIBUTE)
                        .map(|v| v.to_string())
                })
                .collect()
        };
        let drawn = draw_stop_delays(&mut a, &DelayParameters::all(1.0, 120.0), 7);
        draw_stop_delays(&mut b, &DelayParameters::all(1.0, 120.0), 7);
        assert!(drawn.delayed > 0);
        assert_eq!(delays(&a), delays(&b));
        assert_eq!(
            draw_stop_delays(&mut none, &DelayParameters::all(0.0, 120.0), 7).delayed,
            0
        );
        assert!(delays(&none).iter().all(Option::is_none));
    }

    /// A line with probability 1 among lines with 0: only its departures are delayed, with the same delays as when
    /// all lines have probability 1.
    #[test]
    fn stop_delays_per_line() {
        let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../../integration/pt-delays/input/transit_schedule.xml");
        let mut all = TransitSchedule::from_file(&path);
        let mut one = TransitSchedule::from_file(&path);
        let line = all.lines().next().unwrap().id.external().to_string();
        assert!(
            all.num_lines() > 1,
            "the test needs a schedule with several lines"
        );
        let lines_and_delays = |s: &TransitSchedule| -> Vec<(String, Option<String>)> {
            s.indexed_departures()
                .map(|(index, d)| {
                    let line = s
                        .route(s.departure_route(index))
                        .line
                        .external()
                        .to_string();
                    let delay = d
                        .attributes
                        .get::<String>(STOP_DELAYS_ATTRIBUTE)
                        .map(|v| v.to_string());
                    (line, delay)
                })
                .collect()
        };
        draw_stop_delays(&mut all, &DelayParameters::all(1.0, 120.0), 7);
        let only_line = DelayParameters {
            default_probability: 0.0,
            default_mean: 120.0,
            lines: HashMap::from([(
                line.clone(),
                LineDelay {
                    probability: 1.0,
                    mean: None,
                },
            )]),
        };
        let drawn = draw_stop_delays(&mut one, &only_line, 7);
        assert!(drawn.delayed > 0);
        for ((l, expected), (_, actual)) in lines_and_delays(&all)
            .into_iter()
            .zip(lines_and_delays(&one))
        {
            if l == line {
                assert_eq!(actual, expected);
            } else {
                assert_eq!(actual, None);
            }
        }
    }

    /// A line with its own, larger mean: its departures are delayed at the same stops by at least as much, and all
    /// other lines keep their delays.
    #[test]
    fn stop_delays_mean_per_line() {
        let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../../integration/pt-delays/input/transit_schedule.xml");
        let mut base = TransitSchedule::from_file(&path);
        let mut longer = TransitSchedule::from_file(&path);
        let line = base.lines().next().unwrap().id.external().to_string();
        // (line, stop index and delay) of every departure, from the attribute written by draw_stop_delays
        let delays = |s: &TransitSchedule| -> Vec<(String, Option<(u64, u64)>)> {
            s.indexed_departures()
                .map(|(index, d)| {
                    let line = s
                        .route(s.departure_route(index))
                        .line
                        .external()
                        .to_string();
                    let delay = d.attributes.get::<String>(STOP_DELAYS_ATTRIBUTE).map(|v| {
                        let numbers: Vec<u64> = v
                            .split(|c: char| !c.is_ascii_digit())
                            .filter(|n| !n.is_empty())
                            .map(|n| n.parse().unwrap())
                            .collect();
                        (numbers[0], numbers[1])
                    });
                    (line, delay)
                })
                .collect()
        };
        draw_stop_delays(&mut base, &DelayParameters::all(1.0, 120.0), 7);
        let mut parameters = DelayParameters::all(1.0, 120.0);
        parameters.lines.insert(
            line.clone(),
            LineDelay {
                probability: 1.0,
                mean: Some(1000.0),
            },
        );
        draw_stop_delays(&mut longer, &parameters, 7);
        let mut longer_somewhere = false;
        for ((l, before), (_, after)) in delays(&base).into_iter().zip(delays(&longer)) {
            if l != line {
                assert_eq!(after, before);
            } else if let Some((stop, delay)) = before {
                let (stop_after, delay_after) = after.expect("a delayed departure stays delayed");
                assert_eq!(stop_after, stop);
                assert!(delay_after >= delay);
                longer_somewhere |= delay_after > delay;
            }
        }
        assert!(longer_somewhere);
    }
}
