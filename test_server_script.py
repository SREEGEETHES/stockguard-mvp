import requests
import time
import asyncio
import websockets

async def test_ws():
    try:
        async with websockets.connect('ws://localhost:8000/ws/events') as ws:
            print("WS connected")
    except Exception as e:
        print("WS error:", e)

def run():
    try:
        r = requests.get('http://localhost:8000/api/reports/daily.pdf?date=2026-10-10')
        print("PDF status:", r.status_code)
    except Exception as e:
        print("PDF error:", e)

    asyncio.run(test_ws())

if __name__ == "__main__":
    run()
