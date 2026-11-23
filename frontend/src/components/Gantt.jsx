import React from "react";
import { useStore } from "../store.jsx";

const DAY = 86400000;
const d = (s) => new Date(s.slice(0, 10) + "T00:00:00").getTime();
const fmt = (ms) => new Date(ms).toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit" });

// Диаграмма Ганта: полоса от даты создания задачи до срока выполнения
export default function Gantt({ onOpen }) {
  const { state } = useStore();
  const tasks = state.tasks.filter((t) => t.due_date);
  if (tasks.length === 0) return <p className="center">Нет задач со сроком</p>;

  const rows = tasks.map((t) => {
    const end = d(t.due_date);
    const start = Math.min(d(t.created_at), end);
    return { t, start, end };
  });
  const min = Math.min(...rows.map((r) => r.start));
  const max = Math.max(...rows.map((r) => r.end), min + 13 * DAY);
  const span = max - min + DAY;
  const today = d(new Date().toISOString());
  const ticks = [];
  const step = Math.max(1, Math.ceil(span / DAY / 10)) * DAY;
  for (let x = min; x <= max; x += step) ticks.push(x);
  const pct = (ms) => ((ms - min) / span) * 100;

  return (
    <div className="gantt">
      <div className="grow ghead">
        <div className="glabel">Задача</div>
        <div className="gtrack">
          {ticks.map((x) => <span key={x} className="tick" style={{ left: pct(x) + "%" }}>{fmt(x)}</span>)}
        </div>
      </div>
      {rows.map(({ t, start, end }) => (
        <div key={t.id} className="grow" onClick={() => onOpen(t)}>
          <div className="glabel" title={t.title}>{t.title}</div>
          <div className="gtrack">
            {today >= min && today <= max && <span className="today" style={{ left: pct(today) + "%" }} />}
            <span className={`bar p${t.priority} ${t.status === "DONE" ? "done" : ""} ${t.is_overdue ? "late" : ""}`}
              style={{ left: pct(start) + "%", width: ((end - start + DAY) / span) * 100 + "%" }}
              title={`${fmt(start)} — ${fmt(end)}`} />
          </div>
        </div>
      ))}
    </div>
  );
}
