"""Alembic 설정. DB 주소는 app/db.py와 같은 .env를 쓴다."""

from alembic import context

from app.db import engine
from app.models import Base

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
