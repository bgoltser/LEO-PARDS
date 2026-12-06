import argparse
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sim.sessions import (
    BASELINE_HOLD_S,
    MITIGATION_HOLD_S,
    SEED,
    SESSION_COUNT,
    SESSION_SECONDS,
    outage_seconds,
    run_session,
    sample_starts,
)

DEFAULT_TRACE = Path(__file__).resolve().parents[1] / "data" / "visibility.csv"
GAP_SECONDS = 20  # length of the simulated outage


# Score the saved coverage and the same trace with one gap added
def evaluate_gap(trace_path):
    with trace_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) < 2:
        raise ValueError("The visibility trace needs at least two samples.")

    times = [datetime.fromisoformat(row["time"].replace("Z", "+00:00")) for row in rows]
    # Put every timestamp in UTC before comparing samples or reporting the window
    if any(time.utcoffset() is None for time in times):
        raise ValueError("Visibility timestamps need a timezone offset.")
    times = [time.astimezone(timezone.utc) for time in times]

    # The scorer counts elapsed time one sample at a time
    intervals = {right - left for left, right in zip(times, times[1:])}
    if len(intervals) != 1 or times[1] <= times[0]:
        raise ValueError("The visibility trace must use a regular positive sampling interval.")
    step_seconds = (times[1] - times[0]).total_seconds()
    # Keep the gap and session lengths exact instead of rounding to whole rows
    if GAP_SECONDS % step_seconds or SESSION_SECONDS % step_seconds:
        raise ValueError("The sampling interval must divide both 20 and 180 seconds exactly.")

    sky_up = np.array([row["sky_up"] == "1" for row in rows])
    satellite_ids = [row["serving_norad_id"] for row in rows]
    session_steps = int(SESSION_SECONDS / step_seconds)
    gap_steps = int(GAP_SECONDS / step_seconds)
    # Pick the starts once so all four runs score the same sessions
    starts = sample_starts(len(rows), session_steps, SESSION_COUNT, SEED).tolist()

    # Pick the first switch a sampled session can see before the gap and after coverage returns
    for gap_start in range(1, len(rows) - gap_steps):
        recovery = gap_start + gap_steps  # first sample where coverage is back
        if satellite_ids[gap_start - 1] == satellite_ids[gap_start]:
            continue
        # Start with uninterrupted coverage around the switch so the added gap stands out
        if not sky_up[gap_start - 1 : recovery + 1].all():
            continue
        demo_start = next(
            (start for start in starts if start < gap_start and recovery < start + session_steps),
            None,
        )
        if demo_start is not None:
            break
    else:
        raise ValueError("No covered switch is bracketed by a sampled session.")

    # Keep the original flags for the control run
    modified_coverage = sky_up.copy()
    modified_coverage[gap_start:recovery] = False  # Leave the recovery sample up

    # Count any session that touches the gap window, even if it only sees one down sample
    exposed_starts = [
        start for start in starts if start < recovery and gap_start < start + session_steps
    ]

    # Run both grace periods against each trace using the usual session scorer
    results = []
    for scenario, coverage in (("original_trace", sky_up), ("synthetic_gap", modified_coverage)):
        gaps = outage_seconds(coverage, step_seconds)  # elapsed time in each down stretch
        for hold_seconds in (BASELINE_HOLD_S, MITIGATION_HOLD_S):
            outcomes = {
                start: run_session(coverage, gaps, start, session_steps, hold_seconds, step_seconds)
                for start in starts
            }
            # Keep the example session separate from the counts for the whole run
            demo_maintained, demo_result_code = outcomes[demo_start]
            results.append({
                "scenario": scenario,
                "grace_seconds": hold_seconds,
                "maintained": sum(maintained for maintained, _ in outcomes.values()),
                "gap_window_maintained": sum(outcomes[start][0] for start in exposed_starts),
                "demo_session_maintained": demo_maintained,
                "demo_session_result_code": demo_result_code,
            })

    return {
        "sample_interval_seconds": step_seconds,
        "session_seconds": SESSION_SECONDS,
        "session_seed": SEED,
        "session_count": len(starts),
        "sessions_overlapping_gap_window": len(exposed_starts),
        "synthetic_gap": {
            "duration_seconds": GAP_SECONDS,
            "starts_utc": times[gap_start].isoformat(),
            "recovery_utc": times[recovery].isoformat(),
            "previous_satellite": satellite_ids[gap_start - 1],
            "selected_satellite": satellite_ids[gap_start],
        },
        "demo_session": {
            "starts_utc": times[demo_start].isoformat(),
            "ends_utc": (times[demo_start] + timedelta(seconds=SESSION_SECONDS)).isoformat(),
        },
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description="Replay mock sessions with a 20-second coverage gap.")
    parser.add_argument("--trace", type=Path, default=DEFAULT_TRACE, help="Saved visibility CSV.")
    args = parser.parse_args()
    try:
        result = evaluate_gap(args.trace)
    except (OSError, KeyError, ValueError) as error:
        parser.exit(2, f"Cannot run the gap demo: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
