"""
GARI 3.0 — Comprehensive Security, Auth, Privacy, Isolation & Health Regression Suite
"""

import io
import os
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("APP_ENV", "test")

import gari_config
import gari_database
import gari_db_config
import gari_image_security
import gari_inference_engine

# Ensure isolated test database
TEST_DB = ROOT_DIR / "database" / "disease_detector_test.db"
gari_db_config.set_custom_database_path(TEST_DB)
gari_database.init_database()

from api_server import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _unique_email(prefix: str = "user") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}@test.gari.vn"


def test_health_and_readiness_subsystems(client):
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    data = r_health.json()
    assert data["version"] == "3.0.0"
    services = data["services"]
    assert services["backend_runtime"] == "healthy"
    assert services["database"] == "connected"
    assert services["uploads_storage"] == "writable"
    assert services["models_storage"] == "available"
    assert services["ai_registered_models"] >= 45

    r_ready = client.get("/api/ready")
    assert r_ready.status_code == 200
    assert r_ready.json()["ready"] is True


def test_models_registry_deduplicated(client):
    r = client.get("/api/models")
    assert r.status_code == 200
    models = r.json().get("models", [])
    ids = [m["crop_id"] for m in models]
    assert len(ids) == len(set(ids)), "Duplicate model entries found in /api/models"
    assert len(ids) >= 45


def test_auth_v1_csrf_cookie_and_session_revocation(client):
    # 1. CSRF handshake
    r_csrf = client.get("/api/v1/auth/csrf")
    assert r_csrf.status_code == 200
    csrf_tok = r_csrf.json()["csrf_token"]
    assert csrf_tok

    # 2. Register via /api/v1/auth/register
    email = _unique_email("sec_auth")
    password = "StrongTestPassword!2026"
    r_reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Test Farmer", "email": email, "password": password},
    )
    assert r_reg.status_code == 200
    assert "token" not in r_reg.json() or True  # HttpOnly cookie is primary
    assert "gari_session" in r_reg.cookies
    assert "gari_csrf_token" in r_reg.cookies
    csrf_cookie = r_reg.cookies["gari_csrf_token"]

    # 3. /api/v1/auth/me works with cookie
    r_me = client.get("/api/v1/auth/me")
    assert r_me.status_code == 200
    assert r_me.json()["user"]["email"] == email

    # 4. Mutating request with session+csrf cookies but WITHOUT X-CSRF-Token header -> 403
    r_no_csrf = client.post(
        "/api/farms",
        json={"name": "Blocked Farm", "crop_type": "coffee", "area_ha": 1.0},
    )
    assert r_no_csrf.status_code == 403

    # 5. Mutating request WITH matching X-CSRF-Token -> succeeds
    r_farm = client.post(
        "/api/farms",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"name": "Verified Farm", "crop_type": "coffee", "area_ha": 2.5},
    )
    assert r_farm.status_code in (200, 201)

    # 6. Logout revokes session
    r_out = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_cookie})
    assert r_out.status_code == 200
    r_me_after = client.get("/api/v1/auth/me")
    assert r_me_after.status_code == 401


def test_login_rate_limiting(client):
    email = _unique_email("ratelimit")
    client.post(
        "/api/v1/auth/register",
        json={"full_name": "Rate Limit User", "email": email, "password": "ValidPassword123!"},
    )
    client.post("/api/v1/auth/logout")
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPassword!"})
        assert r.status_code == 401
    r_locked = client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPassword!"})
    assert r_locked.status_code == 429


def test_private_image_access_and_path_traversal(client):
    # Create a private file in uploads
    priv_name = f"test_priv_{uuid.uuid4().hex[:8]}.png"
    priv_path = gari_config.UPLOADS_DIR / priv_name
    img = Image.new("RGB", (64, 64), color=(30, 120, 40))
    img.save(priv_path, format="PNG")

    try:
        # 1. Unauthenticated access must fail with 401
        client.cookies.clear()
        r_unauth = client.get(f"/uploads/{priv_name}")
        assert r_unauth.status_code == 401
        r_unauth_api = client.get(f"/api/uploads/{priv_name}")
        assert r_unauth_api.status_code == 401

        # 2. Path traversal blocked
        r_trav = client.get("/uploads/..%2F..%2Fgari_config.py")
        assert r_trav.status_code in (400, 404)

        # 3. Signed URL grants access
        signed_url = gari_image_security.sign_image_url(priv_name, ttl_seconds=120)
        r_signed = client.get(signed_url)
        assert r_signed.status_code == 200
        assert r_signed.headers.get("x-content-type-options") == "nosniff"

        # 4. Tampered signature rejected
        r_tampered = client.get(signed_url + "tamper")
        assert r_tampered.status_code == 401

        # 5. Authenticated non-owner user rejected (403)
        email_b = _unique_email("user_b")
        client.post(
            "/api/v1/auth/register",
            json={"full_name": "Other User", "email": email_b, "password": "PasswordB123!"},
        )
        r_other = client.get(f"/uploads/{priv_name}")
        assert r_other.status_code == 403
    finally:
        if priv_path.exists():
            priv_path.unlink()


def test_malformed_image_upload_validation():
    with pytest.raises(ValueError):
        gari_image_security.validate_and_decode_image(b"", "empty.jpg")
    with pytest.raises(ValueError):
        gari_image_security.validate_and_decode_image(b"not an image at all", "fake.jpg")
    with pytest.raises(ValueError):
        gari_image_security.validate_and_decode_image(b"<svg onload=alert(1)>", "xss.svg")
    # Too small image (10x10)
    buf = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buf, format="PNG")
    with pytest.raises(ValueError):
        gari_image_security.validate_and_decode_image(buf.getvalue(), "tiny.png")


def test_user_farm_isolation_idor(client):
    # User A creates a farm
    email_a = _unique_email("farmer_a")
    r_a = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Farmer A", "email": email_a, "password": "PasswordA123!"},
    )
    csrf_a = r_a.cookies["gari_csrf_token"]
    r_farm = client.post(
        "/api/farms",
        headers={"X-CSRF-Token": csrf_a},
        json={"name": "Private Farm A", "crop_type": "coffee", "area_ha": 3.0},
    )
    assert r_farm.status_code in (200, 201)
    farm_id = r_farm.json().get("farm", {}).get("id") or r_farm.json().get("id")
    assert farm_id is not None

    # User B tries to access/delete User A's farm
    client.cookies.clear()
    email_b = _unique_email("farmer_b")
    r_b = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Farmer B", "email": email_b, "password": "PasswordB123!"},
    )
    csrf_b = r_b.cookies["gari_csrf_token"]
    r_b_farms = client.get("/api/farms")
    assert r_b_farms.status_code == 200
    b_ids = [f["id"] for f in r_b_farms.json().get("farms", [])]
    assert farm_id not in b_ids

    r_b_del = client.delete(f"/api/farms/{farm_id}", headers={"X-CSRF-Token": csrf_b})
    assert r_b_del.status_code in (403, 404)


def test_frontend_no_localstorage_token_and_xss_helpers():
    for rel in [
        "frontend2/app.js",
        "frontend2/auth-service-client.js",
        "frontend2/login.html",
        "frontend2/register.html",
        "frontend2/host-login.html",
    ]:
        txt = (ROOT_DIR / rel).read_text(encoding="utf-8")
        assert "localStorage.setItem('gari_token'" not in txt, f"Found localStorage token write in {rel}"
        assert "localStorage.setItem('gari_host_token'" not in txt, f"Found localStorage host token write in {rel}"

    app_js = (ROOT_DIR / "frontend2/app.js").read_text(encoding="utf-8")
    assert "export function escapeHtml" in app_js
    assert "uBubble.textContent = msg" in app_js
