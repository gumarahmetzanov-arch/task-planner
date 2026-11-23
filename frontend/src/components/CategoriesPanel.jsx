import React, { useState } from "react";
import { api } from "../api.js";
import { useStore } from "../store.jsx";
import CloseButton from "./CloseButton.jsx";

export default function CategoriesPanel({ project, onClose }) {
  const { state, fail, loadProject, loadTasks } = useStore();
  const [name, setName] = useState("");
  const [color, setColor] = useState("#6366f1");
  const run = async (fn) => { try { await fn(); await loadProject(); await loadTasks(); } catch (e) { fail(e); } };

  return (
    <div className="panel">
      <div className="panelhead"><h3>Категории задач</h3><CloseButton onClick={onClose} /></div>
      <div className="chips">
        {state.categories.length === 0 && <small>Категорий пока нет</small>}
        {state.categories.map((c) => (
          <span key={c.id} className="cat big" style={{ background: c.color }}>
            {c.name}
            <button className="x light" title="Удалить категорию" onClick={() => run(() => api.deleteCategory(project.id, c.id))}>✕</button>
          </span>
        ))}
      </div>
      <form className="addrow" onSubmit={(e) => { e.preventDefault(); if (name.trim()) run(async () => { await api.createCategory(project.id, name.trim(), color); setName(""); }); }}>
        <input placeholder="Название категории" value={name} onChange={(e) => setName(e.target.value)} />
        <input type="color" value={color} onChange={(e) => setColor(e.target.value)} />
        <button className="primary">Добавить</button>
      </form>
    </div>
  );
}
