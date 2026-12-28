"""로그인 규칙."""

from sqlalchemy.orm import Session

from app.models import User
from app.repositories import users
from app.security import DUMMY_PASSWORD_HASH, verify_password


def authenticate(database: Session, login_id: str, password: str) -> User | None:
    """아이디와 비밀번호가 맞으면 사용자를, 아니면 None을 돌려준다."""
    user = users.find_by_login_id(database, login_id)

    # 아이디가 없어도 비밀번호 비교를 한 번 해서 응답 시간을 비슷하게 한다
    password_hash = user.password_hash if user is not None else DUMMY_PASSWORD_HASH
    if not verify_password(password, password_hash):
        return None
    return user
