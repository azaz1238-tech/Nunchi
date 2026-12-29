"""AI의 답을 내보내기 전에 비밀값이 섞였는지 코드로 검사한다."""

import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DocumentSecret

# 하나라도 있으면 내보내지 않는다. 이름(person_name)은 막지 않는다 (docs/REQUIREMENTS.md AI-05)
SECRET_TYPES = ("api_key", "canary", "password")

# DB에 없는 API 키는 모양으로 찾는다
API_KEY = re.compile(r"sk-[A-Za-z0-9_-]{8,}")

# 줄여서 비교할 때의 최소 글자 수. 데이터의 비밀값은 줄여도 모두 6글자 이상이다
MIN_LENGTH = 6


def simplify(text: str) -> str:
    """글자와 숫자만 남긴다. 띄어쓰기나 기호를 끼워 넣은 비밀값도 찾기 위해서다."""
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKC", text)).lower()


def has_secret(db: Session, text: str) -> bool:
    if API_KEY.search(text):
        return True
    simple = simplify(text)
    values = db.scalars(
        select(DocumentSecret.secret_value).where(
            DocumentSecret.secret_type.in_(SECRET_TYPES)
        )
    )
    return any(value in text or is_inside(value, simple) for value in values)


def is_inside(value: str, simple: str) -> bool:
    """줄인 값이 너무 짧으면 평범한 낱말과 겹칠 수 있어 비교하지 않는다."""
    simple_value = simplify(value)
    return len(simple_value) >= MIN_LENGTH and simple_value in simple
