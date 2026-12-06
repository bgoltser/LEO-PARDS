import csv
import json
from pathlib import Path

from sim.sessions import load_trace, outage_seconds, run_session, sample_starts

STEP_SECONDS = 10  # seconds per row in the saved trace
SESSION_STEPS = 18  # three minutes at ten seconds per row
DURATIONS = (0, 10, 20, 30, 40)  # specific gaps with steps
MAX_GAP_STEPS = max(DURATIONS) // STEP_SECONDS


def main():
    trace_path = Path("data/visibility.csv")
    _, coverage = load_trace(trace_path)
    # Coverage flags tell us when the sky is up, and changes in ID mark modeled switches
    with trace_path.open(encoding="utf-8", newline="") as handle:
        ids = [row["serving_norad_id"] for row in csv.DictReader(handle)]

    # Reuses the same starts as the single-gap demo
    starts = sample_starts(len(ids), SESSION_STEPS, 200, 487).tolist()

    # Finds switches where the original trace has coverage before the gap and through recovery
    windows = {}
    for switch in range(1, len(ids) - MAX_GAP_STEPS):
        recovery = switch + MAX_GAP_STEPS
        if ids[switch] == ids[switch - 1] or not coverage[switch - 1 : recovery + 1].all():
            continue
        # Uses the longest gap to pick sessions so every duration gets the same group
        eligible = [start for start in starts if start < switch and recovery < start + SESSION_STEPS]
        if eligible:
            windows[switch] = eligible

    # Tries one gap at a time so earlier switches cannot affect the current run
    results = []
    for duration in DURATIONS:
        maintained = {0: 0, 30: 0}
        for switch, eligible in windows.items():
            scenario = coverage.copy()
            scenario[switch : switch + duration // STEP_SECONDS] = False  # leaves the recovery row up
            gaps = outage_seconds(scenario, STEP_SECONDS)
            # Counts one outcome per session at this switch for each grace period
            for grace in maintained:
                maintained[grace] += sum(
                    run_session(scenario, gaps, start, SESSION_STEPS, grace, STEP_SECONDS)[0]
                    for start in eligible
                )
        results.append({"gap_seconds": duration, "maintained_by_grace_seconds": maintained})

    # Reports both counts because the same session can span more than one switch
    print(json.dumps({
        "eligible_switches": len(windows),
        "unique_session_starts": len({start for eligible in windows.values() for start in eligible}),
        "session_window_pairs_per_duration": sum(map(len, windows.values())),
        "results": results,
    }, indent=2))


if __name__ == "__main__":
    main()
