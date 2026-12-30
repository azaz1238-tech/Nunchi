"""Claude 호출 함수 시험. 가짜 서버를 쓰므로 실제 API를 부르지 않는다."""

import json

import anthropic
import httpx2
import pytest
from pydantic import BaseModel
from sqlalchemy import select

from app.main import app
from app.models import AiCall, Department, Document, DocumentSecret, Role, User
from app.services import claude
from app.services.claude import AiUnavailable, call_claude


class Answer(BaseModel):
    title: str | None


@pytest.fixture
def user(db):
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
    db.add(
        DocumentSecret(
            secret_id="S1", doc_id="D1", secret_type="password", secret_value="fake-pw!"
        )
    )
    db.flush()
    return user


@pytest.fixture
def fake_claude(monkeypatch):
    """handler가 돌려주는 답을 Claude의 답으로 쓴다. 보낸 내용은 목록에 담는다."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.delenv("CLAUDE_MODEL", raising=False)

    def install(handler):
        sent = []

        def record(request):
            sent.append(json.loads(request.content))
            return handler(request)

        client = anthropic.Anthropic(
            api_key="test-key",
            base_url="http://fake",
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(
                transport=httpx2.MockTransport(record)
            ),
        )
        monkeypatch.setattr(claude, "get_client", lambda: client)
        return sent

    return install


def reply(text, stop_reason="end_turn"):
    return httpx2.Response(
        200,
        json={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-5-5",
            "content": [{"type": "text", "text": text}],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 11, "output_tokens": 7},
        },
    )


def call(db, user, content="회의 해요"):
    return call_claude(
        db, user, feature="test", system="제목을 뽑는다", content=content, output=Answer
    )


def test_success_returns_data_and_masks_log(db, user, fake_claude):
    """답은 그대로 돌려주고, 기록에는 가린 내용만 남긴다."""
    content = "시험이 비밀번호 fake-pw! 전화 010-1234-5678 메일 a@b.co.kr"
    sent = fake_claude(lambda request: reply('{"title": "시험이 fake-pw!"}'))

    result = call(db, user, content)

    assert result.data.title == "시험이 fake-pw!"
    assert sent[0]["model"] == "claude-haiku-5-5"
    assert sent[0]["messages"][0]["content"] == content
    log = db.scalars(select(AiCall)).one()
    assert (log.success, log.error_type) == (True, None)
    assert (log.input_tokens, log.output_tokens) == (11, 7)
    assert "[이름] 비밀번호 [비밀값] 전화 [전화번호] 메일 [이메일]" in log.prompt_masked
    assert log.response_masked == '{"title":"[이름] [비밀값]"}'


@pytest.mark.parametrize("secret", ['fake"pw', "fake\\pw", "fake\npw"])
def test_log_hides_secret_changed_by_json(db, user, fake_claude, secret):
    """JSON으로 바꾸면 따옴표, 역슬래시, 줄바꿈의 모양이 달라져도 가린다."""
    db.add(
        DocumentSecret(
            secret_id="S2", doc_id="D1", secret_type="password", secret_value=secret
        )
    )
    db.flush()
    fake_claude(lambda request: reply(json.dumps({"title": secret})))

    result = call(db, user, json.dumps({"text": secret}, ensure_ascii=False))

    assert result.data.title == secret
    log = db.scalars(select(AiCall)).one()
    assert '{"text": "[비밀값]"}' in log.prompt_masked
    assert log.response_masked == '{"title":"[비밀값]"}'


def test_waits_only_given_time(db, user, fake_claude):
    waits = []

    def handler(request):
        waits.append(request.extensions["timeout"]["read"])
        return reply('{"title": "회의"}')

    fake_claude(handler)
    options = {"feature": "test", "system": "s", "content": "c", "output": Answer}
    call_claude(db, user, **options)
    call_claude(db, user, **options, timeout=12.5)
    assert waits == [30, 12.5]


@pytest.mark.parametrize("left", [0, -1])
def test_no_time_left_is_timeout_without_calling(db, user, fake_claude, left):
    sent = fake_claude(lambda request: reply('{"title": "회의"}'))

    with pytest.raises(AiUnavailable):
        call_claude(
            db,
            user,
            feature="test",
            system="s",
            content="c",
            output=Answer,
            timeout=left,
        )

    assert sent == []
    log = db.scalars(select(AiCall)).one()
    assert (log.success, log.error_type) == (False, "timeout")


def timeout(request):
    raise httpx2.ReadTimeout("slow", request=request)


def disconnect(request):
    raise httpx2.ConnectError("down", request=request)


@pytest.mark.parametrize(
    ("handler", "error_type"),
    [
        (timeout, "timeout"),
        (disconnect, "connection"),
        (lambda request: httpx2.Response(429, json={}), "rate_limit"),
        (lambda request: httpx2.Response(529, json={}), "http_529"),
        (lambda request: reply("JSON이 아님"), "invalid_output"),
        (lambda request: reply("", "refusal"), "refusal"),
        (lambda request: reply('{"title": ', "max_tokens"), "max_tokens"),
        # 200이지만 Claude의 답이 아닌 것
        (
            lambda request: httpx2.Response(200, text="<html>"),
            "unexpected_AttributeError",
        ),
        (lambda request: httpx2.Response(200, json={}), "unexpected_AttributeError"),
        (
            lambda request: httpx2.Response(
                200, text="{", headers={"content-type": "application/json"}
            ),
            "unexpected_JSONDecodeError",
        ),
    ],
)
def test_failure_is_logged(db, user, fake_claude, handler, error_type):
    """실패해도 기록은 남고, 거기에도 원문은 없다."""
    fake_claude(handler)

    with pytest.raises(AiUnavailable):
        call(db, user, "시험이 비밀번호 fake-pw!")

    log = db.scalars(select(AiCall)).one()
    assert (log.success, log.error_type) == (False, error_type)
    assert "[이름] 비밀번호 [비밀값]" in log.prompt_masked
    assert log.response_masked is None


def test_no_api_key(db, user, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    with pytest.raises(AiUnavailable):
        call(db, user)
    assert db.scalars(select(AiCall)).one().error_type == "no_api_key"


def test_failure_becomes_503(client):
    """오류 이유는 화면에 보내지 않는다."""

    def broken():
        raise AiUnavailable("timeout")

    app.add_api_route("/test-ai-failure", broken)
    try:
        response = client.get("/test-ai-failure")
    finally:
        app.router.routes.pop()

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "AI_UNAVAILABLE"
    assert "timeout" not in response.text
