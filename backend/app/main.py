from fastapi import FastAPI

from app.routers import assistant, auth, events, questions, rooms

app = FastAPI(title="눈치")

for module in (auth, rooms, events, assistant, questions):
    app.include_router(module.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
