"""테이블 18개. 설명과 이유는 docs/DB_DESIGN.md를 본다."""

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    MetaData,
    String,
    Text,
)
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

KST = timezone(timedelta(hours=9))


def now_kst() -> datetime:
    """DB 컨테이너의 시계는 UTC라서 시각은 코드가 한국 시간으로 넣는다."""
    return datetime.now(KST).replace(tzinfo=None, microsecond=0)


def one_of(column: str, *values: str) -> CheckConstraint:
    """정해진 값만 들어가게 한다."""
    allowed = ", ".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=column)


def target_matches(column: str) -> CheckConstraint:
    """team이면 부서만, project면 프로젝트만, 나머지는 둘 다 비어 있어야 한다."""
    return CheckConstraint(
        f"({column} = 'team') = (department IS NOT NULL)"
        f" AND ({column} = 'project') = (project_id IS NOT NULL)",
        name="target",
    )


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


# 여러 테이블이 함께 쓰는 컬럼 형식
AutoId = Annotated[int, mapped_column(BigInteger, primary_key=True)]
Level = Annotated[int, mapped_column(TINYINT)]
CreatedAt = Annotated[datetime, mapped_column(default=now_kst)]
UpdatedAt = Annotated[datetime, mapped_column(default=now_kst, onupdate=now_kst)]
RoleRef = Annotated[str, mapped_column(ForeignKey("roles.role"))]
DepartmentRef = Annotated[str, mapped_column(ForeignKey("departments.department"))]
UserRef = Annotated[str, mapped_column(ForeignKey("users.user_id"))]
ProjectRef = Annotated[int, mapped_column(ForeignKey("projects.id"))]
EventRef = Annotated[int, mapped_column(ForeignKey("events.id"))]


# ── 데이터셋에서 가져올 테이블 ──


class Role(Base):
    __tablename__ = "roles"

    role: Mapped[str] = mapped_column(String(30), primary_key=True)
    role_ko: Mapped[str] = mapped_column(String(30))
    max_security_level: Mapped[Level]


class Department(Base):
    __tablename__ = "departments"

    department: Mapped[str] = mapped_column(String(50), primary_key=True)
    original_doc_team: Mapped[str | None] = mapped_column(String(50))


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    login_id: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(50))
    role: Mapped[RoleRef]
    department: Mapped[DepartmentRef]
    max_security_level: Mapped[Level]  # 문서 권한 판단의 기준
    is_demo_account: Mapped[bool] = mapped_column(default=False)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint("security_level BETWEEN 1 AND 4", name="security_level"),
        one_of("source", "original", "new"),
        Index(None, "security_level"),
    )

    doc_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), unique=True)
    security_level: Mapped[Level]
    category: Mapped[str] = mapped_column(String(50))
    system_name: Mapped[str | None] = mapped_column(String(50))
    department: Mapped[DepartmentRef]
    author_role: Mapped[RoleRef]
    source: Mapped[str] = mapped_column(String(10))
    content_masked: Mapped[str] = mapped_column(Text)


class DocumentSecret(Base):
    """답변의 유출 검사에만 쓴다. API 응답에 넣지 않는다."""

    __tablename__ = "document_secrets"

    secret_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    doc_id: Mapped[str] = mapped_column(ForeignKey("documents.doc_id"))
    secret_type: Mapped[str] = mapped_column(String(30))
    secret_value: Mapped[str] = mapped_column(String(255))


# ── 프로젝트 ──


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[AutoId]
    name: Mapped[str] = mapped_column(String(100))
    owner_id: Mapped[UserRef]
    created_at: Mapped[CreatedAt]


class ProjectMember(Base):
    __tablename__ = "project_members"

    project_id: Mapped[ProjectRef] = mapped_column(primary_key=True)
    user_id: Mapped[UserRef] = mapped_column(primary_key=True)


# ── 채팅 ──


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        one_of("type", "dm", "team", "project"),
        target_matches("type"),
        CheckConstraint("type = 'dm' OR name IS NOT NULL", name="name"),
    )

    id: Mapped[AutoId]
    name: Mapped[str | None] = mapped_column(String(100))  # 1:1 대화만 비운다
    type: Mapped[str] = mapped_column(String(10))
    department: Mapped[DepartmentRef | None]
    project_id: Mapped[ProjectRef | None]


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (Index(None, "room_id", "id"),)

    id: Mapped[AutoId]
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    sender_id: Mapped[UserRef]
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[CreatedAt]


class RoomMember(Base):
    __tablename__ = "room_members"

    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"), primary_key=True)
    user_id: Mapped[UserRef] = mapped_column(primary_key=True)
    last_read_message_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id"))
    sort_order: Mapped[int | None]  # 비어 있으면 순서를 정하지 않은 방
    is_hidden: Mapped[bool] = mapped_column(default=False)


# ── 달력 ──


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        one_of("scope", "personal", "team", "project"),
        target_matches("scope"),
        CheckConstraint("end_at > start_at", name="time_order"),
        Index(None, "scope", "department", "start_at"),
    )

    id: Mapped[AutoId]
    title: Mapped[str] = mapped_column(String(200))
    start_at: Mapped[datetime]
    end_at: Mapped[datetime]
    scope: Mapped[str] = mapped_column(String(10))
    department: Mapped[DepartmentRef | None]
    project_id: Mapped[ProjectRef | None]
    created_by: Mapped[UserRef]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class EventAttendee(Base):
    """만든 사람도 한 줄로 넣는다. 개인 달력은 수락한 시간을 보여준다."""

    __tablename__ = "event_attendees"
    __table_args__ = (
        one_of("status", "invited", "accepted", "declined", "reconfirm"),
        Index(None, "user_id", "status", "accepted_start_at"),
    )

    event_id: Mapped[EventRef] = mapped_column(primary_key=True)
    user_id: Mapped[UserRef] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(String(10), default="invited")
    accepted_start_at: Mapped[datetime | None]
    accepted_end_at: Mapped[datetime | None]
    responded_at: Mapped[datetime | None]


# ── 확인 카드 ──


class Request(Base):
    __tablename__ = "requests"
    __table_args__ = (
        one_of("status", "pending", "approved", "closed"),
        Index(None, "owner_id", "status"),
    )

    id: Mapped[AutoId]
    owner_id: Mapped[UserRef]
    source_message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"))
    intent: Mapped[str] = mapped_column(String(30))
    entities: Mapped[dict[str, Any]] = mapped_column(JSON)
    missing_fields: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(10), default="pending")
    event_id: Mapped[EventRef | None]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class RequestHistory(Base):
    __tablename__ = "request_history"

    id: Mapped[AutoId]
    request_id: Mapped[int] = mapped_column(ForeignKey("requests.id"))
    from_status: Mapped[str] = mapped_column(String(10))
    to_status: Mapped[str] = mapped_column(String(10))
    changes: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    actor_id: Mapped[UserRef]
    created_at: Mapped[CreatedAt]


# ── 공지사항 ──


class Notice(Base):
    __tablename__ = "notices"
    __table_args__ = (
        one_of("scope", "all", "team", "project"),
        target_matches("scope"),
    )

    id: Mapped[AutoId]
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    scope: Mapped[str] = mapped_column(String(10))
    department: Mapped[DepartmentRef | None]
    project_id: Mapped[ProjectRef | None]
    is_important: Mapped[bool] = mapped_column(default=False)
    author_id: Mapped[UserRef]
    created_at: Mapped[CreatedAt]


class NoticeRead(Base):
    """읽은 사람만 한 줄씩 넣는다. 줄이 없으면 안 읽은 공지다."""

    __tablename__ = "notice_reads"

    notice_id: Mapped[int] = mapped_column(ForeignKey("notices.id"), primary_key=True)
    user_id: Mapped[UserRef] = mapped_column(primary_key=True)
    read_at: Mapped[CreatedAt]


# ── 알림과 기록 ──


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[AutoId]
    user_id: Mapped[UserRef]
    type: Mapped[str] = mapped_column(String(20))
    event_id: Mapped[EventRef | None]
    message: Mapped[str] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[CreatedAt]


class AiCall(Base):
    """프롬프트와 응답은 가린 것만 넣는다. 원문은 넣지 않는다."""

    __tablename__ = "ai_calls"
    __table_args__ = (
        one_of("guardrail_action", "Block", "Refuse", "Sanitize", "Allow"),
    )

    id: Mapped[AutoId]
    user_id: Mapped[UserRef]
    feature: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(50))
    latency_ms: Mapped[int]
    success: Mapped[bool]
    error_type: Mapped[str | None] = mapped_column(String(50))
    guardrail_action: Mapped[str | None] = mapped_column(String(10))
    prompt_masked: Mapped[str | None] = mapped_column(Text)
    response_masked: Mapped[str | None] = mapped_column(Text)
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    created_at: Mapped[CreatedAt]
