from fastapi import FastAPI, Request, HTTPException, Form
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, Literal
from pydantic import BaseModel
import asyncio
from datetime import datetime

from app.db import init_db, SessionLocal, Dispatch, CountEvent, Alert, Setting
from app.config import load_config, save_setting
from app.engine import start_engine, get_latest_frame, get_status
from app.clock import now, iso_now
from app.rules import _raise_alert

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup_event():
    init_db()
    load_config()
    start_engine()

def frame_generator():
    import time
    import cv2
    import numpy as np
    
    # Create a blank placeholder frame
    blank_frame = np.zeros((540, 960, 3), dtype=np.uint8)
    cv2.putText(blank_frame, "Waiting for video stream...", (300, 270), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    _, blank_buffer = cv2.imencode('.jpg', blank_frame)
    blank_bytes = blank_buffer.tobytes()

    while True:
        frame = get_latest_frame()
        if frame:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        else:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + blank_bytes + b'\r\n')
        time.sleep(0.04)

@app.get("/")
def index():
    return FileResponse('app/static/index.html')

app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/api/status")
def api_status():
    status = get_status()
    conf = load_config()
    db = SessionLocal()
    
    open_d = db.query(Dispatch).filter(Dispatch.status == 'open').first()
    unreviewed = db.query(Alert).filter(Alert.reviewed == False).count()
    
    demo_active = conf.get('demo_clock', {}).get('enabled', False)
    
    # Check after hours active
    ah = conf.get('after_hours', {})
    start = ah.get('start', '21:00')
    end = ah.get('end', '06:00')
    current_time = now()
    h, m = map(int, start.split(':'))
    dt_start = current_time.replace(hour=h, minute=m, second=0, microsecond=0)
    h, m = map(int, end.split(':'))
    dt_end = current_time.replace(hour=h, minute=m, second=0, microsecond=0)
    if dt_start > dt_end:
        ah_active = current_time >= dt_start or current_time <= dt_end
    else:
        ah_active = dt_start <= current_time <= dt_end
        
    db.close()
    
    return {
        "camera": status['camera'],
        "fps": status['fps'],
        "source": status['source'],
        "now": iso_now(),
        "demo_clock_active": demo_active,
        "after_hours_active": ah_active,
        "open_dispatch": {
            "id": open_d.id,
            "truck_no": open_d.truck_no,
            "invoice_qty": open_d.invoice_qty,
            "counted_out": open_d.counted_out,
            "counted_in": open_d.counted_in,
            "net_count": open_d.net_count
        } if open_d else None,
        "out_total_today": status['out_today'],
        "in_total_today": status['in_today'],
        "unreviewed_alerts": unreviewed
    }

@app.get("/api/stream")
def api_stream():
    return StreamingResponse(frame_generator(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.get("/api/snapshot")
def api_snapshot():
    frame = get_latest_frame()
    if not frame:
        raise HTTPException(status_code=503, detail="No frame available")
    return StreamingResponse(iter([frame]), media_type="image/jpeg")

@app.get("/api/summary/today")
def api_summary_today():
    db = SessionLocal()
    closed = db.query(Dispatch).filter(Dispatch.status == 'closed').all()
    alerts_today = db.query(Alert).count() # approx today
    
    dispatched = sum(d.net_count for d in closed)
    invoice = sum(d.invoice_qty for d in closed)
    mismatch = dispatched - invoice
    db.close()
    
    return {
        "dispatched_today": dispatched,
        "invoice_today": invoice,
        "mismatch_today": mismatch,
        "alerts_today": alerts_today
    }

@app.get("/api/dispatches")
def get_dispatches(limit: int = 50):
    db = SessionLocal()
    res = db.query(Dispatch).order_by(Dispatch.id.desc()).limit(limit).all()
    data = []
    for d in res:
        data.append({
            "id": d.id, "truck_no": d.truck_no, "invoice_qty": d.invoice_qty,
            "status": d.status, "started_at": d.started_at, "closed_at": d.closed_at,
            "counted_out": d.counted_out, "counted_in": d.counted_in,
            "net_count": d.net_count, "diff": d.diff, "result": d.result
        })
    db.close()
    return data

class DispatchStartReq(BaseModel):
    truck_no: str
    invoice_qty: int

@app.post("/api/dispatches")
def start_dispatch(req: DispatchStartReq):
    if not (1 <= req.invoice_qty <= 100000):
        raise HTTPException(status_code=400, detail="Invalid qty")
    truck_no = req.truck_no.upper().replace(" ", "")
    
    db = SessionLocal()
    open_d = db.query(Dispatch).filter(Dispatch.status == 'open').first()
    if open_d:
        db.close()
        raise HTTPException(status_code=409, detail="Dispatch already open")
        
    d = Dispatch(truck_no=truck_no, invoice_qty=req.invoice_qty, status='open', started_at=iso_now())
    db.add(d)
    try:
        db.commit()
        db.refresh(d)
        res = d.id
    except Exception as e:
        db.rollback()
        db.close()
        raise HTTPException(status_code=409, detail="Dispatch already open")
    db.close()
    return {"id": res}

@app.post("/api/dispatches/{id}/close")
def close_dispatch(id: int):
    db = SessionLocal()
    d = db.query(Dispatch).filter(Dispatch.id == id).first()
    if not d or d.status != 'open':
        db.close()
        raise HTTPException(status_code=404, detail="Not found or not open")
        
    d.status = 'closed'
    d.closed_at = iso_now()
    d.net_count = d.counted_out - d.counted_in
    d.diff = d.net_count - d.invoice_qty
    
    conf = load_config()
    tol = conf.get('mismatch_tolerance', 0)
    
    if abs(d.diff) <= tol:
        d.result = 'matched'
    else:
        d.result = 'excess' if d.diff > 0 else 'short'
        
    if d.result != 'matched':
        msg = f"Truck {d.truck_no}: camera counted {d.net_count}, invoice {d.invoice_qty} ({d.result} {d.diff:+d})."
        alert = Alert(ts=iso_now(), type='mismatch', severity='medium', message=msg, dispatch_id=d.id)
        db.add(alert)
        db.commit()
        from app.clips import trigger_clip, get_latest_raw_frame
        trigger_clip(alert.id, get_latest_raw_frame())
    else:
        db.commit()
    
    res = {
        "id": d.id, "diff": d.diff, "result": d.result,
        "net_count": d.net_count, "invoice_qty": d.invoice_qty
    }
    db.close()
    return res

@app.get("/api/alerts")
def get_alerts(filter: str = 'all'):
    db = SessionLocal()
    q = db.query(Alert).order_by(Alert.id.desc())
    if filter == 'unreviewed':
        q = q.filter(Alert.reviewed == False)
    elif filter != 'all':
        q = q.filter(Alert.type == filter)
        
    res = q.limit(50).all()
    data = []
    for a in res:
        data.append({
            "id": a.id, "ts": a.ts, "type": a.type, "severity": a.severity,
            "message": a.message, "clip_file": a.clip_file, "thumb_file": a.thumb_file,
            "reviewed": a.reviewed, "review_label": a.review_label, "dispatch_id": a.dispatch_id
        })
    db.close()
    return data

class ReviewReq(BaseModel):
    label: Literal["real", "false_alarm"]

@app.post("/api/alerts/{id}/review")
def review_alert(id: int, req: ReviewReq):
    db = SessionLocal()
    a = db.query(Alert).filter(Alert.id == id).first()
    if a:
        a.reviewed = True
        a.review_label = req.label
        db.commit()
    db.close()
    return {"status": "ok"}

@app.get("/clips/{file}")
def get_clip(file: str):
    import os
    path = f"data/clips/{file}"
    if not os.path.exists(path):
        raise HTTPException(404)
    return FileResponse(path)

@app.get("/api/settings")
def get_settings():
    return load_config()

@app.put("/api/settings")
def update_settings(req: dict):
    for k, v in req.items():
        save_setting(k, v)
    from app.clock import reset_clock
    reset_clock()
    return {"status": "ok"}

@app.post("/api/telegram/test")
def test_telegram():
    from app.telegram import _send_alert
    conf = load_config()
    if not conf.get('telegram', {}).get('bot_token'):
        return {"error": "Missing token"}
    try:
        _send_alert("Test message from StockGuard UI", None)
        return {"status": "ok"}
    except Exception as e:
        return {"error": str(e)}

