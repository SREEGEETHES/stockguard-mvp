import unittest
from fastapi.testclient import TestClient
from app.main import app
from app.db import init_db

class TestAuth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

    def test_admin_login(self):
        resp = self.client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["role"], "admin")
        self.assertTrue("session" in resp.cookies)

    def test_guard_login(self):
        resp = self.client.post("/api/auth/login", json={"username": "guard", "password": "0000"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["role"], "guard")
        self.assertTrue("session" in resp.cookies)

    def test_invalid_login(self):
        resp = self.client.post("/api/auth/login", json={"username": "admin", "password": "wrongpassword"})
        self.assertEqual(resp.status_code, 401)

    def test_guard_access_denied(self):
        # Login as guard
        resp = self.client.post("/api/auth/login", json={"username": "guard", "password": "0000"})
        session_token = resp.cookies.get("session")
        
        # Try to access settings
        resp = self.client.get("/api/settings", cookies={"session": session_token})
        self.assertEqual(resp.status_code, 403)

    def test_admin_access_allowed(self):
        # Login as admin
        resp = self.client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
        session_token = resp.cookies.get("session")
        
        # Access settings
        resp = self.client.get("/api/settings", cookies={"session": session_token})
        self.assertEqual(resp.status_code, 200)

if __name__ == '__main__':
    unittest.main()