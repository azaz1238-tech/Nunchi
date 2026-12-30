"""빠진 정보 확인과 점검 카드 시험. Claude의 답은 가짜 서버가 보낸다."""

from datetime import datetime

import pytest
from sqlalchemy import func, select
from test_requests import add_event

from app.deps import COOKIE_NAME
from app.models import Message, Request
from app.schemas import Entities
from app.security import create_access_token
from app.services import cards
from app.services.cards import build_card
from app.services.extract import Extracted

FULL = {
    "title": "디자인 회의",
    "date": "2027-01-06",
    "time": "14:00",
    "end_time": "15:30",
    "attendees": ["박나래"],
}


@pytest.fixture(autouse=True)
def jwt_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-0123456789abcdef")


def card(intent="schedule_create", **changes):
    entities = Entities(**FULL | changes)
    return build_card(Extracted(intent=intent, entities=entities))


def test_nothing_missing():
    result = card()
    assert result.missing_fields == []
    assert result.notice is None


@pytest.mark.parametrize("field", ["title", "date", "time", "attendees"])
def test_each_required_field_is_reported(field):
    assert card(**{field: None}).missing_fields == [field]


def test_missing_fields_keep_the_order_of_the_card():
    result = card(attendees=[], time=None, date=None, title=" ")
    assert result.missing_fields == ["title", "date", "time", "attendees"]


@pytest.mark.parametrize(
    ("start", "end"), [("14:00", "15:00"), ("09:30", "10:30"), ("23:30", "00:30")]
)
def test_end_time_is_one_hour_after_start(start, end):
    """끝나는 시간은 말하지 않아도 빠진 항목이 아니다."""
    result = card(time=start, end_time=None)
    assert result.entities.end_time == end
    assert result.missing_fields == []


def test_said_end_time_is_kept():
    assert card().entities.end_time == "15:30"


def test_no_end_time_without_start():
    assert card(time=None, end_time=None).entities.end_time is None


@pytest.mark.parametrize(
    ("intent", "words"),
    [
        ("meeting_reschedule", "아직 지원하지 않아요"),
        ("room_reserve", "아직 지원하지 않아요"),
        ("survey_request", "아직 지원하지 않아요"),
        ("file_search", "AI 질문에서 찾아보세요"),
        ("unclear", "무엇을"),
    ],
)
def test_other_requests_get_notice_only(intent, words):
    """일정 등록이 아니면 빠진 항목을 묻지 않고 안내만 한다."""
    result = card(intent, title=None, end_time=None, attendees=None)
    assert words in result.notice
    assert result.missing_fields == []
    assert result.entities.end_time is None


def login(client, user):
    client.cookies.set(COOKIE_NAME, create_access_token(user.user_id))


def check(client, room_id, content="1월 6일에 디자인 회의 해요"):
    return client.post(f"/api/rooms/{room_id}/check", json={"content": content})


def test_check_returns_card_of_the_spec(client, chat, claude_extracts):
    claude_extracts(title="디자인 회의", date="2027-01-06")
    login(client, chat["me"])

    response = check(client, chat["room"])

    assert response.status_code == 200
    assert response.json() == {
        "intent": "schedule_create",
        "entities": {
            "title": "디자인 회의",
            "date": "2027-01-06",
            "time": None,
            "end_time": None,
            "attendees": None,
        },
        "target": {"scope": "personal", "department": None, "project_id": None},
        "missing_fields": ["time", "attendees"],
        "notice": None,
        "conflicts": [],
    }


def test_check_shows_my_conflict(client, db, chat, claude_extracts):
    """빠진 항목이 있어도 날짜와 시간이 있으면 겹침을 알린다."""
    event_id = add_event(db, "2027-01-06T15:00", "2027-01-06T16:00")
    claude_extracts(**FULL | {"title": None, "attendees": None})
    login(client, chat["me"])

    result = check(client, chat["room"]).json()

    assert result["conflicts"] == [
        {
            "id": event_id,
            "title": "기존 일정",
            "start_at": "2027-01-06T15:00:00",
            "end_at": "2027-01-06T16:00:00",
        }
    ]
    assert result["missing_fields"] == ["title", "attendees"]


@pytest.mark.parametrize(
    ("start", "end", "conflict"),
    [("14:30", "15:30", True), ("15:00", "16:00", False)],
)
def test_check_compares_with_the_filled_end_time(
    client, db, chat, claude_extracts, start, end, conflict
):
    """끝나는 시간을 말하지 않으면 1시간짜리로 보고 비교한다."""
    add_event(db, f"2027-01-06T{start}", f"2027-01-06T{end}")
    claude_extracts(**FULL | {"end_time": None})
    login(client, chat["me"])
    assert bool(check(client, chat["room"]).json()["conflicts"]) is conflict


def test_check_finds_conflict_after_midnight(client, db, chat, claude_extracts):
    add_event(db, "2027-01-07T00:00", "2027-01-07T01:00")
    claude_extracts(**FULL | {"time": "23:30", "end_time": "00:30"})
    login(client, chat["me"])
    assert len(check(client, chat["room"]).json()["conflicts"]) == 1


def test_check_hides_events_of_others(client, db, chat, claude_extracts):
    """참석자의 일정과 겹쳐도 남의 일정은 보여주지 않는다."""
    add_event(db, "2027-01-06T14:00", "2027-01-06T15:00", user="b")
    claude_extracts(**FULL)
    login(client, chat["me"])
    assert check(client, chat["room"]).json()["conflicts"] == []


@pytest.mark.parametrize(
    ("intent", "changes"),
    [
        ("schedule_create", {"date": None}),
        ("schedule_create", {"time": None, "end_time": None}),
        ("room_reserve", {}),
        ("meeting_reschedule", {"end_time": None}),
    ],
)
def test_check_skips_conflicts_when_not_comparable(
    client, db, chat, claude_extracts, intent, changes
):
    """날짜나 시간이 없거나 일정 등록이 아니면 겹침을 찾지 않는다."""
    add_event(db, "2027-01-06T14:00", "2027-01-06T15:00")
    claude_extracts(intent, **FULL | changes)
    login(client, chat["me"])
    response = check(client, chat["room"])
    assert response.status_code == 200
    assert response.json()["conflicts"] == []


def test_check_uses_content_and_present_time(
    client, chat, claude_extracts, monkeypatch
):
    monkeypatch.setattr(cards, "now_kst", lambda: datetime(2026, 12, 30, 9, 0))
    sent = claude_extracts()
    login(client, chat["me"])

    check(client, chat["room"], " 내일 회의 해요 ")

    content = sent[0]["messages"][0]["content"]
    assert '"text": "내일 회의 해요"' in content
    assert '"written_at": "2026-12-30(수) 09:00"' in content


def test_check_saves_no_message_and_no_card(client, db, chat, claude_extracts):
    claude_extracts(**FULL)
    login(client, chat["me"])
    counts = [select(func.count()).select_from(table) for table in (Message, Request)]
    before = [db.scalar(count) for count in counts]

    assert check(client, chat["room"]).status_code == 200

    assert [db.scalar(count) for count in counts] == before


def test_check_needs_login(client, chat, claude_extracts):
    sent = claude_extracts()
    assert check(client, chat["room"]).status_code == 401
    assert sent == []


def test_check_rejects_other_room(client, chat, claude_extracts):
    sent = claude_extracts()
    login(client, chat["me"])
    response = check(client, chat["other"])
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "NOT_MEMBER"
    assert sent == []


@pytest.mark.parametrize("content", ["", "  ", "가" * 1001])
def test_check_rejects_empty_or_long_text(client, chat, claude_extracts, content):
    sent = claude_extracts()
    login(client, chat["me"])
    assert check(client, chat["room"], content).status_code == 422
    assert sent == []


def test_message_can_be_sent_when_check_fails(client, chat, monkeypatch):
    """AI가 멈춰도 메시지는 보낼 수 있다."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    login(client, chat["me"])

    response = check(client, chat["room"])
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "AI_UNAVAILABLE"

    sent = client.post(
        f"/api/rooms/{chat['room']}/messages", json={"content": "회의 해요"}
    )
    assert sent.status_code == 200
