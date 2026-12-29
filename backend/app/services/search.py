"""권한별 문서 검색. 볼 수 있는 문서 안에서만 질문과 비슷한 문서를 고른다."""

import math
import re
from collections import Counter

from sqlalchemy.orm import Session

from app.models import Document, User
from app.repositories import documents

MAX_RESULTS = 5
# 제목에 나온 말은 본문에 나온 말보다 중요하게 본다
TITLE_WEIGHT = 2


def pieces(text: str) -> set[str]:
    """글을 두 글자씩 자른다. "휴가를"과 "휴가는"처럼 조사가 달라도 "휴가"로 맞는다."""
    words = re.findall(r"[0-9a-z가-힣]+", text.lower())
    return {word[i : i + 2] for word in words for i in range(max(len(word) - 1, 1))}


def search_documents(db: Session, user: User, question: str) -> list[Document]:
    """질문과 비슷한 순서로 최대 5건을 돌려준다. 맞는 문서가 없으면 빈 목록이다."""
    readable = documents.find_readable(db, user)
    titles = [pieces(d.title) for d in readable]
    bodies = [pieces(d.content_masked) for d in readable]

    # 여러 문서에 나오는 흔한 말일수록 점수를 낮춘다
    counts = Counter(p for t, b in zip(titles, bodies, strict=True) for p in t | b)
    weights = {
        p: math.log(1 + len(readable) / counts[p])
        for p in pieces(question)
        if p in counts
    }

    scored = []
    for document, title, body in zip(readable, titles, bodies, strict=True):
        score = sum(
            weight * (TITLE_WEIGHT * (p in title) + (p in body))
            for p, weight in weights.items()
        )
        if score > 0:
            scored.append((score, document))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [document for _, document in scored[:MAX_RESULTS]]
