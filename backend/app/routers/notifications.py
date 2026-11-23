from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from ..access import current_user, can_see
from ..database import get_db
from ..models import Notification, User, ProjectMember
from ..schemas import NotificationOut

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(unread: bool = False, user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread:
        stmt = stmt.where(Notification.is_read.is_(False))
    roles = {m.project_id: m for m in db.scalars(select(ProjectMember).where(ProjectMember.user_id == user.id))}
    out = []
    for n in db.scalars(stmt.order_by(Notification.id.desc()).limit(200)):
        m = roles.get(n.task.project_id)
        if m and can_see(m, n.task):  # уведомления только о доступных пользователю задачах
            out.append(NotificationOut.of(n))
    return out


@router.post("/{notification_id}/read", status_code=204)
def mark_read(notification_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Уведомление не найдено")
    n.mark_as_read()
    db.commit()


@router.post("/read-all", status_code=204)
def mark_all_read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == user.id).values(is_read=True))
    db.commit()
