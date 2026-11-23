import React, { useState } from "react";
import { useStore } from "./store.jsx";
import AuthForm from "./components/AuthForm.jsx";
import Board from "./components/Board.jsx";
import TaskList from "./components/TaskList.jsx";
import Calendar from "./components/Calendar.jsx";
import Gantt from "./components/Gantt.jsx";
import TaskDialog from "./components/TaskDialog.jsx";
import Notifications from "./components/Notifications.jsx";
import StatsPanel from "./components/StatsPanel.jsx";
import MembersPanel from "./components/MembersPanel.jsx";
import CategoriesPanel from "./components/CategoriesPanel.jsx";
import Filters from "./components/Filters.jsx";
import CloseButton from "./components/CloseButton.jsx";
import { api } from "./api.js";
import { ROLE_LABEL } from "./labels.js";

const VIEWS = [["board", "Доска"], ["list", "Список"], ["calendar", "Календарь"], ["gantt", "Диаграмма Ганта"]];

export default function App() {
  const { state, patch, fail, logout, selectProject, loadProjects, setView } = useStore();
  const { user, ready, projects, projectId, project, view, error } = state;
  const [dialog, setDialog] = useState(null);
  const [panel, setPanel] = useState(null); // null | members | stats | categories

  if (!ready) return <p className="center">Загрузка…</p>;
  if (!user) return <AuthForm />;

  const myRole = project?.members.find((m) => m.user.id === user.id)?.role;
  const canEdit = myRole === "OWNER" || myRole === "MEMBER";
  const isOwner = myRole === "OWNER";
  const toggle = (name) => setPanel(panel === name ? null : name);

  const newProject = async () => {
    const title = prompt("Название проекта:");
    if (!title) return;
    try { const p = await api.createProject(title); await loadProjects(p.id); } catch (e) { fail(e); }
  };

  return (
    <div className="app">
      <header>
        <div className="logo">✔ Планировщик задач</div>
        <Notifications onOpenTask={(n) => { selectProject(n.project_id).then(() => setDialog({ taskId: n.task_id })); }} />
        <div className="avatar" title={user.email}>{user.name.slice(0, 1).toUpperCase()}</div>
        <span className="who">{user.name}</span>
        <button className="ghost" onClick={logout}>Выйти</button>
      </header>

      {error && <div className="error">{error}<CloseButton onClick={() => patch({ error: "" })} /></div>}

      <div className="toolbar">
        <select className="projectsel" value={projectId ?? ""} onChange={(e) => selectProject(+e.target.value)}>
          {projects.length === 0 && <option value="">Нет проектов</option>}
          {projects.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
        </select>
        <button onClick={newProject}>+ Проект</button>
        {project && <>
          <span className="badge role">{ROLE_LABEL[myRole]}</span>
          <span className="spacer" />
          <button className={panel === "members" ? "active" : ""} onClick={() => toggle("members")}>Участники</button>
          {isOwner && <button className={panel === "categories" ? "active" : ""} onClick={() => toggle("categories")}>Категории</button>}
          {isOwner && <button className={panel === "stats" ? "active" : ""} onClick={() => toggle("stats")}>Статистика</button>}
          {canEdit && <button className="primary" onClick={() => setDialog({ task: null })}>+ Новая задача</button>}
        </>}
      </div>

      {project ? <>
        {panel === "members" && <MembersPanel project={project} myRole={myRole} onClose={() => setPanel(null)} />}
        {panel === "categories" && isOwner && <CategoriesPanel project={project} onClose={() => setPanel(null)} />}
        {panel === "stats" && isOwner && <StatsPanel projectId={project.id} onClose={() => setPanel(null)} />}
        {!isOwner && <div className="hint">Вам доступны только ваши задачи (назначенные вам или созданные вами).</div>}
        <div className="tabs">
          {VIEWS.map(([v, l]) => <button key={v} className={view === v ? "active" : ""} onClick={() => setView(v)}>{l}</button>)}
        </div>
        <Filters project={project} />
        {view === "board" && <Board canEdit={canEdit} onOpen={(t) => setDialog({ task: t })} />}
        {view === "list" && <TaskList onOpen={(t) => setDialog({ task: t })} />}
        {view === "calendar" && <Calendar onOpen={(t) => setDialog({ task: t })} />}
        {view === "gantt" && <Gantt onOpen={(t) => setDialog({ task: t })} />}
      </> : <p className="center">Создайте проект, чтобы начать работу.</p>}

      {dialog && project && (
        <TaskDialog
          key={dialog.task?.id ?? dialog.taskId ?? "new"}
          task={dialog.task} taskId={dialog.taskId}
          project={project} canEdit={canEdit}
          onClose={() => setDialog(null)}
        />
      )}
    </div>
  );
}
