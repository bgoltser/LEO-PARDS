# Security Analysis: satellite_codebase/satellite/SatelliteSubscriberInfo.java

**Chunk:** 1

---

**Security Review – `SatelliteSubscriberInfo.java`**  
*(Android System API – parcelable data holder for satellite‑network subscriber credentials)*  

---

## 1. Summary of Findings
| # | Vulnerability | Severity* | CWE | Brief Impact |
|---|---------------|-----------|-----|--------------|
| 1 | **Sensitive data exposed through `toString()`** | **High** | CWE‑200 (Information Exposure) | `toString()` prints the raw subscriber identifier (ICCID/IMSI‑MSISDN) and other fields. If the object is ever logged, sent to a crash report, or otherwise displayed, an attacker can harvest a unique, long‑term identifier that is personally‑identifying information (PII). |
| 2 | **Missing null‑checks / contract enforcement for `@NonNull` fields** | Medium | CWE‑710 (Improper Adherence to Coding Standards) / CWE‑690 (Unchecked Return Value) | Builder allows `null` to be assigned to fields annotated `@NonNull`. The constructor copies the values without validation, and `readFromParcel()` can also produce `null`. Subsequent code that assumes non‑null will throw `NullPointerException`, which can be leveraged for a denial‑of‑service (crash) in privileged system components. |
| 3 | **No validation of subscriber‑ID format or length** | Medium | CWE‑20 (Improper Input Validation) | The class accepts any `String` for `mSubscriberId`, `mNiddApn`, etc. Malformed or overly‑long strings can cause memory‑exhaustion or downstream parsing errors in the satellite‑gateway service, potentially leading to crashes or logic errors. |
| 4 | **Parcelable implementation does not enforce type safety** | Low | CWE‑502 (Deserialization of Untrusted Data) | Although `Parcelable` is not as dangerous as Java serialization, a malicious caller can craft a `Parcel` that contains unexpected values (e.g., negative carrierId, out‑of‑range `mSubscriberIdType`). The class blindly trusts the data, which can lead to logic bypasses or corrupted state in the receiving service. |
| 5 | **Potential misuse of the `Creator` by untrusted apps** | Low | CWE‑284 (Improper Access Control) | The class is annotated `@SystemApi` but the `CREATOR` field is `public`. If the class were inadvertently exposed to third‑party apps (e.g., via reflection), they could instantiate objects with arbitrary data and pass them to privileged satellite‑services, possibly influencing provisioning decisions. |

\*Severity is assessed for a **system‑level component** that runs