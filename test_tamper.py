import requests
import time

def test_tamper():
    base_url = "http://localhost:8000"
    s_admin = requests.Session()
    s_admin.post(f"{base_url}/api/auth/login", json={"username": "admin", "password": "admin123"})
    
    # Wait some time for engine to run
    time.sleep(2)
    
    # Get alerts
    r = s_admin.get(f"{base_url}/api/alerts")
    print("Alerts:", r.status_code, r.json())

if __name__ == "__main__":
    test_tamper()
