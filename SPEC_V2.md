# StockGuard V2 Upgrade Spec: Multi-Camera Live RTSP + Final Polish

## Objective
Upgrade the existing single-camera StockGuard codebase (`app/`, `config.yaml`, `tests/`) into a production-ready **Multi-Camera Live RTSP** system while fixing all 6 remaining items from `QA_ISSUES.md`. Migrate cleanly so 2 to 4 cameras run concurrently without breaking existing functionality.

## 1. Fix All 6 Remaining QA Polish Items First
1. **UI Polling Separation**: In `app/static/app.js`, poll `/api/status` every `1000 ms`, and refresh tables (`/api/dispatches`, `/api/alerts`, `/api/summary/today`) on a separate `3000 ms` interval.
2. **Amber Unplanned Movement Indicator**: On the Dashboard counter bar, turn `"No open dispatch"` amber (`#D97706`) whenever cartons cross `OUT` with no open dispatch on that camera.
3. **Midnight Counter Reset**: Reset per-camera `out_today` and `in_today` counters automatically when the app clock (`app/clock.py`) crosses midnight (`00:00:00`), or compute them accurately from today's `count_events` in SQLite.
4. **Strict Pydantic Validation on Settings**: Add full Pydantic schemas for `PUT /api/settings` so invalid types, negative tolerances, or malformed line coordinates return HTTP 422 instead of crashing the engine.
5. **Non-Blocking Telegram Queue**: Replace inline `time.sleep(2)` retries in `app/telegram.py` with a background queue + exponential backoff scheduler so bursts of alerts never stall clip uploads.
6. **Exact Mismatch Summary Roll-Up**: In `/api/summary/today`, sum `d.diff` strictly for closed dispatches where `d.result != 'matched'` so deliveries within `mismatch_tolerance` do not inflate `mismatch_today`.

## 2. Multi-Camera Architecture & Live RTSP Hardening
1. **Config & Database Schema (`config.yaml` & `app/db.py`)**:
   - Support a `cameras` list in `config.yaml` (defaulting to 2 cameras: `cam_1` "Loading Bay 1" and `cam_2` "Loading Bay 2", defaulting to `videos/demo_loading_bay.mp4` or `rtsp://...` URLs).
   - Each camera entry stores: `id`, `name`, `source`, `enabled` (bool), `counting_line` (`x1, y1, x2, y2`), `out_side`, and `restricted_zone`.
   - Add `camera_id` (default `'cam_1'`) to `dispatches`, `count_events`, and `alerts` tables with safe SQLite auto-migration on startup.
   - Allow **one open dispatch per camera** simultaneously (HTTP 409 only if the *same* `camera_id` already has an open dispatch).

2. **Concurrent Multi-Camera Engine (`app/engine.py`)**:
   - Load the YOLO model weights (`models/cartons.pt`) **once** in shared memory (with thread-safe inference lock or per-worker predictor) so 2–4 cameras share memory efficiently.
   - Spawn one dedicated `CameraWorker` thread per enabled camera.
   - **Live RTSP Resilience**:
     - Configure OpenCV capture for low-latency TCP RTSP (`CAP_PROP_BUFFERSIZE = 1` and `os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"`).
     - Automatic exponential reconnect (`1s -> 2s -> 5s -> max 15s`) when an RTSP stream drops, updating that camera's `online/offline` status and firing a `camera_offline` alert with a 10-minute cooldown.
   - Per-camera endpoints:
     - `GET /api/stream/{camera_id}` (and keep `/api/stream` defaulting to the first active camera).
     - `GET /api/snapshot/{camera_id}` (and keep `/api/snapshot` defaulting to the first active camera).

3. **Multi-Camera Dashboard & Settings UI (`app/static/`)**:
   - **Dashboard**: Add a Camera Selector bar above the live video card (`All Cameras Grid` 2x2 view + individual camera tabs like `Loading Bay 1`, `Loading Bay 2`) showing live FPS, online dot, `OUT`/`IN` counts, and active truck dispatch per camera.
   - **Dispatches**: Add a `Camera / Bay` dropdown when starting a new dispatch (`Loading Bay 1`, `Loading Bay 2`, etc.) and display the Bay column in the dispatches table.
   - **Alerts**: Show a camera badge (`Bay 1`, `Bay 2`) on each alert card and allow filtering by camera.
   - **Settings**: Add a camera selector at the top of the Counting Line & Zone card so the admin can configure the RTSP URL, counting line coordinates (`x1, y1, x2, y2`), and enable/disable toggle independently for each camera.

4. **Verification**:
   - Add automated tests in `tests/test_multicam.py` verifying simultaneous dispatches on `cam_1` and `cam_2`, isolated line counts per camera, RTSP reconnect handling, and Pydantic settings validation.
   - Run `pytest` and verify zero regressions across all existing tests.
