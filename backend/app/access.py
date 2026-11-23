"""Контроль прав доступа: проверка членства в проекте и роли."""
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import get_db
from .models import User, ProjectMember, Task
from .security import decode_token

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def current_user(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> User:
    uid = decode_token(token)
    user = db.get(User, uid) if uid else None
    if not user:
        raise HTTPException(401, "Недействительный токен")
    return user


def get_member(db: Session, project_id: int, user_id: int) -> ProjectMember:
    m = db.scalar(select(ProjectMember).where(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id))
    if not m:
        raise HTTPException(404, "Проект не найден")
    return m


def require_view(db: Session, project_id: int, user: User) -> ProjectMember:
    return get_member(db, project_id, user.id)


def require_edit(db: Session, project_id: int, user: User) -> ProjectMember:
    m = get_member(db, project_id, user.id)
    if not m.can_edit():
        raise HTTPException(403, "Недостаточно прав: наблюдатель не может изменять данные")
    return m


def require_manage(db: Session, project_id: int, user: User) -> ProjectMember:
    m = get_member(db, project_id, user.id)
    if not m.can_manage():
        raise HTTPException(403, "Доступно только владельцу проекта")
    return m


def can_see(m: ProjectMember, t: Task) -> bool:
    """Конфиденциальность: владелец видит все задачи проекта, остальные — только свои
    (назначенные им или созданные ими)."""
    return m.can_manage() or t.assignee_id == m.user_id or t.creator_id == m.user_id


def get_task_for(db: Session, task_id: int, user: User, edit: bool = False) -> Task:
    t = db.get(Task, task_id)
    if not t:
        raise HTTPException(404, "Задача не найдена")
    m = (require_edit if edit else require_view)(db, t.project_id, user)
    if not can_see(m, t):
        raise HTTPException(404, "Задача не найдена")
    return t
