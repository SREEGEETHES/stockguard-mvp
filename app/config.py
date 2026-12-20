import yaml
import json
import threading
from app.db import SessionLocal, Setting

_lock = threading.Lock()
_cached_config = None
_last_load = 0
import time

def load_config(force=False):
    global _cached_config
    with _lock:
        if not force and _cached_config:
            return _cached_config
            
        with open('config.yaml', 'r') as f:
            conf = yaml.safe_load(f)
            
        db = SessionLocal()
        settings = db.query(Setting).all()
        for s in settings:
            try:
                val = json.loads(s.value)
                if s.key in conf and isinstance(conf[s.key], dict) and isinstance(val, dict):
                    conf[s.key].update(val)
                else:
                    conf[s.key] = val
            except Exception:
                pass
        db.close()
        _cached_config = conf
        _last_load = time.time()
        return conf

def save_setting(key, value):
    db = SessionLocal()
    s = db.query(Setting).filter(Setting.key == key).first()
    if not s:
        s = Setting(key=key)
        db.add(s)
    s.value = json.dumps(value)
    db.commit()
    db.close()
    load_config(force=True)
