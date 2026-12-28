"""요청과 응답의 모양."""

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    """로그인 요청. 길이를 제한해 지나치게 큰 입력을 막는다."""

    login_id: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


class UserResponse(BaseModel):
    """로그인한 사용자 정보. 비밀번호 해시는 절대 넣지 않는다."""

    # DB에서 읽은 User 객체를 그대로 변환할 수 있게 한다
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    name: str
    role: str
    department: str
    max_security_level: int
