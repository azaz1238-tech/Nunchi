from sqlalchemy import select

from app.models import Department, Role, Room, RoomMember, User
from scripts.load_rooms import DM_PAIRS, add_dm_rooms, add_team_rooms


def test_rooms_have_right_members_and_are_made_once(db):
    db.add_all(
        [
            Role(role="Employee", role_ko="사원", max_security_level=2),
            Department(department="가팀"),
            Department(department="나팀"),
        ]
    )
    db.flush()
    user_ids = sorted({u for pair in DM_PAIRS for u in pair})
    for i, user_id in enumerate(user_ids):
        db.add(
            User(
                user_id=user_id,
                login_id=user_id,
                password_hash="x",
                name="시험",
                role="Employee",
                department="가팀" if i == 0 else "나팀",
                max_security_level=2,
            )
        )
    db.flush()

    assert (add_team_rooms(db), add_dm_rooms(db)) == (2, len(DM_PAIRS))
    assert (add_team_rooms(db), add_dm_rooms(db)) == (0, 0)

    team_members = db.scalars(
        select(RoomMember.user_id).join(Room).where(Room.department == "나팀")
    )
    assert sorted(team_members) == user_ids[1:]
