"""EMURegAI REST API (FastAPI).

Wraps the teammate's RAG prototype in ../rag without modifying it: emu_rag.py is
the retrieval/answer core and gui.py's helper functions hold the request rules.
The /api/ask flow mirrors gui.py's do_POST so both servers behave the same.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import requests
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

BACKEND_DIR = Path(__file__).resolve().parent.parent
RAG_DIR = Path(os.environ.get("EMU_RAG_DIR", BACKEND_DIR.parent / "rag")).resolve()
KB_DIR = Path(os.environ.get("EMU_KB_DIR", RAG_DIR / "kb")).resolve()
DEFAULT_MODEL = os.environ.get("EMU_LLM", "qwen3:4b-instruct")
ALLOWED_MODELS = {
    model.strip()
    for model in os.environ.get("EMU_ALLOWED_MODELS", DEFAULT_MODEL).split(",")
    if model.strip()
} or {DEFAULT_MODEL}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
LOCAL_ORIGIN_PORTS = {5173, 8000}

# The prototype is a folder of plain modules, not an installed package.
sys.path.insert(0, str(RAG_DIR))
import emu_rag  # noqa: E402
import gui as prototype  # noqa: E402

SOCIAL_REPLIES = {
    "GREETING": "Hello! How can I help with EMU student regulations?",
    "INTRODUCTION": "Nice to meet you. What would you like to know about EMU student regulations?",
    "THANKS": "You're welcome. Let me know if you need another regulation or clarification.",
    "FAREWELL": "Goodbye! You can return to this chat whenever you need help with student regulations.",
}

# The portal always sends the programme and department, so a clarification
# request must not ask for them again (gui.py does this only after retrieval).
CLARIFY_MESSAGE = ("Please clarify which rule you need and provide your entry year if relevant. "
                   "Your selected programme and department are already included.")

# One question at a time, as in the prototype: the local models serve one request well.
query_lock = threading.Lock()

# The FastAPI and prototype endpoints use the same request size limit.
MAX_ASK_BYTES = 64000


def local_request_allowed(request: Request) -> bool:
    """Keep browser authority on loopback, including through the Vite proxy."""
    try:
        host = urlsplit("//" + request.headers.get("host", ""))
        if (host.hostname not in LOCAL_HOSTS or host.port not in LOCAL_ORIGIN_PORTS
                or host.username or host.password):
            return False
        origin = request.headers.get("origin")
        if not origin:
            return True
        parsed = urlsplit(origin)
        return (parsed.scheme == "http" and parsed.hostname in LOCAL_HOSTS
                and parsed.port in LOCAL_ORIGIN_PORTS
                and not parsed.username and not parsed.password
                and not parsed.path and not parsed.query and not parsed.fragment)
    except ValueError:
        return False


def with_clarify_message(result: dict) -> dict:
    if result.get("status") == "AMBIGUOUS":
        result["message"] = CLARIFY_MESSAGE
    return result


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Load the models in the background so the first question is not slow.
    threading.Thread(target=lambda: print(emu_rag.warm_up(DEFAULT_MODEL, KB_DIR), flush=True),
                     daemon=True).start()
    yield


app = FastAPI(
    title="EMURegAI API",
    version="0.1.0",
    description="Question answering over official EMU student regulations.",
    lifespan=lifespan,
)


@app.middleware("http")
async def ask_request_limits(request: Request, call_next):
    """Reject non-JSON (415) and empty or oversized (413) questions before parsing, as gui.py does."""
    if not local_request_allowed(request):
        return JSONResponse({"message": "Only local browser requests are accepted."}, status_code=403)
    if request.method == "POST" and request.url.path == "/api/ask":
        content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            return JSONResponse({"message": "Send the question as JSON."}, status_code=415)
        length = request.headers.get("content-length", "")
        if not length.isdigit() or not 0 < int(length) <= MAX_ASK_BYTES:
            return JSONResponse({"message": "The request is empty or too large."}, status_code=413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    """Use the prototype's status codes instead of FastAPI's default 422."""
    if request.url.path == "/api/citation":
        return JSONResponse({"message": "Citation not found."}, status_code=404)
    errors = exc.errors()
    first = errors[0] if errors else {}
    field = ".".join(str(part) for part in first.get("loc", ())[1:]) or "request"
    return JSONResponse({"message": f"Invalid {field}: {first.get('msg', 'invalid value')}"}, status_code=400)


class HealthResponse(BaseModel):
    status: str


class StatusResponse(BaseModel):
    ollama_connected: bool
    default_model: str
    models: list[str]
    index_ready: bool
    passages: int
    embedding_windows: int
    reviewed_documents: int


class StudentProfile(BaseModel):
    programme: str = Field("", description="undergraduate, postgraduate, medicine or preparatory")
    department: str = ""
    entry_year: str = Field("", description="Four-digit year, optional")


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AskRequest(BaseModel):
    question: str = Field(description="The student's latest message (1-3000 characters)")
    model: str | None = Field(None, description="Ollama chat model; defaults to the server's model")
    preview: bool = Field(True, description="Allow sources that have not passed editorial review")
    threshold: float = Field(0.50, description="Minimum cosine similarity (-1 to 1)")
    profile: StudentProfile = Field(default_factory=StudentProfile)
    history: list[ChatMessage] = Field(default_factory=list, description="At most 10 recent messages")
    debug: bool = False


# Documentation only (OpenAPI / Swagger): a real response, with whitespace tidied.
ASK_RESPONSES = {
    200: {
        "description": "Quoted sources (SEARCH_PREVIEW or ANSWER), a refusal (OUT_OF_SCOPE, NO_EVIDENCE, "
                       "AMBIGUOUS, UNVERIFIED_SOURCES, UNSUPPORTED_LANGUAGE), CONVERSATION or PROFILE_REQUIRED.",
        "content": {"application/json": {"example": {
            "status": "SEARCH_PREVIEW",
            "message": "Search preview only. These are retrieved source passages, not a verified answer. "
                       "Check their currency and applicability before use. "
                       "Similarity scores are not confidence probabilities.",
            "results": [{
                "quote": "Students are required to attend the registered courses, laboratory, studio, tutorial, "
                         "practice, other academic studies and examinations required by the related course "
                         "instructor. Student attendance is monitored and assessed by the course instructor. "
                         "A student who fails to meet the requirements of a course or who is absent more than "
                         "the limit specified by the Faculty or School is considered to be unsuccessful in "
                         "that course.",
                "excerpts": ["Students are required to attend the registered courses, laboratory, studio, "
                             "tutorial, practice, other academic studies and examinations required by the "
                             "related course instructor."],
                "document_title": "Regulations for Education, Examination and Success",
                "source_url": "https://mevzuat.emu.edu.tr/5-1-0-Regulation-Education_Examination_Success.htm",
                "source_heading": "Attendance Requirements · Article 12",
                "source_article": "12",
                "source_clause": "",
                "unit_id": "6e4876de51c8c1f7:article:12-1:segment:0",
                "source_verified": False,
                "cosine_similarity": 0.65,
                "raw_sha256": "8878ba73880896ee273914bac581bcc335c56784cf8cdc19fcdbb06ab40fe299",
                "html_table_row_zero_based": 13,
                "html_table_cell_zero_based": 2,
            }],
            "resolved_question": "What are the attendance requirements for undergraduate courses at EMU?",
            "timings": {"understand": 1.88, "search": 0.22, "select": 1.82, "total": 4.33},
        }}},
    },
    400: {"description": "Invalid question, profile or history",
          "content": {"application/json": {"example": {
              "message": "Enter a question between 1 and 3,000 characters."}}}},
    413: {"description": "Empty request or body larger than 64 KB",
          "content": {"application/json": {"example": {
              "message": "The request is empty or too large."}}}},
    415: {"description": "Content type is not application/json",
          "content": {"application/json": {"example": {
              "message": "Send the question as JSON."}}}},
    429: {"description": "Another question is being processed",
          "content": {"application/json": {"example": {
              "message": "Another question is being processed. Please wait and try again."}}}},
    503: {"description": "Ollama or the knowledge base is unavailable; the API never falls back to model memory",
          "content": {"application/json": {"example": {
              "status": "SERVICE_UNAVAILABLE",
              "message": "The regulation search service is currently unavailable. "
                         "Please try again later or contact your academic advisor.",
              "citations": [],
              "diagnostic": "Ollama error: connection refused"}}}},
}


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    """Liveness check that does not touch Ollama or the knowledge base."""
    return HealthResponse(status="ok")


@app.get("/api/status", response_model=StatusResponse, tags=["system"])
def status() -> StatusResponse:
    """Ollama connection, installed chat models and knowledge-base size."""
    return StatusResponse(**prototype.knowledge_status(KB_DIR, DEFAULT_MODEL))


@app.post("/api/ask", tags=["chat"], responses=ASK_RESPONSES)
def ask(request: AskRequest):
    """Answer a regulation question with quotations from the official sources."""
    payload = request.model_dump(exclude_none=True)
    try:
        question, model, preview, threshold = prototype.validate_question(payload, DEFAULT_MODEL)
        profile, history = prototype.validate_context(payload)
    except (ValueError, TypeError) as error:
        return JSONResponse({"message": str(error)}, status_code=400)
    if model not in ALLOWED_MODELS:
        return JSONResponse({"message": "Choose an allowed model."}, status_code=400)
    if not query_lock.acquire(blocking=False):
        return JSONResponse({"message": "Another question is being processed. Please wait and try again."},
                            status_code=429)
    try:
        if not profile.get("programme") or not profile.get("department"):
            return {"status": "PROFILE_REQUIRED", "citations": [], "message":
                    "Please set your programme and department so I can find the regulations relevant to you."}
        started = time.perf_counter()
        understanding = emu_rag.reconsider_scope(
            KB_DIR, question, prototype.understand_message(question, model, profile, history), profile)
        timings = {"understand": round(time.perf_counter() - started, 2)}
        intent = understanding["intent"]
        if intent in SOCIAL_REPLIES:
            return {"status": "CONVERSATION", "message": SOCIAL_REPLIES[intent], "citations": []}
        if intent not in ("IN_SCOPE", "FOLLOW_UP"):
            return with_clarify_message(emu_rag.refusal(intent))
        result = emu_rag.ask(KB_DIR, understanding["search_question"], model, threshold,
                             preview=preview, profile=profile, retrieval_query=question,
                             understanding=understanding, timings=timings, debug=request.debug,
                             thread="\n".join(x["content"] for x in history if x["role"] == "user")[-1500:])
        result["resolved_question"] = understanding["search_question"]
        timings["total"] = round(time.perf_counter() - started, 2)
        result["timings"] = timings
        return with_clarify_message(result)
    except (requests.RequestException, ValueError, KeyError, TypeError, OSError, IndexError) as error:
        print(f"Query diagnostic: {type(error).__name__}: {error}", flush=True)
        result = emu_rag.refusal("SERVICE_UNAVAILABLE")
        result["diagnostic"] = str(error)[:600]
        return JSONResponse(result, status_code=503)
    finally:
        query_lock.release()


@app.get("/api/citation", tags=["chat"], responses={
    404: {"description": "Unknown or missing unit_id",
          "content": {"application/json": {"example": {"message": "Citation not found."}}}},
    409: {"description": "The stored quote or original page failed its SHA-256 check",
          "content": {"application/json": {"example": {
              "message": "Original source context could not be verified."}}}},
})
def citation(unit_id: str = Query(min_length=1, max_length=250)):
    """Full source context (heading, article, clause) for a cited passage."""
    try:
        return prototype.citation_context(KB_DIR, unit_id)
    except KeyError:
        return JSONResponse({"message": "Citation not found."}, status_code=404)
    except (ValueError, OSError, IndexError, TypeError):
        return JSONResponse({"message": "Original source context could not be verified."}, status_code=409)


def openapi_schema():
    """OpenAPI without FastAPI's generic 422 entries: these endpoints answer 400 / 404 instead."""
    if app.openapi_schema is None:
        schema = get_openapi(title=app.title, version=app.version,
                             description=app.description, routes=app.routes)
        for path in ("/api/ask", "/api/citation"):
            for operation in schema["paths"].get(path, {}).values():
                operation.get("responses", {}).pop("422", None)
        app.openapi_schema = schema
    return app.openapi_schema


app.openapi = openapi_schema
