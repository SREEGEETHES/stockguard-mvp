import time

_track_history = {}
_track_last_count_time = {}
_track_last_seen = {}

def check_line_crossing(camera_id, track_id, cx, cy, line, out_side, now_ts):
    key = (camera_id, track_id)
    _track_last_seen[key] = now_ts
    
    # 2D cross product: (B.x - A.x)*(P.y - A.y) - (B.y - A.y)*(P.x - A.x)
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
        # t = dot(P-A, B-A) / L2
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
