from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.db.models import User


def test_bcrypt_unique_salts_and_verification():
    h1 = hash_password("SecretPass123!")
    h2 = hash_password("SecretPass123!")
    assert h1 != h2
    assert h1.startswith("$2")
    assert verify_password("SecretPass123!", h1) is True
    assert verify_password("WrongPass!", h1) is False


def test_protected_routes_require_auth(client):
    assert client.get("/api/v1/dashboard/summary").status_code == 401
    assert client.get("/api/v1/visits").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401


def test_login_me_and_logout_invalidates_cookie(client, db_session):
    settings = get_settings()
    admin = db_session.query(User).filter(User.email == settings.DEMO_ADMIN_EMAIL).first()
    assert admin is not None
    assert admin.password_hash != settings.DEMO_ADMIN_PASSWORD

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": settings.DEMO_ADMIN_EMAIL, "password": "wrong-password"},
    )
    assert bad.status_code == 401

    resp = client.post(
        "/api/v1/auth/login",
        json={"email": settings.DEMO_ADMIN_EMAIL, "password": settings.DEMO_ADMIN_PASSWORD},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["email"] == settings.DEMO_ADMIN_EMAIL
    assert "password_hash" not in body["user"]

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == settings.DEMO_ADMIN_EMAIL

    logout = client.post("/api/v1/auth/logout")
    assert logout.status_code == 200

    after = client.get("/api/v1/auth/me")
    assert after.status_code == 401


def test_cors_preflight_and_wildcard_exclusion(client):
    from app.core.config import Settings

    s = Settings(
        CORS_ORIGINS="*,http://localhost:3000",
        FRONTEND_URL="https://fixora-demo.vercel.app/",
        COOKIE_SAMESITE="none",
        COOKIE_SECURE=False,
    )
    assert "*" not in s.cors_origin_list
    assert "http://localhost:3000" in s.cors_origin_list
    assert "https://fixora-demo.vercel.app" in s.cors_origin_list
    assert s.effective_cookie_samesite == "none"
    assert s.effective_cookie_secure is True

    preflight = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, Authorization",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert preflight.headers.get("access-control-allow-credentials") == "true"

