"""시험 공통 설정. nunchi_test DB만 쓰고, 시험이 끝나면 넣은 데이터를 되돌린다."""

import os
from pathlib import Path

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
