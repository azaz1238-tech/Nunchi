"""개인 일정 저장. 확인 카드의 넣기와 일정 직접 등록이 함께 쓴다."""

from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Event, EventAttendee, User, now_kst
from app.repositories import events
from app.schemas import Conflict


def lock_user(db: Session, user: User) -> None:
    """같은 사람의 저장을 하나씩 처리한다. 확인하고 저장하는 일의 맨 처음에 부른다.

    버튼을 빠르게 두 번 눌러도 뒤의 요청은 앞의 저장이 끝난 뒤의 DB를 본다.
    그러려면 잠그기 전에 DB를 읽던 트랜잭션을 끝내야 해서 먼저 commit한다.
    """
    db.commit()
    db.refresh(user, with_for_update=True)


def add_personal_event(
    db: Session,
    user: User,
    title: str,
    start_at: datetime,
    end_at: datetime,
    *,
    ignore_conflict: bool = False,
) -> Event:
    """내 달력에 일정을 넣는다. 겹치면 409로 거절하고, ignore_conflict면 그대로 넣는다.

    lock_user를 먼저 부르고, commit은 부른 쪽이 한다. 다른 저장과 한 번에 처리하기 위해서다.
    """
    if not ignore_conflict:
        reject_conflicts(db, user, start_at, end_at)

    event = Event(
        title=title,
        start_at=start_at,
        end_at=end_at,
        scope="personal",
        created_by=user.user_id,
    )
    db.add(event)
    db.flush()  # 참석자에 넣을 일정 번호를 받는다
    db.add(
        EventAttendee(
            event_id=event.id,
            user_id=user.user_id,
            status="accepted",
            accepted_start_at=start_at,
            accepted_end_at=end_at,
            responded_at=now_kst(),
        )
    )
    return event


def find_conflicts(
    db: Session, user: User, start_at: datetime, end_at: datetime
) -> list[Conflict]:
    """이 시간과 겹치는 내 일정. 남의 일정은 나오지 않는다."""
    return [
        Conflict(
            id=event.id,
            title=event.title,
            start_at=mine.accepted_start_at,
            end_at=mine.accepted_end_at,
        )
        for event, mine in events.find_conflicts(db, user.user_id, start_at, end_at)
    ]


def reject_conflicts(
    db: Session, user: User, start_at: datetime, end_at: datetime
) -> None:
    conflicts = find_conflicts(db, user, start_at, end_at)
    if not conflicts:
        return
    raise HTTPException(
        status_code=409,
        detail={
            "code": "EVENT_CONFLICT",
            "message": "겹치는 일정이 있어요.",
            "conflicts": [c.model_dump(mode="json") for c in conflicts],
        },
    )
