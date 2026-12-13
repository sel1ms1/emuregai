# Changes from the PPM

The PPM (CMSE 405, submitted 26.10.2026) is not resubmitted. This log records
deviations from it so they can be reported in the next report. The supervisor
allowed tool changes during the project. Section numbers refer to the PPM.

Last updated: 2026-11-23

## 1. Roles

| # | PPM says | Change | Status |
| --- | --- | --- | --- |
| R1 | Student 4's role includes "authentication/security" (A.2.1 Student 4 table, B.4.1, C.2.2 organization scheme). | Authentication/security is not Student 4's responsibility; it was listed there by mistake. Note that C.2.1 already lists Kemal Yurtsever as "Security Tester". | Owner to be confirmed by the team |
| R2 | Security testing tasks T and AF and their tools (OWASP ZAP, Semgrep, Trivy, Schemathesis, k6, Microsoft Presidio) are not assigned to anyone. | Assign to the authentication/security owner. Student 4 supplies the OpenAPI schema (Schemathesis) and Docker images (Trivy). | Pending |

## 2. Tools for the backend, frontend and deployment (Student 4)

| # | PPM | Change | Reason | Status |
| --- | --- | --- | --- | --- |
| T1 | No admin-panel libraries named | Add TanStack Table and Recharts | Admin interface tables and statistics (B.2.1, applications) | Adopted |
| T2 | ESLint (B.2.1, coding standards) | Add Prettier, with eslint-config-prettier | Consistent formatting | Adopted |
| T3 | HTTPX (B.1.5) | httpx2 instead of HTTPX for API tests | Starlette's test client deprecates HTTPX in favour of httpx2 | Adopted |
| T4 | "Python unittest" (B.1.5) vs "pytest" (B.2.1, WP3) | pytest for the backend; it also runs the prototype's unittest suites | Resolves the inconsistency | Proposed, team to confirm |
| T5 | Not listed | Portal texts switch between Turkish and English with a small built-in toggle (no library); the assistant stays English. react-i18next only if many more strings or languages are needed | Depends on the language decision (I2) | Interim solution |

Unchanged and in use: FastAPI 0.165, Uvicorn 0.54, Pydantic 2.14 (Python 3.14);
React 19.3, TypeScript 6.0, Vite 8.3, React Router 8.5, Tailwind CSS 4.3,
shadcn/ui (Radix base), Vitest 5.1, React Testing Library 16. Planned as in the
PPM: Playwright, Docker Compose, nginx, GitHub Actions (Docker Desktop with WSL2
on the Windows development machine).

## 3. Prototype implementation compared with the PPM architecture (2026-11-23)

| # | PPM plan | Prototype (`rag/`) | Area | Status |
| --- | --- | --- | --- | --- |
| A1 | FastAPI REST API | Python standard-library `http.server` (`gui.py`); local requests only, one question at a time | Student 4 | Being replaced by `backend/` (FastAPI wrapping the prototype) |
| A2 | React UI | Single-file HTML/CSS/JavaScript (`gui.html`); chats stored in browser localStorage | Student 4 | Being replaced by `frontend/` (React) |
| A3 | PostgreSQL 16 + pgvector, FTS, pg_trgm | NumPy vector file (`kb/vectors.npy`), hand-written BM25 and RRF | Student 2 | Owner to decide |
| A4 | DeepEval, Promptfoo, ranx/pytrec_eval | Custom `evaluate_*.py` scripts | Student 3 | Owner to decide |
| A5 | lxml for document processing | Dataset builder also uses BeautifulSoup4 | Student 1 | Add BeautifulSoup4 to the tool list |
| A6 | Git/GitHub with pull requests | Prototype delivered as ZIP folders without version control | Team | Pending: shared repository |

Unchanged: Ollama with Qwen3 4B Instruct (`qwen3:4b-instruct`) and Qwen3
Embedding 0.6B (`qwen3-embedding:0.6b`); Scrapy, PyMuPDF, python-docx, langdetect.

## 4. PPM text to correct in the next report

| # | Issue | Where |
| --- | --- | --- |
| I1 | Test framework given as both unittest and pytest | B.1.5; B.2.1; WP3 |
| I2 | Language scope: "bilingual (English)", "bilingual retrieval", "languages (EN/TR)" and a Turkish-style "suffixes defeat keyword stemming" risk, while the system is English-only | B.2.1; B.3.1; WP1; C.1.5 |
| I3 | "PostegreSQL" typo | C.2.2 organization scheme |
| I4 | Role contradiction | See R1 |

## 5. Decisions

| Date | Decision |
| --- | --- |
| 2026-11-23 | Continue from the teammate's prototype instead of rewriting. Student 4 builds the FastAPI backend and React frontend around `rag/` without modifying it. |
| 2026-11-23 | The PPM is not resubmitted; deviations are recorded here for the next report. |
