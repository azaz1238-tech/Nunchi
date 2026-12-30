"""확인 카드. 카드 주인이 넣기를 눌러야만 일정이 달력에 들어간다."""

from datetime import datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Message, Request, RequestHistory, User
from app.repositories import requests
from app.schemas import Entities, RequestResponse, SourceMessage
from app.services.cards import build_card, fill_end_time, find_missing
from app.services.events import add_personal_event, lock_user
from app.services.extract import extract_request
from app.services.rooms import require_member

# 넣을 때 꼭 있어야 하는 항목. 참석자는 없어도 된다
NEEDED = {"title": "제목", "date": "날짜", "time": "시간"}


def error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message})


def card_data(card: Request, message: Message) -> RequestResponse:
    """저장한 카드를 응답 모양으로 바꾼다. target은 entities에서 꺼낸다."""
    return RequestResponse(
        id=card.id,
        status=card.status,
        source_message=SourceMessage(id=message.id, content=message.content),
        intent=card.intent,
        entities=card.entities,
        target=card.entities["target"],
        missing_fields=card.missing_fields,
        notice=None,
    )


def create_request(db: Session, user: User, message_id: int) -> RequestResponse:
    """메시지로 카드를 만든다. 달력에는 넣지 않는다."""
    message = db.get(Message, message_id)
    if message is None:
        raise error(404, "NOT_FOUND", "메시지를 찾을 수 없어요.")
    require_member(db, message.room_id, user)

    # 이미 만든 카드가 있으면 AI를 다시 부르지 않는다
    card = requests.find_pending(db, user.user_id, message.id)
    if card:
        return card_data(card, message)

    draft = build_card(
        extract_request(
            db,
            user,
            message.room_id,
            message.content,
            written_at=message.created_at,
            before_id=message.id,
        )
    )
    if draft.notice:
        raise error(422, "UNSUPPORTED_INTENT", draft.notice)

    # AI를 기다리는 사이 버튼을 또 눌렀을 수 있어 다시 확인한다
    lock_user(db, user)
    card = requests.find_pending(db, user.user_id, message.id)
    if card is None:
        card = Request(
            owner_id=user.user_id,
            source_message_id=message.id,
            intent=draft.intent,
            entities=draft.entities.model_dump(mode="json")
            | {"target": draft.target.model_dump()},
            missing_fields=draft.missing_fields,
        )
        db.add(card)
    db.commit()
    return card_data(card, message)


def list_requests(db: Session, user: User, status: str) -> list[RequestResponse]:
    rows = requests.list_requests(db, user.user_id, status)
    return [card_data(card, message) for card, message in rows]


def open_card(db: Session, user: User, request_id: int) -> Request:
    """처리할 카드를 찾는다. 내 카드가 아니거나 이미 처리했으면 거절한다."""
    lock_user(db, user)
    card = db.get(Request, request_id)
    if card is None:
        raise error(404, "NOT_FOUND", "카드를 찾을 수 없어요.")
    if card.owner_id != user.user_id:
        raise error(403, "NOT_OWNER", "카드 주인만 처리할 수 있어요.")
    if card.status != "pending":
        raise error(409, "ALREADY_HANDLED", "이미 처리한 카드예요.")
    return card


def add_history(
    db: Session, user: User, card: Request, to_status: str, changes: dict | None = None
) -> None:
    """처리 이력을 남긴다. 카드의 상태를 바꾸기 전에 부른다."""
    db.add(
        RequestHistory(
            request_id=card.id,
            from_status=card.status,
            to_status=to_status,
            changes=changes,
            actor_id=user.user_id,
        )
    )


def change_request(
    db: Session, user: User, request_id: int, entities: Entities
) -> RequestResponse:
    """카드의 내용을 고치고 빠진 항목을 다시 확인한다."""
    card = open_card(db, user, request_id)
    entities = fill_end_time(entities)
    after = entities.model_dump(mode="json")
    changed = [field for field in after if card.entities[field] != after[field]]
    if changed:
        changes = {
            "before": {field: card.entities[field] for field in changed},
            "after": {field: after[field] for field in changed},
        }
        add_history(db, user, card, "pending", changes)
        card.entities = card.entities | after
        card.missing_fields = find_missing(entities)
    db.commit()
    return card_data(card, db.get(Message, card.source_message_id))


def approve_request(
    db: Session, user: User, request_id: int, ignore_conflict: bool
) -> int:
    """일정을 내 달력에 넣고 카드를 끝낸다. 둘은 한 번에 저장된다."""
    card = open_card(db, user, request_id)
    entities = Entities.model_validate(card.entities)
    missing = [name for field, name in NEEDED.items() if not getattr(entities, field)]
    if missing:
        raise error(422, "MISSING_FIELDS", f"먼저 채워 주세요: {', '.join(missing)}")

    start_at = datetime.combine(entities.date, time.fromisoformat(entities.time))
    end_at = datetime.combine(entities.date, time.fromisoformat(entities.end_time))
    if end_at <= start_at:
        end_at += timedelta(days=1)  # 자정을 넘겨 끝나는 일정
    event = add_personal_event(
        db, user, entities.title, start_at, end_at, ignore_conflict=ignore_conflict
    )
    add_history(db, user, card, "approved")
    card.status = "approved"
    card.event_id = event.id
    db.commit()
    return event.id


def close_request(db: Session, user: User, request_id: int) -> None:
    """달력에 넣지 않고 카드를 닫는다."""
    card = open_card(db, user, request_id)
    add_history(db, user, card, "closed")
    card.status = "closed"
    db.commit()
