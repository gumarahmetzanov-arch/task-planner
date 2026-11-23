// Хранилище состояния приложения
import React, { createContext, useContext, useEffect, useReducer, useRef, useCallback } from "react";
import { api, getToken, setToken } from "./api.js";
import { connectWS } from "./ws.js";

export const LIST_PAGE_SIZE = 10;
const EMPTY_FILTERS = { q: "", status: "", assignee_id: "", priority: "", category_id: "" };

const initial = {
  user: null, ready: false, projects: [], projectId: null, project: null, categories: [],
  tasks: [], total: 0, page: 1, notifications: [], filters: EMPTY_FILTERS,
  view: "board", error: "",
};

function reducer(s, a) {
  switch (a.type) {
    case "patch": return { ...s, ...a.payload };
    case "logout": return { ...initial, ready: true };
    default: return s;
  }
}

const Ctx = createContext(null);
export const useStore = () => useContext(Ctx);

export function StoreProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, initial);
  const ref = useRef(state);
  ref.current = state;
  const patch = useCallback((payload) => { ref.current = { ...ref.current, ...payload }; dispatch({ type: "patch", payload }); }, []);
  const fail = useCallback((e) => patch({ error: e.message }), [patch]);

  const loadTasks = useCallback(async () => {
    const { projectId, filters, view, page } = ref.current;
    if (!projectId) return patch({ tasks: [], total: 0 });
    const paged = view === "list";
    try {
      const r = await api.tasks(projectId, { ...filters, page: paged ? page : 1, page_size: paged ? LIST_PAGE_SIZE : 200 });
      patch({ tasks: r.items, total: r.total });
    } catch (e) { fail(e); }
  }, [patch, fail]);

  const loadProject = useCallback(async () => {
    const { projectId } = ref.current;
    if (!projectId) return patch({ project: null, categories: [] });
    try {
      const [project, categories] = await Promise.all([api.project(projectId), api.categories(projectId)]);
      patch({ project, categories });
    } catch (e) { fail(e); }
  }, [patch, fail]);

  const loadNotifications = useCallback(async () => {
    try { patch({ notifications: await api.notifications() }); } catch (e) { fail(e); }
  }, [patch, fail]);

  const loadProjects = useCallback(async (select) => {
    const projects = await api.projects();
    let projectId = select ?? ref.current.projectId;
    if (!projects.some((p) => p.id === projectId)) projectId = projects[0]?.id ?? null;
    patch({ projects, projectId });
    await loadProject();
    await loadTasks();
  }, [patch, loadProject, loadTasks]);

  const selectProject = useCallback(async (id) => {
    patch({ projectId: id, tasks: [], total: 0, page: 1, filters: EMPTY_FILTERS });
    await loadProject();
    await loadTasks();
  }, [patch, loadProject, loadTasks]);

  const setFilters = useCallback((f) => {
    patch({ filters: { ...ref.current.filters, ...f }, page: 1 });
    loadTasks();
  }, [patch, loadTasks]);

  const resetFilters = useCallback(() => { patch({ filters: EMPTY_FILTERS, page: 1 }); loadTasks(); }, [patch, loadTasks]);
  const setPage = useCallback((page) => { patch({ page }); loadTasks(); }, [patch, loadTasks]);
  const setView = useCallback((view) => { patch({ view, page: 1 }); loadTasks(); }, [patch, loadTasks]);

  const login = useCallback(async (email, password) => {
    const t = await api.login(email, password);
    setToken(t.access_token);
    patch({ user: await api.me(), error: "" });
    await loadProjects();
    await loadNotifications();
  }, [patch, loadProjects, loadNotifications]);

  const register = useCallback(async (name, email, password) => {
    await api.register(name, email, password);
    await login(email, password);
  }, [login]);

  const logout = useCallback(() => { setToken(null); dispatch({ type: "logout" }); }, []);

  // восстановление сессии
  useEffect(() => {
    (async () => {
      if (!getToken()) return patch({ ready: true });
      try {
        patch({ user: await api.me() });
        await loadProjects();
        await loadNotifications();
      } catch { setToken(null); }
      patch({ ready: true });
    })();
  }, []); // eslint-disable-line

  // события реального времени
  useEffect(() => {
    if (!state.user) return;
    return connectWS(getToken(), ({ event, data }) => {
      if (event === "notification") loadNotifications();
      else if (event === "members_changed") loadProjects();
      else if (event === "task_changed" && data.project_id === ref.current.projectId) loadTasks();
    });
  }, [state.user, loadNotifications, loadProjects, loadTasks]);

  const value = { state, patch, fail, loadTasks, loadProject, loadProjects, loadNotifications,
    selectProject, setFilters, resetFilters, setPage, setView, login, register, logout };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
