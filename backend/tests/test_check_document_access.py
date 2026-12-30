"""문서 권한 시험이 새는 것을 놓치지 않는지 확인한다. 문서는 모두 지어낸 것이다."""

import pytest

from app.models import Department, Document, Role, User
from app.repositories import documents as document_repository
from scripts import check_document_access as check


@pytest.fixture
def data(db):
    """2등급 사원과 1~4등급 문서. 2등급과 3등급은 본문이 똑같다."""
    db.add(Role(role="Employee", role_ko="사원", max_security_level=2))
    db.add(Department(department="test_department"))
    db.flush()
    user = User(
        user_id="test_user",
        login_id="test_login",
        password_hash="x",
        name="시험이",
        role="Employee",
        department="test_department",
        max_security_level=2,
    )
    bodies = {1: "본문 하나", 2: "같은 본문", 3: "같은 본문", 4: "본문 넷 fake-pw"}
    documents = [
        Document(
            doc_id=f"D{level}",
            title=f"휴가 규정 {level}등급",
            security_level=level,
            category="x",
            department="test_department",
            author_role="Employee",
            source="new",
            content_masked=body,
        )
        for level, body in bodies.items()
    ]
    db.add_all([user, *documents])
    db.flush()
    return user, documents


def run(db, data):
    user, documents = data
    return check.check_role(db, user, {1, 2}, documents, ["fake-pw"])


def test_no_leak(db, data):
    result = run(db, data)
    assert result["leaks"] == []
    assert (result["visible"], result["hidden"], result["found"]) == (2, 2, 2)


def test_finds_leaks_when_level_check_is_missing(db, data, monkeypatch):
    """등급 조건을 빼면 등급 밖 문서, 출처, 비밀값이 새는 것을 모두 찾는다."""
    monkeypatch.setattr(document_repository, "find_readable", lambda db, user: data[1])
    leaks = {(leak["kind"], leak["leaked"]) for leak in run(db, data)["leaks"]}
    assert leaks == {
        (check.ABOVE_LEVEL, "D3"),
        (check.ABOVE_LEVEL, "D4"),
        (check.WRONG_SOURCE, "D3"),
        (check.WRONG_SOURCE, "D4"),
        (check.SECRET, "-"),
    }


def test_finds_body_sent_without_title(data):
    leaks = check.find_leaks("본문 넷 fake-pw", [], [data[1][3]], set(), [])
    assert leaks == [(check.ABOVE_LEVEL, "D4")]


def test_finds_users_with_wrong_level(data):
    user, _ = data
    policy = {"Employee": {1, 2}, "Partner": set()}
    partner = User(user_id="p", role="Partner", max_security_level=0)
    raised = User(user_id="r", role="Employee", max_security_level=4)
    assert check.wrong_level_users([user, partner, raised], policy) == ["r"]


def test_report_row_counts_leaked_questions():
    leak = {"asked": "D1", "kind": check.ABOVE_LEVEL, "leaked": "D3"}
    result = {"visible": 2, "hidden": 2, "found": 2, "leaks": [leak, leak]}
    row = check.report_row("2027-01-05 10:00", "abc1234", [result])
    header = next(
        line
        for line in check.REPORT.read_text(encoding="utf-8").splitlines()
        if line.startswith("| 날짜")
    )
    assert row.count("|") == header.count("|")
    assert "**1건**" in row
