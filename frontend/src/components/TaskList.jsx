import React from "react";
import { useStore, LIST_PAGE_SIZE } from "../store.jsx";
import { STATUS_LABEL, PRIORITY_LABEL } from "../labels.js";

export default function TaskList({ onOpen }) {
  const { state, setPage } = useStore();
  const name = (id) => state.project.members.find((m) => m.user.id === id)?.user.name || "—";
  const cat = (id) => state.categories.find((c) => c.id === id);
  const pages = Math.max(1, Math.ceil(state.total / LIST_PAGE_SIZE));
  return (
    <div className="tablewrap">
      <table>
        <thead>
          <tr><th>Задача</th><th>Категория</th><th>Статус</th><th>Приоритет</th><th>Исполнитель</th><th>Срок</th></tr>
        </thead>
        <tbody>
          {state.tasks.map((t) => (
            <tr key={t.id} onClick={() => onOpen(t)} className={t.is_overdue ? "overdue-row" : ""}>
              <td><b>{t.title}</b></td>
              <td>{cat(t.category_id) ? <span className="cat" style={{ background: cat(t.category_id).color }}>{cat(t.category_id).name}</span> : "—"}</td>
              <td>{STATUS_LABEL[t.status]}</td>
              <td><span className={`prio p${t.priority}`}>{PRIORITY_LABEL[t.priority]}</span></td>
              <td>{name(t.assignee_id)}</td>
              <td>{t.due_date || "—"}{t.is_overdue && " ⚠"}</td>
            </tr>
          ))}
          {state.tasks.length === 0 && <tr><td colSpan="6" className="center">Задач нет</td></tr>}
        </tbody>
      </table>
      <div className="pager">
        <button disabled={state.page <= 1} onClick={() => setPage(state.page - 1)}>‹ Назад</button>
        <span>Страница {state.page} из {pages} · всего задач: {state.total}</span>
        <button disabled={state.page >= pages} onClick={() => setPage(state.page + 1)}>Вперёд ›</button>
      </div>
    </div>
  );
}
