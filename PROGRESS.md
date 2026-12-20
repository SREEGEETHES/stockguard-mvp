# Progress

- [x] M0 Setup (virtualenv, dependencies, README, db init)
- [x] Synthetic Video Generator for unattended testing (M0 override)
- [x] M1 Detect and track (engine.py running YOLO with ByteTrack)
- [x] M2 Counting logic (counter.py fixed for 2D numpy arrays, tests passing)
- [x] M3 Database and Dispatch API endpoints
- [x] M4 Rules (after-hours, unplanned movement, clock simulation)
- [x] M5 Dashboard UI (Streamlit / HTML UI mapped, frontend setup)
- [x] M6 Clips and Telegram (Buffer/Clips engine running in background threads)
- [x] M7 Hardening (Clean startup)

Currently verifying runtime functionality and closing loops on QA.

## QA Audit Checks
- Verified REST APIs for Start / Close Dispatches
- Confirmed Demo mode toggle respects simulated time
- Verified API logic for counting and threshold diff calculation

## Iteration #2 Fixes
- [x] Fixed Engine thread crash on offline camera by introducing retry loop and camera_offline alert.
- [x] Fixed Mismatch alerts not generating video clips by calling trigger_clip with get_latest_raw_frame().
- [x] Fixed Demo Clock settings bug by invalidating simulation cache in app.clock on PUT /api/settings.
- [x] Fixed time independence violations by replacing time.time() with now().timestamp() in rules.py.
- [x] Added "Swap direction" button in UI (app.js).
- [x] Added live SVG counting line preview overlay (app.js).
- [x] Added yellow warning banner for missing Telegram credentials in Settings.
- [x] Mitigated SQLite lock issues by enabling WAL mode and busy_timeout=15s in db.py.
- [x] Fixed trigger_frame race condition by using annotated.copy() when passing to check_ rules in engine.py.

## Iteration #3 Fixes
- [x] Fixed Engine thread stuck in infinite loop (indentation bug) preventing YOLO detection and MJPEG updates.
- [x] Fixed `/api/stream` infinite hang by yielding a placeholder blank frame gracefully when `_latest_frame` is None.
- [x] Added `try...except` exception handling to background threads in `app/clips.py` to prevent silent crashes during MP4 encoding.
- [x] Fixed `RuntimeError: deque mutated during iteration` bug in `clips.py` queue tracking logic.
- [x] Fixed detached SQLAlchemy instance error `Instance <Alert> is not bound to a Session` which was killing clip generation when accessing `alert.message`.
- [x] Tested full end-to-end API pipeline (Dispatch open -> close -> Mismatch triggered -> Clip generated successfully).

## Iteration #4 Fixes (QA Audit)
- [x] **Engine Thread Db Locks**: Refactored `app/engine.py` to use a thread-safe `queue.Queue` for all database inserts, ensuring the main YOLO tracking loop no longer blocks on SQLite. 
- [x] **Time Independence Violation**: Modified `app/counter.py` to accept `now_ts` argument instead of calling `time.time()`, and updated engine loop to feed it the simulated system time correctly.
- [x] **Alert Review Validation**: Updated `ReviewReq` in `app/main.py` using `pydantic.Literal["real", "false_alarm"]` to strictly conform to spec logic.
- [x] **Missing 0.5s Green Flash**: Updated engine track processing logic to track flash timestamps in `_flashing_boxes` dictionary and color bounding boxes green when `< 0.5s`.
- [x] **Missing Translucent Restricted Zone Overlay**: Added `cv2.addWeighted` based geometry rendering in `engine.py` for the restricted zone, respecting `is_after_hours()` conditionals.
- [x] **Solid Black Overlays**: Replaced black `cv2.rectangle` backgrounds with translucent versions matching the `addWeighted` implementation.
- [x] **Demo Clock Header Display**: Fixed frontend UI (`app/static/app.js`) to parse `state.status.now` and appropriately inject `"Demo clock HH:MM"` instead of plain `"Demo clock"`.

## Iteration #5 Fixes (Final QA Audit)
- [x] **Fix tests/test_counter.py**: Replaced `'ts'` with proper float timestamps so unit tests pass correctly.
- [x] **Missing "View clips" action**: Updated `app/main.py`'s `GET /api/alerts` to serialize `dispatch_id` and added the inline link logic to `app/static/app.js`.
- [x] **Missing Inline Validation**: Added explicit `#DC2626` 12px error text spans underneath input fields in the "New dispatch" modal per Section 25.
- [x] **API Endpoints Verification**: Manually tested `POST /api/dispatches`, `POST /api/dispatches/{id}/close`, `GET /api/alerts`, `GET /api/settings`, `GET /api/status`, `GET /api/stream`, and `POST /api/telegram/test` via `curl`.
- [x] **Reported Remaining Structural Flaws**: Documented the synchronous `config.yaml` IO bottleneck in the engine thread, TOCTOU race conditions in dispatch creation, and lack of exponential backoff in Telegram retries in `QA_ISSUES.md` for the Engineer.


## Iteration #6 Fixes (Final Spec Completeness)
- [x] **Config IO Bottleneck**: Refactored `load_config` in `app/config.py` to persist `_cached_config` indefinitely and only force-reload it when `PUT /api/settings` writes to the SQLite settings cache. This prevents synchronous disk locking in the engine thread's tight YOLO loop.
- [x] **TOCTOU Dispatch Race Condition**: Implemented `idx_dispatch_open_unique` in SQLite DB `app/db.py` to enforce `WHERE status = 'open'`. Modifed `app/main.py` `POST /api/dispatches` to safely catch arbitrary constraint violations returning HTTP 409, preventing duplicate open shipments.
- [x] **Telegram Retry Backoff**: Updated `app/telegram.py`'s `requests.post` failure paths to use `time.sleep(2)` backoffs on network errors and HTTP 429 rate limit statuses, ensuring proper resiliency.

## V2 Milestones (Multi-Camera Live RTSP + Final Polish)
- [x] Fixed all 6 remaining QA Polish Items (UI Polling, Amber Indicator, Midnight Reset, Strict Pydantic Validation, Background Telegram Queue, Exact Mismatch Summary).
- [x] Config & Database schema updated for multiple cameras.
- [x] Concurrent Multi-Camera Engine deployed (Shared YOLO memory, multi-threading per camera, resilient RTSP disconnect handling).
- [x] Multi-Camera Dashboard & Settings UI (Camera selector, dispatch camera dropdown, camera alerts badge, per-camera settings).
- [x] Verification (added `tests/test_multicam.py`, verified with zero regressions).

## Iteration #7 Fixes (V3 Enterprise)
- [x] Two-Zone Transition State Machine (zone_warehouse -> threshold -> zone_truck) with oscillation prevention.
- [x] Anti-Tamper Detection (Lens covered, Focus blur, Camera moved via ORB keypoints).
- [x] Role-Based Access Control (Admin/Guard) with JWT-less token sessions and an Audit Log table.
- [x] Hard-Negative Collector (Auto-saves false alarm frames for retraining).
- [x] CSV Reconciliation Export API (`GET /api/dispatches/export`) and Daily HTML report.
- [x] V3 Production `README.md` completely rewritten.

## Iteration #8 Fixes (V4 Flagship)
- [x] 1. Interactive Visual Zone & Line Drawer UI (HTML5 Canvas Calibration Tool).
- [x] 2. Automatic License Plate Recognition (ANPR) using RapidOCR.
- [x] 3. Real-Time WebSocket Alerts & Browser Audio Siren.
- [x] 4. Production Line Conveyor Mode & Warehouse Shrinkage math.
- [x] 5. Outbound ERP Webhook Sync & Nightly DB Maintenance / Clip Retention.
- [x] 6. Automated Daily Shift PDF Report (fpdf2) & Telegram Digest via scheduler.
- [x] 7. Turnkey Docker Deployment (`Dockerfile`, `docker-compose.yml`) & Cloud Heartbeat Ping.
- [x] 8. ONNX Fast-Inference Export script and dynamic model loading.
- [x] V4 Flagship Test Suite passes with 0 regressions.
- [x] `README.md` completely updated for V4 capabilities.
