@echo off
REM Start the Sefaria Workbench: FastAPI backend + Vite frontend, then open browser.
REM Closing this window stops both servers.

cd /d "%~dp0"

echo [1/3] Starting backend on http://127.0.0.1:8011 ...
start "Sefaria Workbench Codex - Backend" cmd /k python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011

echo [2/3] Starting frontend on http://127.0.0.1:5177 ...
start "Sefaria Workbench Codex - Frontend" cmd /k "cd frontend && npm run dev"

echo [3/3] Waiting 6 seconds for both servers to come up...
timeout /t 6 /nobreak >nul

echo Opening browser...
start "" "http://127.0.0.1:5177"

echo.
echo Two terminal windows opened (backend + frontend). Close them to stop the app.
pause
