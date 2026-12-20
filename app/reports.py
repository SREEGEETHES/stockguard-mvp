import os
from fpdf import FPDF
from app.db import SessionLocal, Dispatch, Alert, CountEvent
from app.config import load_config
from sqlalchemy import func

def generate_daily_pdf(date_str: str) -> str:
    db = SessionLocal()
    try:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font('helvetica', 'B', 16)
        pdf.cell(0, 10, f'StockGuard Daily Shift Reconciliation Report', ln=True, align='C')
        pdf.set_font('helvetica', '', 12)
        pdf.cell(0, 10, f'Date: {date_str}', ln=True, align='C')
        pdf.ln(10)
        
        start_ts = f"{date_str}T00:00:00"
        end_ts = f"{date_str}T23:59:59"
        
        # Dispatches Summary
        dispatches = db.query(Dispatch).filter(Dispatch.started_at >= start_ts, Dispatch.started_at <= end_ts).all()
        total_invoiced = sum(d.invoice_qty for d in dispatches if d.invoice_qty)
        total_counted = sum(d.net_count for d in dispatches if d.net_count)
        
        pdf.set_font('helvetica', 'B', 14)
        pdf.cell(0, 10, 'Truck Dispatches', ln=True)
        pdf.set_font('helvetica', '', 12)
        pdf.cell(0, 10, f'Total Trips: {len(dispatches)}', ln=True)
        pdf.cell(0, 10, f'Total Invoiced Qty: {total_invoiced}', ln=True)
        pdf.cell(0, 10, f'Total Camera Count: {total_counted}', ln=True)
        pdf.ln(5)
        
        # Production Line Summary
        produced = db.query(func.count(CountEvent.id)).filter(
            CountEvent.ts >= start_ts, CountEvent.ts <= end_ts,
            CountEvent.direction == 'out_to_in' # assuming out_to_in means produced, or specific logic
        ).scalar() or 0
        
        pdf.set_font('helvetica', 'B', 14)
        pdf.cell(0, 10, 'Production & Shrinkage', ln=True)
        pdf.set_font('helvetica', '', 12)
        
        # Logic depends on checking camera roles.
        # "production_line" cameras increment produced_today instead of truck counting
        config = load_config()
        cameras = config.get("cameras", {})
        produced_today = 0
        for cam_cfg in cameras:
            cam_id = cam_cfg.get("id")
            if cam_cfg.get("camera_role") == "production_line":
                out_to_in = db.query(func.count(CountEvent.id)).filter(
                    CountEvent.camera_id == cam_id,
                    CountEvent.ts >= start_ts, CountEvent.ts <= end_ts,
                    CountEvent.direction == 'out_to_in'
                ).scalar() or 0
                produced_today += out_to_in
                
        shrinkage = produced_today - total_counted
        
        pdf.cell(0, 10, f'Produced Today: {produced_today}', ln=True)
        pdf.cell(0, 10, f'Net Warehouse Stock Change (Shrinkage): {shrinkage}', ln=True)
        pdf.ln(5)
        
        # Alerts
        alerts = db.query(Alert).filter(Alert.ts >= start_ts, Alert.ts <= end_ts).all()
        pdf.set_font('helvetica', 'B', 14)
        pdf.cell(0, 10, 'Security & Tamper Alerts', ln=True)
        pdf.set_font('helvetica', '', 12)
        pdf.cell(0, 10, f'Total Alerts: {len(alerts)}', ln=True)
        high_severity = sum(1 for a in alerts if a.severity == 'high')
        pdf.cell(0, 10, f'High Severity: {high_severity}', ln=True)
        
        os.makedirs("data/reports", exist_ok=True)
        pdf_path = f"data/reports/daily_{date_str}.pdf"
        pdf.output(pdf_path)
        return pdf_path
    finally:
        db.close()
