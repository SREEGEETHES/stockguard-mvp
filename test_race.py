import requests
import threading

def worker():
    r = requests.post("http://localhost:8000/api/dispatches", json={"truck_no": "TEST1", "invoice_qty": 100})
    print(r.status_code, r.text)

t1 = threading.Thread(target=worker)
t2 = threading.Thread(target=worker)
t1.start()
t2.start()
t1.join()
t2.join()
