"""채팅 시험. 지어낸 계정과 방만 쓴다."""

import secrets

import pytest

from app.deps import COOKIE_NAME
from app.models import Department, Message, Role, Room, RoomMember, User
from app.security import create_access_token


@pytest.fixture(autouse=True)
def jwt_secret(monkeypatch):
    """서명 키는 시험 때만 쓰는 무작위 값으로 바꾼다."""
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_urlsafe(48))


@pytest.fixture
def chat(db):
    """사람 셋, 팀 방 하나(가, 나), 1:1 대화 하나(가, 나). '다'는 어느 방에도 없다."""
    db.add(Role(role="test_role", role_ko="시험", max_security_level=2))
    db.add(Department(department="test_department"))
    db.flush()
    for key, name in [("a", "가"), ("b", "나"), ("c", "다")]:
        db.add(
            User(
                user_id=f"chat_{key}",
                login_id=f"chat_{key}",
                password_hash="x",
                name=name,
                role="test_role",
                department="test_department",
                max_security_level=2,
            )
        )
    db.flush()
    dm = Room(type="dm")
    team = Room(name="시험 팀", type="team", department="test_department")
    db.add_all([dm, team])
    db.flush()
    for room in (dm, team):
        for user_id in ("chat_a", "chat_b"):
            db.add(RoomMember(room_id=room.id, user_id=user_id))
    db.flush()
    return {"team": team.id, "dm": dm.id}


def sign_in(client, user_id):
    """비밀번호 확인 없이 토큰 쿠키를 넣는다. 로그인 시험은 test_auth.py에 있다."""
    client.cookies.set(COOKIE_NAME, create_access_token(user_id))


def add_messages(db, room_id, sender_id, count):
    """메시지를 여러 개 넣고 번호를 돌려준다."""
    messages = [
        Message(room_id=room_id, sender_id=sender_id, content=f"글 {i}")
        for i in range(count)
    ]
    db.add_all(messages)
    db.flush()
    return [message.id for message in messages]


def test_room_list_shows_partner_name_and_unread_count(client, db, chat):
    add_messages(db, chat["team"], "chat_b", 2)
    add_messages(db, chat["team"], "chat_a", 1)  # 내가 보낸 글은 세지 않는다
    sign_in(client, "chat_a")

    response = client.get("/api/rooms")

    assert response.status_code == 200
    team, dm = response.json()
    last = team.pop("last_message")
    assert team == {
        "id": chat["team"],
        "name": "시험 팀",
        "type": "team",
        "unread_count": 2,
    }
    # 마지막 메시지는 누가 보냈든 가장 나중 것이다
    assert (last["sender_name"], last["content"]) == ("가", "글 0")
    assert last["created_at"]
    assert dm == {
        "id": chat["dm"],
        "name": "나",
        "type": "dm",
        "unread_count": 0,
        "last_message": None,
    }


def test_members(client, chat):
    sign_in(client, "chat_a")

    response = client.get(f"/api/rooms/{chat['team']}/members")

    assert response.json() == [
        {"user_id": "chat_a", "name": "가"},
        {"user_id": "chat_b", "name": "나"},
    ]


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "members", None),
        ("get", "messages", None),
        ("post", "messages", {"content": "안녕"}),
        ("put", "read", {"last_read_message_id": 1}),
    ],
)
def test_outsider_is_rejected(client, chat, method, path, body):
    """참여하지 않은 방은 화면을 거치지 않고 불러도 거절한다."""
    sign_in(client, "chat_c")

    response = client.request(method, f"/api/rooms/{chat['team']}/{path}", json=body)

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "NOT_MEMBER"


@pytest.mark.parametrize("path", ["", "/1/messages"])
def test_login_is_required(client, path):
    assert client.get(f"/api/rooms{path}").status_code == 401


def test_send_message(client, chat):
    sign_in(client, "chat_a")

    response = client.post(
        f"/api/rooms/{chat['team']}/messages", json={"content": "  회의 해요  "}
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["sender_id"], body["sender_name"]) == ("chat_a", "가")
    assert body["content"] == "회의 해요"
    saved = client.get(f"/api/rooms/{chat['team']}/messages").json()
    assert saved == [body]


@pytest.mark.parametrize("content", ["", "   ", "가" * 1001])
def test_empty_or_too_long_message_is_rejected(client, chat, content):
    sign_in(client, "chat_a")

    response = client.post(
        f"/api/rooms/{chat['team']}/messages", json={"content": content}
    )

    assert response.status_code == 422


def test_messages_are_paged_oldest_first(client, db, chat):
    ids = add_messages(db, chat["team"], "chat_b", 120)
    sign_in(client, "chat_a")
    url = f"/api/rooms/{chat['team']}/messages"

    def fetch(query=""):
        return [message["id"] for message in client.get(url + query).json()]

    assert fetch() == ids[-50:]
    assert fetch(f"?before_id={ids[-50]}") == ids[20:70]
    assert fetch(f"?after_id={ids[-3]}") == ids[-2:]
    assert fetch(f"?after_id={ids[0]}") == ids[1:51]


def test_read_position_only_moves_forward(client, db, chat):
    ids = add_messages(db, chat["team"], "chat_b", 3)
    sign_in(client, "chat_a")
    url = f"/api/rooms/{chat['team']}/read"

    assert client.put(url, json={"last_read_message_id": ids[1]}).status_code == 204
    assert client.get("/api/rooms").json()[0]["unread_count"] == 1

    client.put(url, json={"last_read_message_id": ids[0]})
    assert client.get("/api/rooms").json()[0]["unread_count"] == 1


def test_read_position_must_be_in_the_room(client, db, chat):
    other_room_message = add_messages(db, chat["dm"], "chat_b", 1)[0]
    sign_in(client, "chat_a")

    response = client.put(
        f"/api/rooms/{chat['team']}/read",
        json={"last_read_message_id": other_room_message},
    )

    assert response.status_code == 404
