# Simulated Satellite Coverage over UMBC

Replays the Starlink sky over UMBC and scores short sessions, where nothing is sent and emergency mode is not enabled.

| Point | Why it matters |
| --- | --- |
| The session is how a phone reaches help | A satellite session is what a phone falls back to when there is no cell tower. If that session drops, the request for help drops with it. |
| A live test would be a real emergency | Trying this on a handset means placing a real satellite session. This simulation evaluates this in a lab setting |
| The switch times are public | The orbit listings are public, so anyone can tell when the serving satellite over UMBC changes, so that schedule is not a secret. |
| The score uses the phone's own answers | The pretend modem returns 0, 17, or 18, which are the same codes Android's satellite send function is documented to return. |

| Step | What it is |
| --- | --- |
| Saved orbit listings | `data/tle_snapshot.txt`, 10,578 satellites, 29 Nov 2026 09:58 UTC |
| Sky table over UMBC | `data/visibility.csv` |
| Pretend modem | Answers 0, 17, or 18, and never sends |
| Session scores | `data/summary.json` and `data/session_results.csv` |

| Setting | Value |
| --- | --- |
| Place | UMBC, 39.2557°N, 76.7111°W |
| Window | 30 Nov 2026, 16:00–20:00 UTC |
| Height cutoff | Under 12° is ignored |
| Switch | Stays with the current satellite unless another is at least 3° higher |
| Sessions | 200 sessions of 3 minutes, same starts both times |
| Passes | Once with no wait, once with a 30 second wait |
| Search budget | 60 seconds, a placeholder in `POINTING_BUDGET_S` |

| Sky | Code | Meaning |
| --- | --- | --- |
| High enough | 0 | The send worked |
| Still looking, under 60 s | 0 | Keep looking |
| Looked past 60 s | 17 | Gave up |
| Had one, then dark too long | 18 | Lost the link |

## Run

```bash
.venv/bin/python sim/run_mock.py
.venv/bin/python sim/run_mock.py --refresh
```
