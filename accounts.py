import hashlib
import hmac
import secrets
import sqlite3
import time
from pathlib import Path
from fastapi import APIRouter, Cookie, HTTPException, Response, Depends
from pydantic import BaseModel

DATABASE = Path(__file__).with_name("projects.db")
router = APIRouter(prefix="/auth")
TTL = 7 * 86400


def initialize(db):
    db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, login TEXT NOT NULL UNIQUE, salt TEXT NOT NULL, digest TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires INTEGER NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS members(project_id INTEGER NOT NULL, user_id INTEGER NOT NULL, PRIMARY KEY(project_id,user_id))")
    for table, field in (("projects", "owner_id"), ("tasks", "assignee_id")):
        if field not in {row[1] for row in db.execute(f"PRAGMA table_info({table})")}:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {field} INTEGER REFERENCES users(id)")


class Credentials(BaseModel):
    login: str
    password: str


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600000).hex()


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(planner_session: str = Cookie(default="")):
    with sqlite3.connect(DATABASE) as db:
        row = db.execute("""SELECT users.id, login FROM sessions JOIN users ON users.id=sessions.user_id
                            WHERE token=? AND expires>?""", (token_hash(planner_session), time.time())).fetchone()
    if not row:
        raise HTTPException(401, "Войдите в аккаунт")
    return {"id": row[0], "login": row[1]}


@router.get("/me")
def me(user=Depends(current_user)):
    return user


@router.post("/register", status_code=201)
def register(data: Credentials):
    login = data.login.strip().casefold()
    if not 2 <= len(login) <= 64 or not 8 <= len(data.password) <= 256:
        raise HTTPException(400, "Логин: 2–64 символа. Пароль: 8–256 символов")
    salt = secrets.token_hex(16)
    with sqlite3.connect(DATABASE) as db:
        try:
            db.execute("INSERT INTO users(login,salt,digest) VALUES(?,?,?)",
                       (login, salt, password_hash(data.password, salt)))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Логин уже занят")
    return {"login": login}


@router.post("/login")
def login(data: Credentials, response: Response):
    with sqlite3.connect(DATABASE) as db:
        row = db.execute("SELECT id,salt,digest FROM users WHERE login=?", (data.login.strip().casefold(),)).fetchone()
        if not row or not hmac.compare_digest(password_hash(data.password, row[1]), row[2]):
            raise HTTPException(401, "Проверьте логин и пароль")
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
        db.execute("INSERT INTO sessions VALUES(?,?,?)", (token_hash(token), row[0], int(time.time()) + TTL))
    response.set_cookie("planner_session", token, httponly=True, samesite="strict", max_age=TTL)
    return {"ok": True}


@router.post("/logout")
def logout(response: Response, planner_session: str = Cookie(default="")):
    with sqlite3.connect(DATABASE) as db:
        db.execute("DELETE FROM sessions WHERE token=?", (token_hash(planner_session),))
    response.delete_cookie("planner_session")
    return {"ok": True}


def project_role(db, project_id, uid):
    row = db.execute("""SELECT owner_id FROM projects WHERE id=? AND
        (owner_id=? OR EXISTS(SELECT 1 FROM members WHERE project_id=projects.id AND user_id=?))""",
        (project_id, uid, uid)).fetchone()
    if not row:
        raise HTTPException(404, "Проект не найден")
    return "owner" if row[0] == uid else "member"


def require_owner(db, project_id, uid):
    if project_role(db, project_id, uid) != "owner":
        raise HTTPException(403, "Доступно владельцу проекта")


def require_task_edit(db, project_id, task_id, uid):
    role = project_role(db, project_id, uid)
    row = db.execute("SELECT assignee_id, assignee FROM tasks WHERE project_id=? AND id=?", (project_id, task_id)).fetchone()
    if not row:
        raise HTTPException(404, "Задача не найдена")
    if role != "owner" and row[0] != uid:
        raise HTTPException(403, "Редактировать может владелец или назначенный исполнитель")
    return role, row


# Запускается владельцем локальной базы вручную для переноса старых проектов.
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--claim-legacy", required=True, metavar="LOGIN")
    args = parser.parse_args()
    with sqlite3.connect(DATABASE) as db:
        row = db.execute("SELECT id FROM users WHERE login=?", (args.claim_legacy.strip().casefold(),)).fetchone()
        if not row:
            parser.error("Сначала зарегистрируйте этот аккаунт")
        count = db.execute("UPDATE projects SET owner_id=? WHERE owner_id IS NULL", row).rowcount
        print("Перенесено проектов:", count)

