"""Local browser interface for the existing EMU regulation search prototype."""
from __future__ import annotations

import argparse
import hashlib
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import re
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit, parse_qs
import webbrowser

import requests
import emu_rag


def validate_question(payload, default_model):
    if not isinstance(payload, dict):
        raise ValueError("The request must be a JSON object.")
    question = payload.get("question", "")
    if not isinstance(question, str) or not question.strip() or len(question) > 3000:
        raise ValueError("Enter a question between 1 and 3,000 characters.")
    model = payload.get("model", default_model)
    if not isinstance(model, str) or not model.strip() or len(model) > 160:
        raise ValueError("Choose a valid installed model.")
    preview = payload.get("preview", True)
    if type(preview) is not bool:
        raise ValueError("Preview must be true or false.")
    threshold = payload.get("threshold", 0.50)
    if type(threshold) not in (int, float) or not math.isfinite(threshold) or not -1 <= threshold <= 1:
        raise ValueError("Minimum similarity must be a number between -1 and 1.")
    return question.strip(), model.strip(), preview, float(threshold)


def knowledge_status(kb, default_model):
    status = {
        "ollama_connected": False, "default_model": default_model,
        "models": [], "index_ready": False, "passages": 0,
        "embedding_windows": 0, "reviewed_documents": 0,
    }
    try:
        response = requests.get(emu_rag.OLLAMA + "/api/tags", timeout=4)
        response.raise_for_status()
        names = [item["name"] for item in response.json().get("models", [])]
        status["models"] = [n for n in names if not any(
            word in n.lower() for word in ("embed", "bge-", "mxbai-"))]
        status["ollama_connected"] = True
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    try:
        meta = emu_rag.json_read(kb / "index.json")
        units = emu_rag.read_jsonl_bytes((kb / "units.jsonl").read_bytes())
        registry = emu_rag.json_read(kb / "review.json") if (kb / "review.json").exists() else {}
        status.update(
            index_ready=(kb / "vectors.npy").is_file() and (kb / "windows.json").is_file(),
            passages=len(units), embedding_windows=meta["window_count"],
            reviewed_documents=len({u["document_id"] for u in units if emu_rag.reviewed(u, registry)}),
        )
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return status


def citation_context(kb, identity):
    """Recover indexed source context without accepting a file path from the browser."""
    blob = (kb / "units.jsonl").read_bytes()
    if hashlib.sha256(blob).hexdigest() != emu_rag.json_read(kb / "index.json")["units_sha256"]:
        raise ValueError("Source index integrity mismatch")
    unit = next((u for u in emu_rag.read_jsonl_bytes(blob) if u["id"] == identity), None)
    if unit is None:
        raise KeyError("Citation not found")
    if hashlib.sha256(unit["quote"].encode()).hexdigest() != unit["quote_sha256"]:
        raise ValueError("Quotation integrity mismatch")
    result = {"quote": unit["quote"], "source_heading": "", "unit_id": identity}
    filename = unit["raw_file"]
    if Path(filename).name != filename:
        raise ValueError("Invalid source file")
    raw_path = kb.parent.parent / "emu_data" / "raw" / filename
    if raw_path.exists():
        raw = raw_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != unit["raw_sha256"]:
            raise ValueError("Original source integrity mismatch")
        context = emu_rag.indexed_source_context(kb, unit)
        result.update({key: context.get(key, "") for key in
                       ("source_heading", "source_article", "source_clause")})
    return result


def validate_context(payload):
    profile = payload.get("profile", {})
    if not isinstance(profile, dict):
        raise ValueError("Student profile must be an object.")
    cleaned = {}
    for key, limit in (("programme", 30), ("department", 120), ("entry_year", 4)):
        value = profile.get(key, "")
        if not isinstance(value, str) or len(value) > limit:
            raise ValueError("Invalid student profile field: " + key)
        cleaned[key] = value.strip()
    if cleaned["programme"] not in ("", "undergraduate", "postgraduate", "medicine", "preparatory"):
        raise ValueError("Choose a supported programme level.")
    if cleaned["entry_year"] and not re.fullmatch(r"(?:19|20)\d{2}", cleaned["entry_year"]):
        raise ValueError("Enter a four-digit entry year.")
    history = payload.get("history", [])
    if not isinstance(history, list) or len(history) > 10:
        raise ValueError("Send at most 10 recent messages.")
    for item in history:
        if (not isinstance(item, dict) or item.get("role") not in ("user", "assistant")
                or not isinstance(item.get("content"), str) or len(item["content"]) > 3000):
            raise ValueError("Invalid conversation history.")
    return cleaned, [{"role": x["role"], "content": x["content"]} for x in history]


def understand_message(question, model, profile, history):
    """One model call: intent, self-contained search question and stated facts."""
    return emu_rag.understand(model, question, history, profile)


class GuiServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, kb, model):
        self.kb = Path(kb).resolve()
        self.model = model
        self.query_lock = threading.Lock()
        self.page = Path(__file__).with_name("gui.html").read_bytes()
        super().__init__(address, GuiHandler)


class GuiHandler(BaseHTTPRequestHandler):
    server: GuiServer

    def log_message(self, format, *args):
        print(f"{datetime.now().strftime('%H:%M:%S')} {format % args}", flush=True)

    def valid_local_request(self):
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origins = {f"http://{host}" for host in hosts}
        return (self.headers.get("Host") in hosts
                and (not self.headers.get("Origin") or self.headers.get("Origin") in origins))

    def respond(self, status, data, content_type="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        try:
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            # The browser closed the request first (page reloaded, tab closed, or
            # Windows WinError 10053). Nothing to send to; do not answer again.
            self.close_connection = True
            print(f"Client disconnected before the reply was sent ({self.path}).", flush=True)

    def do_GET(self):
        if not self.valid_local_request():
            return self.respond(403, {"message": "Only local browser requests are accepted."})
        route = urlsplit(self.path).path
        if route == "/":
            return self.respond(200, self.server.page, "text/html; charset=utf-8")
        if route == "/api/status":
            return self.respond(200, knowledge_status(self.server.kb, self.server.model))
        if route == "/api/citation":
            try:
                identity = parse_qs(urlsplit(self.path).query).get("unit_id", [""])[0]
                if not identity or len(identity) > 250:
                    raise KeyError("Citation not found")
                return self.respond(200, citation_context(self.server.kb, identity))
            except KeyError:
                return self.respond(404, {"message": "Citation not found."})
            except (ValueError, OSError, IndexError, TypeError):
                return self.respond(409, {"message": "Original source context could not be verified."})
        if route == "/favicon.ico":
            return self.respond(204, b"", "image/x-icon")
        return self.respond(404, {"message": "Page not found."})

    def do_POST(self):
        if not self.valid_local_request():
            return self.respond(403, {"message": "Only local browser requests are accepted."})
        if urlsplit(self.path).path != "/api/ask":
            return self.respond(404, {"message": "Endpoint not found."})
        if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
            return self.respond(415, {"message": "Send the question as JSON."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 64000:
                return self.respond(413, {"message": "The request is empty or too large."})
            payload = json.loads(self.rfile.read(length))
            question, model, preview, threshold = validate_question(payload, self.server.model)
            profile, history = validate_context(payload)
        except (ValueError, TypeError, UnicodeDecodeError) as error:
            return self.respond(400, {"message": str(error)})
        if not self.server.query_lock.acquire(blocking=False):
            return self.respond(429, {"message": "Another question is being processed. Please wait and try again."})
        try:
            if not profile.get("programme") or not profile.get("department"):
                return self.respond(200, {"status": "PROFILE_REQUIRED", "message":
                    "Please open Student profile and set your programme and department so I can find the regulations relevant to you.", "citations": []})
            started = time.perf_counter()
            understanding = emu_rag.reconsider_scope(
                self.server.kb, question, understand_message(question, model, profile, history), profile)
            timings = {"understand": round(time.perf_counter() - started, 2)}
            intent = understanding["intent"]
            social = {
                "GREETING": "Hello! How can I help with EMU student regulations?",
                "INTRODUCTION": "Nice to meet you. What would you like to know about EMU student regulations?",
                "THANKS": "You're welcome. Let me know if you need another regulation or clarification.",
                "FAREWELL": "Goodbye! You can return to this chat whenever you need help with student regulations.",
            }
            if intent in social:
                return self.respond(200, {"status": "CONVERSATION", "message": social[intent], "citations": []})
            if intent not in ("IN_SCOPE", "FOLLOW_UP"):
                return self.respond(200, emu_rag.refusal(intent))
            # The model already resolved follow-ups into a self-contained question;
            # the student's own wording is also searched in case rewriting lost detail.
            result = emu_rag.ask(self.server.kb, understanding["search_question"], model, threshold,
                                 preview=preview, profile=profile, retrieval_query=question,
                                 understanding=understanding, timings=timings,
                                 debug=payload.get("debug") is True,
                                 # Earlier student messages in this chat: a category named
                                 # before ("50%", "ÖSYM") still applies even when the model
                                 # treats a question like "what happens to it…" as new.
                                 thread="\n".join(x["content"] for x in history if x["role"] == "user")[-1500:])
            result["resolved_question"] = understanding["search_question"]
            print("Query timings (s): " + ", ".join(f"{k} {v}" for k, v in timings.items())
                  + f", total {round(time.perf_counter() - started, 2)}", flush=True)
            if result.get("status") == "AMBIGUOUS" and profile.get("programme"):
                result["message"] = "Please clarify which rule you need and provide your entry year if relevant. Your selected programme and department are already included."
            self.respond(200, result)
        except (requests.RequestException, ValueError, KeyError, TypeError, OSError, IndexError) as error:
            print(f"Query diagnostic: {type(error).__name__}: {error}", flush=True)
            result = emu_rag.refusal("SERVICE_UNAVAILABLE")
            result["diagnostic"] = str(error)[:600]
            self.respond(503, result)
        finally:
            self.server.query_lock.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kb", type=Path, default=Path(__file__).resolve().parent / "kb")
    parser.add_argument("--llm", default="qwen3:4b-instruct")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="Open the interface in your default browser")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535.")
    try:
        server = GuiServer(("127.0.0.1", args.port), args.kb, args.llm)
    except OSError as error:
        parser.exit(1, f"Could not start the interface: {error}\nTry a different --port, such as 8766.\n")
    url = f"http://127.0.0.1:{args.port}"
    print(f"EMU Regulation Desk: {url}\nKeep this terminal open. Press Ctrl+C to stop.\n", flush=True)
    # Load the models in the background so the first question is not slow.
    threading.Thread(target=lambda: print(emu_rag.warm_up(args.llm, args.kb), flush=True),
                     daemon=True).start()
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nInterface stopped.", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
