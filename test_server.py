import requests

base_url = "http://localhost:8000"

def test():
    # Login as admin
    s_admin = requests.Session()
    r = s_admin.post(f"{base_url}/api/auth/login", json={"username": "admin", "password": "admin123"})
    print("Admin login:", r.status_code, r.json())
    
    # Login as guard
    s_guard = requests.Session()
    r = s_guard.post(f"{base_url}/api/auth/login", json={"username": "guard", "password": "0000"})
    print("Guard login:", r.status_code, r.json())
    
    # Test admin settings
    r = s_admin.get(f"{base_url}/api/settings")
    print("Admin GET /api/settings:", r.status_code)
    
    # Test guard settings
    r = s_guard.get(f"{base_url}/api/settings")
    print("Guard GET /api/settings:", r.status_code)
    
    # CSV export
    r = s_admin.get(f"{base_url}/api/dispatches/export?format=csv")
    print("CSV Export:", r.status_code, r.text[:100])
    
if __name__ == "__main__":
    import time
    time.sleep(2)
    test()
