import argparse
import sys
from pathlib import Path

project_folder = Path(__file__).resolve().parent.parent  # this file is in sim/, so adds the project folder before importing dataset_analysis
if str(project_folder) not in sys.path:
    sys.path.insert(0, str(project_folder))

from dataset_analysis import DATA_DIR, DURATION_MINUTES, SIM_START_UTC, STEP_SECONDS, TLE_SOURCE, build_traces, default_observers
from sim.modem import POINTING_BUDGET_S, check_contract
from sim.sessions import BASELINE_HOLD_S, MITIGATION_HOLD_S, SEED, SESSION_COUNT, SESSION_SECONDS, evaluate_observer, write_results


# Hours, how many sessions, and whether to rebuild the sky
def parse_args():
    parser = argparse.ArgumentParser(description="Replay a pretend satellite session from the recorded sky over UMBC.")
    parser.add_argument("--refresh", action="store_true", help="Recompute the sky table from the saved file.")
    parser.add_argument("--hours", type=float, default=DURATION_MINUTES / 60, help="How many hours of sky to record, when the table is rebuilt.")
    parser.add_argument("--sessions", type=int, default=SESSION_COUNT)
    return parser.parse_args()


# Records the sky if the csv is missing, then scores the sessions
def main():
    args = parse_args()
    check_contract()  # stops here if the modem's answer codes have drifted
    if args.hours <= 0 or args.sessions <= 0:
        raise SystemExit("hours and sessions must be positive")

    duration_minutes = args.hours * 60
    observers = default_observers()
    print("Preparing visibility traces", flush=True)
    header, traces = build_traces(observers, duration_minutes=duration_minutes, refresh=args.refresh)

    evaluations = []
    for trace in traces:
        print(f"Scoring demo sessions for {trace['observer']}", flush=True)
        evaluations.append(evaluate_observer(trace, session_count=args.sessions, step_seconds=trace.get("step_seconds", STEP_SECONDS)))

    summary_meta = {"tle_source": header.get("source", TLE_SOURCE), "tle_epoch_utc": header.get("tle_epoch_utc", ""), "sim_start_utc": SIM_START_UTC.strftime("%Y-%m-%dT%H:%M:%SZ"), "duration_minutes": duration_minutes, "step_seconds": STEP_SECONDS, "min_elevation_deg": traces[0]["min_elevation_deg"], "hysteresis_deg": traces[0]["hysteresis_deg"], "session_seconds": SESSION_SECONDS, "session_count": args.sessions, "seed": SEED, "pointing_budget_s": POINTING_BUDGET_S, "baseline_hold_s": BASELINE_HOLD_S, "mitigation_hold_s": MITIGATION_HOLD_S, "demo_mode": True, "emergency_mode": False}  # the knobs for this run, saved next to the scores so the json can be read alone
    payload = write_results(evaluations, summary_meta, DATA_DIR / "session_results.csv", DATA_DIR / "summary.json")
    for observer in payload["observers"]:
        print(f"{observer['observer']} baseline {observer['baseline_maintained']}/{observer['session_count']} ({observer['baseline_maintained_rate']})", flush=True)
        print(f"{observer['observer']} mitigation {observer['mitigation_maintained']}/{observer['session_count']} ({observer['mitigation_maintained_rate']})", flush=True)
    print(f"Wrote {DATA_DIR / 'summary.json'}", flush=True)


if __name__ == "__main__":
    main()
