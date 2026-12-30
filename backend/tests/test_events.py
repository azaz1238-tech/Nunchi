"""개인 달력 시험. 내 일정만 나오는지, 직접 등록한 일정이 맞게 저장되는지 확인한다."""

import secrets
from datetime import datetime

import pytest
from sqlalchemy import func, select

from app.deps import COOKIE_NAME
from app.models import Event, EventAttendee
from app.security import create_access_token


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_urlsafe(48))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)  # 달력은 AI 없이 동작한다


@pytest.fixture
def me(client, chat):
    client.cookies.set(COOKIE_NAME, create_access_token("ext_a"))
    return client


def add_event(db, start, end, title="회의", user="a", status="accepted", moved_to=None):
    """일정을 바로 넣는다. moved_to는 내가 수락한 뒤 원본 일정이 옮겨 간 시간이다."""
    accepted = [datetime.fromisoformat(value) for value in (start, end)]
    current = [datetime.fromisoformat(value) for value in moved_to or (start, end)]
    event = Event(
        title=title,
        start_at=current[0],
        end_at=current[1],
        scope="personal",
        created_by=f"ext_{user}",
    )
    db.add(event)
    db.flush()
    db.add(
        EventAttendee(
            event_id=event.id,
            user_id=f"ext_{user}",
            status=status,
            accepted_start_at=accepted[0],
            accepted_end_at=accepted[1],
        )
    )
    db.flush()
    return event.id


def get_events(client, first="2027-01-01", last="2027-01-31"):
    return client.get("/api/events", params={"from": first, "to": last})


def titles(response):
    assert response.status_code == 200, response.text
    return [event["title"] for event in response.json()]


def test_event_shape(me, db):
    event_id = add_event(db, "2027-01-06T14:00", "2027-01-06T15:00", "디자인 회의")
    response = get_events(me)
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": event_id,
            "title": "디자인 회의",
            "start_at": "2027-01-06T14:00:00",
            "end_at": "2027-01-06T15:00:00",
            "scope": "personal",
        }
    ]


def test_no_events(me):
    assert titles(get_events(me)) == []


def test_both_days_are_included(me, db):
    add_event(db, "2026-12-31T23:59:59", "2027-01-01T01:00", "전날")
    add_event(db, "2027-01-01T00:00", "2027-01-01T01:00", "첫날")
    add_event(db, "2027-01-31T23:59:59", "2027-02-01T01:00", "마지막 날")
    add_event(db, "2027-02-01T00:00", "2027-02-01T01:00", "다음 날")
    assert titles(get_events(me)) == ["첫날", "마지막 날"]


def test_overnight_event_is_only_on_its_first_day(me, db):
    add_event(db, "2027-01-06T23:00", "2027-01-07T01:00", "야간 점검")
    assert titles(get_events(me, "2027-01-06", "2027-01-06")) == ["야간 점검"]
    assert titles(get_events(me, "2027-01-07", "2027-01-07")) == []


def test_other_persons_event_is_hidden(me, db):
    add_event(db, "2027-01-06T14:00", "2027-01-06T15:00", "남의 일정", user="b")
    assert titles(get_events(me)) == []


@pytest.mark.parametrize(
    ("status", "shown"),
    [
        ("accepted", True),
        ("reconfirm", True),
        ("invited", False),
        ("declined", False),
    ],
)
def test_only_accepted_events_are_shown(me, db, status, shown):
    add_event(db, "2027-01-06T14:00", "2027-01-06T15:00", status=status)
    assert bool(titles(get_events(me))) is shown


def test_shows_the_time_i_accepted(me, db):
    add_event(
        db,
        "2027-01-06T14:00",
        "2027-01-06T15:00",
        status="reconfirm",
        moved_to=("2027-02-10T09:00", "2027-02-10T10:00"),
    )
    [event] = get_events(me).json()
    assert event["start_at"] == "2027-01-06T14:00:00"
    assert event["end_at"] == "2027-01-06T15:00:00"


def test_sorted_by_start_time(me, db):
    add_event(db, "2027-01-08T10:00", "2027-01-08T11:00", "셋째")
    add_event(db, "2027-01-06T10:00", "2027-01-06T11:00", "첫째")
    add_event(db, "2027-01-07T10:00", "2027-01-07T11:00", "둘째")
    assert titles(get_events(me)) == ["첫째", "둘째", "셋째"]


def test_last_possible_date(me):
    assert titles(get_events(me, "9999-12-31", "9999-12-31")) == []


def test_reversed_range_is_rejected(me):
    response = get_events(me, "2027-01-31", "2027-01-01")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_RANGE"


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"from": "2027-01-01"},
        {"to": "2027-01-31"},
        {"from": "2027-02-30", "to": "2027-03-01"},
    ],
)
def test_missing_or_wrong_date_is_rejected(me, params):
    assert me.get("/api/events", params=params).status_code == 422


def test_login_is_required(client):
    response = get_events(client)
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "NOT_LOGGED_IN"


NEW_EVENT = {
    "title": "디자인 회의",
    "start_at": "2027-01-06T14:00:00",
    "end_at": "2027-01-06T15:00:00",
}


def create(client, **changes):
    return client.post("/api/events", json=NEW_EVENT | changes)


def count_events(db):
    return db.scalar(select(func.count()).select_from(Event))


def test_created_event_is_on_my_calendar(me, db):
    response = create(me)
    assert response.status_code == 200, response.text
    created = response.json()
    assert created == NEW_EVENT | {"id": created["id"], "scope": "personal"}
    assert get_events(me).json() == [created]
    assert db.get(Event, created["id"]).created_by == "ext_a"


def test_conflict_is_not_saved(me, db):
    event_id = add_event(db, "2027-01-06T14:30", "2027-01-06T15:30", "기존 일정")
    response = create(me)
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "EVENT_CONFLICT"
    assert detail["conflicts"] == [
        {
            "id": event_id,
            "title": "기존 일정",
            "start_at": "2027-01-06T14:30:00",
            "end_at": "2027-01-06T15:30:00",
        }
    ]
    assert count_events(db) == 1


def test_conflict_is_saved_when_i_insist(me, db):
    add_event(db, "2027-01-06T14:30", "2027-01-06T15:30", "기존 일정")
    assert create(me, ignore_conflict=True).status_code == 200
    assert titles(get_events(me)) == ["디자인 회의", "기존 일정"]


def test_back_to_back_event_is_not_a_conflict(me, db):
    add_event(db, "2027-01-06T13:00", "2027-01-06T14:00")
    assert create(me).status_code == 200


def test_other_persons_event_is_not_a_conflict(me, db):
    add_event(db, "2027-01-06T14:00", "2027-01-06T15:00", user="b")
    assert create(me).status_code == 200


def test_overnight_event_can_be_created(me):
    response = create(me, start_at="2027-01-06T23:00", end_at="2027-01-07T01:00")
    assert response.status_code == 200
    assert response.json()["end_at"] == "2027-01-07T01:00:00"


@pytest.mark.parametrize(
    "end_at",
    [
        "2027-01-06T13:00:00",
        "2027-01-06T14:00:00",
        "2027-01-06T14:00:00.9",  # DB는 초까지만 저장해 시작과 같아진다
    ],
)
def test_end_must_be_after_start(me, db, end_at):
    response = create(me, end_at=end_at)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_RANGE"
    assert count_events(db) == 0


def test_title_is_trimmed(me):
    assert create(me, title="  디자인 회의 ").json()["title"] == "디자인 회의"
    assert create(me, title="가" * 200, ignore_conflict=True).status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"title": ""},
        {"title": "   "},
        {"title": "가" * 201},
        {"title": None},
        {"start_at": None},
        {"end_at": "2027-02-30T15:00:00"},
        # 시간대가 붙은 값을 그대로 저장하면 9시간이 어긋난다
        {"start_at": "2027-01-06T05:00:00Z"},
        {"end_at": "2027-01-06T15:00:00+09:00"},
    ],
)
def test_wrong_input_is_not_saved(me, db, changes):
    assert create(me, **changes).status_code == 422
    assert count_events(db) == 0


def test_login_is_required_to_create(client, db):
    response = create(client)
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "NOT_LOGGED_IN"
    assert count_events(db) == 0
