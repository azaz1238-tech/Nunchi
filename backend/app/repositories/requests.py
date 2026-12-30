"""확인 카드 조회."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Message, Request


def list_requests(
    db: Session, owner_id: str, status: str
) -> list[tuple[Request, Message]]:
    """내 카드와 근거 메시지. 최근에 만든 것부터 돌려준다."""
    query = (
        select(Request, Message)
        .join(Message, Message.id == Request.source_message_id)
        .where(Request.owner_id == owner_id, Request.status == status)
        .order_by(Request.id.desc())
    )
    return [tuple(row) for row in db.execute(query)]


def find_pending(db: Session, owner_id: str, message_id: int) -> Request | None:
    """이 메시지로 만들어 아직 처리하지 않은 내 카드."""
    query = select(Request).where(
        Request.owner_id == owner_id,
        Request.source_message_id == message_id,
        Request.status == "pending",
    )
    return db.scalars(query).first()
