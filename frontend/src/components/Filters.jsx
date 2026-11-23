import React from "react";
import { useStore } from "../store.jsx";
import { STATUSES, PRIORITIES } from "../labels.js";

export default function Filters({ project }) {
  const { state, setFilters, resetFilters } = useStore();
  const f = state.filters;
  const active = Object.values(f).some((v) => v !== "");
  return (
    <div className="filters">
      <input className="search" placeholder="🔍 Поиск по названию и описанию" value={f.q} onChange={(e) => setFilters({ q: e.target.value })} />
      <select value={f.status} onChange={(e) => setFilters({ status: e.target.value })}>
        <option value="">Все статусы</option>
        {STATUSES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
      <select value={f.priority} onChange={(e) => setFilters({ priority: e.target.value })}>
        <option value="">Любой приоритет</option>
        {PRIORITIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
      <select value={f.category_id} onChange={(e) => setFilters({ category_id: e.target.value })}>
        <option value="">Все категории</option>
        {state.categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
      <select value={f.assignee_id} onChange={(e) => setFilters({ assignee_id: e.target.value })}>
        <option value="">Все исполнители</option>
        {project.members.map((m) => <option key={m.user.id} value={m.user.id}>{m.user.name}</option>)}
      </select>
      {active && <button className="ghost" onClick={resetFilters}>✕ Сбросить</button>}
    </div>
  );
}
