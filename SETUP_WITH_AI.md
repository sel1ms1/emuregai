# EMURegAI: setup instructions for an AI coding assistant

> **Türkçe not:** Bu dosyayı bir yapay zekâ asistanına (Claude Code vb.) verin ve
> "SETUP_WITH_AI.md dosyasını oku ve kurulumu yap" deyin. Asistan Node.js veya
> Ollama kurarken Windows yönetici izni (UAC) penceresi çıkarsa **Evet**'e tıklayın.

You are setting up this project on a Windows 10/11 computer. Follow the steps in
order, run the checks, and report what passed or failed. Use PowerShell.
These commands were verified on Windows 11 on 2026-11-23.

## Project layout

| Folder | What it is |
| --- | --- |
| `rag/` | RAG prototype by a teammate: `emu_rag.py` (core), `gui.py` + `gui.html` (prototype UI), `kb/` (ready search index) |
| `emu_data/raw/` | Original regulation pages; must stay next to `rag/` |
| `backend/` | FastAPI REST API that imports `rag/emu_rag.py` and `rag/gui.py` |
| `frontend/` | React + TypeScript + Vite portal with the Regulation Assistant |
| `docs/` | Development notes and the PPM change log |
| `start-demo.bat` | Starts everything and opens the browser |

## Rules

- Do not edit files in `rag/` or `emu_data/`.
- Do not create `rag/kb/review.json` and do not run `emu_rag.py prepare`. Run
  `emu_rag.py index` only if step 3 says so.
- Python environments (`.venv`) and `node_modules` are not in the ZIP; create them as below.
- Commands that install software system-wide need the user's approval (a UAC prompt may appear).

## 1. Check the prerequisites

```powershell
py --list
node --version
ollama --version
```

Install whatever is missing:

```powershell
winget install --id Python.Python.3.14 --exact --scope user --accept-source-agreements --accept-package-agreements
winget install --id OpenJS.NodeJS.LTS --exact --accept-source-agreements --accept-package-agreements
winget install --id Ollama.Ollama --exact --accept-source-agreements --accept-package-agreements
```

After installing, refresh PATH in the current PowerShell session:

```powershell
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
```

`py -3.14 --version` must print Python 3.14.x (64-bit).

## 2. Start Ollama and download the models (about 3.1 GB)

Start the Ollama app (`"$env:LOCALAPPDATA\Programs\Ollama\ollama app.exe"`) if
`Invoke-RestMethod http://127.0.0.1:11434/api/tags` fails, then:

```powershell
ollama pull qwen3:4b-instruct
ollama pull qwen3-embedding:0.6b
ollama list
```

Both exact names must appear. `qwen3:4b` is a different model.

## 3. Check the embedding index matches the model

```powershell
(Invoke-RestMethod http://127.0.0.1:11434/api/tags).models | Where-Object name -eq 'qwen3-embedding:0.6b' | Select-Object -ExpandProperty digest
(Get-Content rag\kb\index.json | ConvertFrom-Json).digest
```

If the two digests are equal, skip to step 4. If they differ, rebuild the index
once after step 4: `cd rag`, then
`.\.venv\Scripts\python.exe emu_rag.py index --kb kb --embedding qwen3-embedding:0.6b`.

## 4. Create the environments

Run from the project root (the folder containing this file):

```powershell
cd rag
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..\backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
cd ..\frontend
npm ci
cd ..
```

## 5. Verify (all should pass)

```powershell
cd rag
.\.venv\Scripts\python.exe -m unittest discover -p "test_*.py"
Get-ChildItem test_*.cjs | ForEach-Object { node $_.FullName }
cd ..\backend
.\.venv\Scripts\python.exe -m pytest
cd ..\frontend
npm run lint
npm run build
npm test
cd ..
```

Then check the live system with the real models (Ollama running):

```powershell
cd backend
Start-Process .\.venv\Scripts\python.exe -ArgumentList "-m","uvicorn","app.main:app","--port","8000" -WindowStyle Hidden -PassThru
Start-Sleep 5
Invoke-RestMethod http://127.0.0.1:8000/api/status
$body = @{ question = "Do I have to attend all of my classes?"; profile = @{ programme = "undergraduate"; department = "Computer Engineering" } } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/ask -Body $body -ContentType "application/json" -TimeoutSec 300
cd ..
```

Expected: `/api/status` shows `ollama_connected: True`, `index_ready: True` and
1334 passages; `/api/ask` returns status `SEARCH_PREVIEW` with a passage from
"Regulations for Education, Examination and Success" (Article 12). The first
answer can take 10-20 seconds while the models load. Stop that uvicorn process
afterwards (`Stop-Process -Id <pid>`).

## 6. Start the demo

Double-click `start-demo.bat` (or run it). It starts Ollama if needed, the backend
(port 8000), the frontend (port 5173) and the prototype (port 8765) in separate
windows, then opens:

- http://localhost:5173 — student portal with the Regulation Assistant
- http://127.0.0.1:8765 — the teammate's prototype UI
- http://127.0.0.1:8000/docs — Swagger / OpenAPI documentation of the API

Close the opened windows to stop the servers. Docker is not needed for the demo.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `py -3.14` not found | Install Python 3.14 (step 1) and open a new PowerShell |
| `node` / `npm` not found | Refresh PATH (step 1) or open a new PowerShell |
| `ollama_connected: False` or `SERVICE_UNAVAILABLE` | Start the Ollama app; check both models with `ollama list` |
| "Embedding model changed; rebuild index" | Rebuild the index (step 3) |
| Port already in use | Close the old server windows, or find the process with `Get-NetTCPConnection -LocalPort 8000` |
| Portal shows "Is the backend running on port 8000?" | The backend window is closed or crashed; read its error and restart `start-demo.bat` |
