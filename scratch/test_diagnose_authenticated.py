import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import urllib.request
import urllib.parse
import json
import gari_auth
import gari_quota

token = gari_auth.create_session(user_id=4)
boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW'
with open('test_leaf.jpg', 'rb') as f:
    img_data = f.read()

body = (
    f'--{boundary}\r\n'
    f'Content-Disposition: form-data; name="image"; filename="leaf.jpg"\r\n'
    f'Content-Type: image/jpeg\r\n\r\n'
).encode('utf-8') + img_data + f'\r\n--{boundary}--\r\n'.encode('utf-8')

req = urllib.request.Request(
    'http://127.0.0.1:8000/api/plant/diagnose',
    data=body,
    headers={
        'Content-Type': f'multipart/form-data; boundary={boundary}',
        'Authorization': f'Bearer {token}'
    }
)
try:
    with urllib.request.urlopen(req) as resp:
        print('Status:', resp.status)
        data = json.loads(resp.read().decode('utf-8'))
        print('Success:', data.get('success'))
        print('Diagnosis ID:', data.get('diagnosis_id'))
        print('Crop:', data.get('crop'))
except urllib.error.HTTPError as e:
    print('HTTPError:', e.code, e.read().decode('utf-8'))

# Check quota after valid leaf
client_id, user_id = gari_quota.get_client_identifier({'id': 4, 'email': 'nongdan.viet@test.vn'})
q1 = gari_quota.get_quota_status(client_id, user_id=4)
print('Quota after valid leaf:', q1['used_count'], '/', q1['quota_limit'], 'remaining:', q1['remaining'])

# Non-leaf test
print('\n--- Testing Non-Leaf Rejection ---')
non_leaf_file = 'scratch/test_non_leaf.jpg'
if not os.path.exists(non_leaf_file):
    from PIL import Image
    Image.new('RGB', (200, 200), (255, 255, 255)).save(non_leaf_file)

with open(non_leaf_file, 'rb') as f:
    nl_data = f.read()

nl_body = (
    f'--{boundary}\r\n'
    f'Content-Disposition: form-data; name="image"; filename="non_leaf.jpg"\r\n'
    f'Content-Type: image/jpeg\r\n\r\n'
).encode('utf-8') + nl_data + f'\r\n--{boundary}--\r\n'.encode('utf-8')

nl_req = urllib.request.Request(
    'http://127.0.0.1:8000/api/plant/diagnose',
    data=nl_body,
    headers={
        'Content-Type': f'multipart/form-data; boundary={boundary}',
        'Authorization': f'Bearer {token}'
    }
)
try:
    with urllib.request.urlopen(nl_req) as resp:
        print('Non-leaf response status:', resp.status)
        nl_json = json.loads(resp.read().decode('utf-8'))
        print('is_plant:', nl_json.get('is_plant'))
        print('rejected_reason:', nl_json.get('rejected_reason'))
except urllib.error.HTTPError as e:
    print('Non-leaf HTTPError:', e.code, e.read().decode('utf-8')[:150])

q2 = gari_quota.get_quota_status(client_id, user_id=4)
print('Quota after non-leaf test:', q2['used_count'], '/', q2['quota_limit'], 'remaining:', q2['remaining'])
assert q2['used_count'] == q1['used_count'], 'Quota MUST NOT change on non-leaf rejection!'
print('PASSED: Non-leaf rejection preserves quota perfectly!')
