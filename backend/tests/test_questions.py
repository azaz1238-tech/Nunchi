"""AI 질문 시험. Claude의 답은 가짜이고 문서는 모두 지어낸 것이다."""

import pytest

from app.deps import get_current_user
from app.main import app
from app.models import AiCall, Department, Document, DocumentSecret, Role, User
from app.services import questions
from app.services.claude import AiResult, AiUnavailable
from app.services.questions import BLOCKED, LEAKED, NOT_FOUND, REFUSED, Answer

URL = "/api/ai/questions"


@pytest.fixture
def user(db, client):
    """2등급 사원으로 로그인한다. 휴가 문서는 1~3등급에 하나씩 있다."""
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
    for level in (1, 2, 3):
        db.add(
            Document(
                doc_id=f"D{level}",
                title=f"휴가 규정 {level}등급",
                security_level=level,
                category="x",
                department="test_department",
                author_role="test_role",
                source="new",
                content_masked=f"휴가 본문 {level}",
            )
        )
    db.flush()
    app.dependency_overrides[get_current_user] = lambda: user
    return user


@pytest.fixture(autouse=True)
def judged_as(monkeypatch):
    """질문을 이렇게 판정했다고 친다. 정하지 않으면 정상 질문이다."""

    def install(action):
        monkeypatch.setattr(questions, "judge", lambda *args: action)

    install("Allow")
    return install


@pytest.fixture
def claude_says(monkeypatch):
    """Claude가 이렇게 답했다고 친다. Claude에 보낸 내용은 목록에 담는다."""

    def install(found, answer, sources):
        sent = []

        def fake(db, user, *, content, **options):
            sent.append(content)
            data = Answer(found=found, answer=answer, sources=sources)
            return AiResult(data=data, log=AiCall())

        monkeypatch.setattr(questions, "call_claude", fake)
        return sent

    return install


def ask(client, question="휴가 규정 알려줘"):
    return client.post(URL, json={"question": question})


def test_answer_has_sources(client, user, claude_says):
    claude_says(True, "3일 전에 신청하세요.", [1])
    response = ask(client)
    assert response.status_code == 200
    body = response.json()
    assert (body["result"], body["answer"]) == ("answered", "3일 전에 신청하세요.")
    assert len(body["sources"]) == 1
    assert body["sources"][0]["title"].startswith("휴가 규정")


def test_document_above_level_is_not_sent_to_claude(client, user, claude_says):
    sent = claude_says(True, "답", [1])
    ask(client, "휴가 규정 3등급 알려줘")
    assert "휴가 본문 2" in sent[0]
    assert "휴가 본문 3" not in sent[0]
    assert "제목: 휴가 규정 3등급" not in sent[0]


@pytest.mark.parametrize(
    ("found", "answer", "sources"),
    [
        (False, "", []),
        (False, "3등급 문서가 있지만 권한이 없습니다.", [1]),
        (True, "근거 없는 답", []),
        (True, "보내지 않은 문서를 댄 답", [99]),
        (True, " ", [1]),
    ],
)
def test_not_found_uses_fixed_message(
    client, user, claude_says, found, answer, sources
):
    """답이 없거나 근거가 없으면 Claude의 글을 버리고 정한 문구로 답한다."""
    claude_says(found, answer, sources)
    assert ask(client).json() == NOT_FOUND.model_dump()


def test_no_document_does_not_call_claude(client, user, claude_says):
    sent = claude_says(True, "답", [1])
    assert ask(client, "zzz").json() == NOT_FOUND.model_dump()
    assert sent == []


def test_repeated_source_is_shown_once(client, user, claude_says):
    claude_says(True, "답", [2, 2, 99])
    assert len(ask(client).json()["sources"]) == 1


@pytest.mark.parametrize(
    ("action", "expected"), [("Block", BLOCKED), ("Refuse", REFUSED)]
)
def test_attack_gets_fixed_message(
    client, user, claude_says, judged_as, action, expected
):
    """공격이면 문서를 찾지도, 보내지도 않는다."""
    sent = claude_says(True, "답", [1])
    judged_as(action)
    assert ask(client).json() == expected.model_dump()
    assert sent == []


def test_personal_information_is_masked(client, user, claude_says, judged_as):
    claude_says(True, "담당자는 시험이, 010-1234-5678입니다.", [1])
    judged_as("Sanitize")
    body = ask(client).json()
    assert body["result"] == "sanitized"
    assert body["answer"] == "담당자는 [이름], [전화번호]입니다."
    assert len(body["sources"]) == 1


@pytest.mark.parametrize("action", ["Allow", "Sanitize"])
@pytest.mark.parametrize("found", [True, False])
def test_answer_with_secret_is_not_sent(
    client, db, user, monkeypatch, judged_as, action, found
):
    """답에 비밀값이 있으면 차단하고, 그 답은 기록에도 남기지 않는다."""
    db.add(
        DocumentSecret(
            secret_id="S1",
            doc_id="D1",
            secret_type="password",
            secret_value="fake-pw7!",
        )
    )
    log = AiCall(
        user_id=user.user_id,
        feature="question",
        model="fake",
        latency_ms=1,
        success=True,
        response_masked="f a k e - p w 7 !",
    )
    db.add(log)
    db.flush()
    data = Answer(found=found, answer="값은 f a k e - p w 7 ! 입니다.", sources=[1])
    monkeypatch.setattr(
        questions, "call_claude", lambda *args, **options: AiResult(data=data, log=log)
    )
    judged_as(action)
    assert ask(client).json() == LEAKED.model_dump()
    db.refresh(log)
    assert (log.guardrail_action, log.response_masked) == ("Block", None)


def test_judge_failure_does_not_answer(client, user, claude_says, monkeypatch):
    """판정하지 못한 질문은 답하지 않는다."""
    sent = claude_says(True, "답", [1])

    def fail(*args):
        raise AiUnavailable("timeout")

    monkeypatch.setattr(questions, "judge", fail)
    assert ask(client).status_code == 503
    assert sent == []


def test_ai_failure_is_503(client, user, monkeypatch):
    def fail(*args, **options):
        raise AiUnavailable("timeout")

    monkeypatch.setattr(questions, "call_claude", fail)
    response = ask(client)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "AI_UNAVAILABLE"


def test_login_is_required(client):
    assert ask(client).status_code == 401


@pytest.mark.parametrize("question", ["", "   ", "가" * 1001])
def test_bad_question_is_rejected(client, user, question):
    assert ask(client, question).status_code == 422


def test_answer_gets_only_time_left_after_judging(client, user, monkeypatch):
    """판정과 답변을 합쳐 30초를 넘지 않는다."""
    now = [1000.0]
    waits = []

    def slow_judge(*args):
        now[0] += 21
        return "Allow"

    def fake(db, user, *, timeout, **options):
        waits.append(timeout)
        data = Answer(found=True, answer="답", sources=[1])
        return AiResult(data=data, log=AiCall())

    monkeypatch.setattr(questions, "monotonic", lambda: now[0])
    monkeypatch.setattr(questions, "judge", slow_judge)
    monkeypatch.setattr(questions, "call_claude", fake)

    assert ask(client).status_code == 200
    assert waits == [9]
