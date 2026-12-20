import json
from sqlalchemy import create_engine, Column, Integer, String, Boolean, Float, ForeignKey, Index
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.engine import Engine
from sqlalchemy import event

@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA busy_timeout=15000")
    cursor.close()

Base = declarative_base()

class Dispatch(Base):
    __tablename__ = 'dispatches'
    id = Column(Integer, primary_key=True)
    truck_no = Column(String)
    invoice_qty = Column(Integer)
    status = Column(String)
    started_at = Column(String)
    closed_at = Column(String, nullable=True)
    counted_out = Column(Integer, default=0)
    counted_in = Column(Integer, default=0)
    net_count = Column(Integer, default=0)
    diff = Column(Integer, nullable=True)
    result = Column(String, nullable=True)
    camera_id = Column(String, default='cam_1')

    __table_args__ = (
        Index('idx_dispatch_open_unique', status, camera_id, unique=True, sqlite_where=status == 'open'),
    )

class CountEvent(Base):
    __tablename__ = 'count_events'
    id = Column(Integer, primary_key=True)
    ts = Column(String)
    direction = Column(String)
    track_id = Column(Integer)
    dispatch_id = Column(Integer, ForeignKey('dispatches.id'), nullable=True)
    camera_id = Column(String, default='cam_1')

class Alert(Base):
    __tablename__ = 'alerts'
    id = Column(Integer, primary_key=True)
    ts = Column(String)
    type = Column(String)
    severity = Column(String)
    message = Column(String)
    clip_file = Column(String, nullable=True)
    thumb_file = Column(String, nullable=True)
    dispatch_id = Column(Integer, ForeignKey('dispatches.id'), nullable=True)
    reviewed = Column(Boolean, default=False)
    review_label = Column(String, nullable=True)
    camera_id = Column(String, default='cam_1')

class AuditLog(Base):
    __tablename__ = 'audit_logs'
    id = Column(Integer, primary_key=True)
    ts = Column(String)
    role = Column(String)
    action = Column(String)
    target = Column(String)
    details = Column(String)

class Setting(Base):
    __tablename__ = 'settings'
    key = Column(String, primary_key=True)
    value = Column(String)

class WebhookOutbox(Base):
    __tablename__ = 'webhook_outbox'
    id = Column(Integer, primary_key=True)
    payload = Column(String)
    created_at = Column(String)
    retries = Column(Integer, default=0)
    status = Column(String, default="pending")

engine = create_engine('sqlite:///data/stockguard.db', connect_args={'check_same_thread': False, 'timeout': 15.0})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Auto-migration for camera_id
    with engine.connect() as conn:
        for table in ['dispatches', 'count_events', 'alerts', 'webhook_outbox']:
            try:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN camera_id VARCHAR DEFAULT 'cam_1'")
            except Exception:
                pass
        # Auto-migration for index
        try:
            conn.execute("DROP INDEX IF EXISTS idx_dispatch_open_unique")
            conn.execute("CREATE UNIQUE INDEX idx_dispatch_open_unique ON dispatches(status, camera_id) WHERE status = 'open'")
        except Exception:
            pass

import threading
db_lock = threading.Lock()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
