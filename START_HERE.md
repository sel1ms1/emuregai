# EMU Regulation Desk for Windows

This package contains the browser app, the RAG code, a ready-to-use search index, and the original EMU regulation pages used by that index.

## Install

1. Extract the whole ZIP. Keep the `rag` and `emu_data` folders next to each other so the app can verify and label original citations.
2. Install 64-bit Python 3.14 and Ollama for Windows. Open Ollama, then open PowerShell in the extracted `EMU-RAG-Windows` folder. [Python for Windows](https://www.python.org/downloads/windows/) · [Ollama for Windows](https://ollama.com/download/windows)
3. Run these commands in PowerShell. The model downloads total about 3.1 GB. [Chat model](https://ollama.com/library/qwen3:4b-instruct) · [Embedding model](https://ollama.com/library/qwen3-embedding:0.6b)

```powershell
Set-Location .\rag
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull qwen3:4b-instruct
ollama pull qwen3-embedding:0.6b
```

If PowerShell cannot find `py` but `python --version` reports Python 3.14, use `python -m venv .venv` for that step. If it cannot find `ollama`, reopen PowerShell after installing Ollama.

## Start the app

From the extracted `rag` folder, run:

```powershell
.\.venv\Scripts\python.exe gui.py --open
```

The app opens at [http://127.0.0.1:8765/](http://127.0.0.1:8765/). Keep Ollama and the PowerShell window running. If that port is occupied, add `--port 8766`. To stop the app, press **Ctrl+C** in its PowerShell window.

Set your programme and department in **Student profile**, keep **Search preview** enabled, and try “Do I have to attend labs?” The package has no approved source registry. Search Preview shows quoted passages and source links for testing, while Reviewed Sources requires an editorial review.

## Check the installation

Run the optional automated checks from `rag`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -p 'test_*.py'
```

If Node.js is installed, you can also run the browser logic checks:

```powershell
Get-ChildItem test_*.cjs | ForEach-Object { node $_.FullName }
```

The archive includes the prebuilt index for `qwen3-embedding:0.6b`, so skip preparation and indexing on first install. The original processed dataset archive is also included for maintainers who need to rebuild the index.
