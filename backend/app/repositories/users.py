"""users 테이블 조회."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


def find_by_login_id(database: Session, login_id: str) -> User | None:
    """로그인 아이디로 사용자를 찾는다. 없으면 None."""
    return database.scalar(select(User).where(User.login_id == login_id))


def find_by_id(database: Session, user_id: str) -> User | None:
    """사용자 번호로 사용자를 찾는다. 없으면 None."""
    return database.get(User, user_id)
