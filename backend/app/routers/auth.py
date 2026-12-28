"""로그인. 담당: 최진영"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import COOKIE_NAME, CurrentUser
from app.schemas import LoginRequest, UserResponse
from app.security import create_access_token, token_lifetime_seconds
from app.services.auth import authenticate

router = APIRouter(prefix="/api/auth", tags=["로그인"])

# 쿠키를 만들 때와 지울 때 똑같이 써야 하는 설정
COOKIE_OPTIONS = {
    "path": "/",
    "httponly": True,  # 화면의 자바스크립트가 토큰을 읽지 못한다
    "samesite": "lax",  # 다른 사이트에서 보낸 POST 요청에는 쿠키가 붙지 않는다
    "secure": False,  # 개발 서버가 http라서 끈다. https로 배포하면 True로 바꾼다
}


@router.post("/login", response_model=UserResponse)
def login(
    request: LoginRequest,
    response: Response,
    database: Annotated[Session, Depends(get_db)],
):
    """아이디와 비밀번호가 맞으면 토큰을 쿠키에 담아 준다."""
    user = authenticate(database, request.login_id, request.password)

    # 어느 쪽이 틀렸는지 알려 주지 않는다
    if user is None:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "LOGIN_FAILED",
                "message": "아이디 또는 비밀번호가 올바르지 않아요.",
            },
        )

    response.set_cookie(
        key=COOKIE_NAME,
        value=create_access_token(user.user_id),
        max_age=token_lifetime_seconds(),
        **COOKIE_OPTIONS,
    )
    return user


@router.post("/logout", status_code=204)
def logout(response: Response):
    """쿠키를 지운다. 로그인하지 않은 상태에서 불러도 204다."""
    response.delete_cookie(key=COOKIE_NAME, **COOKIE_OPTIONS)


@router.get("/me", response_model=UserResponse)
def me(current_user: CurrentUser):
    """지금 로그인한 사용자를 알려 준다."""
    return current_user
