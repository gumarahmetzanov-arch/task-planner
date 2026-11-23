# Сервис для совместного планирования задач

Реализация по аналитике и UML-диаграммам (классов, вариантов использования, компонентов, развёртывания).

## Состав

    backend/    FastAPI, SQLAlchemy, PostgreSQL, WebSocket
    frontend/   React SPA (Vite), раздаётся через Nginx
    docker-compose.yml

## Запуск (Docker)

    docker compose up --build

Интерфейс: http://localhost:8080.

## Запуск без Docker

Backend (по умолчанию SQLite, PostgreSQL задаётся через DATABASE_URL):

    cd backend
    pip install -r requirements.txt
    uvicorn app.main:app --reload

Frontend:

    cd frontend
    npm install
    npm run dev

Откройте http://localhost:5173.

## Тесты

    cd backend
    pytest

## Соответствие диаграммам

Классы: User, Project, ProjectMember (роли OWNER, MEMBER, VIEWER), Task (статусы NEW, IN_PROGRESS, REVIEW, DONE), Comment, Attachment, Notification — `backend/app/models.py`.

Компоненты серверной части:

    Модуль аутентификации          app/routers/auth.py
    Модуль проектов и участников   app/routers/projects.py
    Модуль задач                   app/routers/tasks.py
    Модуль комментариев и вложений app/routers/tasks.py
    Модуль статистики              app/routers/projects.py (GET /projects/{id}/stats)
    Модуль уведомлений             app/notifications.py, app/routers/notifications.py
    Контроль прав доступа          app/access.py
    WebSocket-шлюз                 app/realtime.py, /ws
    Слой доступа к данным (ORM)    app/models.py, app/database.py
    Файловое хранилище             UPLOAD_DIR (том uploads)

Клиентская часть: интерфейс (доска, список, календарь), хранилище состояния (`src/store.jsx`), REST-клиент (`src/api.js`), WebSocket-клиент (`src/ws.js`).

## База данных

СУБД: PostgreSQL 16 (в Docker). При локальном запуске без Docker используется SQLite, строка подключения задаётся в DATABASE_URL.
Полный DDL: `db/schema.sql`.

    users            пользователи (email, хеш пароля, имя)
    projects         проекты
    project_members  участники проекта и их роль (OWNER, MEMBER, VIEWER)
    categories       категории задач проекта (название, цвет)
    tasks            задачи (статус, приоритет 1-3, срок, категория, исполнитель, автор, версия, дата создания)
    comments         комментарии к задачам
    attachments      вложения (имя файла, путь в хранилище)
    notifications    уведомления пользователям (тип, прочитано)

Связи: проект 1—* участников, задач и категорий; задача 1—* комментариев, вложений и уведомлений; задача *—0..1 исполнитель (users).

## Права ролей

- Владелец: создание проекта, управление участниками, ролями и категориями, статистика, видит все задачи проекта.
- Участник: создание и изменение задач, смена статуса, комментарии, вложения, перенос задачи в другой свой проект.
- Наблюдатель: просмотр своих задач и уведомлений.

Конфиденциальность: участник и наблюдатель видят только свои задачи (назначенные им или созданные ими). Чужие задачи недоступны ни в списках, ни по прямому запросу, ни в уведомлениях.

## Список задач

Серверная пагинация (page, page_size), поиск (q), фильтры по статусу, приоритету, категории, исполнителю, сроку и просрочке. Сортировка: сначала высокий приоритет, затем ближайший срок. Срок новой задачи по умолчанию — сегодняшняя дата, дата создания проставляется автоматически.

Представления: доска, список (с пагинацией), календарь, диаграмма Ганта.

## Нефункциональные требования

- Пароли хранятся в виде PBKDF2-хеша.
- Конфликты при одновременном редактировании: у задачи есть номер версии, при несовпадении сервер возвращает 409.
- Уведомления о сроках: фоновая проверка раз в час (DEADLINE_CHECK_SECONDS).
- Интерфейс адаптивный.

Переменные окружения backend: DATABASE_URL, SECRET_KEY, UPLOAD_DIR, MAX_UPLOAD_MB, DEADLINE_CHECK_SECONDS.
