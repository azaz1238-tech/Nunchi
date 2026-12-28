import pytest
from sqlalchemy.exc import DBAPIError

from app.models import Department, Room


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_team_room_needs_department(db):
    db.add(Department(department="시험 부서"))
    db.flush()
    db.add(Room(name="팀 방", type="team", department="시험 부서"))
    db.commit()

    db.add(Room(name="부서 없는 팀 방", type="team"))
    with pytest.raises(DBAPIError):
        db.commit()
