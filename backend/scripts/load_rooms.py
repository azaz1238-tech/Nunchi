"""MVP에서 쓸 채팅방을 미리 만든다. load_data.py가 함께 실행한다."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Department, Room, RoomMember, User

# 시연 계정끼리의 1:1 대화
DM_PAIRS = [
    ("USR_001", "USR_020"),  # 개발팀 팀장, 운영팀 사원
    ("USR_001", "USR_076"),  # 개발팀 팀장, 개발팀 인턴
    ("USR_001", "USR_085"),  # 개발팀 팀장, 개발팀 협력사 직원
]


def add_room(db: Session, room: Room, user_ids: list[str]) -> None:
    db.add(room)
    db.flush()  # 방 번호를 받는다
    db.add_all(RoomMember(room_id=room.id, user_id=u) for u in user_ids)


def add_team_rooms(db: Session) -> int:
    """부서마다 팀 방을 하나 만들고 부서원을 모두 넣는다. 이미 있으면 건너뛴다."""
    existing = set(db.scalars(select(Room.department).where(Room.type == "team")))
    departments = [
        d for d in db.scalars(select(Department.department)) if d not in existing
    ]
    for department in departments:
        members = db.scalars(select(User.user_id).where(User.department == department))
        room = Room(name=department, type="team", department=department)
        add_room(db, room, list(members))
    return len(departments)


def add_dm_rooms(db: Session) -> int:
    """시연 계정의 1:1 대화를 만든다. 이미 있으면 건너뛴다."""
    rows = db.execute(
        select(RoomMember.room_id, RoomMember.user_id)
        .join(Room, Room.id == RoomMember.room_id)
        .where(Room.type == "dm")
    )
    members: dict[int, set[str]] = {}
    for room_id, user_id in rows:
        members.setdefault(room_id, set()).add(user_id)
    new = [pair for pair in DM_PAIRS if set(pair) not in members.values()]
    for pair in new:
        add_room(db, Room(type="dm"), list(pair))
    return len(new)
