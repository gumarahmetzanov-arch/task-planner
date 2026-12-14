from datetime import date, timedelta
import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from accounts import DATABASE, current_user

router = APIRouter(prefix="/notifications")


def initialize_notifications(db):
    db.execute("""CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        task_id INTEGER NOT NULL,
        kind TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        is_read INTEGER NOT NULL DEFAULT 0,
        UNIQUE(user_id,task_id,kind)
    )""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS notice_task_created AFTER INSERT ON tasks
        WHEN NEW.assignee_id IS NOT NULL BEGIN
        INSERT INTO notifications(user_id,task_id,kind) VALUES(NEW.assignee_id,NEW.id,'assigned');
        END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS notice_reassigned AFTER UPDATE OF assignee_id ON tasks
        WHEN NEW.assignee_id IS NOT OLD.assignee_id BEGIN
        DELETE FROM notifications WHERE task_id=NEW.id;
        INSERT INTO notifications(user_id,task_id,kind)
        SELECT NEW.assignee_id,NEW.id,'assigned' WHERE NEW.assignee_id IS NOT NULL;
        END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS notice_deadline_changed AFTER UPDATE ON tasks
        WHEN NEW.due_date IS NOT OLD.due_date OR NEW.status='Готово' BEGIN
        DELETE FROM notifications WHERE task_id=NEW.id AND kind IN ('due','overdue');
        END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS notice_removed AFTER DELETE ON tasks BEGIN
        DELETE FROM notifications WHERE task_id=OLD.id;
        END""")


@router.get("")
def list_notifications(user=Depends(current_user)):
    today = date.today()
    tomorrow = today + timedelta(days=1)
    with sqlite3.connect(DATABASE) as db:
        db.row_factory = sqlite3.Row
        db.execute("""INSERT OR IGNORE INTO notifications(user_id,task_id,kind)
            SELECT assignee_id,id,CASE WHEN due_date < ? THEN 'overdue' ELSE 'due' END
            FROM tasks WHERE assignee_id=? AND status <> 'Готово' AND due_date <= ?""",
            (today.isoformat(), user["id"], tomorrow.isoformat()))
        rows = db.execute("""SELECT n.id,n.kind,n.created_at,n.is_read,t.title,t.due_date,p.title AS project
            FROM notifications n JOIN tasks t ON t.id=n.task_id JOIN projects p ON p.id=t.project_id
            WHERE n.user_id=? AND t.assignee_id=n.user_id
              AND (p.owner_id=n.user_id OR EXISTS (SELECT 1 FROM members m
                   WHERE m.project_id=p.id AND m.user_id=n.user_id))
              AND (n.kind='assigned' OR (t.status<>'Готово' AND
                  ((n.kind='due' AND t.due_date BETWEEN ? AND ?) OR (n.kind='overdue' AND t.due_date<?))))
            ORDER BY n.is_read,n.id DESC""", (user["id"], today.isoformat(), tomorrow.isoformat(), today.isoformat()))
        return [dict(row) for row in rows]


@router.post("/{notice_id}/read")
def mark_read(notice_id: int, user=Depends(current_user)):
    with sqlite3.connect(DATABASE) as db:
        if not db.execute("UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?",
                          (notice_id, user["id"])).rowcount:
            raise HTTPException(404, "Уведомление не найдено")
    return {"ok": True}
