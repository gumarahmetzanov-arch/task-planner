// REST-клиент
let token = localStorage.getItem("token");

export const getToken = () => token;
export const setToken = (t) => {
  token = t;
  if (t) localStorage.setItem("token", t);
  else localStorage.removeItem("token");
};

async function request(path, { method = "GET", json, form, body } = {}) {
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  let payload = body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(json);
  } else if (form) {
    payload = new URLSearchParams(form);
  }
  const r = await fetch("/api" + path, { method, headers, body: payload });
  if (r.status === 204) return null;
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const err = new Error(typeof data.detail === "string" ? data.detail : "Ошибка запроса");
    err.status = r.status;
    throw err;
  }
  return data;
}

export const api = {
  register: (name, email, password) => request("/auth/register", { method: "POST", json: { name, email, password } }),
  login: (email, password) => request("/auth/login", { method: "POST", form: { username: email, password } }),
  me: () => request("/auth/me"),

  projects: () => request("/projects"),
  project: (id) => request(`/projects/${id}`),
  createProject: (title, description = "") => request("/projects", { method: "POST", json: { title, description } }),
  addMember: (id, email, role) => request(`/projects/${id}/members`, { method: "POST", json: { email, role } }),
  setRole: (id, userId, role) => request(`/projects/${id}/members/${userId}`, { method: "PATCH", json: { role } }),
  removeMember: (id, userId) => request(`/projects/${id}/members/${userId}`, { method: "DELETE" }),
  stats: (id) => request(`/projects/${id}/stats`),
  categories: (id) => request(`/projects/${id}/categories`),
  createCategory: (id, name, color) => request(`/projects/${id}/categories`, { method: "POST", json: { name, color } }),
  deleteCategory: (id, cid) => request(`/projects/${id}/categories/${cid}`, { method: "DELETE" }),
  searchUsers: (q) => request(`/users?q=${encodeURIComponent(q)}`),

  tasks: (id, filters = {}) => {
    const q = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => v !== "" && v != null && q.set(k, v));
    return request(`/projects/${id}/tasks?${q}`);
  },
  task: (id) => request(`/tasks/${id}`),
  createTask: (id, data) => request(`/projects/${id}/tasks`, { method: "POST", json: data }),
  updateTask: (id, data) => request(`/tasks/${id}`, { method: "PATCH", json: data }),
  deleteTask: (id) => request(`/tasks/${id}`, { method: "DELETE" }),

  addComment: (taskId, text) => request(`/tasks/${taskId}/comments`, { method: "POST", json: { text } }),
  editComment: (id, text) => request(`/comments/${id}`, { method: "PATCH", json: { text } }),
  upload: (taskId, file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request(`/tasks/${taskId}/attachments`, { method: "POST", body: fd });
  },
  download: async (att) => {
    const r = await fetch(`/api/attachments/${att.id}`, { headers: { Authorization: "Bearer " + token } });
    if (!r.ok) throw new Error("Не удалось скачать файл");
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = att.file_name;
    a.click();
    URL.revokeObjectURL(url);
  },

  notifications: () => request("/notifications"),
  markRead: (id) => request(`/notifications/${id}/read`, { method: "POST" }),
  markAllRead: () => request("/notifications/read-all", { method: "POST" }),
};
