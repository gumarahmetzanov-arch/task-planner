import sqlite3
import asyncio
from typing import Literal
from datetime import date
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from fastapi import Depends, Cookie
from accounts import current_user, initialize, project_role, require_owner, require_task_edit, router

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

app = FastAPI()
from reminders import initialize_notifications, router as reminders_router
app.include_router(reminders_router)
app.include_router(router)

# Папка, в которой лежит этот файл main.py
PROJECT_DIR = Path(__file__).resolve().parent
DATABASE = PROJECT_DIR / "projects.db"
app.mount("/static", StaticFiles(directory=PROJECT_DIR / "static"), name="static")


# Создаём таблицу при первом запуске
with sqlite3.connect(DATABASE) as db:
    db.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL
        )
    """)


class ProjectCreate(BaseModel):
    title: str


with sqlite3.connect(DATABASE) as db:
    db.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY,
            project_id INTEGER NOT NULL REFERENCES projects(id),
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            priority TEXT NOT NULL,
            assignee TEXT NOT NULL,
            status TEXT NOT NULL,
            due_date TEXT
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS tasks_project ON tasks(project_id)")
    db.execute("BEGIN IMMEDIATE")
    db.execute("""CREATE TABLE IF NOT EXISTS board_versions (
        project_id INTEGER PRIMARY KEY, version INTEGER NOT NULL
    )""")
    for action in ("INSERT", "UPDATE"):
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS board_after_{action}
            AFTER {action} ON tasks BEGIN
                INSERT INTO board_versions(project_id,version) VALUES(NEW.project_id,1)
                ON CONFLICT(project_id) DO UPDATE SET version=version+1;
            END""")
    db.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            project_id INTEGER NOT NULL REFERENCES projects(id),
            name TEXT NOT NULL,
            PRIMARY KEY (project_id, name)
        )
    """)
    db.execute("INSERT OR IGNORE INTO categories SELECT id, 'Общее' FROM projects")
    db.execute("INSERT OR IGNORE INTO categories SELECT DISTINCT project_id, category FROM tasks")
    initialize(db)
    initialize_notifications(db)
    columns = {row[1] for row in db.execute("PRAGMA table_info(tasks)")}
    for column in ("created_at", "assigned_at"):
        if column not in columns:
            db.execute(f"ALTER TABLE tasks ADD COLUMN {column} TEXT")
    db.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY,
            task_id INTEGER NOT NULL REFERENCES tasks(id),
            body TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS comments_task ON comments(task_id)")


class TaskData(BaseModel):
    title: str
    category: str = "Общее"
    priority: Literal["Низкая", "Средняя", "Высокая"] = "Средняя"
    assignee_id: int | None = None
    status: Literal["Новая", "В работе", "На проверке", "Готово"] = "Новая"
    due_date: date | None = None


def task_values(task: TaskData, assignee):
    if not task.title.strip():
        raise HTTPException(400, "Введите название задачи")
    return (task.title.strip(), task.category.strip() or "Общее", task.priority,
            assignee, task.status, task.due_date.isoformat() if task.due_date else None)


def assignee_name(db, project_id, uid):
    if uid is None:
        return ""
    project_role(db, project_id, uid)
    return db.execute("SELECT login FROM users WHERE id=?", (uid,)).fetchone()[0]


class MemberAdd(BaseModel):
    login: str


@app.get("/projects/{project_id}/members")
def list_members(project_id: int, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        role = project_role(db, project_id, user["id"])
        rows = db.execute("""SELECT id, login FROM users WHERE id IN
            (SELECT owner_id FROM projects WHERE id=? UNION SELECT user_id FROM members WHERE project_id=?)
            ORDER BY login""", (project_id, project_id))
        return {"role": role, "members": [{"id": uid, "login": login} for uid, login in rows]}


@app.post("/projects/{project_id}/members", status_code=201)
def add_member(project_id: int, data: MemberAdd, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        require_owner(db, project_id, user["id"])
        row = db.execute("SELECT id FROM users WHERE login=?", (data.login.strip().casefold(),)).fetchone()
        if not row:
            raise HTTPException(404, "Такой аккаунт ещё не зарегистрирован")
        db.execute("INSERT OR IGNORE INTO members VALUES(?,?)", (project_id, row[0]))
    return {"ok": True}


class CategoryCreate(BaseModel):
    name: str


@app.get("/projects/{project_id}/categories")
def list_categories(project_id: int, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        project_role(db, project_id, user["id"])
        return [row[0] for row in db.execute(
            "SELECT name FROM categories WHERE project_id=? ORDER BY name", (project_id,)
        )]


@app.post("/projects/{project_id}/categories", status_code=201)
def create_category(project_id: int, category: CategoryCreate, user=Depends(current_user)):
    name = category.name.strip()
    if not 1 <= len(name) <= 80:
        raise HTTPException(400, "Введите название от 1 до 80 символов")
    with sqlite3.connect(DATABASE) as db:
        require_owner(db, project_id, user["id"])
        cursor = db.execute("INSERT OR IGNORE INTO categories VALUES (?,?)", (project_id, name))
        if not cursor.rowcount:
            raise HTTPException(409, "Такая категория уже есть в этом проекте")
    return {"name": name}


def board_version(project_id, user_id):
    with sqlite3.connect(DATABASE) as db:
        project_role(db, project_id, user_id)
        row = db.execute("SELECT version FROM board_versions WHERE project_id=?", (project_id,)).fetchone()
        return row[0] if row else 0


@app.get("/projects/{project_id}/events")
async def board_events(project_id: int, user=Depends(current_user), planner_session: str = Cookie(default="")):
    version = await asyncio.to_thread(board_version, project_id, user["id"])

    async def changes():
        nonlocal version
        # Первое событие также восстанавливает доску после переподключения.
        yield f"data: {version}\n\n"
        while True:
            await asyncio.sleep(0.5)
            try:
                current = await asyncio.to_thread(board_version, project_id, user["id"])
            except HTTPException as error:
                if error.status_code != 404:
                    raise
                yield "event: project-gone\ndata: {}\n\n"
                return
            if current != version:
                try:
                    await asyncio.to_thread(current_user, planner_session)
                except HTTPException:
                    return
                version = current
                yield f"data: {version}\n\n"

    return StreamingResponse(changes(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.get("/projects/{project_id}/tasks")
def list_tasks(project_id: int, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        db.row_factory = sqlite3.Row
        project_role(db, project_id, user["id"])
        rows = db.execute("""
            SELECT * FROM tasks WHERE project_id=?
            ORDER BY CASE priority WHEN 'Высокая' THEN 0 WHEN 'Средняя' THEN 1 ELSE 2 END,
                     due_date IS NULL, due_date, id
        """, (project_id,))
        return [dict(row) for row in rows]


@app.post("/projects/{project_id}/tasks", status_code=201)
def create_task(project_id: int, task: TaskData, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        role = project_role(db, project_id, user["id"])
        uid = task.assignee_id if role == "owner" else user["id"]
        if role != "owner" and task.assignee_id not in (None, uid):
            raise HTTPException(403, "Можно создать задачу только для себя")
        name = assignee_name(db, project_id, uid)
        cursor = db.execute("""
            INSERT INTO tasks(project_id,title,category,priority,assignee,status,due_date,assignee_id,created_at,assigned_at)
            VALUES(?,?,?,?,?,?,?,?,strftime('%Y-%m-%dT%H:%M:%fZ','now'),
                   CASE WHEN ? <> '' THEN strftime('%Y-%m-%dT%H:%M:%fZ','now') END)
        """, (project_id, *task_values(task, name), uid, name))
        db.execute("INSERT OR IGNORE INTO categories VALUES (?,?)", (project_id, task.category.strip() or "Общее"))
        return {"id": cursor.lastrowid}


@app.put("/projects/{project_id}/tasks/{task_id}")
def update_task(project_id: int, task_id: int, task: TaskData, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        db.execute("BEGIN IMMEDIATE")
        role, previous = require_task_edit(db, project_id, task_id, user["id"])
        uid = task.assignee_id if "assignee_id" in task.model_fields_set else previous[0]
        if role != "owner" and uid != previous[0]:
            raise HTTPException(403, "Назначать исполнителя может владелец")
        name = previous[1] if uid == previous[0] else assignee_name(db, project_id, uid)
        cursor = db.execute("""
            UPDATE tasks SET title=?,category=?,priority=?,assignee=?,status=?,due_date=?
                ,assigned_at=CASE WHEN ?='' THEN NULL WHEN assignee_id IS NOT ?
                              THEN strftime('%Y-%m-%dT%H:%M:%fZ','now') ELSE assigned_at END, assignee_id=?
            WHERE project_id=? AND id=?
        """, (*task_values(task, name), name, uid, uid, project_id, task_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Задача не найдена")
        db.execute("INSERT OR IGNORE INTO categories VALUES (?,?)", (project_id, task.category.strip() or "Общее"))
        return {"id": task_id}


@app.delete("/projects/{project_id}/tasks/{task_id}")
def delete_task(project_id: int, task_id: int, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        db.execute("BEGIN IMMEDIATE")
        require_owner(db, project_id, user["id"])
        check_task(db, project_id, task_id)
        db.execute("DELETE FROM comments WHERE task_id=?", (task_id,))
        db.execute("DELETE FROM tasks WHERE project_id=? AND id=?", (project_id, task_id))
        db.execute("""INSERT INTO board_versions(project_id,version) VALUES (?,1)
                      ON CONFLICT(project_id) DO UPDATE SET version=version+1""", (project_id,))
    return {"deleted": task_id}


@app.delete("/projects/{project_id}")
def delete_project(project_id: int, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        db.execute("BEGIN IMMEDIATE")
        require_owner(db, project_id, user["id"])
        db.execute("DELETE FROM comments WHERE task_id IN (SELECT id FROM tasks WHERE project_id=?)", (project_id,))
        for table in ("tasks", "categories", "members", "board_versions"):
            db.execute(f"DELETE FROM {table} WHERE project_id=?", (project_id,))
        db.execute("DELETE FROM projects WHERE id=?", (project_id,))
    return {"deleted": project_id}


class CommentData(BaseModel):
    body: str


def check_task(db, project_id, task_id):
    if not db.execute("SELECT id FROM tasks WHERE project_id=? AND id=?", (project_id, task_id)).fetchone():
        raise HTTPException(404, "Задача не найдена")


@app.get("/projects/{project_id}/tasks/{task_id}/comments")
def list_comments(project_id: int, task_id: int, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        db.row_factory = sqlite3.Row
        project_role(db, project_id, user["id"])
        check_task(db, project_id, task_id)
        return [dict(row) for row in db.execute(
            "SELECT id, body, created_at FROM comments WHERE task_id=? ORDER BY id", (task_id,)
        )]


@app.post("/projects/{project_id}/tasks/{task_id}/comments", status_code=201)
def add_comment(project_id: int, task_id: int, comment: CommentData, user=Depends(current_user)):
    body = comment.body.strip()
    if not body or len(body) > 4000:
        raise HTTPException(400, "Введите от 1 до 4000 символов")
    with sqlite3.connect(DATABASE) as db:
        db.execute("BEGIN IMMEDIATE")
        require_task_edit(db, project_id, task_id, user["id"])
        cursor = db.execute("INSERT INTO comments(task_id,body) VALUES(?,?)", (task_id, body))
        return {"id": cursor.lastrowid}


@app.get("/")
def home():
    return FileResponse(PROJECT_DIR / "index.html")


@app.get("/projects")
def get_projects(user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        rows = db.execute(
            "SELECT id,title FROM projects WHERE owner_id=? OR id IN (SELECT project_id FROM members WHERE user_id=?) ORDER BY id", (user["id"], user["id"])
        ).fetchall()

    return [{"id": row[0], "title": row[1]} for row in rows]


@app.post("/projects", status_code=201)
def create_project(project: ProjectCreate, user=Depends(current_user)):
    title = project.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Введите название проекта")

    with sqlite3.connect(DATABASE) as db:
        cursor = db.execute(
            "INSERT INTO projects (title,owner_id) VALUES (?,?)",
            (title, user["id"]),
        )
        project_id = cursor.lastrowid
        db.execute("INSERT INTO categories VALUES (?, 'Общее')", (project_id,))

    return {"id": project_id, "title": title}
