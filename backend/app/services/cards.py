"""뽑은 정보로 카드를 만든다. 빠진 항목은 AI가 아니라 코드가 확인한다."""

from datetime import datetime, time, timedelta

from sqlalchemy.orm import Session

from app.models import User, now_kst
from app.schemas import CardResponse, CheckResponse, Entities, Target
from app.services.events import find_conflicts
from app.services.extract import Extracted, extract_request

# 일정 등록의 필수 항목 (docs/REQUIREMENTS.md 2-3). 끝나는 시간은 코드가 채운다
REQUIRED = ("title", "date", "time", "attendees")

NOT_SUPPORTED = "아직 지원하지 않아요."
# 여기에 없는 요청은 NOT_SUPPORTED로 안내한다
NOTICES = {
    "file_search": "AI 질문에서 찾아보세요.",
    "unclear": "어떤 요청인지 알기 어려워요. 무엇을 하고 싶은지 조금 더 써 주세요.",
}


def find_missing(entities: Entities) -> list[str]:
    """필수 항목 중 빠진 것을 정한 순서대로 돌려준다."""
    return [field for field in REQUIRED if getattr(entities, field) is None]


def one_hour_later(time: str) -> str:
    """23:30이면 00:30이 된다. 시작보다 빠른 끝은 다음 날로 본다."""
    hour, minute = time.split(":")
    return f"{(int(hour) + 1) % 24:02}:{minute}"


def fill_end_time(entities: Entities) -> Entities:
    """끝나는 시간이 없거나 시작과 같으면 시작 1시간 뒤로 채운다."""
    if entities.time and entities.end_time in (None, entities.time):
        end_time = one_hour_later(entities.time)
        return entities.model_copy(update={"end_time": end_time})
    return entities


def event_period(entities: Entities) -> tuple[datetime, datetime]:
    """일정의 시작과 끝. 날짜와 시간이 있고 끝나는 시간을 채운 뒤에 부른다."""
    start_at = datetime.combine(entities.date, time.fromisoformat(entities.time))
    end_at = datetime.combine(entities.date, time.fromisoformat(entities.end_time))
    if end_at <= start_at:
        end_at += timedelta(days=1)  # 자정을 넘겨 끝나는 일정
    return start_at, end_at


def build_card(extracted: Extracted) -> CardResponse:
    """일정 등록이면 빠진 항목을 찾고, 다른 요청이면 안내 문구만 넣는다."""
    intent, entities = extracted.intent, extracted.entities
    missing, notice = [], None
    if intent == "schedule_create":
        entities = fill_end_time(entities)
        missing = find_missing(entities)
    else:
        notice = NOTICES.get(intent, NOT_SUPPORTED)
    return CardResponse(
        intent=intent,
        entities=entities,
        target=Target(),
        missing_fields=missing,
        notice=notice,
    )


def check_message(db: Session, user: User, room_id: int, text: str) -> CheckResponse:
    """보내기 전의 글을 점검한다. 카드도 메시지도 저장하지 않는다."""
    card = build_card(extract_request(db, user, room_id, text, written_at=now_kst()))
    conflicts = []
    if card.intent == "schedule_create" and card.entities.date and card.entities.time:
        conflicts = find_conflicts(db, user, *event_period(card.entities))
    return CheckResponse(**card.model_dump(), conflicts=conflicts)
