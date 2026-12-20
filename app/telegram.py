import requests
import threading
import time
import logging
import queue
from app.config import load_config

_tg_queue = queue.Queue()

def _tg_worker():
    while True:
        try:
            task = _tg_queue.get()
            if task is None:
                continue
            _process_tg_task(task)
        except Exception as e:
            logging.error(f"TG worker error: {e}")
            time.sleep(1)

threading.Thread(target=_tg_worker, daemon=True).start()

def send_alert_async(message, clip_path=None):
    _tg_queue.put({'message': message, 'clip_path': clip_path})

def send_document_async(doc_path, caption=None):
    _tg_queue.put({'doc_path': doc_path, 'caption': caption})

def _process_tg_task(task):
    if 'doc_path' in task:
        doc_path = task['doc_path']
        caption = task.get('caption', '')
        conf = load_config()
        tg = conf.get('telegram', {})
        token = tg.get('bot_token')
        chat_id = tg.get('chat_id')
        if not token or not chat_id:
            return
            
        url = f"https://api.telegram.org/bot{token}/sendDocument"
        try:
            with open(doc_path, 'rb') as f:
                requests.post(url, data={'chat_id': chat_id, 'caption': caption}, files={'document': f}, timeout=30)
        except Exception:
            pass
        return

    message = task['message']
    clip_path = task['clip_path']
    
    conf = load_config()
    tg = conf.get('telegram', {})
    token = tg.get('bot_token')
    chat_id = tg.get('chat_id')
    
    if not token or not chat_id:
        return
        
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message}
    
    backoff = 2
    for attempt in range(4):
        try:
            r = requests.post(url, json=payload, timeout=10)
            if r.status_code == 200:
                break
            elif r.status_code == 429:
                time.sleep(backoff)
                backoff *= 2
            else:
                time.sleep(backoff)
                backoff *= 2
        except Exception as e:
            logging.error(f"Telegram text error: {e}")
            time.sleep(backoff)
            backoff *= 2
            
    if clip_path:
        v_url = f"https://api.telegram.org/bot{token}/sendVideo"
        backoff = 2
        for attempt in range(4):
            try:
                with open(clip_path, 'rb') as f:
                    files = {'video': f}
                    data = {'chat_id': chat_id, 'caption': message}
                    r = requests.post(v_url, data=data, files=files, timeout=30)
                    if r.status_code == 200:
                        break
                    else:
                        time.sleep(backoff)
                        backoff *= 2
            except Exception as e:
                logging.error(f"Telegram video error: {e}")
                time.sleep(backoff)
                backoff *= 2


