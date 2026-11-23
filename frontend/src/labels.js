export const STATUSES = [
  ["NEW", "Новая"],
  ["IN_PROGRESS", "В работе"],
  ["REVIEW", "На проверке"],
  ["DONE", "Готово"],
];
export const STATUS_LABEL = Object.fromEntries(STATUSES);
export const PRIORITIES = [[1, "Низкий"], [2, "Средний"], [3, "Высокий"]];
export const PRIORITY_LABEL = Object.fromEntries(PRIORITIES);
export const ROLES = [["OWNER", "Владелец"], ["MEMBER", "Участник"], ["VIEWER", "Наблюдатель"]];
export const ROLE_LABEL = Object.fromEntries(ROLES);

export const NOTE_TEXT = {
  TASK_ASSIGNED: "Вам назначена задача",
  STATUS_CHANGED: "Изменён статус задачи",
  TASK_UPDATED: "Задача изменена",
  COMMENT_ADDED: "Новый комментарий к задаче",
  DUE_SOON: "Скоро срок выполнения задачи",
  OVERDUE: "Срок задачи истёк",
};
