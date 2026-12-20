import json
import time
import hmac
import hashlib
import requests
import threading
import logging
from app.db import SessionLocal, WebhookOutbox
from app.config import load_config
from app.clock import iso_now

logger = logging.getLogger(__name__)

def enqueue_webhook(event_type: str, data: dict):
    payload = json.dumps({"event": event_type, "data": data})
    db = SessionLocal()
    try:
        msg = WebhookOutbox(payload=payload, created_at=iso_now(), status="pending")
        db.add(msg)
        db.commit()
    except Exception as e:
        logger.error(f"Failed to enqueue webhook: {e}")
    finally:
        db.close()

class WebhookWorker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.running = True

    def run(self):
        while self.running:
            config = load_config()
            url = config.get("webhook_url")
            secret = config.get("webhook_secret")
            if url:
                db = SessionLocal()
                try:
                    pending = db.query(WebhookOutbox).filter(WebhookOutbox.status == "pending").order_by(WebhookOutbox.id).limit(10).all()
                    for p in pending:
                        signature = ""
                        if secret:
                            signature = hmac.new(secret.encode(), p.payload.encode(), hashlib.sha256).hexdigest()
                        headers = {"Content-Type": "application/json"}
                        if signature:
                            headers["X-Signature"] = signature
                        
                        try:
                            resp = requests.post(url, data=p.payload, headers=headers, timeout=5)
                            if resp.status_code in (200, 201, 202, 204):
                                p.status = "sent"
                            else:
                                p.retries += 1
                                if p.retries > 5:
                                    p.status = "failed"
                        except Exception as e:
                            p.retries += 1
                            if p.retries > 5:
                                p.status = "failed"
                    db.commit()
                except Exception as e:
                    logger.error(f"Webhook worker error: {e}")
                finally:
                    db.close()
            time.sleep(10)

def start_webhook_worker():
    w = WebhookWorker()
    w.start()
    return w
