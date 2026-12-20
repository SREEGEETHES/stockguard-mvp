import time
import requests
import threading
import logging
import psutil
from app.config import load_config

logger = logging.getLogger(__name__)

class HeartbeatThread(threading.Thread):
    def __init__(self, start_time: float):
        super().__init__(daemon=True)
        self.start_time = start_time
        self.running = True

    def run(self):
        while self.running:
            config = load_config()
            heartbeat_url = config.get("heartbeat_url")
            if heartbeat_url:
                uptime_sec = int(time.time() - self.start_time)
                disk_usage = psutil.disk_usage('/')
                disk_free_gb = round(disk_usage.free / (1024**3), 2)
                site_name = config.get("site_name", "StockGuard")
                cameras = config.get("cameras", {})
                
                payload = {
                    "site_name": site_name,
                    "uptime_sec": uptime_sec,
                    "disk_free_gb": disk_free_gb,
                    "cameras": len(cameras)
                }
                try:
                    requests.post(heartbeat_url, json=payload, timeout=5)
                except Exception as e:
                    logger.warning(f"Heartbeat failed: {e}")
                    
            time.sleep(60)

def start_heartbeat(start_time: float):
    t = HeartbeatThread(start_time)
    t.start()
    return t
