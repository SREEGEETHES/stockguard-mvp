# StockGuard V3 Enterprise Spec: Two-Zone Counting, Anti-Tamper, RBAC & Full README

## Objective
Upgrade StockGuard V2 into an enterprise-grade factory theft-prevention system (`v3-enterprise`) and completely update `README.md` so documentation matches all V2 + V3 capabilities.

## 1. Two-Zone Transition State Machine (`app/counter.py` & `config.yaml`)
- Upgrade per-camera counting to support **Two-Zone Transition Counting** (`zone_warehouse` polygon and `zone_truck` polygon) in addition to backward-compatible line endpoints:
  - A tracked carton only counts `OUT` when its centroid transitions cleanly from `zone_warehouse` -> threshold -> `zone_truck`.
  - A carton transitioning `zone_truck` -> `zone_warehouse` counts `IN`.
  - Workers loitering or oscillating on the boundary without completing a full zone transition must NOT double-count.
- Render both translucent zones (`Warehouse` in blue tint, `Truck` in green tint) on the live video overlay and allow editing coordinates in Settings.
- Add comprehensive unit tests in `tests/test_two_zone.py` covering loitering, stack oscillation, valid `OUT`, and valid `IN` transitions.

## 2. Camera Tamper & Obstruction Detection (`app/tamper.py` & `app/engine.py`)
- Run a lightweight tamper check every 30 frames per camera:
  1. **Lens Blocked / Covered**: Detect sudden drop in frame brightness/variance (e.g., cloth, tape, or spray paint covering lens).
  2. **Focus Blur**: Detect severe Laplacian variance drop.
  3. **Camera Moved / Rotated**: Compare ORB keypoints against a stored reference frame (`data/ref_{camera_id}.jpg`); if camera shift exceeds threshold, flag tampering.
- Trigger a high-severity `camera_tamper` alert with a 10-second clip and Telegram notification (10-minute cooldown per camera), plus an endpoint `POST /api/cameras/{camera_id}/reset-reference` in Settings to recalibrate the reference frame.

## 3. Role-Based Access Control (Guard vs. Admin) & Audit Logs (`app/auth.py` & `app/db.py`)
- Add lightweight session/token authentication (`POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`) with two built-in configurable roles in `config.yaml` (`admin` password and `guard` PIN):
  - **Guard role**: Can view Dashboard status and start/close Dispatches ONLY. Blocked (HTTP 403) from modifying Settings, deleting/dismissing Alerts, or changing mismatch tolerances.
  - **Admin role**: Full access to Dashboard, Dispatches, Alerts, Reports, and Settings.
- Create an append-only `audit_logs` table (`id, ts, role, action, target, details`) recording every login, dispatch start/close, alert review, and settings update, viewable via `GET /api/audit-logs` and in a new **Audit Log** tab in Settings.

## 4. Active Learning Hard-Negatives & CSV/PDF Reconciliation Export
- **Hard-Negative Collector**: When an Admin marks an alert as `false_alarm` (`POST /api/alerts/{id}/review`), automatically copy its thumbnail/frame into `data/hard_negatives/` with metadata JSON so it can be used for future model retraining.
- **Reconciliation Export**: Add `GET /api/dispatches/export?format=csv` (and a clean printable HTML/PDF summary endpoint `GET /api/reports/daily`) with a **Download CSV Report** button on the Dispatches page.

## 5. Rewrite `README.md` Completely
- Replace the outdated V1 `README.md` with a comprehensive, clean production guide covering:
  - Full V2/V3 feature list (Multi-Camera RTSP, Two-Zone State Machine, Anti-Tamper Detection, Guard/Admin RBAC, Telegram Clip Alerts, CSV Reports).
  - Step-by-step installation (Windows & Ubuntu), `FFmpeg` setup, and running `python run.py`.
  - Configuring multiple RTSP cameras (Hikvision/CP Plus/Dahua examples) and calibrating zones.
  - Retraining on real factory CCTV footage (`tools/extract_frames.py` + `tools/train_colab.ipynb`).
  - Default Admin/Guard login credentials and how to change them in `config.yaml`.
