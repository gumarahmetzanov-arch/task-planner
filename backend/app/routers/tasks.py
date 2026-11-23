import re
import uuid
from datetime import date
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select, or_, func
from sqlalchemy.orm import Session
from ..access import current_user, require_view, require_edit, get_member, get_task_for
from ..config import UPLOAD_DIR, MAX_UPLOAD_MB
from ..database import get_db
from ..models import User, Task, TaskStatus, Comment, Attachment, NotificationType, Category, ProjectMember
from ..notifications import notify, recipients
from ..realtime import hub
from ..schemas import TaskCreate, TaskUpdate, TaskOut, TaskPage, CommentCreate, CommentOut, AttachmentOut

router = APIRouter(prefix="/api", tags=["tasks"])


def _check_assignee(db: Session, project_id: int, assignee_id: int | None):
    if assignee_id is not None:
        get_member(db, project_id, assignee_id)


def _check_category(db: Session, project_id: int, category_id: int | None):
    if category_id is not None:
        c = db.get(Category, category_id)
        if not c or c.project_id != project_id:
            raise HTTPException(404, "Категория не найдена")


async def _push(db: Session, project_id: int, event: str, data: dict, notified: list[int]):
    await hub.to_project(db, project_id, event, data)
    if notified:
        await hub.send(notified, "notification")


@router.post("/projects/{project_id}/tasks", response_model=TaskOut, status_code=201)
async def create_task(project_id: int, data: TaskCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_edit(db, project_id, user)
    _check_assignee(db, project_id, data.assignee_id)
    _check_category(db, project_id, data.category_id)
    t = Task(**data.model_dump(), project_id=project_id, creator_id=user.id)
    if t.due_date is None:
        t.due_date = date.today()  # дата выставляется автоматически
    db.add(t)
    db.flush()
    notified = []
    if t.assignee_id and t.assignee_id != user.id:
        notified = notify(db, [t.assignee_id], t, NotificationType.TASK_ASSIGNED)
    db.commit()
    await _push(db, project_id, "task_changed", {"id": t.id}, notified)
    return TaskOut.of(t)


@router.get("/projects/{project_id}/tasks", response_model=TaskPage)
def list_tasks(
    project_id: int,
    q: str | None = None,
    status: TaskStatus | None = None,
    assignee_id: int | None = None,
    priority: int | None = None,
    category_id: int | None = None,
    due_from: date | None = None,
    due_to: date | None = None,
    overdue: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    m = require_view(db, project_id, user)
    stmt = select(Task).where(Task.project_id == project_id)
    if not m.can_manage():  # конфиденциальность: только свои задачи
        stmt = stmt.where(or_(Task.assignee_id == user.id, Task.creator_id == user.id))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Task.title.ilike(like), Task.description.ilike(like)))
    if status:
        stmt = stmt.where(Task.status == status.value)
    if assignee_id is not None:
        stmt = stmt.where(Task.assignee_id == assignee_id)
    if priority:
        stmt = stmt.where(Task.priority == priority)
    if category_id is not None:
        stmt = stmt.where(Task.category_id == category_id)
    if due_from:
        stmt = stmt.where(Task.due_date >= due_from)
    if due_to:
        stmt = stmt.where(Task.due_date <= due_to)
    if overdue:
        stmt = stmt.where(Task.due_date < date.today(), Task.status != TaskStatus.DONE.value)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    # высокий приоритет — выше; затем ближайший срок
    stmt = stmt.order_by(Task.priority.desc(), Task.due_date.asc().nulls_last(), Task.id).offset((page - 1) * page_size).limit(page_size)
    items = [TaskOut.of(t) for t in db.scalars(stmt)]
    return TaskPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return TaskOut.of(get_task_for(db, task_id, user))


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(task_id: int, data: TaskUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = get_task_for(db, task_id, user, edit=True)
    changes = data.model_dump(exclude_unset=True)
    base_version = changes.pop("version", None)
    if base_version is not None and base_version != t.version:
        raise HTTPException(409, "Задача была изменена другим пользователем. Обновите данные и повторите.")
    old_project = t.project_id
    new_project = changes.pop("project_id", None)
    moved = new_project is not None and new_project != old_project
    if moved:  # перенос задачи в другой проект
        require_edit(db, new_project, user)
        target = new_project
        if "category_id" not in changes:
            changes["category_id"] = None
        if "assignee_id" not in changes and t.assignee_id is not None:
            in_target = db.scalar(select(ProjectMember.id).where(ProjectMember.project_id == target, ProjectMember.user_id == t.assignee_id))
            changes["assignee_id"] = t.assignee_id if in_target else None
    else:
        target = old_project
    if "assignee_id" in changes:
        _check_assignee(db, target, changes["assignee_id"])
    if "category_id" in changes:
        _check_category(db, target, changes["category_id"])
    old_status, old_assignee = t.status, t.assignee_id
    for k, v in changes.items():
        setattr(t, k, v.value if hasattr(v, "value") else v)
    if moved:
        t.project_id = target
        if t.creator_id != user.id and t.assignee_id != user.id and not get_member(db, target, user.id).can_manage():
            t.creator_id = user.id  # чтобы перенёсший пользователь не потерял доступ к задаче
    t.version += 1
    notified: list[int] = []
    if t.assignee_id != old_assignee and t.assignee_id and t.assignee_id != user.id:
        notified += notify(db, [t.assignee_id], t, NotificationType.TASK_ASSIGNED)
    others = recipients(t, user.id) - set(notified)
    if t.status != old_status:
        notified += notify(db, others, t, NotificationType.STATUS_CHANGED)
    elif changes.keys() - {"assignee_id", "status"}:
        notified += notify(db, others, t, NotificationType.TASK_UPDATED)
    db.commit()
    await _push(db, t.project_id, "task_changed", {"id": t.id}, notified)
    if moved:
        await hub.to_project(db, old_project, "task_changed", {"id": t.id})
    return TaskOut.of(t)


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = get_task_for(db, task_id, user, edit=True)
    pid = t.project_id
    for a in t.attachments:
        Path(UPLOAD_DIR, a.file_path).unlink(missing_ok=True)
    db.delete(t)
    db.commit()
    await hub.to_project(db, pid, "task_changed", {"id": task_id})


# ---- комментарии ----
@router.post("/tasks/{task_id}/comments", response_model=CommentOut, status_code=201)
async def add_comment(task_id: int, data: CommentCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = get_task_for(db, task_id, user, edit=True)
    c = Comment(task_id=t.id, author_id=user.id, text=data.text)
    db.add(c)
    notified = notify(db, recipients(t, user.id), t, NotificationType.COMMENT_ADDED)
    db.commit()
    await _push(db, t.project_id, "task_changed", {"id": t.id}, notified)
    return c


@router.patch("/comments/{comment_id}", response_model=CommentOut)
async def edit_comment(comment_id: int, data: CommentCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Comment, comment_id)
    if not c:
        raise HTTPException(404, "Комментарий не найден")
    t = get_task_for(db, c.task_id, user, edit=True)
    if c.author_id != user.id:
        raise HTTPException(403, "Редактировать можно только свои комментарии")
    c.edit(data.text)
    db.commit()
    await hub.to_project(db, t.project_id, "task_changed", {"id": t.id})
    return c


# ---- вложения ----
@router.post("/tasks/{task_id}/attachments", response_model=AttachmentOut, status_code=201)
async def upload_attachment(task_id: int, file: UploadFile, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = get_task_for(db, task_id, user, edit=True)
    content = await file.read()
    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"Файл больше {MAX_UPLOAD_MB} МБ")
    safe = re.sub(r"[^\w.\- ]", "_", Path(file.filename or "file").name)[:150]
    rel = f"{t.id}/{uuid.uuid4().hex}_{safe}"
    path = Path(UPLOAD_DIR, rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    a = Attachment(task_id=t.id, file_name=file.filename or safe, file_path=rel)
    db.add(a)
    db.commit()
    await hub.to_project(db, t.project_id, "task_changed", {"id": t.id})
    return a


@router.get("/attachments/{attachment_id}")
def download_attachment(attachment_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = db.get(Attachment, attachment_id)
    if not a:
        raise HTTPException(404, "Вложение не найдено")
    get_task_for(db, a.task_id, user)
    path = Path(UPLOAD_DIR, a.file_path)
    if not path.exists():
        raise HTTPException(404, "Файл не найден")
    return FileResponse(path, filename=a.file_name)
