import urllib.request
import urllib.error
import json

endpoints = [
    'api/health',
    'api/auth/firebase-config',
    'api/user/quota',
    'api/plant/diagnose',
    'api/predict'
]

for p in endpoints:
    url = 'https://gari-team.vercel.app/' + p
    req = urllib.request.Request(url, headers={'User-Agent': 'GARI-Incident-Investigator/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            print(f"[{p}] -> HTTP {resp.status} | code={data.get('code') or data.get('status')} | msg={data.get('detail') or data.get('message') or data.get('service')}")
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='ignore')
        try:
            data = json.loads(body)
            print(f"[{p}] -> HTTP {e.code} | code={data.get('code')} | msg={data.get('detail') or data.get('message')}")
        except Exception:
            print(f"[{p}] -> HTTP {e.code} | raw={body[:100]}")
    except Exception as e:
        print(f"[{p}] -> ERROR: {e}")
