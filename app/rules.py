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

def check_after_hours(camera_id, cx, cy, trigger_frame):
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
        
    tid = f'person_in_zone_{camera_id}'
    
    if not is_active:
        _person_dwell.pop(tid, None)
        return False
        
    cam_conf = next((c for c in conf.get('cameras', []) if c['id'] == camera_id), None)
    zone = cam_conf.get('restricted_zone', []) if cam_conf else conf.get('restricted_zone', [])
    if not zone:
        return False
        
    import numpy as np
    pts = np.array(zone, np.int32)
    pts = pts.reshape((-1, 1, 2))
    inside = cv2.pointPolygonTest(pts, (cx, cy), False) >= 0
    
    if inside:
        if tid not in _person_dwell:
            _person_dwell[tid] = current_ts
        else:
            dwell_sec = conf.get('person_dwell_seconds', 3)
            if current_ts - _person_dwell[tid] >= dwell_sec:
                cooldown = conf.get('alert_cooldown_seconds', 120)
                alert_key = f'after_hours_{camera_id}'
                if current_ts - _last_alert_time.get(alert_key, 0) >= cooldown:
                    _last_alert_time[alert_key] = current_ts
                    _person_dwell.pop(tid, None)
                    _raise_alert('after_hours', 'high', f"Person detected in loading zone {camera_id} at {current_time.strftime('%H:%M:%S')}.", trigger_frame, camera_id)
    else:
        _person_dwell.pop(tid, None)
        
    return is_active

def check_unplanned_movement(camera_id, trigger_frame):
    conf = load_config()
    db = SessionLocal()
    open_d = db.query(Dispatch).filter(Dispatch.status == 'open', Dispatch.camera_id == camera_id).first()
    db.close()
    
    current_ts = now().timestamp()
    if not open_d:
        cooldown = 60
        alert_key = f'unplanned_movement_{camera_id}'
        if current_ts - _last_alert_time.get(alert_key, 0) >= cooldown:
            _last_alert_time[alert_key] = current_ts
            _raise_alert('unplanned_movement', 'high', f"Carton left {camera_id} with no open dispatch.", trigger_frame, camera_id)

def _raise_alert(type_, severity, message, trigger_frame, camera_id):
    db = SessionLocal()
    alert = Alert(
        ts=iso_now(),
        type=type_,
        severity=severity,
        message=message,
        camera_id=camera_id
    )
    db.add(alert)
    db.commit()
    alert_id = alert.id
    db.close()
    
    from app.ws import broadcast_event
    broadcast_event("alert_triggered", {"id": alert_id, "type": type_, "severity": severity, "message": message, "camera_id": camera_id})
    
    if severity == "high":
        from app.webhooks import enqueue_webhook
        enqueue_webhook("alert_triggered", {"id": alert_id, "type": type_, "severity": severity, "message": message, "camera_id": camera_id})
    
    trigger_clip(alert_id, trigger_frame, camera_id)
