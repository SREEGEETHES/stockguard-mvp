# StockGuard V4 Flagship

Welcome to **StockGuard V4 Flagship**, the enterprise-grade, plug-and-play industrial vision platform for anti-theft and ERP integration.

## V4 Flagship Features

1. **Interactive Visual Zone & Line Drawer UI**
   - HTML5 Canvas Calibration Tool on the Settings page.
   - Visually draw `zone_warehouse` (blue) and `zone_truck` (green) directly over the camera feed.
   - "Reload Snapshot" and "Reset Tamper Reference" capabilities.

2. **Automatic License Plate Recognition (ANPR)**
   - Utilizes `rapidocr-onnxruntime` for edge-friendly, CPU-based ANPR.
   - Detects trucks, crops license plates, normalizes Indian plate patterns, and stores the latest plate.
   - "Auto-Fill Plate" button on the New Dispatch modal for fast data entry.

3. **Real-Time WebSocket Alerts & Browser Audio Siren**
   - Zero-polling event broadcasting via FastAPI WebSockets (`/ws/events`).
   - Browser Web Audio API siren for high-severity alerts (`camera_tamper`, `after_hours_movement`).

4. **Production Line Conveyor Mode & Warehouse Shrinkage**
   - Configurable `camera_role` (`loading_bay` vs `production_line`).
   - Tracks `Produced Today` from production lines and visualizes Shrinkage/Stock Differences on the Dashboard.

5. **Outbound ERP Webhooks & Storage Maintenance**
   - Webhook outbox using an SQLite queue with auto-retries and HMAC signatures.
   - Automatic nightly maintenance: SQLite DB compression/backup and intelligent >30-day alert clip retention cleanup.

6. **Automated Daily Shift PDF Report & Telegram Digest**
   - Executive PDF generation via `fpdf2` summarizing dispatches, production, shrinkage, and alerts.
   - Automatic Telegram broadcast at configurable times (e.g., `21:00`).

7. **Turnkey Docker Deployment & Cloud Heartbeat Ping**
   - Single-command `docker-compose up` setup.
   - 60-second JSON health pings to external monitoring endpoints reporting uptime and disk usage.

8. **ONNX Fast-Inference Export**
   - `tools/export_onnx.py` provided to natively export PyTorch models to ONNX.
   - Dynamic `inference_backend` selection between PyTorch and ONNX for hardware acceleration.

## Setup & Deployment

Using Docker Compose (Recommended):
```bash
docker-compose up -d --build
```
Volumes (`./data`, `./models`, `./videos`, `./config.yaml`) persist across restarts.

Manual setup:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 tools/export_onnx.py
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
