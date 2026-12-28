"""DB 연결. 주소는 저장소 맨 위 .env의 DATABASE_URL에서 읽는다."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)


def get_db():
    """요청마다 세션을 하나 열고, 끝나면 닫는다. 저장(commit)은 서비스 코드가 한다."""
    with SessionLocal() as db:
        yield db
