from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..access import current_user, require_view, require_manage, get_member
from ..database import get_db
from ..models import User, Project, ProjectMember, Role, Task, TaskStatus, Category
from ..realtime import hub
from ..schemas import ProjectCreate, ProjectOut, MemberAdd, MemberRole, Stats, MemberStats, CategoryCreate, CategoryOut

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(data: ProjectCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = Project(title=data.title, description=data.description)
    p.add_member(user, Role.OWNER)
    db.add(p)
    db.commit()
    return p


@router.get("", response_model=list[ProjectOut])
def list_projects(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Project).join(ProjectMember).where(ProjectMember.user_id == user.id).order_by(Project.id)
    ).all()


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_view(db, project_id, user)
    return db.get(Project, project_id)


@router.post("/{project_id}/members", response_model=ProjectOut, status_code=201)
async def add_member(project_id: int, data: MemberAdd, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_manage(db, project_id, user)
    target = db.scalar(select(User).where(User.email == data.email.lower()))
    if not target:
        raise HTTPException(404, "Пользователь с таким email не найден")
    p = db.get(Project, project_id)
    if any(m.user_id == target.id for m in p.members):
        raise HTTPException(409, "Пользователь уже в проекте")
    if data.role == Role.OWNER:
        raise HTTPException(400, "Владелец проекта один")
    p.add_member(target, data.role)
    db.commit()
    await hub.to_project(db, project_id, "members_changed")
    return p


@router.patch("/{project_id}/members/{user_id}", response_model=ProjectOut)
async def change_role(project_id: int, user_id: int, data: MemberRole, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_manage(db, project_id, user)
    m = get_member(db, project_id, user_id)
    if m.role == Role.OWNER.value or data.role == Role.OWNER:
        raise HTTPException(400, "Роль владельца изменить нельзя")
    m.role = data.role.value
    db.commit()
    await hub.to_project(db, project_id, "members_changed")
    return db.get(Project, project_id)


@router.delete("/{project_id}/members/{user_id}", status_code=204)
async def remove_member(project_id: int, user_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    me = get_member(db, project_id, user.id)
    if not me.can_manage() and user_id != user.id:
        raise HTTPException(403, "Недостаточно прав")
    target = get_member(db, project_id, user_id)
    if target.role == Role.OWNER.value:
        raise HTTPException(400, "Владельца нельзя удалить из проекта")
    db.get(Project, project_id).remove_member(target)
    for t in db.scalars(select(Task).where(Task.project_id == project_id, Task.assignee_id == user_id)):
        t.assignee_id = None
    db.commit()
    await hub.to_project(db, project_id, "members_changed")
    await hub.send([user_id], "members_changed", {"project_id": project_id})


@router.get("/{project_id}/stats", response_model=Stats)
def project_stats(project_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_manage(db, project_id, user)
    p = db.get(Project, project_id)
    tasks = db.scalars(select(Task).where(Task.project_id == project_id)).all()
    by_status = {s.value: 0 for s in TaskStatus}
    for t in tasks:
        by_status[t.status] += 1
    members = []
    for m in p.members:
        mine = [t for t in tasks if t.assignee_id == m.user_id]
        members.append(MemberStats(
            user_id=m.user_id, name=m.user.name, total=len(mine),
            done=sum(t.status == TaskStatus.DONE.value for t in mine),
            overdue=sum(t.is_overdue() for t in mine),
        ))
    return Stats(total=len(tasks), by_status=by_status, overdue=sum(t.is_overdue() for t in tasks), by_member=members)


# ---- категории задач ----
@router.get("/{project_id}/categories", response_model=list[CategoryOut])
def list_categories(project_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_view(db, project_id, user)
    return db.get(Project, project_id).categories


@router.post("/{project_id}/categories", response_model=CategoryOut, status_code=201)
async def create_category(project_id: int, data: CategoryCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_manage(db, project_id, user)
    if db.scalar(select(Category.id).where(Category.project_id == project_id, Category.name == data.name)):
        raise HTTPException(409, "Категория с таким названием уже есть")
    c = Category(project_id=project_id, name=data.name, color=data.color)
    db.add(c)
    db.commit()
    await hub.to_project(db, project_id, "members_changed")
    return c


@router.delete("/{project_id}/categories/{category_id}", status_code=204)
async def delete_category(project_id: int, category_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_manage(db, project_id, user)
    c = db.get(Category, category_id)
    if not c or c.project_id != project_id:
        raise HTTPException(404, "Категория не найдена")
    for t in db.scalars(select(Task).where(Task.category_id == category_id)):
        t.category_id = None
    db.delete(c)
    db.commit()
    await hub.to_project(db, project_id, "members_changed")
