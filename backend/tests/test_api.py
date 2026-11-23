import os, tempfile
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp()
os.environ["DEADLINE_CHECK_SECONDS"] = "3600"

from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from app.database import Base, engine, SessionLocal
from app.main import app
from app.notifications import check_deadlines


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c


def signup(c, name):
    c.post("/api/auth/register", json={"name": name, "email": f"{name}@mail.ru", "password": "secret1"})
    t = c.post("/api/auth/login", data={"username": f"{name}@mail.ru", "password": "secret1"}).json()["access_token"]
    h = {"Authorization": f"Bearer {t}"}
    return h, c.get("/api/auth/me", headers=h).json()["id"]


def setup_project(c):
    a, aid = signup(c, "anna")
    b, bid = signup(c, "boris")
    v, vid = signup(c, "viewer")
    x, xid = signup(c, "outsider")
    pid = c.post("/api/projects", json={"title": "Диплом"}, headers=a).json()["id"]
    c.post(f"/api/projects/{pid}/members", json={"email": "boris@mail.ru"}, headers=a)
    c.post(f"/api/projects/{pid}/members", json={"email": "viewer@mail.ru", "role": "VIEWER"}, headers=a)
    return pid, (a, aid), (b, bid), (v, vid), (x, xid)


def test_roles_and_access(client):
    pid, (a, aid), (b, bid), (v, vid), (x, xid) = setup_project(client)
    assert client.get(f"/api/projects/{pid}", headers=x).status_code == 404
    assert client.post(f"/api/projects/{pid}/members", json={"email": "outsider@mail.ru"}, headers=b).status_code == 403
    assert client.post(f"/api/projects/{pid}/members", json={"email": "boris@mail.ru"}, headers=a).status_code == 409
    assert client.post(f"/api/projects/{pid}/tasks", json={"title": "T"}, headers=v).status_code == 403
    tid = client.post(f"/api/projects/{pid}/tasks", json={"title": "T", "assignee_id": vid}, headers=b).json()["id"]
    assert client.get(f"/api/tasks/{tid}", headers=v).status_code == 200
    assert client.patch(f"/api/tasks/{tid}", json={"title": "X"}, headers=v).status_code == 403
    assert client.get(f"/api/tasks/{tid}", headers=x).status_code == 404
    assert client.patch(f"/api/tasks/{tid}", json={"assignee_id": xid}, headers=a).status_code == 404
    assert client.get(f"/api/projects/{pid}/stats", headers=b).status_code == 403


def test_task_flow_notifications_stats(client):
    pid, (a, aid), (b, bid), (v, vid), _ = setup_project(client)
    past = (date.today() - timedelta(days=2)).isoformat()
    t = client.post(f"/api/projects/{pid}/tasks", headers=a,
                    json={"title": "Написать код", "priority": 3, "assignee_id": bid, "due_date": past}).json()
    assert t["is_overdue"] and t["status"] == "NEW" and t["version"] == 1

    notes = client.get("/api/notifications", headers=b).json()
    assert [n["type"] for n in notes] == ["TASK_ASSIGNED"]

    r = client.patch(f"/api/tasks/{t['id']}", json={"status": "IN_PROGRESS", "version": 1}, headers=b).json()
    assert r["status"] == "IN_PROGRESS" and r["version"] == 2
    assert client.patch(f"/api/tasks/{t['id']}", json={"title": "Z", "version": 1}, headers=a).status_code == 409
    assert [n["type"] for n in client.get("/api/notifications", headers=a).json()] == ["STATUS_CHANGED"]

    cm = client.post(f"/api/tasks/{t['id']}/comments", json={"text": "Начал"}, headers=b).json()
    assert client.patch(f"/api/comments/{cm['id']}", json={"text": "Начал работу"}, headers=a).status_code == 403
    assert client.patch(f"/api/comments/{cm['id']}", json={"text": "Начал работу"}, headers=b).json()["text"] == "Начал работу"

    with SessionLocal() as db:
        assert check_deadlines(db) == [bid]
        assert check_deadlines(db) == []
    types = [n["type"] for n in client.get("/api/notifications?unread=true", headers=b).json()]
    assert "OVERDUE" in types
    nid = client.get("/api/notifications", headers=b).json()[0]["id"]
    assert client.post(f"/api/notifications/{nid}/read", headers=b).status_code == 204
    assert client.post(f"/api/notifications/{nid}/read", headers=a).status_code == 404

    s = client.get(f"/api/projects/{pid}/stats", headers=a).json()
    assert s["total"] == 1 and s["overdue"] == 1 and s["by_status"]["IN_PROGRESS"] == 1
    assert [m for m in s["by_member"] if m["user_id"] == bid][0]["overdue"] == 1

    client.post(f"/api/projects/{pid}/tasks", json={"title": "Другая"}, headers=a)
    assert client.get(f"/api/projects/{pid}/tasks?q=код", headers=a).json()["total"] == 1
    assert client.get(f"/api/projects/{pid}/tasks?status=NEW", headers=a).json()["total"] == 1
    assert client.get(f"/api/projects/{pid}/tasks?overdue=true", headers=a).json()["total"] == 1
    assert client.patch(f"/api/tasks/{t['id']}", json={"status": "bad"}, headers=a).status_code == 422
    assert client.delete(f"/api/tasks/{t['id']}", headers=v).status_code == 403
    assert client.delete(f"/api/tasks/{t['id']}", headers=a).status_code == 204


def test_attachments(client):
    pid, (a, _), (b, _), (v, vid), (x, _) = setup_project(client)
    tid = client.post(f"/api/projects/{pid}/tasks", json={"title": "T", "assignee_id": vid}, headers=a).json()["id"]
    r = client.post(f"/api/tasks/{tid}/attachments", files={"file": ("отчёт.txt", b"hello")}, headers=a)
    assert r.status_code == 201
    aid = r.json()["id"]
    assert client.get(f"/api/attachments/{aid}", headers=v).content == b"hello"
    assert client.get(f"/api/attachments/{aid}", headers=b).status_code == 404
    assert client.get(f"/api/attachments/{aid}", headers=x).status_code == 404
    assert client.post(f"/api/tasks/{tid}/attachments", files={"file": ("a.txt", b"1")}, headers=v).status_code == 403


def test_members(client):
    pid, (a, aid), (b, bid), *_ = setup_project(client)
    assert client.patch(f"/api/projects/{pid}/members/{bid}", json={"role": "VIEWER"}, headers=a).status_code == 200
    assert client.delete(f"/api/projects/{pid}/members/{aid}", headers=a).status_code == 400
    assert client.delete(f"/api/projects/{pid}/members/{bid}", headers=b).status_code == 204


def test_auth_errors(client):
    signup(client, "anna")
    assert client.post("/api/auth/register", json={"name": "A", "email": "anna@mail.ru", "password": "secret1"}).status_code == 409
    assert client.post("/api/auth/login", data={"username": "anna@mail.ru", "password": "bad"}).status_code == 401
    assert client.get("/api/projects").status_code == 401


def test_websocket(client):
    h, _ = signup(client, "anna")
    pid = client.post("/api/projects", json={"title": "P"}, headers=h).json()["id"]
    token = h["Authorization"].split()[1]
    with client.websocket_connect(f"/ws?token={token}") as ws:
        client.post(f"/api/projects/{pid}/tasks", json={"title": "T"}, headers=h)
        msg = ws.receive_json()
        assert msg["event"] == "task_changed" and msg["data"]["project_id"] == pid


def test_privacy_only_own_tasks(client):
    pid, (a, aid), (b, bid), (v, vid), _ = setup_project(client)
    t_a = client.post(f"/api/projects/{pid}/tasks", json={"title": "Задача владельца"}, headers=a).json()["id"]
    t_b = client.post(f"/api/projects/{pid}/tasks", json={"title": "Задача Бориса", "assignee_id": bid}, headers=a).json()["id"]
    t_v = client.post(f"/api/projects/{pid}/tasks", json={"title": "Для наблюдателя", "assignee_id": vid}, headers=a).json()["id"]
    titles = lambda h: [t["title"] for t in client.get(f"/api/projects/{pid}/tasks", headers=h).json()["items"]]
    assert len(titles(a)) == 3                       # владелец видит всё
    assert titles(b) == ["Задача Бориса"]            # участник - только свои
    assert titles(v) == ["Для наблюдателя"]
    assert client.get(f"/api/tasks/{t_a}", headers=b).status_code == 404
    assert client.post(f"/api/tasks/{t_a}/comments", json={"text": "x"}, headers=b).status_code == 404
    assert client.patch(f"/api/tasks/{t_v}", json={"title": "x"}, headers=b).status_code == 404
    # участник видит и задачу, которую сам создал
    mine = client.post(f"/api/projects/{pid}/tasks", json={"title": "Моя"}, headers=b).json()["id"]
    assert sorted(titles(b)) == ["Задача Бориса", "Моя"]
    # уведомления только о доступных задачах
    client.post(f"/api/tasks/{t_a}/comments", json={"text": "c"}, headers=a)
    assert all(n["task_id"] != t_a for n in client.get("/api/notifications", headers=b).json())


def test_pagination_sorting_filters_categories(client):
    pid, (a, aid), (b, bid), *_ = setup_project(client)
    cat = client.post(f"/api/projects/{pid}/categories", json={"name": "Бэкенд", "color": "#ff0000"}, headers=a)
    assert cat.status_code == 201
    cid = cat.json()["id"]
    assert client.post(f"/api/projects/{pid}/categories", json={"name": "Бэкенд"}, headers=a).status_code == 409
    assert client.post(f"/api/projects/{pid}/categories", json={"name": "X"}, headers=b).status_code == 403
    for i in range(5):
        client.post(f"/api/projects/{pid}/tasks", headers=a,
                    json={"title": f"Задача {i}", "priority": 1 if i < 3 else 3, "category_id": cid if i % 2 == 0 else None})
    page = client.get(f"/api/projects/{pid}/tasks?page=1&page_size=2", headers=a).json()
    assert page["total"] == 5 and len(page["items"]) == 2
    assert [t["priority"] for t in page["items"]] == [3, 3]        # высокий приоритет выше
    page3 = client.get(f"/api/projects/{pid}/tasks?page=3&page_size=2", headers=a).json()
    assert len(page3["items"]) == 1
    assert client.get(f"/api/projects/{pid}/tasks?category_id={cid}", headers=a).json()["total"] == 3
    assert client.get(f"/api/projects/{pid}/tasks?priority=3", headers=a).json()["total"] == 2
    first = page["items"][0]
    assert first["due_date"] == date.today().isoformat()           # дата проставляется автоматически
    assert client.delete(f"/api/projects/{pid}/categories/{cid}", headers=a).status_code == 204
    assert client.get(f"/api/projects/{pid}/tasks?category_id={cid}", headers=a).json()["total"] == 0


def test_move_task_between_projects(client):
    pid, (a, aid), (b, bid), (v, vid), (x, xid) = setup_project(client)
    pid2 = client.post("/api/projects", json={"title": "Второй"}, headers=a).json()["id"]
    cid = client.post(f"/api/projects/{pid}/categories", json={"name": "К"}, headers=a).json()["id"]
    t = client.post(f"/api/projects/{pid}/tasks", json={"title": "Перенос", "assignee_id": bid, "category_id": cid}, headers=a).json()
    r = client.patch(f"/api/tasks/{t['id']}", json={"project_id": pid2}, headers=a).json()
    assert r["project_id"] == pid2 and r["assignee_id"] is None and r["category_id"] is None
    assert client.get(f"/api/projects/{pid}/tasks", headers=a).json()["total"] == 0
    assert client.get(f"/api/projects/{pid2}/tasks", headers=a).json()["total"] == 1
    # в чужой проект переносить нельзя
    assert client.patch(f"/api/tasks/{t['id']}", json={"project_id": pid}, headers=x).status_code == 404
    pid3 = client.post("/api/projects", json={"title": "Чужой"}, headers=x).json()["id"]
    assert client.patch(f"/api/tasks/{t['id']}", json={"project_id": pid3}, headers=a).status_code == 404


def test_user_search_and_add_member(client):
    pid, (a, aid), *_ = setup_project(client)
    signup(client, "newbie")
    found = client.get("/api/users?q=newb", headers=a).json()
    assert [u["email"] for u in found] == ["newbie@mail.ru"]
    assert client.get("/api/users?q=n", headers=a).json() == []
    r = client.post(f"/api/projects/{pid}/members", json={"email": "  NEWBIE@mail.ru "}, headers=a)
    assert r.status_code == 201
    assert client.post(f"/api/projects/{pid}/members", json={"email": "nobody@mail.ru"}, headers=a).status_code == 404
