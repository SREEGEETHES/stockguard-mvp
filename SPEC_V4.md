# StockGuard V4 Flagship Spec: Complete Industrial Anti-Theft & ERP Suite

## Objective
Upgrade StockGuard V3 (`v4-flagship`) into an enterprise-grade, plug-and-play industrial vision platform covering 8 major capabilities, plus a complete `README.md` update.

## 1. Interactive Visual Zone & Line Drawer UI (`app/static/`)
- Add an interactive **HTML5 Canvas Calibration Tool** on the Settings page overlaid on `/api/snapshot/{camera_id}`:
  - Visually click/drag vertices to draw `zone_warehouse` (translucent blue polygon) and `zone_truck` (translucent green polygon), with "Reload Snapshot" and "Reset Tamper Reference" buttons.
  - Save directly via `PUT /api/settings` and update the live MJPEG overlay immediately.

## 2. Automatic License Plate Recognition (ANPR) (`app/anpr.py` & `app/engine.py`)
- Add an optional `anpr_enabled` camera mode using lightweight CPU-friendly `rapidocr-onnxruntime` (add to `requirements.txt`):
  - When a `truck` / vehicle is detected in the bay or gate camera, extract the plate text, normalize Indian license plate patterns (e.g., `KA01AB1234`), store the latest detected plate per camera (`GET /api/cameras/{camera_id}/detected-plate`), and expose a **"Auto-Fill Plate"** button on the New Dispatch modal.

## 3. Real-Time WebSocket Alerts & Browser Audio Siren (`app/ws.py` & `app/static/`)
- Add a FastAPI WebSocket endpoint (`/ws/events`) broadcasting instant JSON events (`count_update`, `alert_triggered`, `tamper_detected`, `plate_detected`) without waiting for 1s/3s HTTP polls.
- Add a toggleable **Audio Alarm Siren** (synthesized via browser Web Audio API—zero external MP3 dependencies) on the Dashboard that sounds an audible alert tone whenever a `high` severity alert (`after_hours_movement` or `camera_tamper`) fires.

## 4. Production Line Conveyor Mode & Warehouse Shrinkage (`app/db.py` & `app/reports.py`)
- Support `camera_role: "loading_bay" | "production_line"` per camera in `config.yaml`:
  - `production_line` cameras increment `produced_today` rather than truck dispatch counts.
  - Add a **Warehouse Shrinkage & Stock Balance** card on the Dashboard & Reports showing: `Produced Today` − `Dispatched Today` = `Net Warehouse Stock Change`, flagging unexplained shrinkage anomalies.

## 5. Outbound ERP / Tally / Webhook Sync & Disk Retention Manager (`app/webhooks.py` & `app/maintenance.py`)
- Add configurable `webhook_url` and `webhook_secret` in Settings: whenever a dispatch closes or a high-severity alert triggers, enqueue an HMAC-signed JSON payload in a persistent SQLite `webhook_outbox` table with automatic retry on internet outages.
- Add a nightly **Storage & DB Maintenance** worker (`app/maintenance.py`) that creates a compressed SQLite backup (`data/backups/`) and deletes alert clips older than `clip_retention_days` (default `30`) so factory disks never run out of space.

## 6. Automated Daily Shift PDF Report & Telegram Digest (`app/reports.py` & `app/scheduler.py`)
- Use `fpdf2` to generate an executive **Daily Shift Reconciliation PDF** (`GET /api/reports/daily.pdf?date=YYYY-MM-DD`) summarizing produced cartons, truck dispatches, invoice vs. camera mismatches, shrinkage, and security/tamper alerts.
- Automatically generate and send the PDF to Telegram at `daily_report_time` (default `"21:00"`) via `app/scheduler.py` (respecting `app/clock.py` for deterministic testing).

## 7. Turnkey Docker Deployment & Cloud Heartbeat Ping (`Dockerfile`, `docker-compose.yml`, `app/heartbeat.py`)
- Create production `Dockerfile` and `docker-compose.yml` with persistent volumes (`./data`, `./models`, `./videos`, `./config.yaml`) and `ffmpeg` pre-installed.
- Add `app/heartbeat.py` sending a 60-second JSON health ping (`site_name`, `uptime_sec`, `disk_free_gb`, `cameras`) to `heartbeat_url` when configured.

## 8. ONNX Fast-Inference Export (`tools/export_onnx.py` & `app/engine.py`)
- Create `tools/export_onnx.py` to export `models/cartons.pt` to `models/cartons.onnx` and run it so `models/cartons.onnx` is ready on disk.
- Support `inference_backend: "auto" | "pytorch" | "onnx"` in `config.yaml`.
- Rewrite `README.md` completely to document all V4 Flagship features, Docker setup, ANPR, Visual Zone Drawer, WebSockets, and ERP webhooks.

## Verification
- Add comprehensive tests in `tests/test_v4_flagship.py` verifying ANPR plate normalization/endpoint, WebSocket event broadcast, production line shrinkage math, webhook outbox retries, retention cleanup, daily PDF generation, and ONNX inference.
- Run `pytest` across the entire test suite (all V1 + V2 + V3 + V4 tests passing with zero errors).
