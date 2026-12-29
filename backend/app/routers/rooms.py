"""채팅방과 메시지. 담당: 최진영"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.repositories import rooms
from app.schemas import (
    MemberResponse,
    MessageRequest,
    MessageResponse,
    ReadRequest,
    RoomResponse,
)
from app.services import rooms as room_service

router = APIRouter(prefix="/api/rooms", tags=["채팅"])

Database = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[RoomResponse])
def list_rooms(current_user: CurrentUser, database: Database):
    """내 채팅방과 안 읽은 개수."""
    return room_service.my_rooms(database, current_user)


@router.get("/{room_id}/members", response_model=list[MemberResponse])
def list_members(room_id: int, current_user: CurrentUser, database: Database):
    """참여자 목록."""
    room_service.require_member(database, room_id, current_user)
    return rooms.list_members(database, room_id)


@router.get("/{room_id}/messages", response_model=list[MessageResponse])
def list_messages(
    room_id: int,
    current_user: CurrentUser,
    database: Database,
    after_id: int | None = None,
    before_id: int | None = None,
):
    """메시지를 오래된 것부터 최대 50개 돌려준다."""
    room_service.require_member(database, room_id, current_user)
    rows = rooms.list_messages(
        database, room_id, after_id, before_id, room_service.MESSAGE_LIMIT
    )
    return [room_service.message_data(message, name) for message, name in rows]


@router.post("/{room_id}/messages", response_model=MessageResponse)
def send_message(
    room_id: int,
    request: MessageRequest,
    current_user: CurrentUser,
    database: Database,
):
    """메시지 보내기."""
    return room_service.send_message(database, room_id, current_user, request.content)


@router.put("/{room_id}/read", status_code=204)
def save_read(
    room_id: int,
    request: ReadRequest,
    current_user: CurrentUser,
    database: Database,
):
    """읽은 위치 저장."""
    room_service.save_read(
        database, room_id, current_user, request.last_read_message_id
    )
