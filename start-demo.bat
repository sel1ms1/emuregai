@echo off
setlocal
pushd "%~dp0" || goto :bad_directory

if not exist "backend\.venv\Scripts\python.exe" goto :missing
if not exist "rag\.venv\Scripts\python.exe" goto :missing
if not exist "frontend\node_modules\vite\bin\vite.js" goto :missing
where node.exe >nul 2>&1 || goto :missing
where npm.cmd >nul 2>&1 || goto :missing

curl.exe -fsS --max-time 2 http://127.0.0.1:11434/api/tags >nul 2>&1
if errorlevel 1 (
    where ollama.exe >nul 2>&1 || goto :missing
    start "EMURegAI Ollama" cmd /d /k ollama serve
)

start "EMURegAI backend - port 8000" /D "%CD%\backend" cmd /d /k .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
start "EMURegAI frontend - port 5173" /D "%CD%\frontend" cmd /d /k npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
start "Prototype - port 8765" /D "%CD%\rag" cmd /d /k .venv\Scripts\python.exe gui.py

echo Waiting for the local servers...
call :open_when_ready http://127.0.0.1:5173/api/health http://127.0.0.1:5173/ "portal and API"
call :open_when_ready http://127.0.0.1:8765/api/status http://127.0.0.1:8765/ "prototype"
if defined failed pause
popd
exit /b

:open_when_ready
for /l %%I in (1,1,30) do (
    curl.exe -fsS --max-time 2 "%~1" >nul 2>&1 && (
        start "" "%~2"
        exit /b 0
    )
    timeout /t 1 /nobreak >nul
)
echo The %~3 did not respond. Check its server window for errors.
set "failed=1"
exit /b 1

:missing
echo Missing demo dependencies. Complete the Windows setup in SETUP_WITH_AI.md first.
pause
popd
exit /b 1

:bad_directory
echo Cannot open the project folder. Extract the full archive before running this file.
pause
exit /b 1
