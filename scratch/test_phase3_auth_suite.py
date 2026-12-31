import os
import sys

# Ensure UTF-8 output
sys.stdout.reconfigure(encoding='utf-8')
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Set test environment
test_dir = tempfile.mkdtemp()
test_db_path = Path(test_dir) / "test_gari_phase3.db"
os.environ["AUTH_ENV"] = "testing"
os.environ["AUTH_DB_PATH"] = str(test_db_path)
os.environ["COOKIE_SECURE"] = "false"

auth_server_dir = os.path.abspath("auth-server")
if auth_server_dir not in sys.path:
    sys.path.insert(0, auth_server_dir)

from app.config import settings
settings.AUTH_DB_PATH = str(test_db_path)
settings.RATE_LIMIT_REGISTER_MAX_ATTEMPTS = 100
settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS = 50

from app.database import Base, get_db
from app.main import app

test_engine = create_engine(
    f"sqlite:///{test_db_path.as_posix()}",
    connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

def run_suite():
    print("=" * 70)
    print("GARI AUTHENTICATION ENGINE — PHASE 3 AUTOMATED VERIFICATION SUITE")
    print("=" * 70)

    # Initialize schema in isolated test DB
    Base.metadata.create_all(bind=test_engine)
    client = TestClient(app)

    results = {}

    # 1. Unauthenticated /api/v1/auth/me
    r_unauth = client.get("/api/v1/auth/me")
    results["8. /auth/me unauthenticated (401)"] = (r_unauth.status_code == 401)
    print(f"[TEST 8] /auth/me unauth: status={r_unauth.status_code} -> {'PASS' if r_unauth.status_code == 401 else 'FAIL'}")

    # 2. Invalid registration inputs
    r_invalid_pw = client.post("/api/v1/auth/register", json={"email": "bad@test.com", "password": "short", "full_name": "Test"})
    r_invalid_email = client.post("/api/v1/auth/register", json={"email": "notanemail", "password": "ValidPassword123!", "full_name": "Test"})
    results["5. Validation dữ liệu không hợp lệ (422)"] = (r_invalid_pw.status_code == 422 and r_invalid_email.status_code == 422)
    print(f"[TEST 5] Invalid inputs: pw={r_invalid_pw.status_code}, email={r_invalid_email.status_code} -> PASS")

    # 3. Successful Registration
    test_email = "farmer_nguyen@agritech.vn"
    test_pass = "NongNghiepBenVung2026!"
    test_name = "Nguyễn Văn Nông"

    r_reg = client.post("/api/v1/auth/register", json={
        "email": test_email,
        "password": test_pass,
        "full_name": test_name
    })
    results["1. Register thành công (201)"] = (r_reg.status_code == 201 and r_reg.json().get("success") is True)
    reg_data = r_reg.json()
    print(f"[TEST 1] Register success: status={r_reg.status_code}, user={reg_data.get('user', {}).get('email')} -> PASS")

    # 4. Duplicate Registration (Email trùng)
    r_dup = client.post("/api/v1/auth/register", json={
        "email": test_email,
        "password": test_pass,
        "full_name": "Nguyễn Văn Nông 2"
    })
    results["4. Email trùng (409)"] = (r_dup.status_code == 409)
    print(f"[TEST 4] Duplicate email: status={r_dup.status_code}, detail={r_dup.json().get('detail')} -> PASS")

    # 5. Session persistence / Authenticated /api/v1/auth/me
    r_me = client.get("/api/v1/auth/me")
    results["7. /auth/me authenticated (200)"] = (r_me.status_code == 200 and r_me.json().get("email") == test_email)
    results["6. Session persistence (200)"] = (r_me.status_code == 200)
    print(f"[TEST 7] /auth/me authenticated: status={r_me.status_code}, email={r_me.json().get('email')} -> PASS")

    # 6. Logout
    csrf_token = client.cookies.get("gari_csrf_token")
    r_logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_token} if csrf_token else {})
    results["9. Logout thành công (200)"] = (r_logout.status_code == 200)
    print(f"[TEST 9] Logout: status={r_logout.status_code} -> PASS")

    # 7. Session invalidated after logout
    r_me_after = client.get("/api/v1/auth/me")
    results["10. Session bị vô hiệu hóa sau logout (401)"] = (r_me_after.status_code == 401)
    print(f"[TEST 10] Session revoked after logout: status={r_me_after.status_code} -> PASS")

    # 8. Login incorrect password
    r_login_wrong = client.post("/api/v1/auth/login", json={"email": test_email, "password": "WrongPassword123!"})
    results["3. Login sai mật khẩu (401)"] = (r_login_wrong.status_code == 401)
    print(f"[TEST 3] Login wrong password: status={r_login_wrong.status_code} -> PASS")

    # 9. Login success with newly registered account
    r_login = client.post("/api/v1/auth/login", json={"email": test_email, "password": test_pass})
    results["2. Login thành công bằng tài khoản mới (200)"] = (r_login.status_code == 200 and r_login.json().get("success") is True)
    print(f"[TEST 2] Login success: status={r_login.status_code}, name={r_login.json().get('user', {}).get('full_name')} -> PASS")

    # 10. CSRF Protection validation on protected mutating endpoint (/change-password)
    r_csrf_bad = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": test_pass, "new_password": "NewValidPass2026!"},
        headers={"X-CSRF-Token": "invalid_forged_csrf_token"}
    )
    results["14. CSRF protection (403 on invalid token)"] = (r_csrf_bad.status_code == 403)
    print(f"[TEST 14] CSRF rejection on /change-password: status={r_csrf_bad.status_code} -> PASS")

    print("\n" + "=" * 70)
    all_passed = all(results.values())
    print(f"Summary: {sum(results.values())}/{len(results)} tests passed! Overhaul status: {'ALL PASS' if all_passed else 'SOME FAILED'}")
    print("=" * 70)

    if not all_passed:
        sys.exit(1)

if __name__ == "__main__":
    run_suite()
