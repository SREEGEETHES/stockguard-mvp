import threading
import time
import datetime
import logging
from app.config import load_config
from app.reports import generate_daily_pdf
from app.telegram import send_document_async

logger = logging.getLogger(__name__)

class SchedulerThread(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.running = True
        self.last_run_date = None

    def run(self):
        from app.clock import now
        while self.running:
            config = load_config()
            report_time = config.get("daily_report_time", "21:00")
            
            # Simulated or real time
            current_time = now()
            current_date_str = current_time.strftime("%Y-%m-%d")
            current_hm = current_time.strftime("%H:%M")
            
            if current_hm == report_time and self.last_run_date != current_date_str:
                self.last_run_date = current_date_str
                try:
                    pdf_path = generate_daily_pdf(current_date_str)
                    if pdf_path:
                        send_document_async(pdf_path, caption=f"Daily Report for {current_date_str}")
                except Exception as e:
                    logger.error(f"Daily report error: {e}")
            time.sleep(10)

def start_scheduler():
    s = SchedulerThread()
    s.start()
    return s
