# EMURegAI backend (FastAPI)

REST API around the RAG prototype in `../rag`. The prototype is imported as-is:
`emu_rag.py` does retrieval and answering, and `gui.py`'s helper functions hold the
request rules. Do not edit `../rag`; replace it when a newer prototype is delivered.

## Setup (once)

```powershell
cd C:\Projects\EMU-RAG-Windows\backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

## Run

Keep Ollama running, then:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- Swagger UI (OpenAPI docs): http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/api/health
- Status (Ollama, model, knowledge base): http://127.0.0.1:8000/api/status

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `EMU_RAG_DIR` | `../rag` | Folder containing `emu_rag.py` and `gui.py` |
| `EMU_KB_DIR` | `<EMU_RAG_DIR>/kb` | Knowledge base used for answers and status |
| `EMU_LLM` | `qwen3:4b-instruct` | Default Ollama chat model |
| `EMU_ALLOWED_MODELS` | Value of `EMU_LLM` | Comma-separated Ollama chat models accepted from API requests |

## Endpoints

| Method | Path | Status |
| --- | --- | --- |
| GET | `/api/health` | Done |
| GET | `/api/status` | Done (same data as the prototype's `/api/status`) |
| POST | `/api/ask` | Done (same flow as `gui.py` `do_POST`) |
| GET | `/api/citation` | Done (same as `gui.py` `do_GET`) |

One deliberate difference from `gui.py`: every `AMBIGUOUS` reply uses the
profile-aware clarification message, because the portal always sends the
programme and department.
