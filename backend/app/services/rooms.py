"""채팅의 규칙과 저장. 참여자 확인(require_member)은 다른 API에서도 쓴다."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Message, RoomMember, User
from app.repositories import rooms

# 한 번에 돌려주는 메시지 수
MESSAGE_LIMIT = 50


def require_member(database: Session, room_id: int, user: User) -> RoomMember:
    """참여자가 아니면 403으로 거절한다. 없는 방도 똑같이 답해 있는지 알 수 없게 한다."""
    member = rooms.find_member(database, room_id, user.user_id)
    if member is None:
        raise HTTPException(
            status_code=403,
            detail={"code": "NOT_MEMBER", "message": "참여하지 않은 채팅방이에요."},
        )
    return member


def my_rooms(database: Session, user: User) -> list[dict]:
    """내 방 목록에 이름, 안 읽은 개수, 마지막 메시지를 채운다."""
    counts = rooms.unread_counts(database, user.user_id)
    partners = rooms.partner_names(database, user.user_id)
    lasts = rooms.last_messages(database, user.user_id)
    return [
        {
            "id": room.id,
            # 1:1 대화는 이름을 저장하지 않으므로 상대방 이름을 넣는다
            "name": partners.get(room.id, "") if room.type == "dm" else room.name,
            "type": room.type,
            "unread_count": counts.get(room.id, 0),
            "last_message": message_data(*lasts[room.id]) if room.id in lasts else None,
        }
        for room in rooms.list_rooms(database, user.user_id)
    ]


def message_data(message: Message, sender_name: str) -> dict:
    """메시지를 응답 모양으로 바꾼다."""
    return {
        "id": message.id,
        "sender_id": message.sender_id,
        "sender_name": sender_name,
        "content": message.content,
        "created_at": message.created_at,
    }


def send_message(database: Session, room_id: int, user: User, content: str) -> dict:
    """메시지를 저장한다. AI를 부르지 않으므로 AI가 멈춰도 동작한다."""
    require_member(database, room_id, user)
    message = Message(room_id=room_id, sender_id=user.user_id, content=content)
    database.add(message)
    database.commit()
    return message_data(message, user.name)


def save_read(database: Session, room_id: int, user: User, message_id: int) -> None:
    """마지막으로 읽은 메시지를 저장한다."""
    member = require_member(database, room_id, user)
    if rooms.find_message(database, room_id, message_id) is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "NOT_FOUND", "message": "메시지를 찾을 수 없어요."},
        )
    # 늦게 도착한 요청이 읽은 위치를 뒤로 되돌리지 않게 한다
    if message_id > (member.last_read_message_id or 0):
        member.last_read_message_id = message_id
        database.commit()
