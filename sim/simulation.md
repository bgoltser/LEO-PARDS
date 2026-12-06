# Simulated Satellite Coverage over UMBC

Replays the Starlink sky over UMBC and scores short sessions, where nothing is sent and emergency mode is not enabled.

| Point | Why it matters |
| --- | --- |
| The session is how a phone reaches help | A satellite session is what a phone falls back to when there is no cell tower. If that session drops, the request for help drops with it. |
| A live test would be a real emergency | Trying this on a handset means placing a real satellite session. This simulation evaluates this in a lab setting |
| The orbit data is public | The elevation rule picks a candidate from the public orbit listings, so switch times come from the model |
| The mock uses Android result codes | The model uses the Android code values 0, 17, and 18 to record its own decisions |

| Step | What it is |
| --- | --- |
| Saved orbit listings | `data/tle_snapshot.txt`, 10,578 satellites, 29 Nov 2026 09:58 UTC |
| Predicted sky table over UMBC | `data/visibility.csv` |
| Pretend modem | Answers 0, 17, or 18, and never sends |
| Session scores | `data/summary.json` and `data/session_results.csv` |

| Setting | Value |
| --- | --- |
| Place | UMBC, 39.2557°N, 76.7111°W |
| Window | 30 Nov 2026, 16:00–20:00 UTC |
| Height cutoff | 12° |
| Switch | Stays with the current satellite unless another is at least 3° higher |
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

## Run Basic Simulation

```bash
.venv/bin/python sim/run_mock.py
.venv/bin/python sim/run_mock.py --refresh
```

## Run Simulation w/ 20-second Coverage Gap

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
