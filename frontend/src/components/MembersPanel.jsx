import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useStore } from "../store.jsx";
import { ROLES, ROLE_LABEL } from "../labels.js";
import CloseButton from "./CloseButton.jsx";

export default function MembersPanel({ project, myRole, onClose }) {
  const { state, fail, loadProject, loadProjects } = useStore();
  const [query, setQuery] = useState("");
  const [found, setFound] = useState([]);
  const [picked, setPicked] = useState(null);
  const [role, setRole] = useState("MEMBER");
  const [info, setInfo] = useState("");
  const manage = myRole === "OWNER";
  const inProject = new Set(project.members.map((m) => m.user.id));

  // подсказки: поиск зарегистрированных пользователей по имени или email
  useEffect(() => {
    setPicked(null);
    if (query.trim().length < 2) return setFound([]);
    const t = setTimeout(() => api.searchUsers(query.trim()).then(setFound).catch(() => setFound([])), 250);
    return () => clearTimeout(t);
  }, [query]);

  const run = async (fn) => { try { await fn(); await loadProject(); } catch (e) { fail(e); } };

  const add = () => {
    const email = (picked?.email || query).trim();
    if (!email) return;
    run(async () => {
      await api.addMember(project.id, email, role);
      setInfo(`Добавлен: ${email}`);
      setQuery(""); setFound([]); setPicked(null);
    });
  };

  return (
    <div className="panel">
      <div className="panelhead"><h3>Участники проекта</h3><CloseButton onClick={onClose} /></div>
      <table>
        <tbody>
          {project.members.map((m) => (
            <tr key={m.user.id}>
              <td><b>{m.user.name}</b><br /><small>{m.user.email}</small></td>
              <td>
                {manage && m.role !== "OWNER" ? (
                  <select value={m.role} onChange={(e) => run(() => api.setRole(project.id, m.user.id, e.target.value))}>
                    {ROLES.filter(([r]) => r !== "OWNER").map(([r, l]) => <option key={r} value={r}>{l}</option>)}
                  </select>
                ) : <span className="badge role">{ROLE_LABEL[m.role]}</span>}
              </td>
              <td className="right">
                {m.role !== "OWNER" && (manage || m.user.id === state.user.id) && (
                  <button onClick={() => run(async () => { await api.removeMember(project.id, m.user.id); if (m.user.id === state.user.id) await loadProjects(); })}>
                    {m.user.id === state.user.id ? "Покинуть" : "✕ Удалить"}
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {manage && (
        <div className="addmember">
          <h4>Добавить участника</h4>
          <small>Пользователь должен быть зарегистрирован. Начните вводить имя или email.</small>
          <div className="addrow">
            <div className="suggest">
              <input placeholder="Имя или email" value={picked ? `${picked.name} (${picked.email})` : query}
                onChange={(e) => { setPicked(null); setInfo(""); setQuery(e.target.value); }} />
              {!picked && found.length > 0 && (
                <div className="suggestbox">
                  {found.map((u) => (
                    <div key={u.id} className={"sitem" + (inProject.has(u.id) ? " disabled" : "")}
                      onClick={() => !inProject.has(u.id) && setPicked(u)}>
                      {u.name} <small>{u.email}</small>{inProject.has(u.id) && <small> — уже в проекте</small>}
                    </div>
                  ))}
                </div>
              )}
            </div>
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.filter(([r]) => r !== "OWNER").map(([r, l]) => <option key={r} value={r}>{l}</option>)}
            </select>
            <button className="primary" onClick={add}>Добавить</button>
          </div>
          {info && <small className="okmsg">{info}</small>}
        </div>
      )}
    </div>
  );
}
