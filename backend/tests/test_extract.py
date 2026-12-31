"""요청 정보 뽑기 시험. Claude의 답은 가짜 서버가 보내고, 계정과 대화는 지어낸 것이다."""

import json
from datetime import date, datetime

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models import AiCall, Message
from app.schemas import Entities
from app.services.claude import AiUnavailable
from app.services.extract import extract_request

# 2026-12-29는 화요일이다
NOW = datetime(2026, 12, 29, 14, 0)
EMPTY = dict.fromkeys(Entities.model_fields)


def say(db, room_id, sender, content, created_at=NOW):
    message = Message(
        room_id=room_id,
        sender_id=f"ext_{sender}",
        content=content,
        created_at=created_at,
    )
    db.add(message)
    db.flush()
    return message.id


def extract(db, chat, content="회의 해요", written_at=NOW, **options):
    return extract_request(
        db, chat["me"], chat["room"], content, written_at=written_at, **options
    )


def sent_content(sent):
    """Claude에 보낸 자료를 다시 읽는다."""
    return json.loads(sent[0]["messages"][0]["content"])


def test_returns_intent_and_entities(db, chat, claude_extracts):
    claude_extracts(
        title="디자인 회의",
        date="2027-01-06",
        time="14:00",
        end_time="15:30",
        attendees=["박나래"],
    )

    result = extract(db, chat)

    assert result.intent == "schedule_create"
    assert result.entities.model_dump() == {
        "title": "디자인 회의",
        "date": date(2027, 1, 6),
        "time": "14:00",
        "end_time": "15:30",
        "attendees": ["박나래"],
    }


def test_values_not_found_stay_null(db, chat, claude_extracts):
    """시작 시간만 있어도 끝나는 시간을 여기서 채우지 않는다."""
    claude_extracts(time="14:00")
    assert extract(db, chat).entities.model_dump() == EMPTY | {"time": "14:00"}


@pytest.mark.parametrize(
    ("text", "written", "time", "expected"),
    [
        ("이따 5시에 회의해요", "14:00", "17:00", "2026-12-29"),
        ("이따가 세 시에 회의해요", "14:00", "15:00", "2026-12-29"),
        ("이따 11시에 회의해요", "22:00", "23:00", "2026-12-29"),
        ("이따 12시 반에 회의해요", "23:30", "00:30", "2026-12-30"),
        # 이따가 아니면 날짜를 짐작하지 않는다
        ("5시에 회의해요", "14:00", "17:00", None),
        ("이따 정해요. 회의는 5시에 해요", "14:00", "17:00", None),
        # 다른 날을 말했다
        ("이따 다음 주 5시 회의 정해요", "14:00", "17:00", None),
        # 이따라고 하기에는 너무 멀어서 시각을 잘못 읽었을 수 있다
        ("이따 11시에 회의해요", "22:00", "11:00", None),
    ],
)
def test_later_today_fills_blank_date(
    db, chat, claude_extracts, text, written, time, expected
):
    claude_extracts(time=time)

    written_at = datetime.fromisoformat(f"2026-12-29T{written}")
    found = extract(db, chat, text, written_at).entities

    assert found.date == (expected and date.fromisoformat(expected))


def test_later_today_keeps_what_claude_found(db, chat, claude_extracts):
    claude_extracts(date="2027-01-06", time="17:00")

    assert extract(db, chat, "이따 5시에 회의해요").entities.date == date(2027, 1, 6)

    claude_extracts()

    assert extract(db, chat, "이따 5시에 회의해요").entities.date is None


def test_blank_values_become_null(db, chat, claude_extracts):
    """빈 글이 남으면 빠진 정보 확인에서 있는 값으로 잘못 센다."""
    claude_extracts(title=" ", date="", time="", end_time="", attendees=["", " "])
    assert extract(db, chat).entities.model_dump() == EMPTY


def test_attendees_are_trimmed_without_repeats(db, chat, claude_extracts):
    claude_extracts(attendees=[" 박나래 ", "", "박나래", "김가람"])
    assert extract(db, chat).entities.attendees == ["박나래", "김가람"]


@pytest.mark.parametrize(
    "wrong", [{"time": "25:00"}, {"time": "오후 2시"}, {"date": "2027-02-30"}]
)
def test_impossible_date_or_time_is_ai_failure(db, chat, claude_extracts, wrong):
    claude_extracts(**wrong)
    with pytest.raises(AiUnavailable):
        extract(db, chat)
    assert db.scalars(select(AiCall)).one().error_type == "invalid_output"


def test_unknown_intent_name_is_ai_failure(db, chat, claude_extracts):
    claude_extracts(intent="make_coffee")
    with pytest.raises(AiUnavailable):
        extract(db, chat)


def test_sends_dates_for_relative_words(db, chat, claude_extracts):
    """요일 계산을 AI에게 맡기지 않게 이번 주와 다음 주 날짜를 보낸다."""
    sent = claude_extracts()
    extract(db, chat, "다음 주 화요일에 회의 해요")

    content = sent_content(sent)

    assert content["text"] == "다음 주 화요일에 회의 해요"
    assert content["written_at"] == "2026-12-29(화) 14:00"
    assert content["this_week"][0] == "2026-12-28(월)"
    assert content["this_week"][-1] == "2027-01-03(일)"
    assert content["next_week"][1] == "2027-01-05(화)"
    assert len(content["next_week"]) == 7


def test_sends_recent_messages_of_this_room_only(db, chat, claude_extracts):
    say(db, chat["room"], "b", "내일 2시 어때요", datetime(2026, 12, 28, 9, 30))
    say(db, chat["room"], "a", "좋아요")
    say(db, chat["other"], "b", "다른 방의 비밀 이야기")
    sent = claude_extracts()

    extract(db, chat)

    assert sent_content(sent)["recent_messages"] == [
        {
            "sender": "박나래",
            "sent_at": "2026-12-28(월) 09:30",
            "text": "내일 2시 어때요",
        },
        {"sender": "김가람", "sent_at": "2026-12-29(화) 14:00", "text": "좋아요"},
    ]


def test_sends_only_latest_20_messages(db, chat, claude_extracts):
    for number in range(21):
        say(db, chat["room"], "b", f"글 {number}")
    sent = claude_extracts()

    extract(db, chat)

    texts = [m["text"] for m in sent_content(sent)["recent_messages"]]
    assert (len(texts), texts[0], texts[-1]) == (20, "글 1", "글 20")


def test_before_id_leaves_out_that_message_and_later(db, chat, claude_extracts):
    """확인 카드는 고른 메시지보다 앞선 대화만 본다."""
    say(db, chat["room"], "b", "앞의 글")
    picked = say(db, chat["room"], "b", "고른 글")
    say(db, chat["room"], "b", "뒤의 글")
    sent = claude_extracts()

    extract(db, chat, "고른 글", before_id=picked)

    texts = [m["text"] for m in sent_content(sent)["recent_messages"]]
    assert texts == ["앞의 글"]


def test_non_member_is_rejected_before_calling_claude(db, chat, claude_extracts):
    sent = claude_extracts()
    with pytest.raises(HTTPException) as error:
        extract_request(db, chat["me"], chat["other"], "회의 해요", written_at=NOW)
    assert error.value.status_code == 403
    assert sent == []


def test_log_hides_names(db, chat, claude_extracts):
    claude_extracts(attendees=["박나래"])
    extract(db, chat, "박나래님과 회의 해요")
    log = db.scalars(select(AiCall)).one()
    assert (log.feature, log.success) == ("extract", True)
    assert "박나래" not in log.prompt_masked + log.response_masked
