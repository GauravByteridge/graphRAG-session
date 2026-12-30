@echo off
rem ---------------------------------------------------------------------------
rem  GraphRAG workshop launcher (Windows)
rem  Double-click, or run from a terminal. First run sets everything up.
rem  Opens the control panel at http://127.0.0.1:8090, where you can
rem  edit .env, start/stop the backend and frontend, and run tasks.
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"
title GraphRAG workshop control panel

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python was not found on PATH. Install Python 3.10+ from https://www.python.org/
  goto :fail
)

if not exist ".venv\Scripts\python.exe" (
  echo [setup] Creating virtual environment .venv ...
  python -m venv .venv || goto :fail
)

.venv\Scripts\python.exe -c "import fastapi, uvicorn, strands, neo4j, groq, dotenv" >nul 2>nul
if errorlevel 1 (
  echo [setup] Installing Python packages. This can take a few minutes the first time ...
  .venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt || goto :fail
)

if not exist ".env" (
  echo [setup] Creating .env from .env.example. Fill it in from the control panel.
  copy /y ".env.example" ".env" >nul
)

where npm >nul 2>nul
if errorlevel 1 (
  echo [warn] Node.js/npm not found: the React frontend will not be available.
  echo        The terminal app still works: .venv\Scripts\python.exe app.py
) else (
  if not exist "frontend\node_modules" (
    echo [setup] Installing frontend packages ...
    pushd frontend
    call npm install --no-fund --no-audit
    popd
  )
)

echo.
echo  Control panel: http://127.0.0.1:8090
echo  Close this window or press Ctrl+C to stop the panel and everything it started.
echo.
.venv\Scripts\python.exe -m devops.panel %*
goto :eof

:fail
echo.
echo Setup failed. See the messages above.
pause
exit /b 1
