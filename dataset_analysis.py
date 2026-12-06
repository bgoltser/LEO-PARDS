import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from skyfield.api import EarthSatellite, load, wgs84

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
TLE_SNAPSHOT = DATA_DIR / "tle_snapshot.txt"

TLE_SOURCE = "juliensimon/starlink-tle-latest"
TLE_CONFIG = "starlink"

OBSERVER_LATITUDE = 39.2557  # UMBC campus
OBSERVER_LONGITUDE = -76.7111
OBSERVER_ALTITUDE_METERS = 50.0

MINIMUM_ELEVATION_DEG = 12.0  # below 12 degrees, the satellite is too low
HYSTERESIS_DEG = 3.0  # waits until the satellite is clearly higher
DURATION_MINUTES = 240  # four hours of sky
STEP_SECONDS = 10  # one row every 10 seconds
SIM_START_UTC = datetime(2026, 11, 30, 16, 0, tzinfo=timezone.utc)  # Fixed so a rerun is the same sky


# Date stamped on line 1 of a TLE
def tle_epoch_utc(line1):
    year = int(line1[18:20])
    year += 2000 if year < 57 else 1900  # two-digit year: 57 and up is the 1900s, anything lower is the 2000s
    day_of_year = float(line1[20:32])  # day of the year, with a fraction of a day after the decimal
    whole_day = int(day_of_year)
    fraction = day_of_year - whole_day
    return datetime(year, 1, 1, tzinfo=timezone.utc) + timedelta(days=whole_day - 1, seconds=fraction * 86400.0)


# Header notes, then name / line 1 / line 2 groups
def _header_and_triples(text):
    header = {}
    body = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line:
            continue
        if line.startswith("#"):  # a line is a note, and everything else is part of a listing
            key, _, value = line[1:].partition(":")
            if value:
                header[key.strip()] = value.strip()
            continue
        body.append(line)
    if len(body) % 3 != 0:  # each satellite is three lines: name, line 1, line 2
        raise ValueError("TLE snapshot is not groups of name, line 1, and line 2")
    triples = [(body[i], body[i + 1], body[i + 2]) for i in range(0, len(body), 3)]
    return header, triples


# Packs the listings back into the snapshot file
def _format_snapshot(triples, saved_at):
    epochs = []
    blocks = []
    for name, line1, line2 in triples:
        epochs.append(tle_epoch_utc(line1))
        blocks.append(f"{name}\n{line1}\n{line2}")
    latest = max(epochs) if epochs else saved_at  # newest listing date goes in the header, so we can see how old the file is
    header = "\n".join([f"# source: {TLE_SOURCE}", f"# snapshot_saved_utc: {saved_at.strftime('%Y-%m-%dT%H:%M:%SZ')}", f"# tle_epoch_utc: {latest.strftime('%Y-%m-%dT%H:%M:%SZ')}", f"# satellite_count: {len(triples)}"])
    return header + "\n" + "\n".join(blocks) + "\n"


# Name and two lines from one dataset row, or nothing if the row is junk
def _record_lines(record):
    line1 = record.get("line1") or record.get("tle_line1")
    line2 = record.get("line2") or record.get("tle_line2")
    if not line1 or not line2:
        return None
    line1 = str(line1).strip()
    line2 = str(line2).strip()
    if not line1.startswith("1") or not line2.startswith("2"):  # a real pair starts with 1 and 2, and anything else is not a TLE
        return None
    name = str(record.get("name") or "SAT").replace("\n", " ").strip() or "SAT"
    return name, line1, line2


# Pulls the Starlink list, and if a satellite shows up twice keeps the newer copy
def download_tle_triples():
    from datasets import load_dataset

    dataset = load_dataset(TLE_SOURCE, TLE_CONFIG, split="train")
    newest = {}
    rejected = 0
    for record in dataset:
        parsed = _record_lines(record)
        if parsed is None:
            rejected += 1
            continue
        name, line1, line2 = parsed
        try:
            epoch = tle_epoch_utc(line1)
            satnum = int(line1[2:7])  # catalog number is columns 3 through 7 of line 1
        except ValueError:
            rejected += 1
            continue
        previous = newest.get(satnum)
        if previous is None or epoch >= previous[0]:  # same catalog number twice, so keeps the newer listing
            newest[satnum] = (epoch, name, line1, line2)
    triples = [(name, line1, line2) for _, name, line1, line2 in newest.values()]
    triples.sort(key=lambda item: int(item[1][2:7]))  # catalog-number order, so the saved file doesn't shuffle between downloads
    return triples, rejected


# Reads the saved orbit file, or downloads it the first time
def ensure_tle_snapshot(path=TLE_SNAPSHOT):
    path = Path(path)
    if path.exists() and path.stat().st_size > 0:  # already saved, so doesn't download it again
        header, triples = _header_and_triples(path.read_text(encoding="utf-8"))
        return header, triples

    triples, rejected = download_tle_triples()
    if not triples:
        raise RuntimeError("No usable TLEs were returned by the Starlink dataset")
    saved_at = datetime.now(timezone.utc)
    text = _format_snapshot(triples, saved_at)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".txt.tmp")  # writes beside the real file, then swaps, so a crash leaves no half snapshot
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)
    header, triples = _header_and_triples(text)
    header["rejected_records"] = str(rejected)
    return header, triples


# Loads satellites from the listings, skipping any listing it can't read
def load_satellites(triples, timescale):
    satellites = []
    rejected = 0
    for name, line1, line2 in triples:
        try:
            satellites.append(EarthSatellite(line1, line2, name, timescale))
        except Exception:  
            rejected += 1 # Skyfield was unable to read this listing 
    return satellites, rejected


# Elevation in degrees, and a bad sample counts as below the horizon
def _elevations_deg(satellite, observer, times):
    try:
        relative = (satellite - observer).at(times)
        altitude, _azimuth, _distance = relative.altaz()
    except Exception:  # orbit math failed for the whole pass, so this satellite can't be used
        return None
    elevation = np.asarray(altitude.degrees, dtype=np.float64).copy()
    message = getattr(relative, "message", None)
    if message is not None:
        messages = np.atleast_1d(np.asarray(message, dtype=object))
        if messages.size == elevation.size:  # Skyfield marks a bad sample on the position, so pushes those to -90 so they can't be chosen
            bad = np.array([item is not None and item != "" for item in messages.reshape(-1)])
            elevation.reshape(-1)[bad] = -90.0
        elif messages.size == 1 and messages.reshape(-1)[0] not in (None, ""):  # one error for the whole pass means throws the satellite out
            return None
    elevation[~np.isfinite(elevation)] = -90.0  # NaN can't be compared, so treats it as below the horizon
    return elevation


# Which satellite stays, and how many are high enough, at each step
def _serving_columns(elevations, satnums, min_elevation, hysteresis):
    n_steps = elevations.shape[1]
    serving_id = np.full(n_steps, -1, dtype=np.int64)
    serving_el = np.full(n_steps, np.nan, dtype=np.float64)
    visible_count = np.zeros(n_steps, dtype=np.int32)
    current = None
    for index in range(n_steps):
        column = elevations[:, index]
        visible = column >= min_elevation
        count = int(np.count_nonzero(visible))
        visible_count[index] = count
        if count == 0:  # nobody clears the mask, so the phone is not on a satellite this step
            current = None
            continue
        best = int(np.argmax(np.where(visible, column, -np.inf)))  # highest one that clears the mask, since the ones below it can't win this step
        if current is not None and visible[current]:  # stays with the one we have unless it has set, or another is clearly higher
            if column[best] >= column[current] + hysteresis:
                current = best
        else:
            current = best
        serving_id[index] = satnums[current]
        serving_el[index] = column[current]
    return serving_id, serving_el, visible_count


# One timestamp per step, starting from the fixed clock
def _propagation_times(timescale, sim_start, n_steps, step_seconds):
    return timescale.utc(sim_start.year, sim_start.month, sim_start.day, sim_start.hour, sim_start.minute, sim_start.second + np.arange(n_steps) * step_seconds)


# Satellites that clear the height cutoff at least once in the window
def _candidate_elevations(satellites, observer, times, min_elevation, label):
    candidate_ids = []
    candidate_rows = []
    total = len(satellites)
    for index, satellite in enumerate(satellites, start=1):
        elevation = _elevations_deg(satellite, observer, times)
        if elevation is not None and float(np.max(elevation)) >= min_elevation:  # a satellite that never gets high enough can't serve this window
            candidate_ids.append(int(satellite.model.satnum))
            candidate_rows.append(elevation)
        if index % 500 == 0 or index == total:
            print(f"  {label}: propagated {index}/{total}", flush=True)
    return candidate_ids, candidate_rows


# One csv row every step, which details who is serving, how high, and how many are up
def write_visibility_trace(triples, out_csv, latitude, longitude, observer_name, altitude_m=OBSERVER_ALTITUDE_METERS, duration_minutes=DURATION_MINUTES, step_seconds=STEP_SECONDS, min_elevation_deg=MINIMUM_ELEVATION_DEG, hysteresis_deg=HYSTERESIS_DEG, sim_start=SIM_START_UTC, satellites=None, timescale=None, times=None):
    if duration_minutes <= 0 or step_seconds <= 0:
        raise ValueError("duration and step must be positive")
    n_steps = int((duration_minutes * 60) / step_seconds)
    rejected = 0
    if timescale is None:
        timescale = load.timescale()
    if satellites is None:
        satellites, rejected = load_satellites(triples, timescale)
    if times is None:
        times = _propagation_times(timescale, sim_start, n_steps, step_seconds)
    observer = wgs84.latlon(latitude, longitude, elevation_m=altitude_m)
    candidate_ids, candidate_rows = _candidate_elevations(satellites, observer, times, min_elevation_deg, observer_name)

    if candidate_rows:
        order = np.argsort(np.asarray(candidate_ids))
        satnums = np.asarray(candidate_ids, dtype=np.int64)[order]
        elevations = np.vstack(candidate_rows)[order]
        serving_id, serving_el, visible_count = _serving_columns(elevations, satnums, min_elevation_deg, hysteresis_deg)
    else:
        serving_id = np.full(n_steps, -1, dtype=np.int64)
        serving_el = np.full(n_steps, np.nan, dtype=np.float64)
        visible_count = np.zeros(n_steps, dtype=np.int32)

    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    temporary = out_csv.with_suffix(out_csv.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time", "serving_norad_id", "elevation", "visible_count", "sky_up"])
        for index in range(n_steps):
            stamp = sim_start + timedelta(seconds=index * step_seconds)
            sky_up = int(serving_id[index] >= 0)  # 1 when some satellite cleared the mask, 0 when the sky is empty
            if sky_up:
                norad = str(int(serving_id[index]))
                elevation = f"{serving_el[index]:.2f}"
            else:
                norad = ""
                elevation = ""
            writer.writerow([stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), norad, elevation, int(visible_count[index]), sky_up])
    temporary.replace(out_csv)  # swap the temp csv in only after every row is written
    print(f"  {observer_name}: wrote {out_csv.name} ({len(candidate_ids)} satellites ever above {min_elevation_deg} deg)", flush=True)
    return {"observer": observer_name, "latitude": latitude, "longitude": longitude, "altitude_m": altitude_m, "csv": str(out_csv), "steps": n_steps, "satellites_loaded": len(satellites), "satellites_rejected": rejected, "satellites_ever_visible": len(candidate_ids), "sim_start_utc": sim_start.strftime("%Y-%m-%dT%H:%M:%SZ"), "duration_minutes": duration_minutes, "step_seconds": step_seconds, "min_elevation_deg": min_elevation_deg, "hysteresis_deg": hysteresis_deg}


# The only place is UMBC
def default_observers():
    return [{"name": "umbc", "latitude": OBSERVER_LATITUDE, "longitude": OBSERVER_LONGITUDE, "csv": DATA_DIR / "visibility.csv"}]


# Data rows in a sky csv, not counting the header
def _trace_row_count(path):
    with Path(path).open(encoding="utf-8") as handle:
        return max(sum(1 for _ in handle) - 1, 0)  # drops the header, so this is the number of sky rows


# Summary for a csv kept instead of recomputing
def _cached_trace(observer, header, duration_minutes):
    csv_path = Path(observer["csv"])
    with csv_path.open(encoding="utf-8") as handle:
        next(handle)  # skips the header
        first = next(handle).split(",")[0]  # first timestamp
    return {"observer": observer["name"], "latitude": observer["latitude"], "longitude": observer["longitude"], "altitude_m": OBSERVER_ALTITUDE_METERS, "csv": str(csv_path), "sim_start_utc": first, "duration_minutes": duration_minutes, "step_seconds": STEP_SECONDS, "min_elevation_deg": MINIMUM_ELEVATION_DEG, "hysteresis_deg": HYSTERESIS_DEG, "tle_epoch_utc": header.get("tle_epoch_utc", ""), "tle_source": header.get("source", TLE_SOURCE), "cached": True}


# Reuses the csv when it already has the right number of rows
def build_traces(observers, duration_minutes=DURATION_MINUTES, refresh=False):
    header, triples = ensure_tle_snapshot(TLE_SNAPSHOT)
    expected_steps = int((duration_minutes * 60) / STEP_SECONDS)
    written = {}
    pending = []
    for observer in observers:
        csv_path = Path(observer["csv"])
        fresh = csv_path.exists() and not refresh and _trace_row_count(csv_path) == expected_steps  # same length as this run means we already computed it
        if fresh:
            print(f"  {observer['name']}: using {csv_path.name}", flush=True)
            written[observer["name"]] = _cached_trace(observer, header, duration_minutes)
        else:
            pending.append(observer)

    if pending:  # moves the satellites once, then writes a table for each place still missing
        timescale = load.timescale()
        satellites, _rejected = load_satellites(triples, timescale)
        n_steps = expected_steps
        times = _propagation_times(timescale, SIM_START_UTC, n_steps, STEP_SECONDS)
        for observer in pending:
            print(f"  {observer['name']}: propagating TLEs", flush=True)
            meta = write_visibility_trace(triples, observer["csv"], observer["latitude"], observer["longitude"], observer["name"], duration_minutes=duration_minutes, satellites=satellites, timescale=timescale, times=times)
            meta["tle_epoch_utc"] = header.get("tle_epoch_utc", "")
            meta["tle_source"] = header.get("source", TLE_SOURCE)
            meta["cached"] = False
            written[observer["name"]] = meta

    return header, [written[observer["name"]] for observer in observers]


# Recomputes the sky table and prints where it landed
def main():
    print("Building visibility traces", flush=True)
    _header, written = build_traces(default_observers(), refresh=True)  
    for meta in written:
        print(f"{meta['observer']}: {meta['csv']}", flush=True)


if __name__ == "__main__":
    main()
