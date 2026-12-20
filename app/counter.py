import time
import cv2
import numpy as np

_track_history = {}
_track_last_count_time = {}
_track_last_seen = {}

_track_zone_history = {}

def check_line_crossing(camera_id, track_id, cx, cy, line, out_side, now_ts, zone_warehouse=None, zone_truck=None):
    key = (camera_id, track_id)
    _track_last_seen[key] = now_ts
    
    # Two-Zone Logic
    if zone_warehouse is not None and zone_truck is not None:
        pt = (float(cx), float(cy))
        in_warehouse = cv2.pointPolygonTest(np.array(zone_warehouse, dtype=np.int32), pt, False) >= 0
        in_truck = cv2.pointPolygonTest(np.array(zone_truck, dtype=np.int32), pt, False) >= 0
        
        current_zone = None
        if in_warehouse:
            current_zone = 'WAREHOUSE'
        elif in_truck:
            current_zone = 'TRUCK'
            
        if key not in _track_zone_history:
            _track_zone_history[key] = current_zone
            return None
            
        last_zone = _track_zone_history[key]
        
        if current_zone is not None and current_zone != last_zone:
            _track_zone_history[key] = current_zone
            if last_zone == 'WAREHOUSE' and current_zone == 'TRUCK':
                return 'OUT'
            elif last_zone == 'TRUCK' and current_zone == 'WAREHOUSE':
                return 'IN'
        return None

    # Fallback to Line Logic
    dx = line['x2'] - line['x1']
    dy = line['y2'] - line['y1']
    cross_prod = dx * (cy - line['y1']) - dy * (cx - line['x1'])
    
    side = 'positive' if cross_prod > 0 else 'negative'
    
    if key not in _track_history:
        _track_history[key] = {'side': side, 'frames': 1}
        return None
        
    _track_history[key]['frames'] += 1
    prev_side = _track_history[key]['side']
    _track_history[key]['side'] = side
    
    if prev_side != side and _track_history[key]['frames'] >= 3:
        L2 = dx*dx + dy*dy
        if L2 == 0: return None
        t = ((cx - line['x1']) * dx + (cy - line['y1']) * dy) / L2
        
        if 0 <= t <= 1:
            if key in _track_last_count_time:
                if now_ts - _track_last_count_time[key] < 5.0:
                    return None
            _track_last_count_time[key] = now_ts
            return 'OUT' if side == out_side else 'IN'
    
    return None

def reset_stale_tracks(now_ts):
    stale = [k for k, ts in _track_last_seen.items() if now_ts - ts > 2.0]
    for k in stale:
        _track_history.pop(k, None)
        _track_last_count_time.pop(k, None)
        _track_last_seen.pop(k, None)
        _track_zone_history.pop(k, None)
