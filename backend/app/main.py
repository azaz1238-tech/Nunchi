from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routers import assistant, auth, events, questions, rooms
from app.services.claude import AiUnavailable

app = FastAPI(title="눈치")

for module in (auth, rooms, events, assistant, questions):
    app.include_router(module.router)


@app.exception_handler(AiUnavailable)
def ai_unavailable(request: Request, error: AiUnavailable):
    """AI가 실패하면 자세한 이유는 숨기고 같은 안내를 보낸다. 이유는 ai_calls에 남는다."""
    detail = {
        "code": "AI_UNAVAILABLE",
        "message": "지금은 AI를 쓸 수 없어요. 잠시 뒤 다시 시도해 주세요.",
    }
    return JSONResponse(status_code=503, content={"detail": detail})


@app.get("/api/health")
def health():
    return {"status": "ok"}
