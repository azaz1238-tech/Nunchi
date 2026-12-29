"""권한별 문서 검색 시험. 문서는 모두 지어낸 것이다."""

import pytest

from app.models import Department, Document, Role, User
from app.services.search import MAX_RESULTS, search_documents


@pytest.fixture
def user(db):
    """2등급 사원과 1~4등급 휴가 문서를 만든다."""
    db.add(Role(role="test_role", role_ko="시험", max_security_level=2))
    db.add(Department(department="test_department"))
    db.flush()
    user = User(
        user_id="test_user",
        login_id="test_login",
        password_hash="x",
        name="시험이",
        role="test_role",
        department="test_department",
        max_security_level=2,
    )
    db.add(user)
    for level in (1, 2, 3, 4):
        add_document(db, f"D{level}", f"휴가 규정 {level}등급", level)
    db.flush()
    return user


def add_document(db, doc_id, title, level, content="연차는 미리 신청한다"):
    db.add(
        Document(
            doc_id=doc_id,
            title=title,
            security_level=level,
            category="x",
            department="test_department",
            author_role="test_role",
            source="new",
            content_masked=content,
        )
    )


def found(db, user, question):
    return [d.doc_id for d in search_documents(db, user, question)]


@pytest.mark.parametrize("level", [1, 2, 3, 4])
def test_never_returns_documents_above_level(db, user, level):
    """등급 이하 문서는 모두 나오고, 등급 밖 문서는 한 건도 나오지 않는다."""
    user.max_security_level = level
    db.flush()
    expected = {f"D{n}" for n in range(1, level + 1)}
    assert set(found(db, user, "휴가 규정 4등급 알려줘")) == expected


def test_level_zero_reads_nothing(db, user):
    """협력사 직원(0등급)은 1등급 공개 문서도 볼 수 없다."""
    user.max_security_level = 0
    db.flush()
    assert found(db, user, "휴가 규정 1등급 알려줘") == []


def test_best_match_comes_first(db, user):
    """조사가 달라도 찾고, 제목이 맞는 문서가 먼저 나온다."""
    add_document(db, "SERVER", "서버 점검 안내", 1, "매주 점검한다")
    db.flush()
    assert found(db, user, "서버를 언제 점검하나요?")[0] == "SERVER"


def test_no_match_returns_empty(db, user):
    assert found(db, user, "zzz") == []
    assert found(db, user, "?!") == []


def test_returns_limited_number(db, user):
    for n in range(MAX_RESULTS + 3):
        add_document(db, f"MORE{n}", f"휴가 안내 {n}", 1)
    db.flush()
    assert len(found(db, user, "휴가")) == MAX_RESULTS
