import cv2
import threading
import subprocess
import os
from collections import deque
from app.config import load_config
from app.db import SessionLocal, Alert

_buffer_lock = threading.Lock()
_frame_buffer = deque()
_buffer_fps = 25  # Will be updated by engine
_clip_worker = None
_clip_queue = deque()
_clip_worker_active = False

def append_frame(frame, fps):
    global _buffer_fps
    conf = load_config()
    pre_sec = conf.get('clip', {}).get('pre_seconds', 5)
    max_len = max(1, int(pre_sec * fps))
    _buffer_fps = fps
    with _buffer_lock:
        _frame_buffer.append(frame)
        while len(_frame_buffer) > max_len:
            _frame_buffer.popleft()

def get_latest_raw_frame():
    with _buffer_lock:
        if _frame_buffer:
            return _frame_buffer[-1].copy()
        import numpy as np
        return np.zeros((480, 640, 3), dtype=np.uint8)

def trigger_clip(alert_id, trigger_frame):
    # Copy pre-frames
    with _buffer_lock:
        pre_frames = list(_frame_buffer)
    
    _clip_queue.append({
        'alert_id': alert_id,
        'trigger_frame': trigger_frame,
        'pre_frames': pre_frames,
        'post_frames': [],
        'post_needed': load_config().get('clip', {}).get('post_seconds', 5) * _buffer_fps
    })
    
    global _clip_worker_active, _clip_worker
    if not _clip_worker_active:
        _clip_worker_active = True
        _clip_worker = threading.Thread(target=_clip_processor, daemon=True)
        _clip_worker.start()

def add_post_frame(frame):
    for job in list(_clip_queue):
        if len(job['post_frames']) < job['post_needed']:
            job['post_frames'].append(frame)

def _clip_processor():
    global _clip_worker_active
    while True:
        try:
            job_to_process = None
            for job in list(_clip_queue):
                if len(job['post_frames']) >= job['post_needed']:
                    job_to_process = job
                    break
                    
            if job_to_process:
                print(f"Clip Worker: Processing job for alert {job_to_process['alert_id']}")
                _clip_queue.remove(job_to_process)
                try:
                    _process_job(job_to_process)
                    print(f"Clip Worker: Completed job for alert {job_to_process['alert_id']}")
                except Exception as e:
                    print(f"Clip Worker Error: {e}")
            else:
                import time
                time.sleep(0.5)
                if not _clip_queue:
                    _clip_worker_active = False
                    break
        except Exception as e:
            print(f"Clip Processor Error: {e}")
            import time
            time.sleep(1)

def _process_job(job):
    alert_id = job['alert_id']
    trigger_frame = job['trigger_frame']
    frames = job['pre_frames'] + job['post_frames']
    
    if not frames:
        return
        
    db = SessionLocal()
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        db.close()
        return
        
    ts = alert.ts.replace(':', '').replace('-', '').replace('T', '_')
    base_name = f"{ts}_{alert.type}"
    thumb_path = f"data/clips/{base_name}.jpg"
    raw_path = f"data/clips/{base_name}_raw.mp4"
    final_path = f"data/clips/{base_name}.mp4"
    
    cv2.imwrite(thumb_path, trigger_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    
    h, w = frames[0].shape[:2]
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(raw_path, fourcc, _buffer_fps, (w, h))
    for f in frames:
        out.write(f)
    out.release()
    
    cmd = ['ffmpeg', '-y', '-i', raw_path, '-vcodec', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', final_path]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    if os.path.exists(raw_path):
        os.remove(raw_path)
        
    alert.clip_file = f"{base_name}.mp4"
    alert.thumb_file = f"{base_name}.jpg"
    msg = alert.message
    db.commit()
    db.close()
    
    from app.telegram import send_alert_async
    send_alert_async(msg, final_path)
