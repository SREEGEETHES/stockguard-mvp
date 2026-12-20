import cv2
import threading
import time
import queue
import numpy as np
from ultralytics import YOLO
from app.config import load_config
from app.db import SessionLocal, CountEvent, Dispatch, Alert
from app.clock import iso_now, now
from app.counter import check_line_crossing, reset_stale_tracks
from app.rules import check_after_hours, check_unplanned_movement, is_after_hours
from app.clips import append_frame, add_post_frame

_latest_frame = None
_latest_frame_lock = threading.Lock()
_camera_status = 'offline'
_fps = 0
_source_type = 'video'
_engine_thread = None
_out_today = 0
_in_today = 0

_db_queue = queue.Queue()
_open_dispatch_id = None
_dispatch_lock = threading.Lock()
_flashing_boxes = {}

def db_worker():
    global _open_dispatch_id, _out_today, _in_today
    db = SessionLocal()
    while True:
        try:
            task = _db_queue.get()
            if task is None:
                continue
            
            task_type = task.get('type')
            
            if task_type == 'update_dispatch_cache':
                open_d = db.query(Dispatch).filter(Dispatch.status == 'open').first()
                with _dispatch_lock:
                    _open_dispatch_id = open_d.id if open_d else None
            elif task_type == 'count_event':
                cross_dir = task['direction']
                tid = task['track_id']
                iso_ts = task['iso_ts']
                
                open_d = db.query(Dispatch).filter(Dispatch.status == 'open').first()
                dispatch_id = open_d.id if open_d else None
                with _dispatch_lock:
                    _open_dispatch_id = dispatch_id
                
                evt = CountEvent(ts=iso_ts, direction=cross_dir, track_id=tid, dispatch_id=dispatch_id)
                db.add(evt)
                
                if cross_dir == 'OUT':
                    if open_d:
                        open_d.counted_out += 1
                        open_d.net_count = open_d.counted_out - open_d.counted_in
                    else:
                        check_unplanned_movement(task['frame'])
                else:
                    if open_d:
                        open_d.counted_in += 1
                        open_d.net_count = open_d.counted_out - open_d.counted_in
                
                db.commit()
            elif task_type == 'camera_offline':
                alert = Alert(ts=task['iso_ts'], type='camera_offline', severity='medium', message=task['message'])
                db.add(alert)
                db.commit()
        except Exception as e:
            print(f"DB worker error: {e}")
            db.rollback()

threading.Thread(target=db_worker, daemon=True).start()

def start_engine():
    global _engine_thread
    if not _engine_thread:
        _db_queue.put({'type': 'update_dispatch_cache'})
        _engine_thread = threading.Thread(target=_loop, daemon=True)
        _engine_thread.start()

def get_latest_frame():
    with _latest_frame_lock:
        return _latest_frame

def get_status():
    with _dispatch_lock:
        dispatch_id = _open_dispatch_id
    return {
        'camera': _camera_status,
        'fps': _fps,
        'source': _source_type,
        'out_today': _out_today,
        'in_today': _in_today,
        'dispatch_id': dispatch_id
    }

def _loop():
    global _latest_frame, _camera_status, _fps, _source_type, _out_today, _in_today, _flashing_boxes
    
    last_camera_offline_alert_time = 0
    model = None
    last_dispatch_sync = 0
    
    while True:
        conf = load_config()
        source = conf.get('source', 'videos/demo_loading_bay.mp4')
        model_path = conf.get('model_path', 'yolov8n.pt')
        
        _source_type = 'rtsp' if source.startswith('rtsp') else 'video'
        
        if model is None:
            model = YOLO(model_path)
            
        cap = cv2.VideoCapture(source)
        
        if not cap.isOpened():
            _camera_status = 'offline'
            if time.time() - last_camera_offline_alert_time > 600:
                _db_queue.put({'type': 'camera_offline', 'iso_ts': iso_now(), 'message': 'Camera is offline'})
                last_camera_offline_alert_time = time.time()
            time.sleep(2)
            continue
            
        _camera_status = 'online'
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        
        frame_time = 1.0 / fps
        last_read_time = time.time()
        
        classes_map = conf.get('class_names', {'carton': 0, 'person': 1})
        carton_cls = classes_map.get('carton', 0)
        person_cls = classes_map.get('person', 1)

        while True:
            current_time = time.time()
            if current_time - last_dispatch_sync > 2.0:
                _db_queue.put({'type': 'update_dispatch_cache'})
                last_dispatch_sync = current_time

            conf = load_config()
            frame_skip = conf.get('frame_skip', 1)
            conf_thresh = conf.get('confidence', 0.20)
            imgsz = conf.get('image_size', 640)
            
            ok, frame = cap.read()
            if not ok:
                if conf.get('loop_video', True) and _source_type == 'video':
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                else:
                    _camera_status = 'offline'
                    if time.time() - last_camera_offline_alert_time > 600:
                        _db_queue.put({'type': 'camera_offline', 'iso_ts': iso_now(), 'message': 'Camera stream disconnected'})
                        last_camera_offline_alert_time = time.time()
                    break
                
            append_frame(frame.copy(), fps)
            add_post_frame(frame.copy())
            
            # Detection
            results = model.track(frame, persist=True, tracker='bytetrack.yaml', conf=conf_thresh, imgsz=imgsz, verbose=False)
            
            annotated = frame.copy()
            current_tracks = []
            
            current_now_ts = now().timestamp()
            current_iso_now = iso_now()
            
            if results[0].boxes and results[0].boxes.id is not None:
                boxes = results[0].boxes.xyxy.cpu().numpy()
                track_ids = results[0].boxes.id.cpu().numpy()
                clss = results[0].boxes.cls.cpu().numpy()
                confs = results[0].boxes.conf.cpu().numpy()
                
                for box, tid, cls, cnf in zip(boxes, track_ids, clss, confs):
                    tid = int(tid)
                    current_tracks.append(tid)
                    x1, y1, x2, y2 = map(int, box)
                    cx = int((x1 + x2) / 2)
                    cy = int((y1 + y2) / 2)
                    
                    if cls == carton_cls:
                        cross_dir = check_line_crossing(tid, cx, cy, conf.get('counting_line'), conf.get('out_side'), current_now_ts)
                        if cross_dir:
                            _flashing_boxes[tid] = current_now_ts
                            if cross_dir == 'OUT':
                                _out_today += 1
                            else:
                                _in_today += 1
                                
                            _db_queue.put({
                                'type': 'count_event',
                                'direction': cross_dir,
                                'track_id': tid,
                                'iso_ts': current_iso_now,
                                'frame': annotated.copy()
                            })
                            
                        color = (235, 99, 37) # Blue-ish for normal
                        if tid in _flashing_boxes:
                            if current_now_ts - _flashing_boxes[tid] < 0.5:
                                color = (80, 200, 0) # Green for flashing
                            else:
                                del _flashing_boxes[tid]
                                
                        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                        cv2.putText(annotated, f"carton #{tid} {cnf:.2f}", (x1, max(0, y1-10)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                            
                    elif cls == person_cls and cnf >= 0.5:
                        cv2.rectangle(annotated, (x1, y1), (x2, y2), (11, 158, 245), 2)
                        check_after_hours(cx, cy, annotated.copy())
            
            reset_stale_tracks(current_now_ts)
            
            # Draw Overlays
            overlay = annotated.copy()
            
            # Restricted zone translucent overlay
            if is_after_hours(current_iso_now, conf):
                zone = conf.get('restricted_zone')
                if zone:
                    pts = np.array(zone, np.int32)
                    pts = pts.reshape((-1, 1, 2))
                    cv2.polylines(overlay, [pts], isClosed=True, color=(0, 0, 255), thickness=2)
                    cv2.fillPoly(overlay, [pts], color=(0, 0, 255))
                    cv2.addWeighted(overlay, 0.2, annotated, 0.8, 0, annotated)

            line = conf.get('counting_line')
            if line:
                cv2.line(annotated, (line['x1'], line['y1']), (line['x2'], line['y2']), (80, 200, 0), 3)
                mid_x = (line['x1'] + line['x2']) // 2
                mid_y = (line['y1'] + line['y2']) // 2
                off_y = -20 if conf.get('out_side') == 'positive' else 20
                cv2.putText(annotated, "OUT SIDE", (mid_x, mid_y + off_y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (80, 200, 0), 2)
                
            # UI overlays with translucent backgrounds
            overlay2 = annotated.copy()
            overlay_txt = f"OUT {_out_today}   IN {_in_today}"
            cv2.rectangle(overlay2, (10, 10), (250, 50), (0, 0, 0), -1)
            
            clock_txt = now().strftime('%Y-%m-%d %H:%M:%S')
            cv2.rectangle(overlay2, (10, annotated.shape[0]-40), (250, annotated.shape[0]-10), (0,0,0), -1)
            
            cv2.addWeighted(overlay2, 0.5, annotated, 0.5, 0, annotated)
            
            cv2.putText(annotated, overlay_txt, (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
            cv2.putText(annotated, clock_txt, (20, annotated.shape[0]-20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 1)
            
            # Encode for stream
            annotated = cv2.resize(annotated, (960, 540))
            _, buffer = cv2.imencode('.jpg', annotated, [cv2.IMWRITE_JPEG_QUALITY, 70])
            with _latest_frame_lock:
                _latest_frame = buffer.tobytes()
                
            _fps = int(fps)
            
            # Pace loop for video files
            if _source_type == 'video':
                elapsed = time.time() - last_read_time
                sleep_time = frame_time - elapsed
                if sleep_time > 0:
                    time.sleep(sleep_time)
            last_read_time = time.time()
