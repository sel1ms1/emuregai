# Development layout

| Folder | Owner | Notes |
| --- | --- | --- |
| `rag/` | Teammate's prototype (RAG core, prototype UI `gui.py` + `gui.html`) | Do not edit here. Replace it with the next delivered version. |
| `emu_data/` | Teammate's prototype (original regulation pages) | Must stay next to `rag/` for citation checks. |
| `backend/` | Student 4 | FastAPI REST API that imports `rag/emu_rag.py` and `rag/gui.py`. |
| `frontend/` | Student 4 | React UI (student chat + admin panel). |
| `docs/` | Team | Development notes and the PPM change log. |

Keeping new work outside `rag/` and `emu_data/` means a newer prototype can be
dropped in without merging.

## First-time setup (after extracting the ZIP)

The ZIP leaves out the Python environments (`.venv`) and `node_modules`; create
them once per computer. Run in PowerShell from the extracted `EMU-RAG-Windows` folder.

1. Install 64-bit Python 3.14, Node.js LTS and Ollama, then download the models:
   `ollama pull qwen3:4b-instruct` and `ollama pull qwen3-embedding:0.6b`
2. Prototype: `cd rag`, `py -3.14 -m venv .venv`,
   `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`, `cd ..`
3. Backend: `cd backend`, `py -3.14 -m venv .venv`,
   `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`, `cd ..`
4. Frontend: `cd frontend`, `npm install`, `cd ..`
5. Double-click `start-demo.bat`.

## Daily start

Double-click `start-demo.bat` in the project root: it starts Ollama if needed,
the backend, the frontend and the prototype, then opens the browser. Or by hand:

1. Open Ollama.
2. Terminal 1: `cd backend` then `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000`
3. Terminal 2: `cd frontend` then `npm run dev`
4. Open http://127.0.0.1:5173

The prototype UI still works independently: `cd rag` then
`.\.venv\Scripts\python.exe gui.py --open` (port 8765).

## Integration contract

The React UI and the FastAPI backend keep the prototype's JSON contract
(`/api/status`, `/api/ask`, `/api/citation`), so behaviour can be compared with
`gui.py` while porting. The request rules (question length, profile values,
history limits) live in `rag/gui.py` (`validate_question`, `validate_context`).
