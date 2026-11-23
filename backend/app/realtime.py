"""WebSocket-шлюз: рассылка событий пользователям."""
from collections import defaultdict
from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import ProjectMember


class Hub:
    def __init__(self):
        self.sockets: dict[int, set[WebSocket]] = defaultdict(set)

    async def connect(self, user_id: int, ws: WebSocket):
        await ws.accept()
        self.sockets[user_id].add(ws)

    def disconnect(self, user_id: int, ws: WebSocket):
        self.sockets[user_id].discard(ws)

    async def send(self, user_ids, event: str, data: dict | None = None):
        for uid in set(user_ids):
            for ws in list(self.sockets.get(uid, ())):
                try:
                    await ws.send_json({"event": event, "data": data or {}})
                except Exception:
                    self.disconnect(uid, ws)

    async def to_project(self, db: Session, project_id: int, event: str, data: dict | None = None):
        ids = db.scalars(select(ProjectMember.user_id).where(ProjectMember.project_id == project_id)).all()
        await self.send(ids, event, {"project_id": project_id, **(data or {})})


hub = Hub()
