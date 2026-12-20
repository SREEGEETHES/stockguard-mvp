import os
import time
import shutil
import threading
import logging
import datetime
from app.db import SessionLocal, Alert
from app.config import load_config

logger = logging.getLogger(__name__)

class MaintenanceWorker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.running = True

    def run(self):
        while self.running:
            now = datetime.datetime.now()
            # Run maintenance at 3 AM
            if now.hour == 3 and now.minute < 10:
                self.perform_maintenance()
                time.sleep(3600)  # sleep an hour to prevent re-running
            else:
                time.sleep(60)

    def perform_maintenance(self):
        logger.info("Starting nightly maintenance")
        config = load_config()
        retention_days = config.get("clip_retention_days", 30)
        
        # 1. Backup DB
        db_path = "data/stockguard.db"
        backup_dir = "data/backups"
        os.makedirs(backup_dir, exist_ok=True)
        date_str = datetime.datetime.now().strftime("%Y%m%d")
        backup_path = os.path.join(backup_dir, f"stockguard_{date_str}.db")
        try:
            shutil.copy2(db_path, backup_path)
            # keep only last 7 backups
            backups = sorted([f for f in os.listdir(backup_dir) if f.startswith("stockguard_")])
            for b in backups[:-7]:
                os.remove(os.path.join(backup_dir, b))
        except Exception as e:
            logger.error(f"Backup failed: {e}")

        # 2. Cleanup old clips
        cutoff = datetime.datetime.now() - datetime.timedelta(days=retention_days)
        cutoff_iso = cutoff.isoformat()
        
        db = SessionLocal()
        try:
            old_alerts = db.query(Alert).filter(Alert.ts < cutoff_iso, Alert.clip_file != None).all()
            for a in old_alerts:
                if a.clip_file and os.path.exists(a.clip_file):
                    os.remove(a.clip_file)
                if a.thumb_file and os.path.exists(a.thumb_file):
                    os.remove(a.thumb_file)
                a.clip_file = None
                a.thumb_file = None
            db.commit()
        except Exception as e:
            logger.error(f"Cleanup failed: {e}")
        finally:
            db.close()

def start_maintenance():
    m = MaintenanceWorker()
    m.start()
    return m
