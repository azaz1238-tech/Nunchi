"""AI 호출 기록에 남길 글에서 비밀값, 이름, 연락처를 가린다."""

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DocumentSecret, User

# DB에 없는 값은 모양으로 찾는다
PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9_-]{8,}"), "[비밀값]"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[이메일]"),
    (re.compile(r"(?<!\d)\d{6}-?[1-8]\d{6}(?!\d)"), "[주민번호]"),
    (re.compile(r"(?<!\d)01\d[- .]?\d{3,4}[- .]?\d{4}(?!\d)"), "[전화번호]"),
]


def mask(db: Session, text: str) -> str:
    """가린 글을 돌려준다. 긴 값부터 바꿔야 일부만 가려지는 일이 없다."""
    hidden = {
        value: "[이름]" if kind == "person_name" else "[비밀값]"
        for value, kind in db.execute(
            select(DocumentSecret.secret_value, DocumentSecret.secret_type)
        )
    }
    hidden |= {name: "[이름]" for name in db.scalars(select(User.name))}
    # JSON으로 바꾼 글에서는 따옴표, 역슬래시, 줄바꿈의 모양이 달라진다
    hidden |= {
        json.dumps(value, ensure_ascii=False)[1:-1]: label
        for value, label in hidden.items()
    }
    for value in sorted(hidden, key=len, reverse=True):
        text = text.replace(value, hidden[value])
    for pattern, label in PATTERNS:
        text = pattern.sub(label, text)
    return text
