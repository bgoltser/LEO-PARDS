# Security Analysis: satellite_codebase/satellite/SatelliteModemEnableRequestAttributes.java

**Chunk:** 1

---

**Summary**

`SatelliteModemEnableRequestAttributes` is a simple `Parcelable` container that is part of the Android system‑level satellite telephony API.  
Even though the class itself does not contain any cryptographic or permission‑checking logic, the way it handles **parcel deserialization** and **string representation** can be abused when the object crosses a process boundary (e.g., from an un‑trusted app or a compromised component).  

Below is a systematic review of the code, the possible attack surfaces, their likely impact, and concrete mitigations.

---

## 1.  Insecure Deserialization via `Parcelable`

| Issue | Description | Severity* | Impact | Fix |
|-------|-------------|-----------|--------|-----|
| **Unvalidated `Parcel.readParcelable`** | The private constructor `SatelliteModemEnableRequestAttributes(Parcel in)` reads a `SatelliteSubscriptionInfo` object directly with `in.readParcelable(..., SatelliteSubscriptionInfo.class)`. No sanity checks are performed on the class name, version, or the object’s internal fields. If an attacker can supply a crafted `Parcel` (e.g., via a Binder call from a non‑system app that has been granted the hidden API via reflection or a malicious system component), they can cause the framework to instantiate an arbitrary subclass of `SatelliteSubscriptionInfo` that overrides `readFromParcel`/`writeToParcel` to execute malicious code, trigger a **deserialization attack**, or cause a denial‑of‑service (DoS) via `OutOfMemoryError` or infinite loops. | **Medium‑High** (depends on how easy it is to get a parcel into this code path; in a pure‑system context it is lower, but the class is `@SystemApi` and can be called from carrier apps that may be compromised). | • Remote code execution (RCE) if a malicious subclass is loaded. <br>• Privilege escalation: the malicious object runs with system‑level permissions because the class lives in the system server process. <br>• Crash / DoS of Telephony services, leading to loss of satellite connectivity. | 1. **Validate the class** before casting: <br>`Class<?> cls = in.readParcelableClass();` <br>`if (!SatelliteSubscriptionInfo.class.isAssignableFrom(cls)) { throw new BadParcelableException(...); }` <br>2. **Prefer `readParcelable` with a strict classloader** (`getClass().getClassLoader()`) and check the returned object for `null`. <br>3. **Add a version/parcel‑size check** (e.g., read an explicit int “parcel version” first and reject unknown versions). <br>4. **Mark the constructor as `@VisibleForTesting` only** and expose a static factory that performs the validation, making the unsafe constructor `private` and inaccessible via reflection.