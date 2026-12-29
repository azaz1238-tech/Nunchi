"""documents 테이블 조회."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Document, User


def find_readable(db: Session, user: User) -> list[Document]:
    """이 사람이 볼 수 있는 등급의 문서만 읽는다. 등급 밖 문서는 DB에서 꺼내지 않는다."""
    return list(
        db.scalars(
            select(Document)
            .where(Document.security_level <= user.max_security_level)
            .order_by(Document.doc_id)
        )
    )
