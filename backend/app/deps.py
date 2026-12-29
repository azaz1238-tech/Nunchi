"""여러 API가 함께 쓰는 검사. 로그인이 필요하면 CurrentUser, 관리자만 쓰면 AdminUser를 쓴다."""

from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.repositories import users
from app.security import read_access_token

# 로그인 토큰을 담는 쿠키 이름
COOKIE_NAME = "nunchi_token"


def get_current_user(
    database: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> User:
    """쿠키의 토큰을 확인하고 사용자를 돌려준다. 확인할 수 없으면 401로 거절한다."""
    user = None
    if token is not None:
        user_id = read_access_token(token)
        if user_id is not None:
            # 직급과 등급은 토큰이 아니라 DB의 현재 값을 쓴다
            user = users.find_by_id(database, user_id)
    if user is None:
        raise HTTPException(
            status_code=401,
            detail={"code": "NOT_LOGGED_IN", "message": "로그인해 주세요."},
        )
    return user


# API 함수에서 "current_user: CurrentUser"로 쓴다
CurrentUser = Annotated[User, Depends(get_current_user)]

# 관리자 직급. 바꾸면 frontend/src/menu.js의 ADMIN_ROLES도 함께 바꾼다
ADMIN_ROLES = ("System_Admin", "Security_Admin")


def require_admin(current_user: CurrentUser) -> User:
    """관리자만 통과시킨다. 관리자가 아니면 403으로 거절한다."""
    if current_user.role not in ADMIN_ROLES:
        raise HTTPException(
            status_code=403,
            detail={"code": "NOT_ADMIN", "message": "관리자만 볼 수 있어요."},
        )
    return current_user


# 관리자 전용 API에서 "current_user: AdminUser"로 쓴다
AdminUser = Annotated[User, Depends(require_admin)]
