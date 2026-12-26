@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 py -3.12 -m venv .venv || goto fail
 .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
)
set PORT=8000
.venv\Scripts\python.exe -m alembic upgrade head || goto fail
echo Open http://127.0.0.1:8000 after startup
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
:fail
pause