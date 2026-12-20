from datetime import datetime
from app.config import load_config
from app.db import SessionLocal, Alert, Dispatch
from app.clock import now, iso_now
from app.clips import trigger_clip
from app.telegram import send_alert_async
import time
import cv2

_person_dwell = {}
_last_alert_time = {}

def is_after_hours(iso_now_str, conf):
    ah = conf.get('after_hours', {})
    start = ah.get('start', '21:00')
    end = ah.get('end', '06:00')
    
    current_time = now()
    h, m = map(int, start.split(':'))
    dt_start = current_time.replace(hour=h, minute=m, second=0, microsecond=0)
    h, m = map(int, end.split(':'))
    dt_end = current_time.replace(hour=h, minute=m, second=0, microsecond=0)
    
    if dt_start > dt_end:
        return current_time >= dt_start or current_time <= dt_end
    else:
        return dt_start <= current_time <= dt_end

def check_after_hours(cx, cy, trigger_frame):
    conf = load_config()
    ah = conf.get('after_hours', {})
    start = ah.get('start', '21:00')
    end = ah.get('end', '06:00')
    
    current_time = now()
    current_ts = current_time.timestamp()
    h, m = map(int, start.split(':'))
    dt_start = current_time.replace(hour=h, minute=m, second=0, microsecond=0)
    h, m = map(int, end.split(':'))
    dt_end = current_time.replace(hour=h, minute=m, second=0, microsecond=0)
    
    if dt_start > dt_end:
        is_active = current_time >= dt_start or current_time <= dt_end
    else:
        is_active = dt_start <= current_time <= dt_end
        
    if not is_active:
        _person_dwell.clear()
        return False
        
    zone = conf.get('restricted_zone', [])
    if not zone:
        return False
        
    import numpy as np
    pts = np.array(zone, np.int32)
    pts = pts.reshape((-1, 1, 2))
    inside = cv2.pointPolygonTest(pts, (cx, cy), False) >= 0
    
    tid = 'person_in_zone'
    if inside:
        if tid not in _person_dwell:
            _person_dwell[tid] = current_ts
        else:
            dwell_sec = conf.get('person_dwell_seconds', 3)
            if current_ts - _person_dwell[tid] >= dwell_sec:
                cooldown = conf.get('alert_cooldown_seconds', 120)
                if current_ts - _last_alert_time.get('after_hours', 0) >= cooldown:
                    _last_alert_time['after_hours'] = current_ts
                    _person_dwell.pop(tid, None)
                    _raise_alert('after_hours', 'high', f"Person detected in loading zone at {current_time.strftime('%H:%M:%S')}.", trigger_frame)
    else:
        _person_dwell.pop(tid, None)
        
    return is_active

def check_unplanned_movement(trigger_frame):
    conf = load_config()
    db = SessionLocal()
    open_d = db.query(Dispatch).filter(Dispatch.status == 'open').first()
    db.close()
    
    current_ts = now().timestamp()
    if not open_d:
        cooldown = 60
        if current_ts - _last_alert_time.get('unplanned_movement', 0) >= cooldown:
            _last_alert_time['unplanned_movement'] = current_ts
            _raise_alert('unplanned_movement', 'high', "Carton left the loading bay with no open dispatch.", trigger_frame)

def _raise_alert(type_, severity, message, trigger_frame):
    db = SessionLocal()
    alert = Alert(
        ts=iso_now(),
        type=type_,
        severity=severity,
        message=message
    )
    db.add(alert)
    db.commit()
    alert_id = alert.id
    db.close()
    
    trigger_clip(alert_id, trigger_frame)
