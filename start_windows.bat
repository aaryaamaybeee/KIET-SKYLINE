@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv || goto :fail
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt || goto :fail
start "" cmd /c "timeout /t 6 >nul & start http://localhost:8000"
python -m uvicorn app.main:app --port 8000
:fail
pause
