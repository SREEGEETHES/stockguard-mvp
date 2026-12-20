# StockGuard

StockGuard is an AI dispatch counter and theft alert system.

## Setup
1. Create a virtual environment: `python -m venv .venv`
2. Activate it: `. .venv/bin/activate` (or `.\.venv\Scripts\activate` on Windows)
3. Install dependencies: `pip install -r requirements.txt`
4. Run the app: `python run.py`
5. Open `http://localhost:8000` in your browser.

## Swapping the video for RTSP
Edit `config.yaml` or use the Settings UI to change the `source` to your RTSP URL.

## Retraining the model
Use `tools/train_colab.ipynb` (or similar) on Google Colab to fine-tune a YOLOv8 model, then place it in `models/cartons.pt`.

## Known limitations
- Single camera only.
- No roles/login implemented.
