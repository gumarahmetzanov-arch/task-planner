import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from .config import UPLOAD_DIR
from .database import Base, engine
from .notifications import deadline_loop
from .realtime import hub
from .routers import auth, projects, tasks, notifications, users
from .security import decode_token


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    Path(UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    job = asyncio.create_task(deadline_loop())
    yield
    job.cancel()


app = FastAPI(title="Сервис совместного планирования задач", lifespan=lifespan)
for r in (auth, projects, tasks, notifications, users):
    app.include_router(r.router)


@app.get("/api/health", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket, token: str = ""):
    uid = decode_token(token)
    if not uid:
        await ws.close(code=4401)
        return
    await hub.connect(uid, ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(uid, ws)
