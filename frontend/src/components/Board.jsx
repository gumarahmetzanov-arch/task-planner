import React from "react";
import { useStore } from "../store.jsx";
import { api } from "../api.js";
import { STATUSES } from "../labels.js";
import TaskCard from "./TaskCard.jsx";

export default function Board({ canEdit, onOpen }) {
  const { state, fail, loadTasks } = useStore();

  const drop = async (e, status) => {
    e.preventDefault();
    const t = state.tasks.find((x) => x.id === +e.dataTransfer.getData("id"));
    if (!t || t.status === status) return;
    try { await api.updateTask(t.id, { status, version: t.version }); } catch (err) { fail(err); }
    loadTasks();
  };

  return (
    <div className="board">
      {STATUSES.map(([s, label]) => {
        const items = state.tasks.filter((t) => t.status === s);
        return (
          <div key={s} className={`col st-${s}`} onDragOver={(e) => canEdit && e.preventDefault()} onDrop={(e) => canEdit && drop(e, s)}>
            <h3>{label} <span className="count">{items.length}</span></h3>
            {items.map((t) => (
              <TaskCard key={t.id} task={t} onOpen={onOpen} draggable={canEdit}
                onDragStart={(e) => e.dataTransfer.setData("id", t.id)} />
            ))}
            {items.length === 0 && <div className="emptycol">Пусто</div>}
          </div>
        );
      })}
    </div>
  );
}
