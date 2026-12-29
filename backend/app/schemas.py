"""요청과 응답의 모양."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class LoginRequest(BaseModel):
    """로그인 요청. 길이를 제한해 지나치게 큰 입력을 막는다."""

    login_id: str = Field(min_length=1, max_length=20)
    password: str = Field(min_length=1, max_length=64)


class UserResponse(BaseModel):
    """로그인한 사용자 정보. 비밀번호 해시는 절대 넣지 않는다."""

    # DB에서 읽은 User 객체를 그대로 변환할 수 있게 한다
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    name: str
    role: str
    department: str
    max_security_level: int


class QuestionRequest(BaseModel):
    """AI 질문. 빈 글은 받지 않는다."""

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class Source(BaseModel):
    title: str


class QuestionResponse(BaseModel):
    """AI 답변. 화면은 result와 관계없이 answer를 보여준다."""

    # 공격 판정을 만들면 sanitized, blocked, refused를 더한다
    result: Literal["answered", "not_found"]
    answer: str
    sources: list[Source]


class LastMessage(BaseModel):
    """방 목록에 미리 보여 줄 마지막 메시지."""

    sender_name: str
    content: str
    created_at: datetime


class RoomResponse(BaseModel):
    """채팅방 목록의 한 줄."""

    id: int
    name: str
    type: str
    unread_count: int
    last_message: LastMessage | None


class MemberResponse(BaseModel):
    """채팅방 참여자."""

    model_config = ConfigDict(from_attributes=True)

    user_id: str
    name: str


class MessageRequest(BaseModel):
    """보낼 메시지. 빈칸만 있는 글은 받지 않는다."""

    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class MessageResponse(BaseModel):
    """메시지 한 건."""

    id: int
    sender_id: str
    sender_name: str
    content: str
    created_at: datetime


class ReadRequest(BaseModel):
    """마지막으로 읽은 메시지 번호."""

    last_read_message_id: int
