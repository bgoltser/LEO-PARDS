# Security Analysis: satellite_codebase/satellite/EarfcnRange.java

**Chunk:** 1

---

**Security Review – `android.telephony.satellite.EarfcnRange`**

| # | Vulnerability | Severity* | Why it matters (impact) | Recommended fix |
|---|---------------|-----------|--------------------------|-----------------|
| 1 | **Missing runtime validation of constructor arguments** (start‑/end‑EARFCN) | **Medium** | The `@IntRange` annotation is only a compile‑time hint; it does **not** enforce the limits at runtime. A malicious caller (or a corrupted `Parcel`) can create an `EarfcnRange` with values outside the 0‑65535 range or with `startEarfcn > endEarfcn`. Down‑stream code that assumes a *valid* range may calculate illegal frequencies, cause array‑index errors, or configure the radio with out‑of‑spec values – potentially leading to **Denial‑of‑Service (DoS)** of the telephony stack or **interference** with other radio systems. | • Add explicit checks in the public constructor: <br>`if (startEarfcn < 0 || startEarfcn > 65535) throw new IllegalArgumentException(...);`<br>`if (endEarfcn < 0 || endEarfcn > 65535) throw new IllegalArgumentException(...);`<br>`if (startEarfcn > endEarfcn) throw new IllegalArgumentException("start must be ≤ end");`<br>• Make the fields `final` so they cannot be altered after construction. |
| 2 | **Missing validation when reading from a `Parcel`** | **Medium** | `readFromParcel()` blindly copies the two `int`s from the incoming `Parcel`. An attacker controlling a cross‑process `Parcel` can therefore inject out‑of‑range or inverted values that bypass the constructor checks (if the constructor is never used). This can propagate the same problems described above, and because `Parcelable` objects are often passed between privileged system components, the impact can be **privilege‑escalation‑like** (e.g., a low‑privilege app causing a system service to accept an illegal EARFCN range). | • Perform the same validation logic inside `readFrom