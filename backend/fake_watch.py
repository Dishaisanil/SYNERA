import random
import time
import requests

# Simulated smartwatch: posts realistic vitals to the backend every 3 seconds.
steps = 6000
while True:
    steps += random.randint(5, 40)
    try:
        requests.post("http://localhost:8000/sensor", json={
            "hr": random.randint(68, 92),
            "spo2": random.randint(96, 99),
            "steps": steps,
        }, timeout=3)
        print("sent", steps)
    except Exception as e:
        print("backend not reachable:", e)
    time.sleep(3)