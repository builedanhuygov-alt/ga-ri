with open('scratch/test_phase_3_5h_3_acceptance.py', 'r', encoding='utf-8') as f:
    text = f.read()

# Fix Test 15
old_t15 = """# Test 15: F-07 OpenAPI docs protection policy
try:
    # In test mode, docs should be accessible
    res_test = client.get("/docs")
    # Simulate production mode
    gari_config.IS_PRODUCTION = True
    from api_server import _EXEMPT_EXACT_PATHS
    docs_in_prod_exempt = ("/docs" in _EXEMPT_EXACT_PATHS)
    gari_config.IS_PRODUCTION = False
    passed = (res_test.status_code == 200 and not docs_in_prod_exempt)
    record(15, "F-07 OpenAPI Docs Protection Policy Verified", passed, "Accessible in dev/test, protected in prod", f"Test mode HTTP {res_test.status_code}, In prod exempt: {docs_in_prod_exempt}", "Docs secured for prod")
except Exception as e:
    gari_config.IS_PRODUCTION = False
    record(15, "F-07 OpenAPI Docs Protection Policy Verified", False, "Policy verified", str(e), "Exception")"""

new_t15 = """# Test 15: F-07 OpenAPI docs protection policy
try:
    # In dev/test mode, docs should be accessible without worker key
    gari_config.IS_PRODUCTION = False
    res_dev = client.get("/docs")
    
    # In production mode, docs must require worker key (fail-closed 401)
    gari_config.IS_PRODUCTION = True
    res_prod = client.get("/docs")
    gari_config.IS_PRODUCTION = False
    
    passed = (res_dev.status_code == 200 and res_prod.status_code == 401)
    record(15, "F-07 OpenAPI Docs Protection Policy Verified", passed,
           "HTTP 200 in dev/test, HTTP 401 in production",
           f"Dev/Test={res_dev.status_code}, Production={res_prod.status_code}",
           "Dynamic production check verified")
except Exception as e:
    gari_config.IS_PRODUCTION = False
    record(15, "F-07 OpenAPI Docs Protection Policy Verified", False, "Policy verified", str(e), "Exception")"""

if old_t15 in text:
    text = text.replace(old_t15, new_t15, 1)

# Fix user_quotas insert statements
text = text.replace(
    "INSERT INTO user_quotas (user_id, client_identifier, quota_limit, used_count) VALUES (?, ?, 5, 0)",
    "INSERT INTO user_quotas (user_id, client_identifier, quota_limit, used_count, cycle_start, cycle_end) VALUES (?, ?, 5, 0, datetime('now'), datetime('now', '+1 day'))"
)
text = text.replace(
    "INSERT INTO user_quotas (user_id, client_identifier, quota_limit, used_count) VALUES (?, ?, 5, 1)",
    "INSERT INTO user_quotas (user_id, client_identifier, quota_limit, used_count, cycle_start, cycle_end) VALUES (?, ?, 5, 1, datetime('now'), datetime('now', '+1 day'))"
)

with open('scratch/test_phase_3_5h_3_acceptance.py', 'w', encoding='utf-8') as f:
    f.write(text)

print('Updated scratch/test_phase_3_5h_3_acceptance.py successfully.')
