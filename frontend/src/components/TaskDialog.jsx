import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useStore } from "../store.jsx";
import { STATUSES, PRIORITIES } from "../labels.js";
import CloseButton from "./CloseButton.jsx";

const today = () => new Date().toLocaleDateString("sv-SE"); // YYYY-MM-DD в локальном часовом поясе

export default function TaskDialog({ task: initial, taskId, project, canEdit, onClose }) {
  const { state, loadTasks, loadProjects } = useStore();
  const [task, setTask] = useState(initial || null);
  const [f, setF] = useState(null);
  const [err, setErr] = useState("");
  const [comment, setComment] = useState("");
  const [editing, setEditing] = useState(null);
  const isNew = !initial && !taskId;

  const fill = (t) => setF({
    title: t.title, description: t.description, status: t.status, priority: t.priority,
    due_date: t.due_date || "", assignee_id: t.assignee_id ?? "", category_id: t.category_id ?? "", project_id: project.id,
  });

  useEffect(() => {
    if (isNew) return fill({ title: "", description: "", status: "NEW", priority: 2, due_date: today(), assignee_id: "", category_id: "" });
    if (initial) return fill(initial);
    api.task(taskId).then((t) => { setTask(t); fill(t); }).catch((e) => setErr(e.message));
  }, []); // eslint-disable-line

  // актуальные данные (комментарии, вложения) при изменениях других пользователей
  const live = task && state.tasks.find((t) => t.id === task.id);
  useEffect(() => { if (live) setTask(live); }, [live]); // eslint-disable-line

  if (!f) return null;
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const guard = async (fn) => { setErr(""); try { await fn(); } catch (e) { setErr(e.message); } };

  const myRoleIn = (p) => p.members.find((m) => m.user.id === state.user.id)?.role;
  const targets = state.projects.filter((p) => myRoleIn(p) && myRoleIn(p) !== "VIEWER");
  const moving = !isNew && +f.project_id !== project.id;
  const targetProject = state.projects.find((p) => p.id === +f.project_id) || project;

  const save = () => guard(async () => {
    const body = {
      title: f.title, description: f.description, status: f.status, priority: +f.priority,
      due_date: f.due_date || null,
      assignee_id: f.assignee_id === "" ? null : +f.assignee_id,
      category_id: f.category_id === "" ? null : +f.category_id,
    };
    if (isNew) await api.createTask(project.id, body);
    else {
      if (moving) { body.project_id = +f.project_id; delete body.assignee_id; delete body.category_id; }
      await api.updateTask(task.id, { ...body, version: task.version });
    }
    await loadTasks();
    if (moving) await loadProjects();
    onClose();
  });

  const remove = () => guard(async () => {
    if (!confirm("Удалить задачу?")) return;
    await api.deleteTask(task.id);
    await loadTasks();
    onClose();
  });

  const addComment = () => guard(async () => {
    if (!comment.trim()) return;
    await api.addComment(task.id, comment);
    setComment("");
    await loadTasks();
  });

  const saveEdit = () => guard(async () => {
    await api.editComment(editing.id, editing.text);
    setEditing(null);
    await loadTasks();
  });

  const upload = (e) => guard(async () => {
    const file = e.target.files[0];
    if (!file) return;
    await api.upload(task.id, file);
    e.target.value = "";
    await loadTasks();
  });

  const ro = !canEdit;
  return (
    <div className="overlay" onClick={onClose}>
      <div className="dialog" onClick={(e) => e.stopPropagation()}>
        <div className="panelhead">
          <h3>{isNew ? "Новая задача" : "Задача"}</h3>
          <CloseButton onClick={onClose} />
        </div>
        {!isNew && task && <small>Создана: {new Date(task.created_at + "Z").toLocaleString("ru-RU")}</small>}
        <input placeholder="Название" value={f.title} onChange={set("title")} disabled={ro} />
        <textarea rows="3" placeholder="Описание" value={f.description} onChange={set("description")} disabled={ro} />
        <div className="row">
          <label>Статус
            <select value={f.status} onChange={set("status")} disabled={ro}>
              {STATUSES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          <label>Приоритет
            <select value={f.priority} onChange={set("priority")} disabled={ro}>
              {PRIORITIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
        </div>
        <div className="row">
          <label>Срок
            <input type="date" value={f.due_date} onChange={set("due_date")} disabled={ro} />
          </label>
          <label>Категория
            <select value={f.category_id} onChange={set("category_id")} disabled={ro || moving}>
              <option value="">Без категории</option>
              {state.categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
        </div>
        <label>Исполнитель
          <select value={f.assignee_id} onChange={set("assignee_id")} disabled={ro || moving}>
            <option value="">Не назначен</option>
            {project.members.filter((m) => m.role !== "VIEWER").map((m) => <option key={m.user.id} value={m.user.id}>{m.user.name}</option>)}
          </select>
        </label>
        {!isNew && canEdit && targets.length > 1 && (
          <label>Проект
            <select value={f.project_id} onChange={set("project_id")}>
              {targets.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
            </select>
          </label>
        )}
        {moving && <small>Задача будет перенесена в проект «{targetProject.title}». Категория сбросится, исполнитель сохранится, если он есть в новом проекте.</small>}

        {err && <div className="error inline">{err}</div>}
        <div className="row actions">
          {canEdit && <button className="primary" onClick={save}>{moving ? "Перенести и сохранить" : "Сохранить"}</button>}
          {canEdit && !isNew && <button className="danger" onClick={remove}>Удалить</button>}
          <button onClick={onClose}>Закрыть</button>
        </div>

        {!isNew && task && <>
          <h4>Вложения</h4>
          {task.attachments.map((a) => <div key={a.id}><a href="#" onClick={(e) => { e.preventDefault(); guard(() => api.download(a)); }}>📎 {a.file_name}</a></div>)}
          {task.attachments.length === 0 && <small>Нет вложений</small>}
          {canEdit && <input type="file" onChange={upload} />}

          <h4>Комментарии</h4>
          {task.comments.map((c) => (
            <div key={c.id} className="comment">
              <b>{c.author.name}</b> <small>{new Date(c.created_at + "Z").toLocaleString("ru-RU")}</small>
              {editing?.id === c.id ? (
                <div className="row">
                  <input value={editing.text} onChange={(e) => setEditing({ ...editing, text: e.target.value })} />
                  <button onClick={saveEdit}>OK</button>
                  <button onClick={() => setEditing(null)}>✕</button>
                </div>
              ) : (
                <div>{c.text} {canEdit && c.author.id === state.user.id && <a href="#" onClick={(e) => { e.preventDefault(); setEditing({ id: c.id, text: c.text }); }}>изменить</a>}</div>
              )}
            </div>
          ))}
          {canEdit && (
            <div className="row">
              <input placeholder="Комментарий" value={comment} onChange={(e) => setComment(e.target.value)} />
              <button onClick={addComment}>Отправить</button>
            </div>
          )}
        </>}
      </div>
    </div>
  );
}
