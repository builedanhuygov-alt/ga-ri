import time
import requests
import json

URL = "https://gari-team.vercel.app/api/v1/auth/register"

def test_timing():
    # Use an email that already exists in DB to test the entire execution path
    # without consuming registration quota
    payload = {
        "email": "test_existing_check@gari.vn",
        "password": "Password123!",
        "full_name": "Test Timing Check"
    }
    
    print(f"Sending POST {URL}...")
    t0 = time.time()
    try:
        resp = requests.post(URL, json=payload, timeout=30)
        elapsed = time.time() - t0
        print(f"Status Code: {resp.status_code}")
        print(f"Elapsed Time: {elapsed:.2f} seconds")
        print(f"Headers: {dict(resp.headers)}")
        print(f"Response: {resp.text}")
    except Exception as e:
        elapsed = time.time() - t0
        print(f"Failed after {elapsed:.2f} seconds: {e}")

if __name__ == "__main__":
    test_timing()
