"""비밀번호 확인과 로그인 토큰. 비밀 값은 저장소 맨 위 .env에서 읽는다."""

import os
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

# 토큰 서명 방식
ALGORITHM = "HS256"
# 서명 키의 최소 길이
MINIMUM_SECRET_LENGTH = 32
# bcrypt가 처리할 수 있는 비밀번호의 최대 바이트 수
MAXIMUM_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    """비밀번호를 해시로 바꾼다. DB에는 이 값만 저장한다."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


# 없는 아이디로 로그인할 때 비교하는 값.
# 아이디가 있을 때와 걸리는 시간을 비슷하게 해서 아이디가 있는지 알 수 없게 한다.
DUMMY_PASSWORD_HASH = hash_password("dummy-password-for-timing")


def verify_password(password: str, password_hash: str) -> bool:
    """입력한 비밀번호가 저장된 해시와 맞는지 확인한다."""
    password_bytes = password.encode("utf-8")
    # 너무 긴 비밀번호는 bcrypt가 오류를 내므로 틀린 것으로 처리한다
    if len(password_bytes) > MAXIMUM_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(password_bytes, password_hash.encode("utf-8"))
    except ValueError:
        # DB에 해시 형식이 아닌 값이 들어 있는 경우
        return False


def secret_key() -> str:
    """토큰 서명 키를 읽는다. 없거나 짧으면 로그인을 진행하지 않는다."""
    key = os.environ.get("JWT_SECRET_KEY", "")
    if len(key) < MINIMUM_SECRET_LENGTH:
        raise RuntimeError(".env의 JWT_SECRET_KEY에 32자 이상의 값을 넣어 주세요.")
    return key


def token_lifetime_seconds() -> int:
    """로그인이 유지되는 시간(초)."""
    minutes = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "120"))
    return minutes * 60


def create_access_token(user_id: str) -> str:
    """사용자 번호와 만료 시각을 담은 토큰을 만든다."""
    expires_at = datetime.now(UTC) + timedelta(seconds=token_lifetime_seconds())
    return jwt.encode(
        {"sub": user_id, "exp": expires_at}, secret_key(), algorithm=ALGORITHM
    )


def read_access_token(token: str) -> str | None:
    """토큰이 올바르면 사용자 번호를, 위조됐거나 만료됐으면 None을 돌려준다."""
    try:
        payload = jwt.decode(
            token,
            secret_key(),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        return None
    return payload["sub"]
