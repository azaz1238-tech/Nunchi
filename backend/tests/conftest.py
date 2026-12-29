"""시험 공통 설정. nunchi_test DB만 쓰고, 시험이 끝나면 넣은 데이터를 되돌린다."""

import json
import os
from pathlib import Path

import anthropic
import httpx2
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
test_url = os.environ["TEST_DATABASE_URL"]
if not make_url(test_url).database.endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL은 이름이 _test로 끝나는 DB여야 합니다")
os.environ["DATABASE_URL"] = test_url  # app을 불러오기 전에 바꾼다

from app.db import engine, get_db
from app.main import app
from app.models import Department, Role, Room, RoomMember, User
from app.schemas import Entities
from app.services import claude


@pytest.fixture
def db():
    with engine.connect() as connection:
        transaction = connection.begin()
        # 코드가 commit해도 시험이 끝나면 모두 되돌린다
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def chat(db):
    """'가'와 '나'가 있는 방, '나'만 있는 다른 방."""
    db.add(Role(role="test_role", role_ko="시험", max_security_level=2))
    db.add(Department(department="test_department"))
    db.flush()
    users = {
        key: User(
            user_id=f"ext_{key}",
            login_id=f"ext_{key}",
            password_hash="x",
            name=name,
            role="test_role",
            department="test_department",
            max_security_level=2,
        )
        for key, name in [("a", "김가람"), ("b", "박나래")]
    }
    db.add_all(users.values())
    room, other = Room(type="dm"), Room(type="dm")
    db.add_all([room, other])
    db.flush()
    for room_id, key in [(room.id, "a"), (room.id, "b"), (other.id, "b")]:
        db.add(RoomMember(room_id=room_id, user_id=f"ext_{key}"))
    db.flush()
    return {"me": users["a"], "room": room.id, "other": other.id}


@pytest.fixture
def claude_extracts(monkeypatch):
    """Claude가 이렇게 답했다고 친다. Claude에 보낸 요청은 목록에 담는다."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    def install(intent="schedule_create", **entities):
        sent = []
        answer = {
            "intent": intent,
            "entities": dict.fromkeys(Entities.model_fields) | entities,
        }

        def handler(request):
            sent.append(json.loads(request.content))
            return httpx2.Response(
                200,
                json={
                    "id": "msg_1",
                    "type": "message",
                    "role": "assistant",
                    "model": "claude-haiku-5-5",
                    "content": [{"type": "text", "text": json.dumps(answer)}],
                    "stop_reason": "end_turn",
                    "stop_sequence": None,
                    "usage": {"input_tokens": 1, "output_tokens": 1},
                },
            )

        client = anthropic.Anthropic(
            api_key="test-key",
            base_url="http://fake",
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(
                transport=httpx2.MockTransport(handler)
            ),
        )
        monkeypatch.setattr(claude, "get_client", lambda: client)
        return sent

    return install
