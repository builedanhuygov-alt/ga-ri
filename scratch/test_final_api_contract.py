import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from api_server import app
from fastapi.testclient import TestClient
import io, uuid
from PIL import Image

client = TestClient(app)
img = Image.new('RGB', (256, 256), color=(40, 145, 40))
buf = io.BytesIO()
img.save(buf, format='JPEG')
img_bytes = buf.getvalue()

test_client_id = f'test_runner_{uuid.uuid4().hex[:8]}'

for ep in ['/api/plant/diagnose', '/api/predict', '/predict']:
    safe_ep = ep.replace('/', '_')
    resp = client.post(
        ep,
        data={'crop': 'coffee'},
        files={'image': ('test.jpg', img_bytes, 'image/jpeg')},
        headers={'X-Client-Identifier': f'{test_client_id}_{safe_ep}'}
    )
    d = resp.json()
    print(ep, 'STATUS:', resp.status_code, 'is_verified:', d.get('is_verified'), 'disease_id:', d.get('disease_id'), 'recs:', d.get('recommendations'), 'quota_deducted:', d.get('quota_deducted'))
    assert d.get('is_verified') is False
    assert d.get('disease_id') is None
    assert d.get('recommendations') == []
    assert d.get('quota_deducted') is False

print('ALL PUBLIC ENDPOINTS COMPLIANT!')
