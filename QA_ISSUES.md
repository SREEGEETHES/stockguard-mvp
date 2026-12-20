# QA Issues Audit (Iteration #1)

## Bugs Found
1. **Missing Tests:** `tests/test_tamper.py` and `tests/test_auth.py` do not exist, despite the spec requiring unit and integration tests across these modules.
2. **Dashboard UI Failure for Guard Role:** The frontend Dashboard fetches `/api/alerts` to render. However, in `app/main.py`, the `GET /api/alerts` endpoint enforces `role: str = Depends(require_admin)`. This returns an HTTP 403 for the Guard role, causing the `fetchTables()` Javascript function to abort, which prevents the Dashboard page from rendering/updating entirely for the Guard.
3. **Time Independence Violation in Tamper Detection:** In `app/engine.py` (lines 241 and 251), the `check_tamper` loop uses the native `time.time()` for its 10-minute cooldown logic (`time.time() - last_tamper_alert > 600`). This completely bypasses the simulated `demo_clock` subsystem, violating time independence.
4. **Uninitialized / Stale Variable Usage:** In `app/engine.py` (line 243), when a tamper alert is generated, it uses `ts=current_iso_now`. However, `current_iso_now` is instantiated *after* this block (on line 263). Consequently, the alert timestamp is falsely recorded as the exact time of the *previous* frame's loop iteration (or worse, risks throwing an `UnboundLocalError` if the tamper logic ever runs on the very first frame).
