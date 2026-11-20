# Security Analysis: satellite_codebase/satellite/SatelliteManager.java

**Chunk:** 6

---

**Quick TL;DR**

| Issue | Where it appears (approx.) | CWE / OWASP Ref. | Severity* |
|-------|----------------------------|------------------|-----------|
| 1️⃣ Unsynchronized static callback map (`sSelectedNbIotSatelliteSubscriptionCallbackMap`) | `registerForSelectedNbIotSatelliteSubscriptionChanged` / `unregister…` | CWE‑362 (Race Condition) / CWE‑775 (Missing Release of Resource) | **High** |
| 2️⃣ Missing validation of `subId` (and other integer arguments) before sending them to the Telephony service | `requestAttachEnabledForCarrier`, `requestIsAttachEnabledForCarrier`, several other “request…” methods | CWE‑20 (Improper Input Validation) | **Medium** |
| 3️⃣ Potential privilege‑escalation / over‑exposed API surface | All public methods are annotated only with `@RequiresPermission(Manifest.permission.SATELLITE_COMMUNICATION)` | CWE‑285 (Improper Authorization) | **Medium‑High** (depends on the protection level of the permission) |
| 4️⃣ Callback‑executor supplied by the caller is used without any sanity checks | Every method that accepts an `@CallbackExecutor Executor` | CWE‑770 (Allocation of Resources Without Limits) – a malicious executor could block the thread pool or run code with the caller’s privileges | **Low‑Medium** |
| 5️⃣ Potential information leakage through log statements | `loge("… RemoteException: " + ex)` and similar | CWE‑532 (Information Exposure Through Log Files) | **Low** |
| 6️⃣ `ResultReceiver` created with a `null` handler (runs on binder thread) – could lead to long‑running work on a system thread | Every `new ResultReceiver(null)` block | CWE‑664 (Improper Control of a Resource) – not a direct security flaw, but can cause DoS | **Low** |
| 7️⃣ No explicit timeout / cancellation handling for the asynchronous request | All the `ResultReceiver`‑based APIs | CWE‑404 (Improper Resource Shutdown or Release) – can be abused for resource exhaustion | **Low** |

\*Severity is judged from the perspective of a **system‑level** component (the Satellite manager lives