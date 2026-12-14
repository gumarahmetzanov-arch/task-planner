const el = id => document.getElementById(id);
const statuses = ["Новая", "В работе", "На проверке", "Готово"];
const priorities = ["Высокая", "Средняя", "Низкая"];
const projects = el("projects");
const taskForm = el("task-form");
const filters = ["category", "priority", "assignee"];
let tasks = [];
let editing = null;
let user;
let role;
let members = [];
let subscription;
let watchedProject;
let loadNumber = 0;

async function request(path, method = "GET", data) {
  const response = await fetch(path, {method, headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)});
  if (!response.ok) {
    const error = await response.json();
    throw new Error(typeof error.detail === "string" ? error.detail : "Проверьте поля формы");
  }
  return response.json();
}

function report(error) {
  const dialog = document.querySelector("dialog[open]");
  if (dialog) window.alert(error.message);
  else el("message").textContent = error.message;
}

function options(select, values, all = false) {
  const previous = select.value;
  select.replaceChildren();
  if (all) select.add(new Option("Все", ""));
  for (const value of values) select.add(new Option(value, value));
  if (values.includes(previous)) select.value = previous;
}

function drawBoard() {
  const today = localDay();
  const board = el("board");
  board.replaceChildren();
  const visible = tasks.filter(task => filters.every(key => {
    const selected = el(key + "-filter").value;
    return !selected || task[key] === selected;
  }));
  for (const status of statuses) {
    const column = document.createElement("article");
    const group = visible.filter(task => task.status === status);
    const heading = document.createElement("h2");
    heading.textContent = status + " · " + group.length;
    column.append(heading);
    if (status === "Готово") {
      const key = "planner:done:" + user?.id + ":" + projects.value;
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "done-toggle";
      function setCollapsed(collapsed) {
        column.classList.toggle("done-collapsed", collapsed);
        toggle.textContent = collapsed ? "Показать" : "Скрыть";
        toggle.setAttribute("aria-expanded", String(!collapsed));
      }
      setCollapsed(localStorage.getItem(key) === "hidden");
      toggle.onclick = () => {
        const collapsed = !column.classList.contains("done-collapsed");
        localStorage.setItem(key, collapsed ? "hidden" : "visible");
        setCollapsed(collapsed);
      };
      heading.append(" ", toggle);
    }
    for (const task of group) {
      const card = document.createElement("button");
      card.className = "card";
      const title = document.createElement("strong");
      title.textContent = task.title;
      const priority = document.createElement("span");
      priority.textContent = task.priority + " важность";
      if (task.priority === "Высокая") priority.className = "high";
      const info = document.createElement("small");
      info.textContent = [task.category, task.assignee || "Без исполнителя", task.due_date].filter(Boolean).join(" · ");
      card.append(title, priority, info);
      if (isOverdue(task, today)) {
        const label = document.createElement("small");
        label.className = "late";
        label.textContent = "Просрочена";
        card.append(label);
      }
      card.onclick = () => openTask(task);
      column.append(card);
    }
    board.append(column);
  }
}

function watchProject(id) {
  if (watchedProject === id) return;
  subscription?.close();
  watchedProject = id;
  if (!id) return;
  subscription = new EventSource("/projects/" + id + "/events");
  subscription.addEventListener("project-gone", () => {
    if (projects.value === id) location.reload();
  });
  subscription.onmessage = () => {
    if (projects.value === id) loadTasks(true).catch(report);
  };
}

async function loadTasks(background = false) {
  const id = projects.value;
  const number = ++loadNumber;
  watchProject(id);
  if (!background) {
    el("delete-project").hidden = true;
    tasks = [];
    drawBoard();
    el("new-task").disabled = true;
    el("new-category").disabled = true;
    el("invite").hidden = true;
  }
  el("message").textContent = "";
  el("project-name").textContent = projects.selectedOptions[0]?.text || "Создайте первый проект";
  const [rows, categories, team] = id ? await Promise.all([
    request("/projects/" + id + "/tasks"),
    request("/projects/" + id + "/categories"), request("/projects/" + id + "/members")
  ]) : [[], [], {role:null, members:[]}];
  if (projects.value !== id || number !== loadNumber) return;
  role = team.role;
  el("delete-project").hidden = role !== "owner";
  members = team.members;
  el("new-category").disabled = role !== "owner";
  el("invite").hidden = role !== "owner";
  el("account").textContent = user.login + (role ? " · " + (role === "owner" ? "Владелец" : "Исполнитель") : "");
  tasks = rows;
  if (editing && el("task-dialog").open && !tasks.some(task => task.id === editing)) {
    el("task-dialog").close();
    el("message").textContent = "Задача удалена.";
  }
  options(taskForm.elements.category, categories);
  el("new-task").disabled = !id;
  for (const key of filters) {
    const values = key === "category" ? categories :
      key === "priority" ? priorities : [...new Set(tasks.map(task => task[key]).filter(Boolean))].sort();
    options(el(key + "-filter"), values, true);
  }
  drawBoard();
}

function openTask(task) {
  editing = task?.id ?? null;
  el("dates").textContent = task ? "Создана: " + formatDate(task.created_at) +
    (task.assignee ? "\nНазначена исполнителю: " + formatDate(task.assigned_at) : "") : "";
  el("discussion").hidden = !task;
  el("comment-form").reset();
  if (task) loadComments(commentsPath()).catch(report);
  const fields = task || {title:"", category:"Общее", assignee:"", priority:"Средняя", status:"Новая", due_date:""};
  for (const key of ["title","category","priority","status","due_date"]) {
    taskForm.elements[key].value = fields[key] || "";
  }
  const allowed = !task || role === "owner" || task.assignee_id === user.id;
  el("delete-task").hidden = !task || role !== "owner";
  el("complete-task").hidden = !task || !allowed || task.status === "Готово";
  const picker = taskForm.elements.assignee_id;
  picker.replaceChildren(new Option(task?.assignee && !task.assignee_id ? task.assignee + " (старое назначение)" : "Без исполнителя", ""));
  for (const person of members) picker.add(new Option(person.login, person.id));
  picker.value = task ? task.assignee_id ?? "" : role === "owner" ? "" : user.id;
  for (const field of taskForm.querySelectorAll("input,select")) field.disabled = !allowed;
  picker.disabled = role !== "owner";
  taskForm.querySelector(".primary").hidden = !allowed;
  el("comment-form").hidden = !allowed;
  el("task-heading").textContent = !task ? "Новая задача" : allowed ? "Изменить задачу" : "Просмотр задачи";
  el("task-dialog").showModal();
}

async function saveForm(event, save) {
  event.preventDefault();
  const form = event.target;
  const submit = event.submitter || form.querySelector(".primary");
  submit.disabled = true;
  try { await save(Object.fromEntries(new FormData(form))); }
  catch (error) { report(error); }
  finally { submit.disabled = false; }
}

function formatDate(value) {
  return value ? new Date(value).toLocaleString("ru-RU", {dateStyle:"short", timeStyle:"short"}) : "дата неизвестна";
}

function commentsPath() {
  return "/projects/" + projects.value + "/tasks/" + editing + "/comments";
}

async function loadComments(path) {
  const list = el("comments");
  list.textContent = "Загрузка…";
  const comments = await request(path);
  if (path !== commentsPath()) return;
  list.textContent = comments.length ? "" : "Пока нет комментариев";
  for (const comment of comments) {
    const time = document.createElement("small");
    time.textContent = formatDate(comment.created_at);
    const message = document.createElement("p");
    message.textContent = comment.body;
    list.append(time, message);
  }
}

el("comment-form").onsubmit = event => saveForm(event, async data => {
  const path = commentsPath();
  await request(path, "POST", data);
  if (path !== commentsPath()) return;
  el("comment-form").reset();
  await loadComments(path);
});

taskForm.onsubmit = event => saveForm(event, async data => {
  if (editing && role !== "owner" && tasks.find(t => t.id === editing)?.assignee_id !== user.id) return;
  if ("assignee_id" in data) data.assignee_id = data.assignee_id ? Number(data.assignee_id) : null;
  data.due_date ||= null;
  const path = "/projects/" + projects.value + "/tasks";
  await request(editing ? path + "/" + editing : path, editing ? "PUT" : "POST", data);
  el("task-dialog").close();
  await loadTasks();
});
el("project-form").onsubmit = event => saveForm(event, async data => {
  const project = await request("/projects", "POST", data);
  projects.add(new Option(project.title, project.id));
  projects.value = project.id;
  el("project-dialog").close();
  el("project-form").reset();
  await loadTasks();
});
projects.onchange = () => {
  for (const key of filters) el(key + "-filter").value = "";
  loadTasks().catch(report);
};
el("new-project").onclick = () => el("project-dialog").showModal();
el("new-category").onclick = () => {
  el("category-form").reset();
  el("category-dialog").showModal();
};
el("category-form").onsubmit = event => saveForm(event, async data => {
  await request("/projects/" + projects.value + "/categories", "POST", data);
  el("category-dialog").close();
  await loadTasks();
});
el("new-task").onclick = () => openTask(null);
el("complete-task").onclick = () => {
  taskForm.elements.status.value = "Готово";
  taskForm.requestSubmit(taskForm.querySelector(".primary"));
};

function localDay(now = new Date()) {
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return now.getFullYear() + "-" + month + "-" + day;
}

function isOverdue(task, today) {
  return Boolean(task.due_date && task.due_date < today && task.status !== "Готово");
}

let lastDay = localDay();
function refreshDate() {
  const today = localDay();
  if (today !== lastDay) { lastDay = today; drawBoard(); }
}
setInterval(refreshDate, 1000);
document.addEventListener("visibilitychange", refreshDate);

function confirmDeletion(task) {
  const id = projects.value;
  const path = "/projects/" + id + (task ? "/tasks/" + task.id : "");
  const name = task ? task.title : projects.selectedOptions[0].text;
  el("delete-title").textContent = "Удалить «" + name + "»?";
  el("delete-detail").textContent = task ? "Будут удалены задача и её комментарии." :
    "Будут удалены проект, его задачи, категории и комментарии.";
  const confirm = el("confirm-delete");
  confirm.onclick = async () => {
    confirm.disabled = true;
    try {
      await request(path, "DELETE");
      el("delete-dialog").close();
      if (!task) { location.reload(); return; }
      el("task-dialog").close();
      await loadTasks();
    } catch (error) { report(error); }
    finally { confirm.disabled = false; }
  };
  el("delete-dialog").showModal();
}
el("delete-project").onclick = () => confirmDeletion(null);
el("delete-task").onclick = () => {
  const task = tasks.find(item => item.id === editing);
  if (task) confirmDeletion(task);
};
for (const cancel of document.querySelectorAll(".cancel")) cancel.onclick = () => cancel.closest("dialog").close();
for (const key of filters) el(key + "-filter").onchange = drawBoard;
options(taskForm.elements.priority, priorities);
options(taskForm.elements.status, statuses);
el("invite").onclick = () => el("member-dialog").showModal();
el("member-form").onsubmit = event => saveForm(event, async data => {
  await request("/projects/" + projects.value + "/members", "POST", data);
  el("member-dialog").close();
  el("member-form").reset();
  await loadTasks();
});
el("logout").onclick = async () => {
  try { await request("/auth/logout", "POST"); location.reload(); } catch(error) { report(error); }
};
el("auth-form").onsubmit = async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    if (event.submitter?.value === "register") await request("/auth/register", "POST", data);
    await request("/auth/login", "POST", data);
    location.reload();
  } catch(error) { el("auth-error").textContent = error.message; }
};
const noticeKinds = {assigned: "Вам назначили задачу", due: "Приближается срок", overdue: "Задача просрочена"};
let noticeRequest = 0;
let displayedNotices = "";

async function loadNotices() {
  const number = ++noticeRequest;
  const rows = await request("/notifications");
  if (number !== noticeRequest) return;
  const unread = rows.filter(row => !row.is_read).length;
  el("notices-button").textContent = unread ? "Уведомления · " + unread : "Уведомления";
  const snapshot = JSON.stringify(rows);
  if (snapshot === displayedNotices) return;
  displayedNotices = snapshot;
  const list = el("notices-list");
  list.textContent = rows.length ? "" : "Пока нет уведомлений";
  for (const row of rows) {
    const item = document.createElement("section");
    const heading = document.createElement("strong");
    heading.textContent = noticeKinds[row.kind];
    const text = document.createElement("p");
    text.textContent = row.project + " · " + row.title;
    const detail = document.createElement("small");
    detail.textContent = row.kind === "assigned" ? formatDate(row.created_at) : "Срок: " + row.due_date;
    item.append(heading, text, detail);
    if (!row.is_read) {
      const read = document.createElement("button");
      read.textContent = "Прочитано";
      read.onclick = async () => {
        try { await request("/notifications/" + row.id + "/read", "POST"); await loadNotices(); }
        catch (error) { report(error); }
      };
      item.append(document.createElement("br"), read);
    }
    list.append(item);
  }
}

el("notices-button").onclick = () => {
  el("notices-dialog").showModal();
  loadNotices().catch(report);
};

async function start() {
  const response = await fetch("/auth/me");
  if (response.status === 401) { el("auth").hidden = false; return; }
  el("workspace").hidden = false;
  if (!response.ok) throw new Error("Не удалось проверить вход");
  user = await response.json();
  await loadNotices();
  setInterval(() => { if (!document.hidden) loadNotices().catch(console.error); }, 10000);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) loadNotices().catch(console.error);
  });
  for (const project of await request("/projects")) projects.add(new Option(project.title, project.id));
  await loadTasks();
}
start().catch(report);

