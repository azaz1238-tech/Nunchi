"""점검 카드와 확인 카드. 담당: 서승범"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas import (
    ApproveRequest,
    ApproveResponse,
    CheckResponse,
    MessageRequest,
    RequestChange,
    RequestCreate,
    RequestResponse,
)
from app.services import cards, requests

router = APIRouter(prefix="/api", tags=["메시지 어시스턴트"])

Database = Annotated[Session, Depends(get_db)]


@router.post("/rooms/{room_id}/check", response_model=CheckResponse)
def check(
    room_id: int,
    request: MessageRequest,
    current_user: CurrentUser,
    db: Database,
):
    """보내기 전의 글에서 빠진 정보와 겹치는 내 일정을 찾는다. 저장하지 않는다."""
    return cards.check_message(db, current_user, room_id, request.content)


@router.post("/requests", response_model=RequestResponse)
def create_request(request: RequestCreate, current_user: CurrentUser, db: Database):
    """메시지로 확인 카드를 만든다. 달력에는 넣지 않는다."""
    return requests.create_request(db, current_user, request.message_id)


@router.get("/requests", response_model=list[RequestResponse])
def list_requests(
    current_user: CurrentUser,
    db: Database,
    status: Literal["pending", "approved", "closed"] = "pending",
):
    """내 확인 카드 목록."""
    return requests.list_requests(db, current_user, status)


@router.patch("/requests/{request_id}", response_model=RequestResponse)
def change_request(
    request_id: int, request: RequestChange, current_user: CurrentUser, db: Database
):
    """고치기."""
    return requests.change_request(db, current_user, request_id, request.entities)


@router.post("/requests/{request_id}/approve", response_model=ApproveResponse)
def approve_request(
    request_id: int, request: ApproveRequest, current_user: CurrentUser, db: Database
):
    """넣기. 이때만 달력에 저장한다."""
    event_id = requests.approve_request(
        db, current_user, request_id, request.ignore_conflict
    )
    return ApproveResponse(event_id=event_id)


@router.post("/requests/{request_id}/close", status_code=204)
def close_request(request_id: int, current_user: CurrentUser, db: Database):
    """닫기."""
    requests.close_request(db, current_user, request_id)
