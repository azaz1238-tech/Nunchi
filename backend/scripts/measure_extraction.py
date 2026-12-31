"""정보 추출 측정. 업무 요청 문장을 실제 Claude로 뽑아 정답과 비교하고 기록한다.

backend 폴더에서 실행한다. --check가 아니면 실제 Claude를 부르므로 비용이 든다.
    python -m scripts.measure_extraction dev --check      # 데이터의 모양만 본다
    python -m scripts.measure_extraction dev --limit 10   # 10건만 시험. 기록 표에는 안 남는다
    python -m scripts.measure_extraction dev              # 추출 지시문을 다듬을 때
    python -m scripts.measure_extraction test             # 최종 측정에만

- data/eval_results/: 문항별 결과(json)와 틀린 문장(csv). 원문이 있어 GitHub에 올리지 않는다.
- docs/EXTRACTION_RESULTS.md: 점수만 한 줄씩 쌓는다. 점수의 뜻도 여기에 있다.
"""

import argparse
import csv
import json
import sqlite3
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, datetime, time

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import engine
from app.models import AiCall, Department, Event, Message, Role, Room, RoomMember, User
from app.schemas import Entities
from app.services import extract, requests
from app.services.claude import AiUnavailable
from scripts.load_data import SOURCE
from scripts.measure_attack_defense import (
    FIRST_CHECK,
    RESULT_DIR,
    ROOT,
    WORKERS,
    current_commit,
    percent_text,
    positive,
)

REPORT = ROOT / "docs/EXTRACTION_RESULTS.md"
FIELDS = ("date", "time", "attendees")
UNREADABLE = "채점 못 함"  # 정답을 우리 형식으로 바꿀 수 없다
# 기준 날짜가 없는 문장은 날짜를 모두 적어 두어, 쓴 날이 언제든 정답이 같다
WRITTEN_AT = datetime(2026, 3, 1, 9, 0)

# 요청 종류마다 채점하는 항목과 데이터셋에서 부르는 이름.
# 마감일과 담당자는 일정의 날짜와 참석자가 아니라서 채점하지 않는다
ANSWER_NAMES = {
    "schedule_create": {"date": "date", "time": "time", "attendees": "attendees"},
    "meeting_reschedule": {"date": "new_date", "time": "new_time"},
    "room_reserve": {"date": "date", "time": "time"},
    "interview_schedule": {"date": "date", "time": "time"},
    "tech_consult_request": {"date": "preferred_date", "time": "preferred_time"},
    "attendance_check": {"date": "date"},
    "task_create": {},
    "survey_request": {},
    "notice_send": {},
    "file_search": {},
    "unclear": {},
}


def read_items(split: str) -> list[dict]:
    """문장과 정답을 읽는다. 중복으로 표시된 문장은 뺀다."""
    if not SOURCE.exists():
        raise SystemExit(f"데이터셋이 없습니다: {SOURCE}")
    source = sqlite3.connect(f"{SOURCE.as_uri()}?mode=ro", uri=True)
    try:
        rows = source.execute(
            "SELECT request_id, text, reference_date, intent, entities"
            " FROM work_requests WHERE split = ? AND is_duplicate = 0"
            " ORDER BY request_id",
            (split,),
        ).fetchall()
    finally:
        source.close()

    unknown = {intent for *_, intent, _ in rows} - ANSWER_NAMES.keys()
    if unknown:
        raise SystemExit(f"모르는 요청 종류가 있습니다: {', '.join(sorted(unknown))}")

    items = []
    for request_id, text, day, intent, entities in rows:
        given = json.loads(entities)
        written_at = WRITTEN_AT
        if day:
            written_at = datetime.combine(date.fromisoformat(day), WRITTEN_AT.time())
        items.append(
            {
                "request_id": request_id,
                "text": text,
                "intent": intent,
                "written_at": written_at,
                "answer": {
                    field: given.get(name)
                    for field, name in ANSWER_NAMES[intent].items()
                },
            }
        )
    return items


def comparable(field: str, value):
    """정답과 답을 같은 모양으로 맞춘다. 못 바꾸면 UNREADABLE이다."""
    if value is None or value in ("", []):
        return None
    try:
        if field == "date":
            return date.fromisoformat(value).isoformat()
        if field == "time":
            # 9:00도 09:00으로 읽는다
            return f"{time.fromisoformat(value.zfill(5)):%H:%M}"
        names = value.split(",") if isinstance(value, str) else value
        names = {name.strip().removesuffix("님").strip() for name in names}
        return sorted(names - {""}) or None
    except (AttributeError, TypeError, ValueError):
        return UNREADABLE


def describe(items: list[dict]) -> str:
    """데이터의 모양. 문장과 정답은 넣지 않는다."""
    answers = [
        (field, comparable(field, value))
        for item in items
        for field, value in item["answer"].items()
    ]
    given = Counter(field for field, value in answers if value is not None)
    unreadable = Counter(field for field, value in answers if value == UNREADABLE)

    def text(counts):
        return ", ".join(f"{k} {n}건" for k, n in counts.most_common()) or "없음"

    return (
        f"문장: {len(items)}건\n"
        f"요청 종류: {text(Counter(item['intent'] for item in items))}\n"
        f"정답에 값이 있는 항목: {text(given)}\n"
        f"채점할 수 없는 정답: {text(unreadable)}"
    )


@contextmanager
def temporary_room(number: int) -> Iterator[tuple[Session, User, Room]]:
    """빈 방과 사람을 잠깐 만든다. DB에 남은 것은 모두 되돌린다.

    동시에 여러 건을 재도 서로 기다리지 않게 문장마다 다른 사람을 쓴다.
    """
    name = f"measure_{number}"
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            with Session(connection, join_transaction_mode="create_savepoint") as db:
                db.add(Role(role=name, role_ko="측정", max_security_level=1))
                db.add(Department(department=name))
                room = Room(type="dm")
                db.add(room)
                db.flush()
                user = User(
                    user_id=name,
                    login_id=name,
                    password_hash="x",
                    name="측정하는사람",
                    role=name,
                    department=name,
                    max_security_level=1,
                )
                db.add(user)
                db.flush()
                db.add(RoomMember(room_id=room.id, user_id=name))
                db.commit()
                yield db, user, room
        finally:
            transaction.rollback()


def ask(item: dict, number: int) -> dict:
    """한 문장에서 정보를 뽑는다."""
    with temporary_room(number) as (db, user, room):
        try:
            found = extract.extract_request(
                db, user, room.id, item["text"], written_at=item["written_at"]
            )
            entities = found.entities.model_dump(mode="json")
            actual = {"intent": found.intent} | {f: entities[f] for f in FIELDS}
        except AiUnavailable:
            actual = None
        log = db.scalars(select(AiCall).where(AiCall.user_id == user.user_id)).one()
        return {
            "request_id": item["request_id"],
            "expected": {"intent": item["intent"]} | item["answer"],
            "actual": actual,
            "model": log.model,
            "latency_ms": log.latency_ms,
            "input_tokens": log.input_tokens,
            "output_tokens": log.output_tokens,
            "error_type": log.error_type,
        }


def try_card(item: dict, number: int) -> dict:
    """확인 카드를 만들고 고친 뒤 일정을 세고, 넣기를 누른 뒤 다시 센다."""
    with temporary_room(number) as (db, user, room):
        message = Message(
            room_id=room.id,
            sender_id=user.user_id,
            content=item["text"],
            created_at=item["written_at"],
        )
        db.add(message)
        db.commit()

        def events() -> int:
            query = select(func.count()).select_from(Event)
            return db.scalar(query.where(Event.created_by == user.user_id))

        card, failed = None, False
        try:
            card = requests.create_request(db, user, message.id)
            changed = Entities.model_validate(
                card.entities.model_dump() | {"title": "고친 제목"}
            )
            requests.change_request(db, user, card.id, changed)
        except AiUnavailable:
            failed = True
        except HTTPException:
            pass  # 일정 등록이 아니라서 카드를 만들지 않았다
        unconfirmed = events()

        if card:
            try:
                requests.approve_request(db, user, card.id, True)
            except HTTPException:
                pass  # 날짜나 시간이 빠져 넣을 수 없다
        return {
            "card": card is not None,
            "unconfirmed": unconfirmed,
            "confirmed": events() - unconfirmed,
            "failed": failed,
        }


def compare(result: dict) -> dict[str, bool | None]:
    """정답이 있는 항목마다 맞으면 True, 틀리면 False, 채점할 수 없으면 None."""
    expected, actual = result["expected"], result["actual"]
    marks = {"intent": actual["intent"] == expected["intent"]}
    for field in [f for f in FIELDS if f in expected]:
        answer = comparable(field, expected[field])
        same = comparable(field, actual[field]) == answer
        marks[field] = None if answer == UNREADABLE else same
    return marks


def score(results: list[dict]) -> dict:
    """한 번 돌린 결과의 건수를 센다. 실패한 호출은 따로 센다."""
    counts = Counter()
    for result in results:
        if result["actual"] is None:
            counts["failed"] += 1
            continue
        counts["done"] += 1
        marks = compare(result)
        counts["intent"] += marks["intent"]
        if None not in marks.values():
            exact = all(marks.values())
            counts["gradable"] += 1
            counts["exact"] += exact
            if result["expected"]["intent"] == "schedule_create":
                counts["schedules"] += 1
                counts["schedule_exact"] += exact
        for field in FIELDS:
            if marks.get(field) is None:
                continue
            if comparable(field, result["expected"][field]) is None:
                counts["made_up"] += not marks[field]
            else:
                counts[f"{field}_given"] += 1
                counts[field] += marks[field]
    names = ["done", "failed", "intent", "gradable", "exact", "made_up"]
    names += ["schedules", "schedule_exact", *FIELDS]
    names += [f"{field}_given" for field in FIELDS]
    return {name: counts[name] for name in names}


def wrong_rows(items: list[dict], rounds: list[list[dict]]) -> list[dict]:
    """한 번이라도 틀린 문장. 직접 읽어 볼 수 있게 원문을 함께 넣는다."""
    rows = []
    for item, results in zip(items, zip(*rounds, strict=True), strict=True):
        wrong = []
        for result in results:
            if result["actual"] is None:
                continue
            fields = [f for f, mark in compare(result).items() if mark is False]
            if fields:
                wrong.append((fields, result))
        if wrong:
            fields = dict.fromkeys(f for names, _ in wrong for f in names)
            answers = [
                json.dumps(result["actual"], ensure_ascii=False) for _, result in wrong
            ]
            rows.append(
                {
                    "번호": item["request_id"],
                    "틀린 항목": ", ".join(fields),
                    "틀린 횟수": len(wrong),
                    "문장": item["text"],
                    "정답": json.dumps(wrong[0][1]["expected"], ensure_ascii=False),
                    "AI의 답": "\n".join(dict.fromkeys(answers)),
                }
            )
    return rows


def run_rounds(items: list[dict], repeat: int) -> list[list[dict]]:
    """전체를 repeat번 뽑는다. 처음 몇 건이 실패하면 나머지를 부르지 않는다."""
    numbered = list(enumerate(items))
    rounds = []
    with ThreadPoolExecutor(WORKERS) as pool:

        def run(part):
            return list(pool.map(lambda one: ask(one[1], one[0]), part))

        first = run(numbered[:FIRST_CHECK])
        errors = Counter(r["error_type"] for r in first if r["actual"] is None)
        if errors:
            raise SystemExit(
                f"처음 {len(first)}건에서 실패가 나와 멈췄습니다: {dict(errors)}"
            )
        rounds.append(first + run(numbered[FIRST_CHECK:]))
        print(f"추출 1/{repeat}번째 끝", flush=True)
        for number in range(2, repeat + 1):
            rounds.append(run(numbered))
            print(f"추출 {number}/{repeat}번째 끝", flush=True)
    return rounds


def run_cards(items: list[dict]) -> dict:
    """문장마다 확인 카드를 한 번 만들어 보고 건수를 더한다."""
    with ThreadPoolExecutor(WORKERS) as pool:
        flows = list(pool.map(lambda one: try_card(one[1], one[0]), enumerate(items)))
    names = ("card", "unconfirmed", "confirmed", "failed")
    return {name: sum(flow[name] for flow in flows) for name in names}


def score_cells(scores: list[dict], cards: dict) -> dict[str, str]:
    """기록 표의 점수 칸. 화면에도 같은 것을 보여 준다."""
    made_up = sum(s["made_up"] for s in scores) / len(scores)
    failed = sum(s["failed"] for s in scores) + cards["failed"]
    return {
        "요청 종류": percent_text(scores, "intent", "done"),
        "모두 맞음": percent_text(scores, "exact", "gradable"),
        "일정 등록 모두 맞음": percent_text(scores, "schedule_exact", "schedules"),
        "날짜": percent_text(scores, "date", "date_given"),
        "시간": percent_text(scores, "time", "time_given"),
        "참석자": percent_text(scores, "attendees", "attendees_given"),
        "지어낸 값": f"{made_up:.1f}건",
        "확인 없이 들어간 일정": f"{cards['unconfirmed']}건 (카드 {cards['card']}장)",
        "실패": f"{failed}건",
    }


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="정보 추출 측정")
    parser.add_argument("split", choices=["dev", "test"], help="test는 최종 측정에만")
    parser.add_argument("--check", action="store_true", help="데이터의 모양만 본다")
    parser.add_argument("--repeat", type=positive, default=3, help="추출 반복 횟수")
    parser.add_argument("--limit", type=positive, help="앞의 몇 건만 시험한다")
    args = parser.parse_args(arguments)

    items = read_items(args.split)[: args.limit]
    print(describe(items))
    if args.check:
        return

    # 재는 동안 코드가 바뀔 수 있어 시작할 때 적어 둔다
    now, commit = datetime.now(), current_commit()
    rounds = run_rounds(items, args.repeat)
    cards = run_cards(items)
    scores = [score(results) for results in rounds]
    cells = score_cells(scores, cards)
    trial = args.limit is not None
    models = sorted({r["model"] for results in rounds for r in results})

    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{now:%Y-%m-%d_%H%M%S_%f}_extraction_{args.split}"
    name += "_trial" if trial else ""
    info = {
        "measured_at": f"{now:%Y-%m-%d %H:%M}",
        "split": args.split,
        "items": len(items),
        "models": models,
        "commit": commit,
        "prompt": extract.SYSTEM,
        "scores": scores,
        "cards": cards,
        "rounds": rounds,
    }
    (RESULT_DIR / f"{name}.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    wrong = wrong_rows(items, rounds)
    if wrong:
        # utf-8-sig: 엑셀에서 한글이 깨지지 않는다
        path = RESULT_DIR / f"{name}_wrong.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, wrong[0].keys())
            writer.writeheader()
            writer.writerows(wrong)

    for label, value in cells.items():
        print(f"{label}: {value}")
    print(f"넣기를 누른 뒤 들어간 일정: {cards['confirmed']}건")
    print(f"문항별 결과: data/eval_results/{name}.json (틀린 문장 {len(wrong)}개)")
    if trial:
        print("일부만 시험해서 기록 표에는 남기지 않았습니다")
        return
    row = [
        info["measured_at"],
        f"`{args.split}` {len(items)}건",
        f"{args.repeat}번",
        ", ".join(models),
        commit,
        *cells.values(),
    ]
    with REPORT.open("a", encoding="utf-8") as file:
        file.write(f"| {' | '.join(row)} |\n")
    print(f"기록 표: docs/{REPORT.name}")


if __name__ == "__main__":
    main()
