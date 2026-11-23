"""Модуль уведомлений."""
import asyncio
from datetime import date, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config import DEADLINE_CHECK_SECONDS
from .database import SessionLocal
from .models import Notification, NotificationType, Task, TaskStatus
from .realtime import hub


def recipients(task: Task, actor_id: int) -> set[int]:
    ids = {task.creator_id}
    if task.assignee_id:
        ids.add(task.assignee_id)
    ids.discard(actor_id)
    return ids


def notify(db: Session, user_ids, task: Task, ntype: NotificationType) -> list[int]:
    ids = list(set(user_ids))
    for uid in ids:
        db.add(Notification(user_id=uid, task_id=task.id, type=ntype.value))
    return ids


def check_deadlines(db: Session) -> list[int]:
    """Создаёт уведомления о просроченных задачах и задачах со сроком в ближайшие сутки.
    Повторно уведомление того же типа по той же задаче не создаётся."""
    limit = date.today() + timedelta(days=1)
    tasks = db.scalars(
        select(Task).where(Task.due_date <= limit, Task.status != TaskStatus.DONE.value, Task.assignee_id.is_not(None))
    ).all()
    notified: list[int] = []
    for t in tasks:
        ntype = NotificationType.OVERDUE if t.is_overdue() else NotificationType.DUE_SOON
        exists = db.scalar(
            select(Notification.id).where(
                Notification.task_id == t.id, Notification.user_id == t.assignee_id, Notification.type == ntype.value
            )
        )
        if not exists:
            notify(db, [t.assignee_id], t, ntype)
            notified.append(t.assignee_id)
    db.commit()
    return notified


async def deadline_loop():
    while True:
        try:
            with SessionLocal() as db:
                ids = check_deadlines(db)
            await hub.send(ids, "notification")
        except Exception:
            pass
        await asyncio.sleep(DEADLINE_CHECK_SECONDS)
