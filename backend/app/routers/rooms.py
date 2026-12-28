"""채팅방과 메시지. 담당: 최진영"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/rooms", tags=["채팅"])
