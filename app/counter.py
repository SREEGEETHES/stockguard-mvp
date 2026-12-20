import time

_track_history = {}
_track_last_count_time = {}
_track_last_seen = {}

def check_line_crossing(track_id, cx, cy, line, out_side, now_ts):
    _track_last_seen[track_id] = now_ts
    
    # 2D cross product: (B.x - A.x)*(P.y - A.y) - (B.y - A.y)*(P.x - A.x)
    dx = line['x2'] - line['x1']
    dy = line['y2'] - line['y1']
    cross_prod = dx * (cy - line['y1']) - dy * (cx - line['x1'])
    
    side = 'positive' if cross_prod > 0 else 'negative'
    
    if track_id not in _track_history:
        _track_history[track_id] = {'side': side, 'frames': 1}
        return None
        
    _track_history[track_id]['frames'] += 1
    prev_side = _track_history[track_id]['side']
    _track_history[track_id]['side'] = side
    
    if prev_side != side and _track_history[track_id]['frames'] >= 3:
        L2 = dx*dx + dy*dy
        if L2 == 0: return None
        # t = dot(P-A, B-A) / L2
        t = ((cx - line['x1']) * dx + (cy - line['y1']) * dy) / L2
        
        if 0 <= t <= 1:
            if track_id in _track_last_count_time:
                if now_ts - _track_last_count_time[track_id] < 5.0:
                    return None
            _track_last_count_time[track_id] = now_ts
            return 'OUT' if side == out_side else 'IN'
    
    return None

def reset_stale_tracks(now_ts):
    stale = [tid for tid, ts in _track_last_seen.items() if now_ts - ts > 2.0]
    for tid in stale:
        _track_history.pop(tid, None)
        _track_last_count_time.pop(tid, None)
        _track_last_seen.pop(tid, None)
