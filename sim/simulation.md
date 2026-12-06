# Simulated Satellite Coverage over UMBC

This project uses saved Starlink orbit data to estimate which satellites are visible over UMBC

We replay 200 mock sessions to see what happens when coverage drops during a modeled switch

The mock modem uses Android result codes and runs offline

| Step | What it is |
| --- | --- |
| Saved orbit listings | `data/tle_snapshot.txt`, 10,576 orbit entries, saved November 30th, 2026 at 18:46:29 UTC |
| Predicted sky table over UMBC | `data/visibility.csv` |
| Pretend modem | Answers 0, 17, or 18, and never sends |
| Session scores | `data/summary.json` and `data/session_results.csv` |

| Setting | Value |
| --- | --- |
| Place | UMBC, 39.2557°N, 76.7111°W |
| Window | Nov 30 2026, 16:00–20:00 UTC |
| Elevation cutoff | 12° above the horizon |
| Switch | Picks the highest visible satellite when the current one falls below 12°, or when a visible candidate is at least 3° higher |
| Sessions | 200 sessions of 3 minutes |
| Passes | Once with no wait, once with a 30 second wait |
| Search restriction | 60 seconds |

| Sky | Code | Meaning |
| --- | --- | --- |
| High enough | 0 | Continue with modeled coverage |
| Still looking, under 60 s | 0 | Keep looking |
| Looked past 60 s | 17 | Gave up |
| Had one, then dark too long | 18 | Lost the link |

## Files

| File | What it does |
| --- | --- |
| `dataset_analysis.py` | Turns the saved orbit listings into the UMBC sky table |
| `sim/modem.py` | Returns 0, 17, or 18 from that sky, and never sends |
| `sim/sessions.py` | Scores 200 short sessions, once with no wait and once with 30 seconds |
| `sim/run_mock.py` | Runs the sky and the scores, and writes `summary.json` |
| `sim/gap_demo.py` | Replays one modeled switch with a 20-second gap and prints both sets of results as JSON |
| `sim/gap_demo_sweep.py` | Repeats the gap experiment at multiple modeled switches with five gap durations |

## Running Basic Simulation

```bash
.venv/bin/python sim/run_mock.py
.venv/bin/python sim/run_mock.py --refresh
```

## Running Simulation w/ 20-second Coverage Gap

Use [`sim/gap_demo.py`](gap_demo.py) to test a brief loss of coverage at one modeled switch

From the repository root, run

```bash
.venv/bin/python -m sim.gap_demo
```

1. Reuse the same 200 three-minute session starts with seed 487
2. Find the first covered switch where a sampled session starts before the gap and finishes after recovery
3. Mark two 10-second samples down in a copy of the trace, then score both traces with each grace period

Only **one of the 200 sessions** overlaps the synthetic gap

| Trace | Grace | Maintained overall | Maintained among sessions in the gap window |
| --- | ---: | ---: | ---: |
| Original | 0 s | 200/200 | 1/1 |
| Original | 30 s | 200/200 | 1/1 |
| Synthetic gap | 0 s | 199/200 | 0/1 |
| Synthetic gap | 30 s | 200/200 | 1/1 |

The zero-second policy drops that session on the first down sample and the 30-second policy keeps it open until coverage returns

To use a custom CSV, pass `--trace PATH` with regularly spaced timestamps that include a timezone offset

The experiment measures mock session continuity during an assumed gap

## Running Simulation w/ Coverage Sweep

From the repository root, run

```bash
.venv/bin/python -m sim.gap_demo_sweep
```

The sweep tries gaps of 0, 10, 20, 30, and 40 seconds with both grace periods

It uses the same session and switch pairs for each duration by requiring every session to start before the switch and include the 40-second recovery sample

The 0-second gap is the control with the original coverage flags

| Synthetic gap | Maintained with 0 s grace | Maintained with 30 s grace |
| ---: | ---: | ---: |
| 0 s | 1,095/1,095 | 1,095/1,095 |
| 10 s | 0/1,095 | 1,095/1,095 |
| 20 s | 0/1,095 | 1,095/1,095 |
| 30 s | 0/1,095 | 1,095/1,095 |
| 40 s | 0/1,095 | 0/1,095 |

The saved trace gives **530 eligible switches** and **1,095 session-window pairs per duration**

One pair means replaying one of the 200 session starts at one switch, so the same start can count at more than one switch

The JSON reports the pair count and maintained counts for each grace period
