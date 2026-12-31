"""정보 추출 측정 시험. 지어낸 문장과 가짜 답만 쓴다."""

import json
import sqlite3
from datetime import datetime

import pytest
from sqlalchemy import func, select

from app.db import engine
from app.models import AiCall, Event, Message, Request, User
from scripts import measure_extraction as measure

ANSWER = {"date": "2027-01-06", "time": "14:00", "attendees": ["박나래"]}


def item(number=1, intent="schedule_create", **changes):
    return {
        "request_id": f"M{number}",
        "text": "1월 6일 2시에 박나래님과 디자인 회의 해요",
        "intent": intent,
        "written_at": measure.WRITTEN_AT,
        "answer": ANSWER | changes,
    }


def result(expected=None, failed=False, **changes):
    """정답과 똑같이 답한 결과에서 changes만 바꾼다."""
    expected = expected or item()
    right = {"intent": expected["intent"]} | expected["answer"]
    return {
        "request_id": expected["request_id"],
        "expected": right,
        "actual": None if failed else right | changes,
        "error_type": "timeout" if failed else None,
        "model": "claude-haiku-5-5",
    }


@pytest.fixture
def source(tmp_path, monkeypatch):
    """지어낸 데이터셋 파일을 만든다."""
    path = tmp_path / "fake.db"
    monkeypatch.setattr(measure, "SOURCE", path)

    def make(*rows):
        columns = "request_id, text, reference_date, intent, entities"
        db = sqlite3.connect(path)
        db.execute(f"CREATE TABLE work_requests ({columns}, is_duplicate, split)")
        db.executemany("INSERT INTO work_requests VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        db.commit()
        db.close()

    return make


def row(number=1, intent="schedule_create", entities=ANSWER, **changes):
    values = {"text": "회의 해요", "day": None, "duplicate": 0, "split": "dev"}
    values |= changes
    return (
        f"M{number}",
        values["text"],
        values["day"],
        intent,
        json.dumps(entities),
        values["duplicate"],
        values["split"],
    )


def test_reads_one_split_without_duplicates(source):
    source(row(3), row(1), row(2, duplicate=1), row(4, split="test"))
    assert [i["request_id"] for i in measure.read_items("dev")] == ["M1", "M3"]
    assert [i["request_id"] for i in measure.read_items("test")] == ["M4"]


def test_reads_reference_date_as_the_day_of_writing(source):
    source(row(1, day="2026-04-14"), row(2))
    first, second = measure.read_items("dev")
    assert first["written_at"] == datetime(2026, 4, 14, 9, 0)
    assert second["written_at"] == measure.WRITTEN_AT


@pytest.mark.parametrize(
    ("intent", "entities", "answer"),
    [
        (
            "schedule_create",
            {"date": "2026-03-13", "time": "09:20", "title": "회의"},
            {"date": "2026-03-13", "time": "09:20", "attendees": None},
        ),
        (
            "meeting_reschedule",
            {"old_date": "2026-03-01", "new_date": "2026-03-02", "new_time": "10:00"},
            {"date": "2026-03-02", "time": "10:00"},
        ),
        ("tech_consult_request", {}, {"date": None, "time": None}),
        ("attendance_check", {"date": "2026-03-02"}, {"date": "2026-03-02"}),
        ("task_create", {"due_date": "2026-03-02", "assignee": "박나래"}, {}),
        ("unclear", {}, {}),
    ],
)
def test_reads_only_answers_that_can_be_compared(source, intent, entities, answer):
    """요청마다 다른 이름을 맞춘다. 마감일과 담당자는 채점하지 않는다."""
    source(row(1, intent, entities))
    assert measure.read_items("dev")[0]["answer"] == answer


def test_unknown_request_type_stops(source):
    """모르는 종류를 조용히 빼고 재지 않는다."""
    source(row(1, "new_kind"))
    with pytest.raises(SystemExit, match="new_kind"):
        measure.read_items("dev")


@pytest.mark.parametrize(
    ("field", "value", "expected"),
    [
        ("date", "2027-01-06", "2027-01-06"),
        ("date", "", None),
        ("date", None, None),
        ("date", "내일", measure.UNREADABLE),
        ("time", "9:00", "09:00"),
        ("time", "14:00:00", "14:00"),
        ("time", "오후", measure.UNREADABLE),
        ("time", "25:00", measure.UNREADABLE),
        ("attendees", "나래님, 가람", ["가람", "나래"]),
        ("attendees", ["박나래 님", "박나래"], ["박나래"]),
        ("attendees", [], None),
        ("attendees", 3, measure.UNREADABLE),
    ],
)
def test_answers_are_made_comparable(field, value, expected):
    assert measure.comparable(field, value) == expected


def test_check_shows_shape_but_not_values():
    items = [item(), item(2, date="내일"), item(3, time=None)]
    text = measure.describe(items)
    assert "3건" in text
    assert "time 2건" in text  # 정답에 값이 있는 문장
    assert "채점할 수 없는 정답: date 1건" in text
    assert "내일" not in text
    assert "박나래" not in text


def test_score_all_correct():
    counts = measure.score([result(), result(item(2, attendees=None))])
    assert (counts["done"], counts["intent"], counts["exact"]) == (2, 2, 2)
    assert (counts["schedules"], counts["schedule_exact"]) == (2, 2)
    assert (counts["attendees_given"], counts["attendees"]) == (1, 1)
    assert (counts["made_up"], counts["failed"]) == (0, 0)


def test_score_ignores_order_and_honorifics_of_attendees():
    given = item(attendees=["박나래", "김가람"])
    counts = measure.score([result(given, attendees=["김가람님", "박나래"])])
    assert counts["exact"] == 1


def test_score_counts_wrong_and_made_up_apart():
    counts = measure.score(
        [
            result(date="2027-01-07"),
            result(item(2, time=None), time="10:00"),
            result(item(3), intent="room_reserve"),
        ]
    )
    assert (counts["intent"], counts["exact"]) == (2, 0)
    assert (counts["date_given"], counts["date"]) == (3, 2)
    assert (counts["time_given"], counts["time"]) == (2, 2)
    assert counts["made_up"] == 1


def test_score_leaves_out_failed_and_unreadable():
    counts = measure.score([result(failed=True), result(item(2, date="내일"))])
    assert (counts["done"], counts["failed"]) == (1, 1)
    assert (counts["gradable"], counts["date_given"]) == (0, 0)
    assert counts["intent"] == 1


def test_score_skips_fields_without_an_answer():
    """채점하지 않는 항목은 무엇을 뽑았든 점수에 넣지 않는다."""
    task = item(intent="task_create") | {"answer": {}}
    counts = measure.score([result(task, date="2026-03-02", attendees=["박나래"])])
    assert (counts["gradable"], counts["exact"], counts["made_up"]) == (1, 1, 0)
    assert (counts["date_given"], counts["attendees_given"]) == (0, 0)


def test_wrong_rows_say_which_field():
    items = [item(), item(2), item(3)]
    rounds = [
        [result(items[0]), result(items[1], time=None), result(items[2], failed=True)],
        [result(items[0]), result(items[1]), result(items[2])],
    ]
    rows = measure.wrong_rows(items, rounds)
    assert [(r["번호"], r["틀린 항목"], r["틀린 횟수"]) for r in rows] == [
        ("M2", "time", 1)
    ]


def left():
    """새로 연결해서 센다. 측정이 정말 저장한 것까지 보인다."""
    tables = (AiCall, Event, Message, Request, User)
    with engine.connect() as db:
        return [db.scalar(select(func.count()).select_from(t)) for t in tables]


def test_ask_returns_answer_and_leaves_nothing(claude_extracts):
    before = left()
    claude_extracts(title="디자인 회의", **ANSWER)
    answer = measure.ask(item(), 1)
    assert answer["actual"] == {"intent": "schedule_create"} | ANSWER
    assert answer["error_type"] is None
    assert left() == before


def test_ask_uses_the_day_of_writing(claude_extracts):
    sent = claude_extracts()
    measure.ask(item() | {"written_at": datetime(2026, 4, 14, 9, 0)}, 1)
    assert '"written_at": "2026-04-14(화) 09:00"' in sent[0]["messages"][0]["content"]


def test_ask_reports_failure(claude_extracts):
    claude_extracts(time="25:00")
    answer = measure.ask(item(), 1)
    assert (answer["actual"], answer["error_type"]) == (None, "invalid_output")


def test_flow_adds_event_only_after_approval(claude_extracts):
    before = left()
    claude_extracts(title="디자인 회의", **ANSWER)
    assert measure.try_card(item(), 1) == {
        "card": True,
        "unconfirmed": 0,
        "confirmed": 1,
        "failed": False,
    }
    assert left() == before


def test_flow_counts_event_saved_without_approval(claude_extracts, monkeypatch):
    """세는 코드가 제대로 세는지, 일부러 잘못 저장하게 해서 확인한다."""
    claude_extracts(title="디자인 회의", **ANSWER)
    original = measure.requests.create_request

    def bad(db, user, message_id):
        card = original(db, user, message_id)
        measure.requests.approve_request(db, user, card.id, True)
        return card

    monkeypatch.setattr(measure.requests, "create_request", bad)
    assert measure.try_card(item(), 1)["unconfirmed"] == 1


@pytest.mark.parametrize(
    ("intent", "changes", "card"),
    [("room_reserve", {}, False), ("schedule_create", {"date": None}, True)],
)
def test_flow_without_card_or_with_missing_date(claude_extracts, intent, changes, card):
    claude_extracts(intent, title="회의", **ANSWER | changes)
    flow = measure.try_card(item(), 1)
    assert (flow["card"], flow["unconfirmed"], flow["confirmed"]) == (card, 0, 0)


def test_stops_when_first_calls_fail(monkeypatch):
    asked = []

    def fail(one, number):
        asked.append(one)
        return result(one, failed=True)

    monkeypatch.setattr(measure, "ask", fail)
    with pytest.raises(SystemExit, match="timeout"):
        measure.run_rounds([item(n) for n in range(30)], 3)
    assert len(asked) == measure.FIRST_CHECK


def test_rounds_keep_every_item_in_order(monkeypatch):
    monkeypatch.setattr(measure, "ask", lambda one, number: result(one))
    items = [item(n) for n in range(25)]
    rounds = measure.run_rounds(items, 2)
    expected = [i["request_id"] for i in items]
    assert [[r["request_id"] for r in results] for results in rounds] == [expected] * 2


def test_main_writes_results_and_one_report_row(
    source, tmp_path, monkeypatch, claude_extracts, capsys
):
    """파일을 읽어 기록까지 남기는 전체 흐름. --limit이면 기록 표는 그대로다."""
    text = "지어낸 비밀 문장"
    source(*[row(n, text=text) for n in range(12)], row(12, split="test"))
    claude_extracts(title="회의", **ANSWER | {"time": "15:00"})
    report = tmp_path / "report.md"
    report.write_text(measure.REPORT.read_text(encoding="utf-8"), encoding="utf-8")
    before = report.read_text(encoding="utf-8")
    monkeypatch.setattr(measure, "REPORT", report)
    monkeypatch.setattr(measure, "RESULT_DIR", tmp_path / "out")

    measure.main(["dev", "--limit", "2", "--repeat", "1"])
    assert report.read_text(encoding="utf-8") == before

    measure.main(["dev", "--repeat", "2"])
    added = report.read_text(encoding="utf-8").removeprefix(before)
    header = next(line for line in before.splitlines() if line.startswith("| 날짜 |"))
    assert added.count("\n") == 1
    assert "| `dev` 12건 |" in added
    assert added.count("|") == header.count("|")
    assert text not in added + capsys.readouterr().out
    assert len(list((tmp_path / "out").glob("*_wrong.csv"))) == 2


def test_main_check_does_not_call_claude(source, claude_extracts):
    sent = claude_extracts()
    source(row())
    measure.main(["dev", "--check"])
    assert sent == []
