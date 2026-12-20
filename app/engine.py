import cv2
import threading
import time
import queue
import numpy as np
import os
from ultralytics import YOLO
from app.config import load_config
from app.db import SessionLocal, CountEvent, Dispatch, Alert
from app.clock import iso_now, now
from app.counter import check_line_crossing, reset_stale_tracks
from app.rules import check_after_hours, check_unplanned_movement, is_after_hours
from app.clips import append_frame, add_post_frame

_latest_frame = {}
_latest_frame_lock = threading.Lock()
_camera_status = {}
_fps = {}
_source_type = {}
_engine_threads = {}
_out_today = {}
_in_today = {}
_latest_plates = {}
_current_day_str = None

_db_queue = queue.Queue()
_open_dispatch_id = {}
_dispatch_lock = threading.Lock()
_flashing_boxes = {}

_inference_lock = threading.Lock()
_yolo_model = None

def get_today_str():
    return now().strftime('%Y-%m-%d')

def db_worker():
    global _open_dispatch_id, _out_today, _in_today, _current_day_str
    db = SessionLocal()
    while True:
        try:
            task = _db_queue.get()
            if task is None:
                continue
                
            task_type = task.get('type')
            
            # Reset counters at midnight
            today = get_today_str()
            if today != _current_day_str:
                _out_today.clear()
                _in_today.clear()
                # Compute them accurately from today's count_events in SQLite
                events = db.query(CountEvent).filter(CountEvent.ts.like(f"{today}%")).all()
                for e in events:
                    cam = e.camera_id
                    _out_today.setdefault(cam, 0)
                    _in_today.setdefault(cam, 0)
                    if e.direction == 'OUT':
                        _out_today[cam] += 1
                    elif e.direction == 'IN':
                        _in_today[cam] += 1
                _current_day_str = today
            
            if task_type == 'update_dispatch_cache':
                open_ds = db.query(Dispatch).filter(Dispatch.status == 'open').all()
                with _dispatch_lock:
                    _open_dispatch_id.clear()
                    for d in open_ds:
                        _open_dispatch_id[d.camera_id] = d.id
            elif task_type == 'count_event':
                cross_dir = task['direction']
                tid = task['track_id']
                iso_ts = task['iso_ts']
                camera_id = task['camera_id']
                
                open_d = db.query(Dispatch).filter(Dispatch.status == 'open', Dispatch.camera_id == camera_id).first()
                dispatch_id = open_d.id if open_d else None
                with _dispatch_lock:
                    _open_dispatch_id[camera_id] = dispatch_id
                
                evt = CountEvent(ts=iso_ts, direction=cross_dir, track_id=tid, dispatch_id=dispatch_id, camera_id=camera_id)
                db.add(evt)
                
                if cross_dir == 'OUT':
                    _out_today[camera_id] = _out_today.get(camera_id, 0) + 1
                    if open_d:
                        open_d.counted_out += 1
                        open_d.net_count = open_d.counted_out - open_d.counted_in
                    else:
                        check_unplanned_movement(camera_id, task['frame'])
                else:
                    _in_today[camera_id] = _in_today.get(camera_id, 0) + 1
                    if open_d:
                        open_d.counted_in += 1
                        open_d.net_count = open_d.counted_out - open_d.counted_in
                
                db.commit()
                from app.ws import broadcast_event
                broadcast_event("count_update", {
                    "camera_id": camera_id,
                    "direction": cross_dir,
                    "dispatch_id": dispatch_id,
                    "net_count": open_d.net_count if open_d else 0,
                    "produced_today": _out_today.get(camera_id, 0)
                })
            elif task_type == 'camera_offline':
                alert = Alert(ts=task['iso_ts'], type='camera_offline', severity='medium', message=task['message'], camera_id=task['camera_id'])
                db.add(alert)
                db.commit()
            elif task_type == 'plate_detected':
                _latest_plates[task['camera_id']] = task['plate']
        except Exception as e:
            print(f"DB worker error: {e}")
            db.rollback()

threading.Thread(target=db_worker, daemon=True).start()

def start_engine():
    global _engine_threads, _yolo_model
    _db_queue.put({'type': 'update_dispatch_cache'})
    
    conf = load_config()
    model_path = conf.get('model_path', 'models/cartons.pt')
    inference_backend = conf.get('inference_backend', 'auto')
    
    if inference_backend == 'onnx' and model_path.endswith('.pt'):
        model_path = model_path.replace('.pt', '.onnx')
    
    if _yolo_model is None:
        _yolo_model = YOLO(model_path)
        
    cameras = conf.get('cameras', [])
    for cam in cameras:
        cid = cam['id']
        if cam.get('enabled', True):
            if cid not in _engine_threads:
                t = threading.Thread(target=_camera_worker, args=(cid,), daemon=True)
                _engine_threads[cid] = t
                t.start()

def get_latest_plate(camera_id):
    return _latest_plates.get(camera_id, None)

def get_latest_frame(camera_id=None):
    with _latest_frame_lock:
        if camera_id:
            return _latest_frame.get(camera_id)
        # Default to first available active camera
        for cid, frame in _latest_frame.items():
            if frame: return frame
        return None

def get_status():
    with _dispatch_lock:
        dispatch_ids = _open_dispatch_id.copy()
    
    cameras_status = {}
    conf = load_config()
    for cam in conf.get('cameras', []):
        cid = cam['id']
        cameras_status[cid] = {
            'camera': _camera_status.get(cid, 'offline'),
            'fps': _fps.get(cid, 0),
            'source': _source_type.get(cid, 'video'),
            'out_today': _out_today.get(cid, 0),
            'in_today': _in_today.get(cid, 0),
            'dispatch_id': dispatch_ids.get(cid)
        }
        
    # Maintain backwards compatibility for single camera UI
    first_cid = conf.get('cameras', [{'id': 'cam_1'}])[0]['id']
    base_status = cameras_status.get(first_cid, {
        'camera': 'offline', 'fps': 0, 'source': 'video', 
        'out_today': 0, 'in_today': 0, 'dispatch_id': None
    }).copy()
    base_status['cameras'] = cameras_status
    return base_status

def _camera_worker(camera_id):
    global _latest_frame, _camera_status, _fps, _source_type, _flashing_boxes
    
    _flashing_boxes[camera_id] = {}
    last_camera_offline_alert_time = 0
    last_dispatch_sync = 0
    reconnect_delay = 1
    
    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
    
    while True:
        conf = load_config()
        cam_conf = next((c for c in conf.get('cameras', []) if c['id'] == camera_id), None)
        
        if not cam_conf or not cam_conf.get('enabled', True):
            _camera_status[camera_id] = 'offline'
            time.sleep(5)
            continue
            
        source = cam_conf.get('source', 'videos/demo_loading_bay.mp4')
        _source_type[camera_id] = 'rtsp' if source.startswith('rtsp') else 'video'
        
        cap = cv2.VideoCapture(source)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        if not cap.isOpened():
            _camera_status[camera_id] = 'offline'
            if time.time() - last_camera_offline_alert_time > 600:
                _db_queue.put({'type': 'camera_offline', 'iso_ts': iso_now(), 'message': f'Camera {camera_id} is offline', 'camera_id': camera_id})
                last_camera_offline_alert_time = time.time()
            time.sleep(reconnect_delay)
            reconnect_delay = min(reconnect_delay * 2, 15)
            continue
            
        reconnect_delay = 1
        _camera_status[camera_id] = 'online'
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        
        frame_time = 1.0 / fps
        last_read_time = time.time()
        
        classes_map = conf.get('class_names', {'carton': 0, 'person': 1, 'truck': 7})
        carton_cls = classes_map.get('carton', 0)
        person_cls = classes_map.get('person', 1)
        truck_cls = classes_map.get('truck', 7)
        anpr_enabled = cam_conf.get('anpr_enabled', False)

        from app.tamper import check_tamper
        
        frame_count = 0
        last_tamper_alert = 0
        
        while True:
            current_time = time.time()
            if current_time - last_dispatch_sync > 2.0:
                _db_queue.put({'type': 'update_dispatch_cache'})
                last_dispatch_sync = current_time

            conf = load_config()
            cam_conf = next((c for c in conf.get('cameras', []) if c['id'] == camera_id), None)
            if not cam_conf or not cam_conf.get('enabled', True):
                break # Exit inner loop and restart
                
            frame_skip = conf.get('frame_skip', 1)
            conf_thresh = conf.get('confidence', 0.20)
            imgsz = conf.get('image_size', 640)
            
            ok, frame = cap.read()
            if not ok:
                if conf.get('loop_video', True) and _source_type[camera_id] == 'video':
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                else:
                    _camera_status[camera_id] = 'offline'
                    if time.time() - last_camera_offline_alert_time > 600:
                        _db_queue.put({'type': 'camera_offline', 'iso_ts': iso_now(), 'message': f'Camera {camera_id} stream disconnected', 'camera_id': camera_id})
                        last_camera_offline_alert_time = time.time()
                    break
                
            current_now_ts = now().timestamp()
            current_iso_now = iso_now()
            
            frame_count += 1
            if frame_count % 30 == 0:
                is_tampered, reason = check_tamper(frame, camera_id)
                if is_tampered and (current_now_ts - last_tamper_alert > 600):
                    db = SessionLocal()
                    alert = Alert(ts=current_iso_now, type='camera_tamper', severity='high', message=reason, camera_id=camera_id)
                    db.add(alert)
                    db.commit()
                    alert_id = alert.id
                    db.close()
                    
                    from app.clips import trigger_clip
                    trigger_clip(alert_id, frame.copy(), camera_id)
                    last_tamper_alert = current_now_ts
                
            append_frame(camera_id, frame.copy(), fps)
            add_post_frame(camera_id, frame.copy())
            
            # Detection
            with _inference_lock:
                results = _yolo_model.track(frame, persist=True, tracker='bytetrack.yaml', conf=conf_thresh, imgsz=imgsz, verbose=False)
            
            annotated = frame.copy()
            
            if results[0].boxes and results[0].boxes.id is not None:
                boxes = results[0].boxes.xyxy.cpu().numpy()
                track_ids = results[0].boxes.id.cpu().numpy()
                clss = results[0].boxes.cls.cpu().numpy()
                confs = results[0].boxes.conf.cpu().numpy()
                
                for box, tid, cls, cnf in zip(boxes, track_ids, clss, confs):
                    tid = int(tid)
                    x1, y1, x2, y2 = map(int, box)
                    cx = int((x1 + x2) / 2)
                    cy = int((y1 + y2) / 2)
                    
                    if cls == carton_cls:
                        cross_dir = check_line_crossing(
                            camera_id, tid, cx, cy, 
                            cam_conf.get('counting_line'), 
                            cam_conf.get('out_side'), 
                            current_now_ts,
                            cam_conf.get('zone_warehouse'),
                            cam_conf.get('zone_truck')
                        )
                        if cross_dir:
                            _flashing_boxes[camera_id][tid] = current_now_ts
                            _db_queue.put({
                                'type': 'count_event',
                                'direction': cross_dir,
                                'track_id': tid,
                                'iso_ts': current_iso_now,
                                'frame': annotated.copy(),
                                'camera_id': camera_id
                            })
                            
                        color = (235, 99, 37) # Blue-ish for normal
                        if tid in _flashing_boxes[camera_id]:
                            if current_now_ts - _flashing_boxes[camera_id][tid] < 0.5:
                                color = (80, 200, 0) # Green for flashing
                            else:
                                del _flashing_boxes[camera_id][tid]
                                
                        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                        cv2.putText(annotated, f"carton #{tid} {cnf:.2f}", (x1, max(0, y1-10)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                            
                    elif cls == person_cls and cnf >= 0.5:
                        cv2.rectangle(annotated, (x1, y1), (x2, y2), (11, 158, 245), 2)
                        check_after_hours(camera_id, cx, cy, annotated.copy())
                    elif cls == truck_cls and anpr_enabled and cnf >= 0.5:
                        cv2.rectangle(annotated, (x1, y1), (x2, y2), (255, 0, 0), 2)
                        cv2.putText(annotated, f"truck #{tid}", (x1, max(0, y1-10)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,0,0), 2)
                        
                        from app.anpr import extract_plate
                        plate = extract_plate(frame, [x1, y1, x2, y2])
                        if plate:
                            from app.ws import broadcast_event
                            _db_queue.put({'type': 'plate_detected', 'plate': plate, 'camera_id': camera_id})
                            broadcast_event('plate_detected', {'plate': plate, 'camera_id': camera_id})
            
            reset_stale_tracks(current_now_ts)
            
            # Draw Overlays
            overlay = annotated.copy()
            
            # Warehouse and Truck zones translucent overlay
            zw = cam_conf.get('zone_warehouse')
            zt = cam_conf.get('zone_truck')
            if zw:
                pts = np.array(zw, np.int32).reshape((-1, 1, 2))
                cv2.fillPoly(overlay, [pts], color=(255, 0, 0)) # Blue
                cv2.polylines(overlay, [pts], isClosed=True, color=(255, 0, 0), thickness=2)
            if zt:
                pts = np.array(zt, np.int32).reshape((-1, 1, 2))
                cv2.fillPoly(overlay, [pts], color=(0, 255, 0)) # Green
                cv2.polylines(overlay, [pts], isClosed=True, color=(0, 255, 0), thickness=2)
            cv2.addWeighted(overlay, 0.2, annotated, 0.8, 0, annotated)
            
            overlay = annotated.copy()

            # Restricted zone translucent overlay
            if is_after_hours(current_iso_now, conf):
                zone = cam_conf.get('restricted_zone')
                if zone:
                    pts = np.array(zone, np.int32)
                    pts = pts.reshape((-1, 1, 2))
                    cv2.polylines(overlay, [pts], isClosed=True, color=(0, 0, 255), thickness=2)
                    cv2.fillPoly(overlay, [pts], color=(0, 0, 255))
                    cv2.addWeighted(overlay, 0.2, annotated, 0.8, 0, annotated)

            line = cam_conf.get('counting_line')
            if line:
                cv2.line(annotated, (line['x1'], line['y1']), (line['x2'], line['y2']), (80, 200, 0), 3)
                mid_x = (line['x1'] + line['x2']) // 2
                mid_y = (line['y1'] + line['y2']) // 2
                off_y = -20 if cam_conf.get('out_side') == 'positive' else 20
                cv2.putText(annotated, "OUT SIDE", (mid_x, mid_y + off_y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (80, 200, 0), 2)
                
            # UI overlays with translucent backgrounds
            overlay2 = annotated.copy()
            out_c = _out_today.get(camera_id, 0)
            in_c = _in_today.get(camera_id, 0)
            overlay_txt = f"OUT {out_c}   IN {in_c}"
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
                _latest_frame[camera_id] = buffer.tobytes()
                
            _fps[camera_id] = int(fps)
            
            # Pace loop for video files
            if _source_type[camera_id] == 'video':
                elapsed = time.time() - last_read_time
                sleep_time = frame_time - elapsed
                if sleep_time > 0:
                    time.sleep(sleep_time)
            last_read_time = time.time()
