import React from "react";
import { useStore } from "../store.jsx";
import { PRIORITY_LABEL } from "../labels.js";

export default function TaskCard({ task, onOpen, draggable, onDragStart }) {
  const { state } = useStore();
  const who = state.project?.members.find((m) => m.user.id === task.assignee_id)?.user.name;
  const cat = state.categories.find((c) => c.id === task.category_id);
  return (
    <div className={`card p${task.priority} ${task.is_overdue ? "overdue" : ""}`}
      onClick={() => onOpen(task)} draggable={draggable} onDragStart={onDragStart}>
      <div className="cardtop">
        <span className={`prio p${task.priority}`}>{PRIORITY_LABEL[task.priority]}</span>
        {cat && <span className="cat" style={{ background: cat.color }}>{cat.name}</span>}
      </div>
      <b>{task.title}</b>
      <div className="meta">
        <span>👤 {who || "не назначен"}</span>
        {task.due_date && <span className={task.is_overdue ? "late" : ""}>📅 {task.due_date}</span>}
      </div>
    </div>
  );
}
