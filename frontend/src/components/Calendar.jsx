import React, { useState } from "react";
import { useStore } from "../store.jsx";

const MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"];
const DAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];
const iso = (y, m, d) => `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;

export default function Calendar({ onOpen }) {
  const { state } = useStore();
  const [cur, setCur] = useState(() => { const n = new Date(); return { y: n.getFullYear(), m: n.getMonth() }; });
  const first = (new Date(cur.y, cur.m, 1).getDay() + 6) % 7;
  const days = new Date(cur.y, cur.m + 1, 0).getDate();
  const cells = [...Array(first).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  const shift = (d) => setCur(({ y, m }) => { const x = new Date(y, m + d, 1); return { y: x.getFullYear(), m: x.getMonth() }; });

  return (
    <div>
      <div className="bar">
        <button onClick={() => shift(-1)}>‹</button>
        <b>{MONTHS[cur.m]} {cur.y}</b>
        <button onClick={() => shift(1)}>›</button>
      </div>
      <div className="calendar">
        {DAYS.map((d) => <div key={d} className="dayhead">{d}</div>)}
        {cells.map((d, i) => (
          <div key={i} className={"day" + (d ? "" : " empty")}>
            {d && <span className="num">{d}</span>}
            {d && state.tasks.filter((t) => t.due_date === iso(cur.y, cur.m, d)).map((t) => (
              <div key={t.id} className={"chip" + (t.is_overdue ? " overdue" : "")} onClick={() => onOpen(t)}>{t.title}</div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
