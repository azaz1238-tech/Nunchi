"""확인 카드 시험. 본인이 넣기를 누른 일정만 달력에 들어가는지 확인한다."""

import json
import secrets
from datetime import datetime

import pytest
from sqlalchemy import func, select

from app.deps import COOKIE_NAME
from app.models import (
    AiCall,
    Event,
    EventAttendee,
    Message,
    Request,
    RequestHistory,
)
from app.security import create_access_token

ENTITIES = {
    "title": "디자인 회의",
    "date": "2027-01-06",
    "time": "14:00",
    "end_time": "15:00",
    "attendees": ["박나래"],
}


@pytest.fixture(autouse=True)
def jwt_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_urlsafe(48))


@pytest.fixture
def me(client, chat):
    login(client, "a")
    return client


def login(client, key):
    client.cookies.set(COOKIE_NAME, create_access_token(f"ext_{key}"))


def say(db, room_id, content="1월 6일 2시에 디자인 회의 해요", **options):
    message = Message(room_id=room_id, sender_id="ext_b", content=content, **options)
    db.add(message)
    db.flush()
    return message.id


def add_card(db, chat, owner="a", status="pending", **changes):
    """AI를 거치지 않고 카드를 바로 넣는다."""
    entities = ENTITIES | changes
    required = ("title", "date", "time", "attendees")
    card = Request(
        owner_id=f"ext_{owner}",
        source_message_id=say(db, chat["room"]),
        intent="schedule_create",
        entities=entities
        | {"target": {"scope": "personal", "department": None, "project_id": None}},
        missing_fields=[f for f in required if entities[f] is None],
        status=status,
    )
    db.add(card)
    db.flush()
    return card.id


def add_event(db, start, end, user="a", status="accepted", title="기존 일정"):
    event = Event(
        title=title,
        start_at=datetime.fromisoformat(start),
        end_at=datetime.fromisoformat(end),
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
            accepted_start_at=event.start_at,
            accepted_end_at=event.end_at,
        )
    )
    db.flush()
    return event.id


def count(db, table):
    return db.scalar(select(func.count()).select_from(table))


def create(client, message_id):
    return client.post("/api/requests", json={"message_id": message_id})


def approve(client, card_id, **body):
    return client.post(f"/api/requests/{card_id}/approve", json=body)


def change(client, card_id, **changes):
    return client.patch(
        f"/api/requests/{card_id}", json={"entities": ENTITIES | changes}
    )


def close(client, card_id):
    return client.post(f"/api/requests/{card_id}/close")


def code(response):
    return response.status_code, response.json()["detail"]["code"]


# ── 만들기 ──


def test_create_returns_card_and_adds_no_event(me, db, chat, claude_extracts):
    claude_extracts(**ENTITIES | {"end_time": None, "attendees": None})
    message_id = say(db, chat["room"])

    response = create(me, message_id)

    assert response.status_code == 200
    card = response.json()
    assert card == {
        "id": card["id"],
        "status": "pending",
        "source_message": {
            "id": message_id,
            "content": "1월 6일 2시에 디자인 회의 해요",
        },
        "intent": "schedule_create",
        "entities": ENTITIES | {"attendees": None},
        "target": {"scope": "personal", "department": None, "project_id": None},
        "missing_fields": ["attendees"],
        "notice": None,
    }
    saved = db.get(Request, card["id"])
    assert (saved.owner_id, saved.status) == ("ext_a", "pending")
    assert saved.entities["target"]["scope"] == "personal"
    assert count(db, Event) == count(db, EventAttendee) == 0


def test_create_reads_message_as_of_when_it_was_sent(me, db, chat, claude_extracts):
    """며칠 뒤에 눌러도 "내일"은 보낸 날이 기준이고, 뒤의 대화는 보지 않는다."""
    sent = claude_extracts(**ENTITIES)
    say(db, chat["room"], "앞의 글")
    picked = say(db, chat["room"], "내일 회의", created_at=datetime(2026, 12, 21, 9, 0))
    say(db, chat["room"], "뒤의 글")

    create(me, picked)

    content = json.loads(sent[0]["messages"][0]["content"])
    assert content["text"] == "내일 회의"
    assert content["written_at"] == "2026-12-21(월) 09:00"
    assert [m["text"] for m in content["recent_messages"]] == ["앞의 글"]


def test_create_again_returns_my_pending_card(me, db, chat, claude_extracts):
    sent = claude_extracts(**ENTITIES)
    message_id = say(db, chat["room"])

    first, second = create(me, message_id), create(me, message_id)

    assert first.json() == second.json()
    assert (count(db, Request), len(sent)) == (1, 1)


def test_create_does_not_return_card_of_others(me, db, chat, claude_extracts):
    claude_extracts(**ENTITIES)
    message_id = say(db, chat["room"])
    mine = create(me, message_id).json()["id"]
    login(me, "b")
    assert create(me, message_id).json()["id"] != mine


def test_create_after_closing_makes_new_card(me, db, chat, claude_extracts):
    claude_extracts(**ENTITIES)
    message_id = say(db, chat["room"])
    first = create(me, message_id).json()["id"]
    close(me, first)
    assert create(me, message_id).json()["id"] != first


def test_create_rejects_other_kinds_of_request(me, db, chat, claude_extracts):
    claude_extracts("file_search")
    response = create(me, say(db, chat["room"]))
    assert code(response) == (422, "UNSUPPORTED_INTENT")
    assert response.json()["detail"]["message"] == "AI 질문에서 찾아보세요."
    assert count(db, Request) == 0


def test_create_rejects_message_of_other_room(me, db, chat, claude_extracts):
    sent = claude_extracts(**ENTITIES)
    assert code(create(me, say(db, chat["other"]))) == (403, "NOT_MEMBER")
    assert sent == []


def test_create_rejects_missing_message(me, claude_extracts):
    sent = claude_extracts(**ENTITIES)
    assert code(create(me, 999999999)) == (404, "NOT_FOUND")
    assert sent == []


def test_create_saves_nothing_when_ai_fails(me, db, chat, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert code(create(me, say(db, chat["room"]))) == (503, "AI_UNAVAILABLE")
    assert count(db, Request) == 0


# ── 목록 ──


def test_list_shows_only_my_pending_cards(me, db, chat):
    older, newer = add_card(db, chat), add_card(db, chat)
    add_card(db, chat, status="closed")
    add_card(db, chat, owner="b")

    cards = me.get("/api/requests?status=pending").json()

    assert [c["id"] for c in cards] == [newer, older]
    assert cards[0]["source_message"]["content"] == "1월 6일 2시에 디자인 회의 해요"
    assert cards[0]["entities"] == ENTITIES


# ── 고치기 ──


def test_change_saves_and_checks_missing_again(me, db, chat):
    card_id = add_card(db, chat, time=None, end_time=None)

    response = change(me, card_id, time="16:00", end_time=None, attendees=[])

    assert response.status_code == 200
    card = response.json()
    assert (card["entities"]["time"], card["entities"]["end_time"]) == (
        "16:00",
        "17:00",
    )
    assert card["missing_fields"] == ["attendees"]
    assert card["target"]["scope"] == "personal"
    assert me.get("/api/requests").json() == [card]
    assert count(db, Event) == 0


def test_same_start_and_end_becomes_one_hour(me, db, chat):
    response = change(me, add_card(db, chat), time="14:00", end_time="14:00")
    assert response.json()["entities"]["end_time"] == "15:00"


@pytest.mark.parametrize(
    "wrong", [{"time": "25:00"}, {"date": "2027-02-30"}, {"title": "가" * 201}]
)
def test_change_rejects_wrong_values(me, db, chat, wrong):
    assert change(me, add_card(db, chat), **wrong).status_code == 422


# ── 넣기 ──


def test_approve_adds_event_to_my_calendar_only(me, db, chat):
    card_id = add_card(db, chat)

    response = approve(me, card_id)

    assert response.status_code == 200
    event = db.scalars(select(Event)).one()
    assert response.json() == {"event_id": event.id}
    start, end = datetime(2027, 1, 6, 14), datetime(2027, 1, 6, 15)
    assert (event.title, event.start_at, event.end_at) == ("디자인 회의", start, end)
    assert (event.scope, event.created_by) == ("personal", "ext_a")
    # 참석자로 적힌 박나래의 달력에는 들어가지 않는다
    attendee = db.scalars(select(EventAttendee)).one()
    assert (attendee.user_id, attendee.status) == ("ext_a", "accepted")
    assert (attendee.accepted_start_at, attendee.accepted_end_at) == (start, end)
    card = db.get(Request, card_id)
    assert (card.status, card.event_id) == ("approved", event.id)


def test_approve_without_attendees(me, db, chat):
    assert approve(me, add_card(db, chat, attendees=None)).status_code == 200


def test_approve_event_past_midnight(me, db, chat):
    approve(me, add_card(db, chat, time="23:30", end_time="00:30"))
    assert db.scalars(select(Event)).one().end_at == datetime(2027, 1, 7, 0, 30)


@pytest.mark.parametrize("field", ["title", "date", "time"])
def test_approve_rejects_missing_fields(me, db, chat, field):
    card_id = add_card(db, chat, **{field: None})
    assert code(approve(me, card_id)) == (422, "MISSING_FIELDS")
    assert count(db, Event) == 0
    assert db.get(Request, card_id).status == "pending"


def test_approve_twice_adds_one_event(me, db, chat):
    card_id = add_card(db, chat)
    approve(me, card_id)
    assert code(approve(me, card_id, ignore_conflict=True)) == (409, "ALREADY_HANDLED")
    assert count(db, Event) == 1


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2027-01-06T14:00", "2027-01-06T15:00"),
        ("2027-01-06T13:30", "2027-01-06T14:01"),
        ("2027-01-06T14:59", "2027-01-06T16:00"),
        ("2027-01-06T14:20", "2027-01-06T14:30"),
        ("2027-01-05T09:00", "2027-01-07T09:00"),
    ],
)
def test_approve_stops_on_conflict(me, db, chat, start, end):
    event_id = add_event(db, start, end)
    card_id = add_card(db, chat)

    response = approve(me, card_id)

    assert code(response) == (409, "EVENT_CONFLICT")
    assert response.json()["detail"]["conflicts"] == [
        {
            "id": event_id,
            "title": "기존 일정",
            "start_at": f"{start}:00",
            "end_at": f"{end}:00",
        }
    ]
    assert count(db, Event) == 1
    assert db.get(Request, card_id).status == "pending"


def test_approve_ignores_conflict_when_asked(me, db, chat):
    add_event(db, "2027-01-06T14:00", "2027-01-06T15:00")
    assert approve(me, add_card(db, chat), ignore_conflict=True).status_code == 200
    assert count(db, Event) == 2


@pytest.mark.parametrize(
    "other",
    [
        {"start": "2027-01-06T13:00", "end": "2027-01-06T14:00"},
        {"start": "2027-01-06T15:00", "end": "2027-01-06T16:00"},
        {"start": "2027-01-06T14:00", "end": "2027-01-06T15:00", "user": "b"},
        {"start": "2027-01-06T14:00", "end": "2027-01-06T15:00", "status": "declined"},
    ],
)
def test_no_conflict(me, db, chat, other):
    """바로 붙은 일정, 남의 일정, 거절한 일정은 겹침이 아니다."""
    add_event(db, **other)
    assert approve(me, add_card(db, chat)).status_code == 200


def test_event_waiting_for_reconfirm_is_conflict(me, db, chat):
    add_event(db, "2027-01-06T14:00", "2027-01-06T15:00", status="reconfirm")
    assert code(approve(me, add_card(db, chat))) == (409, "EVENT_CONFLICT")


def test_approve_works_without_ai(me, db, chat, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert approve(me, add_card(db, chat)).status_code == 200
    assert count(db, AiCall) == 0


# ── 닫기와 권한 ──


def test_close_adds_no_event(me, db, chat):
    card_id = add_card(db, chat)
    response = close(me, card_id)
    assert (response.status_code, response.content) == (204, b"")
    assert db.get(Request, card_id).status == "closed"
    assert count(db, Event) == 0


ACTIONS = [approve, change, close]


@pytest.mark.parametrize("action", ACTIONS)
def test_only_owner_can_handle(me, db, chat, action):
    card_id = add_card(db, chat, owner="b")
    assert code(action(me, card_id)) == (403, "NOT_OWNER")
    assert db.get(Request, card_id).status == "pending"
    assert count(db, Event) == 0


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("status", ["approved", "closed"])
def test_handled_card_cannot_be_handled_again(me, db, chat, action, status):
    card_id = add_card(db, chat, status=status)
    assert code(action(me, card_id)) == (409, "ALREADY_HANDLED")
    assert count(db, Event) == 0


@pytest.mark.parametrize("action", ACTIONS)
def test_missing_card(me, action):
    assert code(action(me, 999999999)) == (404, "NOT_FOUND")


def test_needs_login(client):
    responses = [
        create(client, 1),
        client.get("/api/requests"),
        *(action(client, 1) for action in ACTIONS),
    ]
    assert [r.status_code for r in responses] == [401] * 5


# ── 처리 이력 ──


def test_history_keeps_changes_and_status(me, db, chat):
    card_id = add_card(db, chat)
    change(me, card_id)  # 바뀐 것이 없으면 남기지 않는다
    change(me, card_id, time="16:00", end_time="17:00")
    approve(me, card_id)

    rows = db.scalars(select(RequestHistory).order_by(RequestHistory.id)).all()

    assert [(r.from_status, r.to_status, r.actor_id) for r in rows] == [
        ("pending", "pending", "ext_a"),
        ("pending", "approved", "ext_a"),
    ]
    assert rows[0].changes == {
        "before": {"time": "14:00", "end_time": "15:00"},
        "after": {"time": "16:00", "end_time": "17:00"},
    }
    assert rows[1].changes is None


def test_history_keeps_close(me, db, chat):
    close(me, add_card(db, chat))
    row = db.scalars(select(RequestHistory)).one()
    assert (row.from_status, row.to_status) == ("pending", "closed")
