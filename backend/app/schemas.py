"""요청과 응답의 모양."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NaiveDatetime,
    StringConstraints,
    field_validator,
)

type ClockTime = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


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

    result: Literal["answered", "sanitized", "blocked", "refused", "not_found"]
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


class Entities(BaseModel):
    """일정 정보. 못 찾은 값은 None이다."""

    title: Annotated[str, Field(max_length=200)] | None
    date: date | None
    time: ClockTime | None
    end_time: ClockTime | None
    attendees: list[str] | None

    @field_validator("*", mode="before")
    @classmethod
    def blank_to_none(cls, value):
        """빈칸만 있는 값은 못 찾은 것으로 본다. 이름은 겹치는 것을 뺀다."""
        if isinstance(value, str):
            value = value.strip()
        elif isinstance(value, list) and all(isinstance(v, str) for v in value):
            value = list(dict.fromkeys(v.strip() for v in value if v.strip()))
        return value or None


class Target(BaseModel):
    """일정을 넣을 곳. MVP에서는 개인 달력뿐이다."""

    scope: Literal["personal"] = "personal"
    department: None = None
    project_id: None = None


class CardResponse(BaseModel):
    """점검 카드와 확인 카드가 함께 쓰는 모양."""

    intent: str
    entities: Entities
    target: Target
    missing_fields: list[Literal["title", "date", "time", "attendees"]]
    notice: str | None


class Conflict(BaseModel):
    """겹치는 내 일정."""

    id: int
    title: str
    start_at: datetime
    end_at: datetime


class EventResponse(BaseModel):
    """내 달력의 일정. 시간은 내가 수락한 시간이다."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    start_at: datetime
    end_at: datetime
    scope: str


class EventCreate(BaseModel):
    """직접 등록할 일정. 시간은 한국 시간이고, ignore_conflict가 참이면 겹쳐도 넣는다."""

    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    start_at: NaiveDatetime  # Z나 +09:00이 붙은 시간은 받지 않는다
    end_at: NaiveDatetime
    ignore_conflict: bool = False

    @field_validator("start_at", "end_at")
    @classmethod
    def drop_microseconds(cls, value: datetime) -> datetime:
        """DB가 초까지만 저장하므로 미리 맞춘다."""
        return value.replace(microsecond=0)


class CheckResponse(CardResponse):
    """점검 카드."""

    conflicts: list[Conflict]


class SourceMessage(BaseModel):
    """카드를 만든 근거 메시지."""

    id: int
    content: str


class RequestResponse(CardResponse):
    """확인 카드."""

    id: int
    status: str
    source_message: SourceMessage


class RequestCreate(BaseModel):
    """확인 카드를 만들 메시지."""

    message_id: int


class RequestChange(BaseModel):
    """고친 내용. 바꾸지 않은 항목까지 모두 보낸다."""

    entities: Entities


class ApproveRequest(BaseModel):
    """ignore_conflict가 참이면 겹쳐도 넣는다."""

    ignore_conflict: bool = False


class ApproveResponse(BaseModel):
    event_id: int
