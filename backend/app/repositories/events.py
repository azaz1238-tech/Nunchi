"""일정 조회."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Event, EventAttendee

ON_CALENDAR = ("accepted", "reconfirm")  # 내 달력에 있는 일정의 상태


def find_conflicts(
    db: Session, user_id: str, start_at: datetime, end_at: datetime
) -> list[tuple[Event, EventAttendee]]:
    """이 시간과 겹치는 내 일정. 끝나자마자 시작하는 일정은 겹치지 않는다."""
    query = (
        select(Event, EventAttendee)
        .join(EventAttendee, EventAttendee.event_id == Event.id)
        .where(
            EventAttendee.user_id == user_id,
            EventAttendee.status.in_(ON_CALENDAR),
            EventAttendee.accepted_start_at < end_at,
            EventAttendee.accepted_end_at > start_at,
        )
        .order_by(EventAttendee.accepted_start_at, Event.id)
    )
    return [tuple(row) for row in db.execute(query)]


def list_events(
    db: Session, user_id: str, start_at: datetime, end_at: datetime
) -> list[tuple[Event, EventAttendee]]:
    """두 시각을 포함해 그 사이에 시작하는 내 일정. 먼저 시작하는 것부터."""
    query = (
        select(Event, EventAttendee)
        .join(EventAttendee, EventAttendee.event_id == Event.id)
        .where(
            EventAttendee.user_id == user_id,
            EventAttendee.status.in_(ON_CALENDAR),
            EventAttendee.accepted_start_at.between(start_at, end_at),
        )
        .order_by(EventAttendee.accepted_start_at, Event.id)
    )
    return [tuple(row) for row in db.execute(query)]
