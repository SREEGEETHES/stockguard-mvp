import requests

base_url = "http://localhost:8000"
s_guard = requests.Session()
s_guard.post(f"{base_url}/api/auth/login", json={"username": "guard", "password": "0000"})

r = s_guard.get(f"{base_url}/api/alerts")
print("Guard GET /api/alerts:", r.status_code)
