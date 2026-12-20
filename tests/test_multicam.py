import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import init_db, SessionLocal, Dispatch
from app.config import load_config
from app.engine import start_engine
import time
import os

client = TestClient(app)

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    if os.path.exists("data/stockguard.db"):
        os.remove("data/stockguard.db")
    init_db()
    load_config()
    start_engine()
    yield
    if os.path.exists("data/stockguard.db"):
        os.remove("data/stockguard.db")

def login():
    resp = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert resp.status_code == 200
    token = resp.cookies.get("session")
    return token

def test_simultaneous_dispatches():
    token = login()
    client.cookies.set("session", token)
    
    # Dispatch on cam_1
    resp1 = client.post("/api/dispatches", json={"truck_no": "TEST1", "invoice_qty": 100, "camera_id": "cam_1"})
    assert resp1.status_code == 200
    
    # Dispatch on cam_2
    resp2 = client.post("/api/dispatches", json={"truck_no": "TEST2", "invoice_qty": 200, "camera_id": "cam_2"})
    assert resp2.status_code == 200

    # Second open dispatch on cam_1 should fail with 409
    resp3 = client.post("/api/dispatches", json={"truck_no": "TEST3", "invoice_qty": 300, "camera_id": "cam_1"})
    assert resp3.status_code == 409

    # Close both
    id1 = resp1.json()["id"]
    id2 = resp2.json()["id"]
    client.post(f"/api/dispatches/{id1}/close")
    client.post(f"/api/dispatches/{id2}/close")

def test_pydantic_settings_validation():
    token = login()
    client.cookies.set("session", token)

    # Valid update
    resp = client.put("/api/settings", json={"mismatch_tolerance": 5})
    assert resp.status_code == 200

    # Invalid update (negative tolerance)
    resp = client.put("/api/settings", json={"mismatch_tolerance": -1})
    assert resp.status_code == 422

    # Malformed update (type mismatch)
    resp = client.put("/api/settings", json={"mismatch_tolerance": "invalid_string"})
    assert resp.status_code == 422
