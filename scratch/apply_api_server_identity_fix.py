import sys

with open('api_server.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. get_user_quota_api
t1 = """    client_override = request.headers.get("X-Client-Id")
    client_id, user_id_val = gari_quota.get_client_identifier(current_user, ip_address=client_ip, client_override=client_override)"""

r1 = """    trusted_guest = request.headers.get("X-Gari-Trusted-Guest")
    client_id, user_id_val = gari_quota.get_client_identifier(
        current_user, ip_address=client_ip, trusted_guest_id=trusted_guest
    )"""

# 2. predict
t2 = """        client_ip = request.client.host if request.client else "127.0.0.1"
        client_override = request.headers.get("X-Client-Id")
        client_id, user_id_val = gari_quota.get_client_identifier(current_user, ip_address=client_ip, client_override=client_override)"""

r2 = """        client_ip = request.client.host if request.client else "127.0.0.1"
        trusted_guest = request.headers.get("X-Gari-Trusted-Guest")
        client_id, user_id_val = gari_quota.get_client_identifier(
            current_user, ip_address=client_ip, trusted_guest_id=trusted_guest
        )"""

# 3. Privacy endpoints
t3_1 = """    client_override = request.headers.get("X-Client-Id")
    client_id = f"user_{user_id}" if user_id else (f"client_{client_override}" if client_override else f"guest_{client_ip}")"""
r3_1 = """    trusted_guest = request.headers.get("X-Gari-Trusted-Guest")
    client_id = f"user_{user_id}" if user_id else (f"guest_{trusted_guest}" if trusted_guest else f"guest_{client_ip}")"""

t3_2 = """    client_override = request.headers.get("X-Client-Id")
    user_id = current_user["id"] if current_user else None
    c_id = f"user_{user_id}" if user_id else (f"client_{client_override}" if client_override else f"guest_{client_ip}")"""
r3_2 = """    trusted_guest = request.headers.get("X-Gari-Trusted-Guest")
    user_id = current_user["id"] if current_user else None
    c_id = f"user_{user_id}" if user_id else (f"guest_{trusted_guest}" if trusted_guest else f"guest_{client_ip}")"""

t3_3 = """    client_override = request.headers.get("X-Client-Id")
    user_id = current_user["id"] if current_user else None
    c_id = f"user_{user_id}" if user_id else (f"client_{client_override}" if client_override else f"guest_{client_ip}")"""
r3_3 = """    trusted_guest = request.headers.get("X-Gari-Trusted-Guest")
    user_id = current_user["id"] if current_user else None
    c_id = f"user_{user_id}" if user_id else (f"guest_{trusted_guest}" if trusted_guest else f"guest_{client_ip}")"""

# Normalize CRLF
def normalize(s):
    return s.replace('\r\n', '\n')

content_norm = normalize(content)
assert normalize(t1) in content_norm, "t1 not found!"
assert normalize(t2) in content_norm, "t2 not found!"
assert normalize(t3_1) in content_norm, "t3_1 not found!"
assert normalize(t3_2) in content_norm, "t3_2 not found!"

content_norm = content_norm.replace(normalize(t1), normalize(r1), 1)
content_norm = content_norm.replace(normalize(t2), normalize(r2), 1)
content_norm = content_norm.replace(normalize(t3_1), normalize(r3_1), 1)
content_norm = content_norm.replace(normalize(t3_2), normalize(r3_2), 1)

# Preserve original line endings (\r\n)
if '\r\n' in content:
    content_final = content_norm.replace('\n', '\r\n')
else:
    content_final = content_norm

with open('api_server.py', 'w', encoding='utf-8') as f:
    f.write(content_final)

print("api_server.py updated with trusted identity verification successfully!")
