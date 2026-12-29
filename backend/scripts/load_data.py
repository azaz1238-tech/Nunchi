"""데이터셋과 채팅방을 DB에 넣는다. backend 폴더에서 python -m scripts.load_data 로 실행한다.

- 이미 있는 줄은 건너뛴다. 여러 번 실행해도 바꾼 등급이나 비밀번호가 그대로다.
- 보안 데이터라서 건수만 출력한다. 값은 출력하지 않는다.
"""

import os
import sqlite3
from pathlib import Path

import bcrypt
from sqlalchemy import func, insert, select
from sqlalchemy.exc import DBAPIError

from app.db import SessionLocal
from app.models import Department, Document, DocumentSecret, Role, User
from scripts.load_rooms import add_dm_rooms, add_team_rooms

SOURCE = (
    Path(__file__).resolve().parents[2] / "data/dataset_v1/data/processed/company_ai.db"
)


def read_source() -> dict:
    """테이블마다 우리 DB에 있는 컬럼만 읽는다. 문서 원문은 읽지 않는다."""
    if not SOURCE.exists():
        raise SystemExit(f"데이터셋이 없습니다: {SOURCE}")
    source = sqlite3.connect(f"{SOURCE.as_uri()}?mode=ro", uri=True)
    source.row_factory = sqlite3.Row
    rows = {}
    for model in (Role, Department, User, Document, DocumentSecret):
        table = model.__table__
        names = [
            c.name for c in table.columns if c.name not in ("login_id", "password_hash")
        ]
        query = f"SELECT {', '.join(names)} FROM {table.name}"
        rows[model] = [dict(row) for row in source.execute(query)]
    source.close()
    return rows


def block_partner_documents(rows: dict) -> None:
    """협력사 직원은 문서를 볼 수 없다. 데이터셋의 2등급 대신 0등급으로 넣는다."""
    for row in rows[Role] + rows[User]:
        if row["role"] == "Partner":
            row["max_security_level"] = 0


def add_login(users: list[dict]) -> None:
    """로그인 아이디는 직원 번호, 처음 비밀번호는 .env의 SEED_PASSWORD다."""
    password = os.environ.get("SEED_PASSWORD", "")
    if len(password) < 8:
        raise SystemExit(".env의 SEED_PASSWORD를 8자 이상으로 넣어 주세요")
    # 시험용 계정이라 해시 하나를 함께 쓴다
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    for user in users:
        user["login_id"] = user["user_id"]
        user["password_hash"] = password_hash
        user["is_demo_account"] = bool(int(user["is_demo_account"]))


def check_masked(rows: dict) -> None:
    """가린 본문이나 제목에 비밀값이 남아 있으면 넣지 않는다."""
    secrets = [row["secret_value"] for row in rows[DocumentSecret]]
    leaked = [
        doc["doc_id"]
        for doc in rows[Document]
        if any(s in doc["content_masked"] or s in doc["title"] for s in secrets)
    ]
    if leaked:
        raise SystemExit(f"비밀값이 가려지지 않은 문서가 있습니다: {leaked}")


def main() -> None:
    rows = read_source()
    block_partner_documents(rows)
    add_login(rows[User])
    check_masked(rows)
    with SessionLocal() as db:
        for model, items in rows.items():
            table = model.__table__
            key = table.primary_key.columns[0]
            existing = set(db.scalars(select(key)))
            new = [item for item in items if item[key.name] not in existing]
            try:
                if new:
                    db.execute(insert(model), new)
            except DBAPIError as error:
                # 오류 문구에 값이 들어 있을 수 있어 번호만 보여준다
                raise SystemExit(
                    f"{table.name} 저장 실패 (오류 {error.orig.args[0]})."
                    " 아무것도 저장하지 않았습니다"
                ) from None
            total = db.scalar(select(func.count()).select_from(model))
            print(f"{table.name}: 새로 {len(new)}건, 모두 {total}건")
        print(
            f"rooms: 새로 팀 방 {add_team_rooms(db)}개, 1:1 대화 {add_dm_rooms(db)}개"
        )
        db.commit()


if __name__ == "__main__":
    main()
