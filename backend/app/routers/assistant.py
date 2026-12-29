"""점검 카드와 확인 카드. 담당: 서승범"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas import CardResponse, MessageRequest
from app.services import cards

router = APIRouter(prefix="/api", tags=["메시지 어시스턴트"])


@router.post("/rooms/{room_id}/check", response_model=CardResponse)
def check(
    room_id: int,
    request: MessageRequest,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """보내기 전의 글에서 빠진 정보를 찾는다. 저장하지 않는다."""
    return cards.check_message(db, current_user, room_id, request.content)
