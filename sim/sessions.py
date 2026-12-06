import csv
import json
from pathlib import Path

import numpy as np

from sim.modem import SATELLITE_RESULT_SUCCESS, StubModem

SESSION_SECONDS = 180  # three minutes per pretend session
SESSION_COUNT = 200  # how many starts it draws
BASELINE_HOLD_S = 0  # no patience: any gap after a satellite drops the session
MITIGATION_HOLD_S = 30  # forgives a gap of half a minute
SEED = 487  # same 200 starts every run, so the two passes can be compared


# Times and the sky-up flags out of a visibility csv
def load_trace(path):
    times = []
    sky_up = []
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            times.append(row["time"])
            sky_up.append(row["sky_up"] == "1")  # the csv stores this as 1 or 0
    if len(times) < 2:
        raise ValueError(f"{path} does not contain a visibility trace")
    return times, np.asarray(sky_up, dtype=bool)


# How long the sky has been too low, counted from the last good step
def outage_seconds(sky_up, step_seconds):
    gap = np.zeros(len(sky_up), dtype=np.float64)
    down_for = 0.0
    for index, up in enumerate(sky_up):
        if up:  # back up means the dark stretch is over
            down_for = 0.0
        else:
            down_for += step_seconds
            gap[index] = down_for
    return gap


# Walks one session, and it survives only if every step comes back 0
def run_session(sky_up, gaps, start, n_steps, hold_seconds, step_seconds):
    modem = StubModem()
    modem.begin()
    code = SATELLITE_RESULT_SUCCESS
    for index in range(start, start + n_steps):
        code = modem.send_datagram(bool(sky_up[index]), float(gaps[index]), hold_seconds, step_seconds)
        if code != SATELLITE_RESULT_SUCCESS:  # first failure ends it, and the rest of the session doesn't get scored
            return False, code
    return True, code


# Random start rows, but the same ones every time for a given seed
def sample_starts(n_rows, session_steps, session_count, seed):
    span = n_rows - session_steps  # leaves enough rows after the start that a full session still fits
    if span < 0:
        raise ValueError("trace is shorter than one session")
    count = min(session_count, span + 1)
    rng = np.random.default_rng(seed)
    return np.sort(rng.choice(span + 1, size=count, replace=False))  # no repeated starts, and sorted so the csv comes out in time order


# Same starts, scored once with no wait and once with the 30 second wait
def evaluate_observer(trace_meta, session_seconds=SESSION_SECONDS, session_count=SESSION_COUNT, seed=SEED, baseline_hold_s=BASELINE_HOLD_S, mitigation_hold_s=MITIGATION_HOLD_S, step_seconds=10):
    times, sky_up = load_trace(trace_meta["csv"])
    session_steps = int(session_seconds / step_seconds)
    gaps = outage_seconds(sky_up, step_seconds)
    starts = sample_starts(len(times), session_steps, session_count, seed)
    passes = (("baseline", baseline_hold_s), ("mitigation", mitigation_hold_s))  # baseline forgives nothing, mitigation forgives the longer gap
    rows = []
    maintained_counts = {}
    for pass_name, hold in passes:
        kept = 0
        for session_index, start in enumerate(starts):
            maintained, code = run_session(sky_up, gaps, int(start), session_steps, hold, step_seconds)
            kept += int(maintained)
            rows.append({"observer": trace_meta["observer"], "latitude": trace_meta["latitude"], "longitude": trace_meta["longitude"], "session_index": session_index, "start_time": times[int(start)], "pass_name": pass_name, "hold_seconds": hold, "maintained": int(maintained), "result_code": code})
        maintained_counts[pass_name] = kept

    total = len(starts)
    return {"rows": rows, "summary": {"observer": trace_meta["observer"], "latitude": trace_meta["latitude"], "longitude": trace_meta["longitude"], "session_count": total, "baseline_hold_s": baseline_hold_s, "baseline_maintained": maintained_counts["baseline"], "baseline_maintained_rate": round(maintained_counts["baseline"] / total, 4), "mitigation_hold_s": mitigation_hold_s, "mitigation_maintained": maintained_counts["mitigation"], "mitigation_maintained_rate": round(maintained_counts["mitigation"] / total, 4)}}


# One row per session in the csv, and the kept counts in the json
def write_results(evaluations, summary_meta, results_csv, summary_json):
    results_csv = Path(results_csv)
    summary_json = Path(summary_json)
    results_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["observer", "latitude", "longitude", "session_index", "start_time", "pass_name", "hold_seconds", "maintained", "result_code"]
    with results_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for evaluation in evaluations:
            writer.writerows(evaluation["rows"])

    payload = {"metadata": summary_meta, "observers": [evaluation["summary"] for evaluation in evaluations]}
    summary_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
