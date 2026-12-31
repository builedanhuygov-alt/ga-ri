import sys
import json
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gari_database, gari_auth

with gari_database.get_connection() as conn:
    cursor = conn.cursor()
    cursor.execute('SELECT id, email FROM users ORDER BY id ASC LIMIT 1')
    u = cursor.fetchone()
    token = gari_auth.create_session(u[0])

with open('test_leaf.jpg', 'rb') as f:
    leaf_bytes = f.read()

boundary = 'testboundary'
payload = (
    b'--testboundary\r\n'
    b'Content-Disposition: form-data; name="file"; filename="leaf.jpg"\r\n'
    b'Content-Type: image/jpeg\r\n\r\n' + leaf_bytes + b'\r\n'
    b'--testboundary\r\n'
    b'Content-Disposition: form-data; name="crop_name"\r\n\r\n'
    b'Coffee\r\n'
    b'--testboundary--\r\n'
)
req = urllib.request.Request(
    'http://127.0.0.1:8000/api/plant/diagnose',
    data=payload,
    headers={
        'Content-Type': 'multipart/form-data; boundary=testboundary',
        'Authorization': f'Bearer {token}'
    },
    method='POST'
)
with urllib.request.urlopen(req) as resp:
    data = json.loads(resp.read().decode())
    print('Keys:', list(data.keys()))
    print('Status field:', data.get('status'))
    print('Success field:', data.get('success'))
    print('Disease:', data.get('predicted_disease') or data.get('disease'))
    print('Confidence:', data.get('confidence'))
    print('Model ID:', data.get('model_id'))
    print('Validation:', data.get('validation'))
