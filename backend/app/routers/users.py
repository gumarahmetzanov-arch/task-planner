from fastapi import APIRouter, Depends
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from ..access import current_user
from ..database import get_db
from ..models import User
from ..schemas import UserOut

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserOut])
def search_users(q: str = "", user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Поиск зарегистрированных пользователей по имени или email (для добавления в проект)."""
    q = q.strip()
    if len(q) < 2:
        return []
    like = f"%{q}%"
    return db.scalars(
        select(User).where(or_(User.email.ilike(like), User.name.ilike(like)), User.id != user.id).order_by(User.name).limit(10)
    ).all()
