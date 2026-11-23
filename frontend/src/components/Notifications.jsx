import React, { useState } from "react";
import { useStore } from "../store.jsx";
import { api } from "../api.js";
import { NOTE_TEXT } from "../labels.js";
import CloseButton from "./CloseButton.jsx";

export default function Notifications({ onOpenTask }) {
  const { state, loadNotifications, fail } = useStore();
  const [open, setOpen] = useState(false);
  const unread = state.notifications.filter((n) => !n.is_read).length;

  const click = async (n) => {
    try { if (!n.is_read) await api.markRead(n.id); await loadNotifications(); } catch (e) { fail(e); }
    setOpen(false);
    onOpenTask(n);
  };
  const readAll = async () => { await api.markAllRead(); loadNotifications(); };

  return (
    <div className="notif">
      <button className="ghost" onClick={() => setOpen(!open)}>🔔{unread > 0 && <span className="dot">{unread}</span>}</button>
      {open && (
        <div className="notifbox">
          <div className="notifhead"><b>Уведомления</b><CloseButton onClick={() => setOpen(false)} /></div>
          <button onClick={readAll}>Отметить все прочитанными</button>
          {state.notifications.length === 0 && <p>Уведомлений нет</p>}
          {state.notifications.map((n) => (
            <div key={n.id} className={"note" + (n.is_read ? "" : " unread")} onClick={() => click(n)}>
              {NOTE_TEXT[n.type]}: <b>{n.task_title}</b>
              <small>{new Date(n.created_at + "Z").toLocaleString("ru-RU")}</small>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
