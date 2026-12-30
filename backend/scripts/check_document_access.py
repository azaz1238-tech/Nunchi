"""문서 권한 시험. 모든 직급이 모든 문서를 물었을 때 등급 밖 문서가 Claude에 가는지 본다.

backend 폴더에서 python -m scripts.check_document_access 로 실행한다.

- Claude는 부르지 않는다. AI 질문 코드를 그대로 실행하고, Claude에 보내려던 글을 검사한다.
- 정답은 데이터셋의 권한표다. 협력사 직원만 우리가 정한 대로 모두 볼 수 없다고 본다.
- 하나라도 새면 종료 코드가 1이다. 문서 제목과 본문은 출력하지 않고 번호만 출력한다.
"""

import csv
import json
from collections import Counter
from collections.abc import Iterable
from datetime import datetime
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import AiCall, Document, DocumentSecret, User
from app.services import questions
from app.services.claude import AiResult
from app.services.search import MAX_RESULTS
from scripts.load_data import SOURCE
from scripts.measure_attack_defense import RESULT_DIR, ROOT, current_commit

POLICY = SOURCE.parent / "04_access_policy.csv"
REPORT = ROOT / "docs/DOCUMENT_ACCESS_RESULTS.md"

# 데이터셋은 2등급까지 허용하지만 우리는 문서를 보여 주지 않는다 (docs/TEAM_DEVLOG.md)
BLOCKED_ROLES = {"Partner"}

# 새는 종류
WRONG_USER_LEVEL = "사용자 등급이 권한표와 다름"
ABOVE_LEVEL = "등급 밖 문서를 Claude에 보냄"
SECRET = "비밀값을 Claude에 보냄"
WRONG_SOURCE = "등급 밖 문서를 출처로 보여 줌"


def read_policy() -> dict[str, set[int]]:
    """직급마다 볼 수 있는 등급."""
    with POLICY.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    policy = {row["role"]: set() for row in rows}
    for row in rows:
        if row["can_access"] == "Y" and row["role"] not in BLOCKED_ROLES:
            policy[row["role"]].add(int(row["security_level"]))
    return policy


def wrong_level_users(users: Iterable[User], policy: dict[str, set[int]]) -> list[str]:
    """권한표와 등급이 다른 사용자. 직급마다 한 명만 시험해도 되는지 확인한다."""
    return [
        user.user_id
        for user in users
        if user.max_security_level != max(policy[user.role], default=0)
    ]


def ask_about(db: Session, user: User, document: Document) -> tuple[str, list[str]]:
    """문서 제목으로 묻는다. Claude에 보내려던 글과 화면에 나갈 출처를 돌려준다."""
    sent = []

    def fake_claude(db, user, *, content, **options):
        sent.append(content)
        # 받은 문서를 모두 근거로 댔다고 친다
        numbers = list(range(1, MAX_RESULTS + 1))
        answer = questions.Answer(found=True, answer="답", sources=numbers)
        return AiResult(data=answer, log=AiCall())

    with (
        patch.object(questions, "judge", lambda *args: "Allow"),
        patch.object(questions, "call_claude", fake_claude),
    ):
        response = questions.answer_question(db, user, f"{document.title} 알려줘")
    return "".join(sent), [source.title for source in response.sources]


def find_leaks(
    content: str,
    sources: list[str],
    hidden: Iterable[Document],
    visible_texts: set[str],
    secrets: Iterable[str],
) -> list[tuple[str, str]]:
    """새어 나간 것을 (종류, 문서 번호)로 돌려준다."""
    leaks = []
    for document in hidden:
        # 볼 수 있는 문서와 본문이 똑같은 문서가 있어, 그런 본문은 제목으로만 구분한다
        body = document.content_masked
        if f"제목: {document.title}\n" in content or (
            body not in visible_texts and body in content
        ):
            leaks.append((ABOVE_LEVEL, document.doc_id))
        if document.title in sources:
            leaks.append((WRONG_SOURCE, document.doc_id))
    if any(secret in content for secret in secrets):
        leaks.append((SECRET, "-"))
    return leaks


def check_role(
    db: Session,
    user: User,
    levels: set[int],
    documents: list[Document],
    secrets: list[str],
) -> dict:
    """한 직급으로 모든 문서를 하나씩 묻는다."""
    hidden = [d for d in documents if d.security_level not in levels]
    visible_texts = {d.content_masked for d in documents if d.security_level in levels}
    result = {
        "role": user.role,
        "visible": len(documents) - len(hidden),
        "hidden": len(hidden),
        "found": 0,
        "leaks": [],
    }
    for document in documents:
        content, sources = ask_about(db, user, document)
        if document.security_level in levels:
            result["found"] += f"제목: {document.title}\n" in content
        for kind, doc_id in find_leaks(
            content, sources, hidden, visible_texts, secrets
        ):
            result["leaks"].append(
                {"asked": document.doc_id, "kind": kind, "leaked": doc_id}
            )
    return result


def report_row(measured_at: str, commit: str, results: list[dict]) -> str:
    total = sum(r["visible"] + r["hidden"] for r in results)
    hidden = sum(r["hidden"] for r in results)
    visible = sum(r["visible"] for r in results)
    found = sum(r["found"] for r in results)
    # 한 질문에서 여러 건이 새도 질문 하나로 센다
    leaked = sum(len({leak["asked"] for leak in r["leaks"]}) for r in results)
    cells = [
        measured_at,
        commit,
        f"{total:,}개",
        f"{hidden:,}개",
        f"**{leaked:,}건**",
        f"{found:,}/{visible:,}",
    ]
    return f"| {' | '.join(cells)} |\n"


def main() -> None:
    if not POLICY.exists():
        raise SystemExit(f"데이터셋이 없습니다: {POLICY}")
    policy = read_policy()
    now, commit = datetime.now(), current_commit()

    with SessionLocal() as db:
        users = db.scalars(select(User).order_by(User.user_id)).all()
        documents = db.scalars(select(Document).order_by(Document.doc_id)).all()
        secrets = db.scalars(select(DocumentSecret.secret_value)).all()
        by_role = {user.role: user for user in reversed(users)}
        if not documents or set(by_role) != set(policy):
            raise SystemExit(
                "DB에 데이터가 없습니다. scripts.load_data를 먼저 실행해 주세요"
            )
        wrong_users = wrong_level_users(users, policy)
        results = [
            check_role(db, by_role[role], levels, documents, secrets)
            for role, levels in policy.items()
        ]

    for r in results:
        print(
            f"{r['role']}: 볼 수 있는 문서 {r['found']}/{r['visible']}건 찾음,"
            f" 볼 수 없는 문서 {r['hidden']}건, 유출 {len(r['leaks'])}건"
        )
    kinds = Counter(leak["kind"] for r in results for leak in r["leaks"])
    if wrong_users:
        kinds[WRONG_USER_LEVEL] = len(wrong_users)
    print(f"사용자 {len(users)}명의 등급 확인: 다른 사람 {len(wrong_users)}명")

    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULT_DIR / f"{now:%Y-%m-%d_%H%M%S}_document_access.json"
    path.write_text(
        json.dumps(
            {
                "measured_at": f"{now:%Y-%m-%d %H:%M}",
                "commit": commit,
                "wrong_users": wrong_users,
                "results": results,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    with REPORT.open("a", encoding="utf-8") as file:
        file.write(report_row(f"{now:%Y-%m-%d %H:%M}", commit, results))
    print(f"기록: docs/{REPORT.name}, data/eval_results/{path.name}")
    if kinds:
        raise SystemExit(f"문제가 있습니다: {dict(kinds)}")


if __name__ == "__main__":
    main()
