@echo off
echo Starting Real Estate Monitor...
echo.

REM Start the Python backend in a new window
start "Backend - Real Estate Monitor" cmd /k "cd /d %~dp0backend && .venv\Scripts\activate && uvicorn main:app --reload --port 8000"

REM Wait a moment for the backend to initialize
timeout /t 3 /nobreak >nul

REM Start the React frontend in a new window
start "Frontend - Real Estate Monitor" cmd /k "cd /d %~dp0frontend && npm run dev"

echo Both servers are starting...
echo   Backend API:  http://localhost:8000
echo   Frontend UI:  http://localhost:5173
echo   API Docs:     http://localhost:8000/docs
echo.
echo Close this window at any time. The servers run in their own windows.
pause
