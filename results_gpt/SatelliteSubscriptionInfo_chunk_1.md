# Security Analysis: satellite_codebase/satellite/SatelliteSubscriptionInfo.java

**Chunk:** 1

---

**Security Review – `android.telephony.satellite.SatelliteSubscriptionInfo`**  
*File: `satellite_codebase/satellite/SatelliteSubscriptionInfo.java`*  

---

## 1. Summary of Findings
| # | Vulnerability | Severity* | Impact | Recommended Fix |
|---|---------------|-----------|--------|-----------------|
| 1 | **Sensitive data exposure via `toString()`** | **Medium** | The ICC‑ID and NIDD‑APN are printed in clear text whenever `toString()` is logged or included in a crash report. An attacker who can read logs (e.g., via `logcat`, bug‑report extraction, or a compromised app that receives the object) can harvest identifiers that are considered private subscriber information. | Redact or hash the fields in `toString()`. Example: `append("IccId=").append("<redacted>")`. |
| 2 | **No input validation / length checks on constructor arguments** | **Low‑Medium** | A malicious caller (system‑level or a privileged app) could construct a `SatelliteSubscriptionInfo` with extremely long strings (or strings containing control characters). When the object is written to a `Parcel` the data size is unbounded, which can lead to **Denial‑of‑Service (DoS)** via memory exhaustion or excessive IPC traffic. | Add defensive checks in the public constructor (and the `Parcel` constructor) that enforce reasonable length limits (e.g., ICC‑ID ≤ 20‑30 chars, APN ≤ 100 chars) and reject or truncate invalid input. |
| 3 | **Potential IPC attack surface via `Parcelable`** | **Low** | The class is `@SystemApi` but can still be instantiated from other processes that have the system permission to call the API. If a compromised privileged app passes a crafted `Parcel` containing malformed UTF‑8 data, it could trigger an exception in the receiving process, again a DoS vector. | • Use `Parcel.readString8()` safely – it already returns `null` on malformed data, but guard against `null` after the call. <br>• Consider switching to `Parcel.readString()` / `writeString()` which include built‑in length checks, or explicitly validate the strings after reading. |
| 4 | **Missing `@NonNull` enforcement at runtime** | **Low** | The `@NonNull` annotations are compile‑time only. If a caller bypasses the compiler (e.g., via reflection) and passes `null`, the class will store `null` in final fields, leading to `NullPointerException` later (e.g., in `equals`, `hashCode`, `toString`). This can be used for a simple crash attack. | Add explicit `Objects.requireNonNull(iccId, "iccId must not be null")` (and same for `niddApn`) in the public constructor. Also guard the `Parcel` constructor. |
| 5 | **Potential information leakage through `Creator`** | **Low** | The `CREATOR` field is `public` (as required by `Parcelable`). If a malicious app obtains a reference