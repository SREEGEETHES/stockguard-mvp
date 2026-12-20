import time
from app.db import init_db
from app.engine import start_engine, get_status
from app.config import load_config

init_db()
load_config()
start_engine()

print("Waiting for engine to start processing frames...")
for i in range(15):
    time.sleep(1)
    status = get_status()
    print(status)
    if status['fps'] > 0:
        print("Engine is running.")
        break

print("Testing finished.")
