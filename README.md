 Сервис планирования задач

Учебный проект по программной инженерии. Интерфейс написан на HTML, CSS и JavaScript, сервер - на Python с FastAPI. SQLite хранит проекты, задачи, комментарии и аккаунты.

# Запуск в Windows

Откройте PowerShell в папке с main.py. Использовался Python 3.13.

~~~powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --port 8001 --reload
~~~

Откройте http://127.0.0.1:8001/ и зарегистрируйте аккаунт. База projects.db создаётся автоматически. Для проверки ролей зарегистрируйте второй аккаунт и добавьте его в проект по логину.
