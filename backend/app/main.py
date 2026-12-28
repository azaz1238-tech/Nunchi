from fastapi import FastAPI

app = FastAPI(title="눈치")


@app.get("/api/health")
def health():
    return {"status": "ok"}
