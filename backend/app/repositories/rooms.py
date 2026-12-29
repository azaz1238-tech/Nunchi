"""채팅방, 참여자, 메시지 조회."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Message, Room, RoomMember, User


def find_member(database: Session, room_id: int, user_id: str) -> RoomMember | None:
    """이 방의 참여자 정보를 찾는다. 참여하지 않았으면 None."""
    return database.get(RoomMember, (room_id, user_id))


def list_rooms(database: Session, user_id: str) -> list[Room]:
    """내가 참여한 방. 팀과 프로젝트 방을 먼저, 1:1 대화를 뒤에 둔다."""
    query = (
        select(Room)
        .join(RoomMember, RoomMember.room_id == Room.id)
        .where(RoomMember.user_id == user_id)
        .order_by(Room.type == "dm", Room.id)
    )
    return list(database.scalars(query))


def unread_counts(database: Session, user_id: str) -> dict[int, int]:
    """방마다 마지막으로 읽은 뒤에 다른 사람이 보낸 메시지 수. 없는 방은 빠진다."""
    query = (
        select(Message.room_id, func.count())
        .join(
            RoomMember,
            (RoomMember.room_id == Message.room_id) & (RoomMember.user_id == user_id),
        )
        .where(
            Message.sender_id != user_id,
            # 한 번도 읽지 않았으면 처음부터 센다
            Message.id > func.coalesce(RoomMember.last_read_message_id, 0),
        )
        .group_by(Message.room_id)
    )
    return {room_id: count for room_id, count in database.execute(query)}


def last_messages(database: Session, user_id: str) -> dict[int, tuple[Message, str]]:
    """내 방마다 마지막 메시지와 보낸 사람 이름. 메시지가 없는 방은 빠진다."""
    my_rooms = select(RoomMember.room_id).where(RoomMember.user_id == user_id)
    # 번호가 가장 큰 메시지가 마지막 메시지다
    last_ids = (
        select(func.max(Message.id))
        .where(Message.room_id.in_(my_rooms))
        .group_by(Message.room_id)
    )
    query = (
        select(Message, User.name)
        .join(User, User.user_id == Message.sender_id)
        .where(Message.id.in_(last_ids))
    )
    return {
        message.room_id: (message, name) for message, name in database.execute(query)
    }


def partner_names(database: Session, user_id: str) -> dict[int, str]:
    """1:1 대화의 상대방 이름. 방 번호로 찾는다."""
    my_rooms = select(RoomMember.room_id).where(RoomMember.user_id == user_id)
    query = (
        select(RoomMember.room_id, User.name)
        .join(Room, Room.id == RoomMember.room_id)
        .join(User, User.user_id == RoomMember.user_id)
        .where(
            Room.type == "dm",
            Room.id.in_(my_rooms),
            RoomMember.user_id != user_id,
        )
    )
    return {room_id: name for room_id, name in database.execute(query)}


def list_members(database: Session, room_id: int) -> list[User]:
    """방의 참여자 목록."""
    query = (
        select(User)
        .join(RoomMember, RoomMember.user_id == User.user_id)
        .where(RoomMember.room_id == room_id)
        .order_by(User.user_id)
    )
    return list(database.scalars(query))


def list_messages(
    database: Session,
    room_id: int,
    after_id: int | None,
    before_id: int | None,
    limit: int,
) -> list[tuple[Message, str]]:
    """메시지와 보낸 사람 이름을 오래된 것부터 돌려준다."""
    query = (
        select(Message, User.name)
        .join(User, User.user_id == Message.sender_id)
        .where(Message.room_id == room_id)
    )
    if before_id is not None:
        query = query.where(Message.id < before_id)

    if after_id is not None:
        # 새 메시지 확인: 본 것 다음부터 순서대로 가져온다
        query = query.where(Message.id > after_id).order_by(Message.id).limit(limit)
        return [tuple(row) for row in database.execute(query)]

    # 처음 들어오거나 지난 메시지 보기: 최근 것을 골라 순서를 뒤집는다
    query = query.order_by(Message.id.desc()).limit(limit)
    return [tuple(row) for row in database.execute(query)][::-1]


def find_message(database: Session, room_id: int, message_id: int) -> Message | None:
    """이 방의 메시지를 찾는다. 다른 방의 메시지면 None."""
    query = select(Message).where(Message.id == message_id, Message.room_id == room_id)
    return database.scalar(query)
