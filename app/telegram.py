import requests
import threading
import time
import logging
from app.config import load_config

def send_alert_async(message, clip_path=None):
    threading.Thread(target=_send_alert, args=(message, clip_path), daemon=True).start()

def _send_alert(message, clip_path):
    conf = load_config()
    tg = conf.get('telegram', {})
    token = tg.get('bot_token')
    chat_id = tg.get('chat_id')
    
    if not token or not chat_id:
        return
        
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message}
    
    for attempt in range(2):
        try:
            r = requests.post(url, json=payload, timeout=10)
            if r.status_code == 200:
                break
            elif r.status_code == 429:
                time.sleep(2)
            else:
                time.sleep(2)
        except Exception as e:
            logging.error(f"Telegram text error: {e}")
            time.sleep(2)
            
    if clip_path:
        v_url = f"https://api.telegram.org/bot{token}/sendVideo"
        for attempt in range(2):
            try:
                with open(clip_path, 'rb') as f:
                    files = {'video': f}
                    data = {'chat_id': chat_id, 'caption': message}
                    r = requests.post(v_url, data=data, files=files, timeout=30)
                    if r.status_code == 200:
                        break
                    else:
                        time.sleep(2)
            except Exception as e:
                logging.error(f"Telegram video error: {e}")
                time.sleep(2)
