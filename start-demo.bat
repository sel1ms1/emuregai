@echo off
rem Starts the EMURegAI demo: Ollama, the FastAPI backend, the React frontend
rem and the teammate's prototype. Close the opened windows to stop the servers.
cd /d "%~dp0"

tasklist /FI "IMAGENAME eq ollama.exe" | find /I "ollama.exe" >nul || start "" "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe"

start "EMURegAI backend - port 8000" /D "%~dp0backend" cmd /k .venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
start "EMURegAI frontend - port 5173" /D "%~dp0frontend" cmd /k npm run dev -- --port 5173 --strictPort
rem Prototype disabled for now; remove "rem" here and on the last line to restore it.
rem start "Prototype - port 8765" /D "%~dp0rag" cmd /k .venv\Scripts\python.exe gui.py

echo Starting the servers. The browser opens in about 10 seconds.
timeout /t 10 /nobreak >nul
start "" "http://localhost:5173/#"
rem start "" http://127.0.0.1:8765/
