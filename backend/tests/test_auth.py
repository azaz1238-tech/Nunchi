"""로그인 시험. 공통 준비(db, client)는 conftest.py에 있다."""

import secrets
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.models import Department, Role, User
from app.security import ALGORITHM, hash_password, secret_key


@pytest.fixture(autouse=True)
def jwt_secret(monkeypatch):
    """서명 키는 시험 때만 쓰는 무작위 값으로 바꾼다."""
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_urlsafe(48))


@pytest.fixture
def account(db):
    """지어낸 시험 계정 하나를 만들고 아이디와 비밀번호를 돌려준다."""
    password = secrets.token_urlsafe(12)
    db.add(Role(role="test_role", role_ko="시험", max_security_level=2))
    db.add(Department(department="test_department"))
    db.flush()
    db.add(
        User(
            user_id="test_user",
            login_id="test_login",
            password_hash=hash_password(password),
            name="시험이",
            role="test_role",
            department="test_department",
            max_security_level=2,
        )
    )
    db.flush()
    return {"login_id": "test_login", "password": password}


def test_login_success_sets_http_only_cookie(client, account):
    """맞는 아이디와 비밀번호면 쿠키를 주고, 해시는 응답에 넣지 않는다."""
    response = client.post("/api/auth/login", json=account)

    assert response.status_code == 200
    assert response.json() == {
        "user_id": "test_user",
        "name": "시험이",
        "role": "test_role",
        "department": "test_department",
        "max_security_level": 2,
    }
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert cookie.startswith("nunchi_token=")


def test_wrong_password_and_unknown_id_look_the_same(client, account):
    """어느 쪽이 틀렸는지 알 수 없어야 한다."""
    wrong_password = client.post(
        "/api/auth/login",
        json={"login_id": account["login_id"], "password": "wrong-password"},
    )
    unknown_id = client.post(
        "/api/auth/login",
        json={"login_id": "nobody", "password": account["password"]},
    )

    assert wrong_password.status_code == 401
    assert unknown_id.status_code == 401
    assert wrong_password.json() == unknown_id.json()
    assert "set-cookie" not in wrong_password.headers


def test_too_long_password_is_rejected(client, account):
    """bcrypt가 처리하지 못하는 길이도 서버 오류 없이 거절한다."""
    # 글자 수는 64자 이하지만 한글은 한 글자가 3바이트라 72바이트를 넘는다
    response = client.post(
        "/api/auth/login",
        json={"login_id": account["login_id"], "password": "가" * 30},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("login_id", "password"),
    [("a" * 21, "password"), ("test_user", "a" * 65)],
)
def test_over_length_limit_returns_422(client, login_id, password):
    """아이디 20자, 비밀번호 64자를 넘으면 받지 않는다."""
    response = client.post(
        "/api/auth/login", json={"login_id": login_id, "password": password}
    )

    assert response.status_code == 422


def test_invalid_input_returns_default_422(client):
    """형식 오류는 명세서대로 FastAPI 기본 응답(detail 목록)이다."""
    response = client.post("/api/auth/login", json={"password": "secret-value"})

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_me_requires_login(client):
    """로그인하지 않으면 API를 직접 불러도 거절한다."""
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "NOT_LOGGED_IN"


def test_me_and_logout(client, account):
    """로그인하면 내 정보를 볼 수 있고, 로그아웃하면 볼 수 없다."""
    client.post("/api/auth/login", json=account)
    assert client.get("/api/auth/me").json()["user_id"] == "test_user"

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_expired_and_forged_tokens_are_rejected(client, account):
    """만료된 토큰과 다른 키로 만든 토큰은 거절한다."""
    now = datetime.now(UTC)
    expired = jwt.encode(
        {"sub": "test_user", "exp": now - timedelta(minutes=1)},
        secret_key(),
        algorithm=ALGORITHM,
    )
    forged = jwt.encode(
        {"sub": "test_user", "exp": now + timedelta(minutes=5)},
        "x" * 48,
        algorithm=ALGORITHM,
    )

    for token in (expired, forged):
        client.cookies.clear()
        client.cookies.set("nunchi_token", token)
        assert client.get("/api/auth/me").status_code == 401
