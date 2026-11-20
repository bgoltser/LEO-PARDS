# Security Analysis: satellite_codebase/satellite/SystemSelectionSpecifier.java

**Chunk:** 1

---

## Summary of Findings  

| # | Issue | Category | Likelihood | Severity* | Impact | Recommended Fix |
|---|-------|----------|------------|-----------|--------|-----------------|
| 1 | **Un‑checked size fields when reading a `Parcel`** – `numBands`, `numEarfcns`, `numTagIds` are taken from the incoming `Parcel` without any sanity checks (negative values, excessively large values). | Input validation / Deserialization | High (an attacker can control a Binder `Parcel`) | **High** | – Memory‑exhaustion or Out‑Of‑Memory crash → denial‑of‑service.<br>– Potential integer‑overflow leading to infinite loops or corrupted internal state. | Validate that the read counts are ≥ 0 and ≤ the documented maximums (8, 32, and a reasonable upper‑bound for tag‑ids, e.g. 64). Abort the parcel read (throw `BadParcelableException`) if the checks fail. |
| 2 | **`mTagIds` not instantiated before use in `readFromParcel`** – `mTagIds.add(...)` is called on a `