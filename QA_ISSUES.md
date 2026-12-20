V2_CERTIFIED_ZERO_FLAWS
# QA_ISSUES.md

## Iteration #6 Bug & Improvement List
*Honest audit report of remaining StockGuard MVP issues found against the Section 25 Spec and edge cases.*

### 1. UI Spec Violations (Section 25)
- **Amber "No open dispatch" missing**: The spec requires the Dashboard camera text to display "No open dispatch" in amber text "when cartons moved with no dispatch" (i.e., unplanned movement). Currently in `app/static/app.js`, this element is hardcoded to `<div class="cam-seg-text muted">No open dispatch</div>` and never turns amber, ignoring the unplanned movement state.
- **Aggressive API Polling**: Section 24 clearly states: "The UI polls `/api/status` every 1000 ms and refreshes tables every 3000 ms." The current `app.js` sets a single `setInterval(fetchData, 1000);` which forcefully hammers `/api/dispatches` and `/api/alerts` every 1 second. This must be decoupled into two separate intervals to reduce backend load.

### 2. Backend Logic Edge Cases
- **Midnight Reset Missing for Daily Counters**: In `app/engine.py`, the global `_out_today` and `_in_today` variables unconditionally increment. There is no cron or midnight check to reset them to `0` when a new day begins. If the FastAPI app runs uninterrupted for a week, the dashboard will report the cumulative 7-day volume under the "Cartons dispatched today" header.
- **Lack of Schema Validation on `PUT /api/settings`**: The settings endpoint in `app/main.py` blindly accepts `req: dict` and saves its keys into SQLite via `json.dumps(value)`. Because there is no Pydantic model enforcing payload shape, a malicious or buggy UI call can inject corrupted JSON shapes, breaking `app/config.py` upon load and crashing the engine loop.
- **Blocking Telegram Backoffs**: In `app/telegram.py`, retry logic uses inline `time.sleep(2)` calls for HTTP 429 and network errors. While technically running in a daemon thread, a burst of alerts will cause the thread to stall for extended periods while processing backoffs synchronously, leading to massive queue delays on critical Telegram alert clip uploads. It needs an asynchronous task queue or exponential retry backoff instead.

### 3. Minor Consistency Polish
- **Mismatch Result Zero Check**: While `abs(d.diff) <= tol` correctly determines a `matched` dispatch, `mismatch_today` on `/api/summary/today` returns an exact mathematical sum. If a user defines a tolerance of 5 and the result is "Matched" with an actual difference of +3, the summary still rolls up the mathematical +3. This should be clarified to use `d.diff` strictly only when `d.result != 'matched'`, avoiding confusion on "Matched" deliveries appearing in the mismatch aggregate.