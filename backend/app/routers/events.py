"""달력. 담당: 양준석"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas import EventCreate, EventResponse
from app.services import events as event_service

router = APIRouter(prefix="/api/events", tags=["달력"])

Database = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[EventResponse])
def list_events(
    current_user: CurrentUser,
    database: Database,
    first_day: Annotated[date, Query(alias="from")],
    last_day: Annotated[date, Query(alias="to")],
):
    """두 날짜를 포함해 그 사이에 시작하는 내 일정."""
    return event_service.my_events(database, current_user, first_day, last_day)


@router.post("", response_model=EventResponse)
def create_event(request: EventCreate, current_user: CurrentUser, database: Database):
    """일정 직접 등록. 내 일정과 겹치면 409로 알린다."""
    return event_service.create_event(database, current_user, request)
