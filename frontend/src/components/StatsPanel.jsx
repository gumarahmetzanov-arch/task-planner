import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useStore } from "../store.jsx";
import { STATUSES } from "../labels.js";
import CloseButton from "./CloseButton.jsx";

export default function StatsPanel({ projectId, onClose }) {
  const { state, fail } = useStore();
  const [s, setS] = useState(null);
  useEffect(() => { api.stats(projectId).then(setS).catch(fail); }, [projectId, state.tasks]); // eslint-disable-line
  if (!s) return null;
  return (
    <div className="panel">
      <div className="panelhead"><h3>Статистика проекта</h3><CloseButton onClick={onClose} /></div>
      <div className="statcards">
        <div className="stat"><b>{s.total}</b>всего задач</div>
        {STATUSES.map(([k, l]) => <div key={k} className="stat"><b>{s.by_status[k]}</b>{l}</div>)}
        <div className="stat bad"><b>{s.overdue}</b>просрочено</div>
      </div>
      <table>
        <thead><tr><th>Участник</th><th>Назначено</th><th>Выполнено</th><th>Просрочено</th></tr></thead>
        <tbody>
          {s.by_member.map((m) => <tr key={m.user_id}><td>{m.name}</td><td>{m.total}</td><td>{m.done}</td><td>{m.overdue}</td></tr>)}
        </tbody>
      </table>
    </div>
  );
}
