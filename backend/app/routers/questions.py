"""문서 질문과 가드레일. 담당: 양준석"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas import QuestionRequest, QuestionResponse
from app.services.questions import answer_question

router = APIRouter(prefix="/api/ai", tags=["AI 질문"])


@router.post("/questions", response_model=QuestionResponse)
def ask(
    request: QuestionRequest,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """볼 수 있는 문서에서 답을 찾아 출처와 함께 돌려준다."""
    return answer_question(db, current_user, request.question)
