# Security Analysis: satellite_codebase/satellite/SatelliteSubscriberProvisionStatus.java

**Chunk:** 1

---

**Security‑review of `SatelliteSubscriberProvisionStatus.java`**  
(Version from AOSP, System‑API, Parcelable data holder)

| # | Issue | Description & Impact | Severity* | Recommended Fix |
|---|-------|----------------------|-----------|-----------------|
| 1 | **Missing `@NonNull` / null‑validation on builder fields** | The `Builder` allows `setSatelliteSubscriberInfo()` to be omitted or passed a `null` reference. The resulting `SatelliteSubscriberProvisionStatus` instance will contain `mSubscriberInfo == null`. Subsequent callers (e.g., `getSatelliteSubscriberInfo()`, `toString()`, `hashCode()`, `equals()`) will throw a `NullPointerException`. In an IPC‑driven system this can be used to crash a privileged service (Denial‑of‑Service) or to force the service into an unexpected error path that may be exploitable. | **Low → Medium** (DoS, potential escalation if error handling is insecure) | • Add `Objects.requireNonNull(builder.mSubscriberInfo, "SatelliteSubscriberInfo must not be null")` in the constructor.<br>• Declare the builder fields `private @NonNull SatelliteSubscriberInfo mSubscriberInfo;` and annotate the setter with `@NonNull` (already present) **and** enforce it at runtime.<br>• Optionally provide a `build()` that throws `IllegalStateException` if required fields are missing. |
| 2 | **Mutable exposure of internal state** | `getSatelliteSubscriberInfo()` returns the raw reference stored in the object. If `SatelliteSubscriberInfo` is mutable (it contains setters or mutable collections), a caller can change the subscriber information after the object has been handed to a privileged component. This breaks the *immutability* guarantee that most `Parcelable` value objects rely on and may allow a malicious app to tamper with data that a system service believes is trustworthy (e.g., changing the subscriber ID to bypass provisioning checks). | **Medium** (integrity risk) | • Make `SatelliteSubscriberInfo` immutable or, if that is not possible, return a defensive copy (e.g