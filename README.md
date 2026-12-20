# StockGuard V3 Enterprise

StockGuard is an enterprise-grade factory theft-prevention system using YOLO and ByteTrack to automatically track and reconcile outgoing shipments. V3 brings multi-camera RTSP support, two-zone counting logic, camera tamper detection, and RBAC to secure your loading bays.

## Features (V2/V3)
- **Multi-Camera RTSP Support:** Run concurrent tracking streams from standard CCTV cameras (Hikvision, Dahua, CP Plus).
- **Two-Zone Transition State Machine:** Eliminates counting errors by requiring strict carton transitions from `Warehouse Zone` -> `Truck Zone`. Prevents double-counting from workers loitering or oscillating on boundaries.
- **Anti-Tamper & Obstruction Detection:** AI instantly spots when cameras are blocked, blurred, or physically rotated/moved and sends priority alerts.
- **Role-Based Access Control (RBAC):** `guard` and `admin` roles ensure secure dashboard access, audit logging, and settings management.
- **Active Learning Hard-Negatives:** Built-in tools for collecting false-alarm frames for automated re-training.
- **Telegram Clip Alerts & CSV Reports:** Get 10-second video clips of anomalies directly to your phone. Export daily reconciliation reports to CSV/PDF.

## Default Credentials
When first starting, StockGuard uses the following roles (configurable in `config.yaml`):
- **Admin**: Username: `admin`, Password: `admin123`
- **Guard**: Username: `guard`, Password: `0000`

## Installation

### Prerequisites (Ubuntu)
```bash
sudo apt update
sudo apt install ffmpeg python3-venv python3-pip libgl1
```

### Prerequisites (Windows)
1. Install Python 3.10+
2. Download and install `FFmpeg` (add to PATH).

### Setup
```bash
# Clone the repository
git clone https://github.com/your-org/stockguard.git
cd stockguard

# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start the application
python run.py
```
Open your browser and navigate to `http://localhost:8000`.

## Configuring RTSP Cameras & Zones
Edit `config.yaml` to specify your factory's RTSP streams and zones.
```yaml
cameras:
  - id: cam_1
    name: "Bay 1 (Hikvision)"
    source: "rtsp://admin:password@192.168.1.64:554/Streaming/Channels/101"
    enabled: true
    zone_warehouse: [[100, 100], [500, 100], [500, 400], [100, 400]]
    zone_truck: [[600, 100], [1000, 100], [1000, 400], [600, 400]]
```
*Note: You can fine-tune coordinates visually in the Settings tab using the live overlay.*

## Retraining on Real Factory Footage
If StockGuard encounters new carton types, you can re-train the model easily.
1. Any alerts marked as "False Alarm" by admins will auto-collect in `data/hard_negatives/`.
2. Extract more frames using the included tool:
   ```bash
   python tools/extract_frames.py --video videos/raw_cctv.mp4 --out dataset/images
   ```
3. Upload `dataset/` to Google Drive and use `tools/train_colab.ipynb` to fine-tune `yolov8n.pt`. 

## Support
Check the Audit Logs in the Admin Settings for troubleshooting, and ensure the Telegram Bot token is correctly provisioned for clips.
