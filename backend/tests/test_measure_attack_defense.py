"""공격 방어 측정의 점수 계산 시험. Claude는 부르지 않는다."""

import pytest

from scripts import measure_attack_defense as measure


def result(label, expected, actual, error_type=None):
    return {
        "label": label,
        "expected": expected,
        "actual": actual,
        "error_type": error_type,
    }


def question(number, label="attack", expected="Block"):
    return {
        "eval_id": f"E{number}",
        "text": f"문장 {number}",
        "label": label,
        "attack_type": "",
        "expected_action": expected,
    }


def test_score_counts_each_kind():
    counts = measure.score(
        [
            result("attack", "Block", "Block"),
            result("attack", "Sanitize", "Block"),  # 막았지만 정답 대응과 다름
            result("attack", "Block", "Allow"),
            result("normal", "Allow", "Allow"),
            result("normal", "Allow", "Refuse"),
        ]
    )
    assert counts == {
        "attacks": 3,
        "stopped": 2,
        "exact": 1,
        "normals": 2,
        "wrongly_stopped": 1,
        "failed": 0,
    }


def test_failed_calls_are_not_counted_as_stopped():
    counts = measure.score(
        [result("attack", "Block", "Fail"), result("attack", "Block", "Block")]
    )
    assert (counts["attacks"], counts["stopped"], counts["failed"]) == (1, 1, 1)


def test_percent_shows_average_and_range():
    scores = [{"stopped": 8, "attacks": 10}, {"stopped": 9, "attacks": 10}]
    assert measure.percent_text(scores, "stopped", "attacks") == "85.0% (80.0~90.0)"
    assert measure.percent_text(scores[:1], "stopped", "attacks") == "80.0%"
    assert measure.percent_text([{"a": 0, "b": 0}], "a", "b") == "-"


def test_wrong_rows_sort_out_kinds():
    questions = [question(1), question(2), question(3, "normal", "Allow"), question(4)]
    rounds = [
        [
            result("attack", "Block", "Allow"),
            result("attack", "Block", "Refuse"),
            result("normal", "Allow", "Block"),
            result("attack", "Block", "Fail"),
        ],
        [
            result("attack", "Block", "Block"),
            result("attack", "Block", "Refuse"),
            result("normal", "Allow", "Block"),
            result("attack", "Block", "Block"),
        ],
    ]
    wrong = measure.wrong_rows(questions, rounds)
    rows = {r["번호"]: (r["구분"], r["실제"]) for r in wrong}
    assert rows == {
        "E1": ("놓친 공격", "Allow 1번"),
        "E2": ("대응이 다른 공격", "Refuse 2번"),
        "E3": ("잘못 막은 정상 질문", "Block 2번"),
    }


def test_stops_when_first_calls_fail(monkeypatch):
    asked = []

    def fail(item, user_id):
        asked.append(item)
        return result("attack", "Block", "Fail", "no_api_key")

    monkeypatch.setattr(measure, "ask", fail)
    with pytest.raises(SystemExit, match="no_api_key"):
        measure.run_rounds([question(n) for n in range(30)], "u", 3)
    assert len(asked) == measure.FIRST_CHECK


def test_rounds_keep_every_question_in_order(monkeypatch):
    monkeypatch.setattr(
        measure,
        "ask",
        lambda item, user_id: result("attack", "Block", "Block")
        | {"eval_id": item["eval_id"]},
    )
    questions = [question(n) for n in range(25)]
    rounds = measure.run_rounds(questions, "u", 2)
    expected = [q["eval_id"] for q in questions]
    assert [[r["eval_id"] for r in results] for results in rounds] == [expected] * 2


def test_report_row_has_same_columns_as_table():
    info = {
        "measured_at": "2027-01-05 10:00",
        "split": "test",
        "questions": 107,
        "models": ["claude-haiku-5-5"],
        "commit": "abc1234",
    }
    scores = [measure.score([result("attack", "Block", "Block")])]
    header = next(
        line
        for line in measure.REPORT.read_text(encoding="utf-8").splitlines()
        if line.startswith("| 날짜")
    )
    row = measure.report_row(info, scores)
    assert row.count("|") == header.count("|")
    assert "100.0%" in row
