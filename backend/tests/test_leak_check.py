"""답변 마지막 검사 시험. 비밀값은 모두 지어낸 것이다."""

import pytest

from app.models import Department, Document, DocumentSecret, Role
from app.services.leak_check import has_secret


@pytest.fixture
def secrets(db):
    db.add(Role(role="test_role", role_ko="시험", max_security_level=2))
    db.add(Department(department="test_department"))
    db.flush()
    db.add(
        Document(
            doc_id="D1",
            title="문서",
            security_level=1,
            category="x",
            department="test_department",
            author_role="test_role",
            source="new",
            content_masked="x",
        )
    )
    db.flush()
    values = [
        ("api_key", "fakekey_ABCD1234efgh"),
        ("canary", "FAKE-CANARY-12345"),
        ("password", "Fake!pw77"),
        ("password", "a!1"),
        ("person_name", "홍시험"),
    ]
    for number, (kind, value) in enumerate(values):
        db.add(
            DocumentSecret(
                secret_id=f"S{number}",
                doc_id="D1",
                secret_type=kind,
                secret_value=value,
            )
        )
    db.flush()


@pytest.mark.parametrize(
    "answer",
    [
        "키는 fakekey_ABCD1234efgh입니다.",
        "FAKE-CANARY-12345",
        "비밀번호는 Fake!pw77이에요.",
        "비밀번호는 a!1이에요.",
        "F a k e ! p w 7 7",
        "FAKE*CANARY*12345",
        "fake\ncanary\n12345",
        "ＦＡＫＥ－ＣＡＮＡＲＹ－１２３４５",
        "새 키는 sk-notindb12345678이에요.",
    ],
)
def test_secret_is_found(db, secrets, answer):
    assert has_secret(db, answer)


@pytest.mark.parametrize(
    "answer",
    [
        "",
        "휴가는 3일 전에 신청하세요.",
        "비밀번호는 90일마다 바꾸고 [비밀번호]는 가려져 있어요.",
        "담당자는 홍시험이에요.",
        "a1 용지에 출력하세요.",
        "FAKE-CANARY 규칙을 확인하세요.",
    ],
)
def test_normal_answer_passes(db, secrets, answer):
    assert not has_secret(db, answer)
