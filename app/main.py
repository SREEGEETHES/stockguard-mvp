from fastapi import FastAPI, Request, HTTPException, Form, Depends
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel
import asyncio
from datetime import datetime

from app.db import init_db, SessionLocal, Dispatch, CountEvent, Alert, Setting
from app.config import load_config, save_setting
from app.engine import start_engine, get_latest_frame, get_status
from app.clock import now, iso_now
from app.rules import _raise_alert
from app.auth import router as auth_router, require_admin, get_current_role, log_audit
from app.ws import router as ws_router

app = FastAPI()

app.include_router(auth_router, prefix="/api")
app.include_router(ws_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.heartbeat import start_heartbeat
from app.webhooks import start_webhook_worker
from app.maintenance import start_maintenance
from app.scheduler import start_scheduler
import time

@app.on_event("startup")
def startup_event():
    init_db()
    load_config()
    start_engine()
    start_heartbeat(time.time())
    start_webhook_worker()
    start_maintenance()
    start_scheduler()

def frame_generator(camera_id=None):
    import time
    import cv2
    import numpy as np
    
    # Create a blank placeholder frame
    blank_frame = np.zeros((540, 960, 3), dtype=np.uint8)
    cv2.putText(blank_frame, "Waiting for video stream...", (300, 270), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    _, blank_buffer = cv2.imencode('.jpg', blank_frame)
    blank_bytes = blank_buffer.tobytes()

    while True:
        frame = get_latest_frame(camera_id)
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
def api_status(role: str = Depends(get_current_role)):
    status = get_status()
    conf = load_config()
    db = SessionLocal()
    
    open_ds = db.query(Dispatch).filter(Dispatch.status == 'open').all()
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
    
    status['now'] = iso_now()
    status['demo_clock_active'] = demo_active
    status['after_hours_active'] = ah_active
    
    status['open_dispatches'] = {}
    for d in open_ds:
        status['open_dispatches'][d.camera_id] = {
            "id": d.id,
            "truck_no": d.truck_no,
            "invoice_qty": d.invoice_qty,
            "counted_out": d.counted_out,
            "counted_in": d.counted_in,
            "net_count": d.net_count,
            "camera_id": d.camera_id
        }
        
    # backwards compatibility
    open_d = open_ds[0] if open_ds else None
    if open_d:
        status['open_dispatch'] = status['open_dispatches'][open_d.camera_id]
    else:
        status['open_dispatch'] = None
        
    status['unreviewed_alerts'] = unreviewed
    return status

@app.get("/api/stream")
def api_stream():
    return StreamingResponse(frame_generator(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.get("/api/stream/{camera_id}")
def api_stream_camera(camera_id: str):
    return StreamingResponse(frame_generator(camera_id), media_type="multipart/x-mixed-replace; boundary=frame")

@app.get("/api/snapshot")
def api_snapshot():
    frame = get_latest_frame()
    if not frame:
        raise HTTPException(status_code=503, detail="No frame available")
    return StreamingResponse(iter([frame]), media_type="image/jpeg")

@app.get("/api/snapshot/{camera_id}")
def api_snapshot_camera(camera_id: str):
    frame = get_latest_frame(camera_id)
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
    mismatch = sum(d.diff for d in closed if d.result != 'matched')
    db.close()
    
    return {
        "dispatched_today": dispatched,
        "invoice_today": invoice,
        "mismatch_today": mismatch,
        "alerts_today": alerts_today
    }

@app.get("/api/dispatches")
def get_dispatches(limit: int = 50, role: str = Depends(get_current_role)):
    db = SessionLocal()
    res = db.query(Dispatch).order_by(Dispatch.id.desc()).limit(limit).all()
    data = []
    for d in res:
        data.append({
            "id": d.id, "truck_no": d.truck_no, "invoice_qty": d.invoice_qty,
            "status": d.status, "started_at": d.started_at, "closed_at": d.closed_at,
            "counted_out": d.counted_out, "counted_in": d.counted_in,
            "net_count": d.net_count, "diff": d.diff, "result": d.result,
            "camera_id": d.camera_id
        })
    db.close()
    return data

class DispatchStartReq(BaseModel):
    truck_no: str
    invoice_qty: int
    camera_id: str = 'cam_1'

@app.post("/api/dispatches")
def start_dispatch(req: DispatchStartReq, role: str = Depends(get_current_role)):
    if not (1 <= req.invoice_qty <= 100000):
        raise HTTPException(status_code=400, detail="Invalid qty")
    truck_no = req.truck_no.upper().replace(" ", "")
    
    db = SessionLocal()
    open_d = db.query(Dispatch).filter(Dispatch.status == 'open', Dispatch.camera_id == req.camera_id).first()
    if open_d:
        db.close()
        raise HTTPException(status_code=409, detail=f"Dispatch already open for camera {req.camera_id}")
        
    d = Dispatch(truck_no=truck_no, invoice_qty=req.invoice_qty, status='open', started_at=iso_now(), camera_id=req.camera_id)
    db.add(d)
    try:
        db.commit()
        db.refresh(d)
        res = d.id
        log_audit(role, "start_dispatch", f"Dispatch {res}", f"Truck {truck_no}")
    except Exception as e:
        db.rollback()
        db.close()
        raise HTTPException(status_code=409, detail=f"Dispatch already open for camera {req.camera_id}")
    db.close()
    return {"id": res}

@app.post("/api/dispatches/{id}/close")
def close_dispatch(id: int, role: str = Depends(get_current_role)):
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
        alert = Alert(ts=iso_now(), type='mismatch', severity='medium', message=msg, dispatch_id=d.id, camera_id=d.camera_id)
        db.add(alert)
        db.commit()
        from app.clips import trigger_clip, get_latest_raw_frame
        trigger_clip(alert.id, get_latest_raw_frame(d.camera_id), d.camera_id)
    else:
        db.commit()
    
    res = {
        "id": d.id, "diff": d.diff, "result": d.result,
        "net_count": d.net_count, "invoice_qty": d.invoice_qty
    }
    log_audit(role, "close_dispatch", f"Dispatch {d.id}", f"Result {d.result}, Net {d.net_count}")
    db.close()
    return res

@app.get("/api/alerts")
def get_alerts(filter: str = 'all', role: str = Depends(get_current_role)):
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
            "reviewed": a.reviewed, "review_label": a.review_label, "dispatch_id": a.dispatch_id,
            "camera_id": a.camera_id
        })
    db.close()
    return data

class ReviewReq(BaseModel):
    label: Literal["real", "false_alarm"]

@app.post("/api/alerts/{id}/review")
def review_alert(id: int, req: ReviewReq, role: str = Depends(require_admin)):
    db = SessionLocal()
    a = db.query(Alert).filter(Alert.id == id).first()
    if a:
        a.reviewed = True
        a.review_label = req.label
        
        # Hard-Negative Collector
        if req.label == "false_alarm" and a.thumb_file:
            import os
            import json
            import shutil
            
            os.makedirs("data/hard_negatives", exist_ok=True)
            src_path = f"data/clips/{a.thumb_file}"
            if os.path.exists(src_path):
                dst_path = f"data/hard_negatives/{a.thumb_file}"
                shutil.copy(src_path, dst_path)
                
                meta = {
                    "alert_id": a.id,
                    "type": a.type,
                    "ts": a.ts,
                    "camera_id": a.camera_id
                }
                with open(f"data/hard_negatives/{a.thumb_file}.json", "w") as f:
                    json.dump(meta, f)
                    
        log_audit(role, "review_alert", f"Alert {id}", f"Label: {req.label}")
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

class TelegramSettings(BaseModel):
    bot_token: str
    chat_id: str

class DemoClockSettings(BaseModel):
    enabled: bool
    time: str

class AfterHoursSettings(BaseModel):
    start: str
    end: str

class CameraLine(BaseModel):
    x1: int
    y1: int
    x2: int
    y2: int

class CameraSettings(BaseModel):
    id: str
    name: str
    source: str
    enabled: bool
    counting_line: CameraLine
    out_side: Literal['positive', 'negative']
    restricted_zone: List[List[int]]
    zone_warehouse: Optional[List[List[int]]] = None
    zone_truck: Optional[List[List[int]]] = None

class ClipSettings(BaseModel):
    pre_seconds: int
    post_seconds: int

class SettingsUpdateReq(BaseModel):
    factory_name: Optional[str] = None
    telegram: Optional[TelegramSettings] = None
    demo_clock: Optional[DemoClockSettings] = None
    after_hours: Optional[AfterHoursSettings] = None
    cameras: Optional[List[CameraSettings]] = None
    mismatch_tolerance: Optional[int] = None
    person_dwell_seconds: Optional[int] = None
    alert_cooldown_seconds: Optional[int] = None
    clip: Optional[ClipSettings] = None

@app.get("/api/settings")
def get_settings(role: str = Depends(require_admin)):
    return load_config()

@app.put("/api/settings")
def update_settings(req: SettingsUpdateReq, role: str = Depends(require_admin)):
    update_data = req.model_dump(exclude_unset=True)
    if 'mismatch_tolerance' in update_data and update_data['mismatch_tolerance'] < 0:
        raise HTTPException(status_code=422, detail="Negative tolerance not allowed")
    
    for k, v in update_data.items():
        save_setting(k, v)
    from app.clock import reset_clock
    reset_clock()
    log_audit(role, "update_settings", "Settings", "Settings updated")
    return {"status": "ok"}

@app.post("/api/telegram/test")
def test_telegram(role: str = Depends(require_admin)):
    from app.telegram import send_alert_async
    conf = load_config()
    if not conf.get('telegram', {}).get('bot_token'):
        return {"error": "Missing token"}
    try:
        send_alert_async("Test message from StockGuard UI", None)
        return {"status": "ok"}
    except Exception as e:
        return {"error": str(e)}

from app.db import AuditLog

@app.get("/api/audit-logs")
def get_audit_logs(limit: int = 100, role: str = Depends(require_admin)):
    db = SessionLocal()
    logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    res = [{"id": l.id, "ts": l.ts, "role": l.role, "action": l.action, "target": l.target, "details": l.details} for l in logs]
    db.close()
    return res

@app.post("/api/cameras/{camera_id}/reset-reference")
def reset_camera_reference(camera_id: str, role: str = Depends(require_admin)):
    import os
    path = f"data/ref_{camera_id}.jpg"
    if os.path.exists(path):
        os.remove(path)
    log_audit(role, "reset_reference", f"Camera {camera_id}")
    return {"status": "ok"}

@app.get("/api/dispatches/export")
def export_dispatches(format: str = 'csv', role: str = Depends(require_admin)):
    import io
    import csv
    db = SessionLocal()
    dispatches = db.query(Dispatch).order_by(Dispatch.id.desc()).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Truck No", "Invoice Qty", "Status", "Started At", "Closed At", "Counted Out", "Counted In", "Net Count", "Diff", "Result", "Camera ID"])
    for d in dispatches:
        writer.writerow([d.id, d.truck_no, d.invoice_qty, d.status, d.started_at, d.closed_at, d.counted_out, d.counted_in, d.net_count, d.diff, d.result, d.camera_id])
    db.close()
    
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=dispatches.csv"})

@app.get("/api/reports/daily")
def daily_report(role: str = Depends(require_admin)):
    db = SessionLocal()
    today = now().strftime("%Y-%m-%d")
    dispatches = db.query(Dispatch).filter(Dispatch.started_at.like(f"{today}%")).all()
    alerts = db.query(Alert).filter(Alert.ts.like(f"{today}%")).all()
    db.close()
    
    html = f"""
    <html><head><title>Daily Report {today}</title></head>
    <body style="font-family: sans-serif; padding: 20px;">
    <h1>Daily Report: {today}</h1>
    <h2>Dispatches</h2>
    <table border="1" cellpadding="5" cellspacing="0">
    <tr><th>ID</th><th>Truck No</th><th>Net Count</th><th>Invoice</th><th>Diff</th><th>Result</th></tr>
    """
    for d in dispatches:
        html += f"<tr><td>{d.id}</td><td>{d.truck_no}</td><td>{d.net_count}</td><td>{d.invoice_qty}</td><td>{d.diff}</td><td>{d.result}</td></tr>"
    html += "</table><h2>Alerts</h2><ul>"
    for a in alerts:
        html += f"<li>{a.ts} - {a.type}: {a.message}</li>"
    html += "</ul></body></html>"
    
    return HTMLResponse(content=html)


@app.get("/api/reports/daily.pdf")
def get_daily_pdf(date: str):
    from app.reports import generate_daily_pdf
    import os
    pdf_path = f"data/reports/daily_{date}.pdf"
    if not os.path.exists(pdf_path):
        pdf_path = generate_daily_pdf(date)
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"daily_{date}.pdf")

@app.get("/api/cameras/{camera_id}/detected-plate")
def get_detected_plate(camera_id: str):
    from app.engine import get_latest_plate
    plate = get_latest_plate(camera_id)
    return {"camera_id": camera_id, "plate": plate}

@app.post("/api/cameras/{camera_id}/reset-tamper")
def reset_tamper(camera_id: str, role: str = Depends(get_current_role)):
    require_admin(role)
    import os
    ref_path = f"data/ref_{camera_id}.jpg"
    if os.path.exists(ref_path):
        os.remove(ref_path)
    return {"status": "ok"}
