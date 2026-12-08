import json
import queue
import threading
import time
from pathlib import Path

import ollama
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from src.accountant.execute import DB_PATH
from src.config import load_config
from src.progress import listening
from src.router.router import RouterResult, answer
from src.verifier.verify import Verification, verify

INDEX_FILE = Path("data/index/chunks.json")
UI_DIST = Path("ui/dist")                      # the built React app, once it exists
DEV_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]   # the React dev server

app = FastAPI(
    title="Hybrid RAG and Text-to-SQL Agent",
    description="Answers business questions from company documents and a read-only database, with proof.",
    version="0.1.0",
)
app.add_middleware(CORSMiddleware, allow_origins=DEV_ORIGINS, allow_methods=["GET", "POST"], allow_headers=["*"])


# ------------------------------------------------------------------ request and response shapes
class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    verify: bool = True

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question is empty")
        return value.strip()


class Source(BaseModel):
    number: int                 # the [n] used in the answer
    file: str
    section: str
    text: str
    judge_score: int | None


class SqlResult(BaseModel):
    sql: str
    explanation: str
    columns: list[str]
    rows: list[list]
    row_count: int
    truncated: bool             # True when the row limit cut the result
    elapsed_ms: int


class ClaimCheck(BaseModel):
    claim: str
    cited: list[int]
    verdict: str                # supported, partial, unsupported or missing_passage
    reason: str


class Checks(BaseModel):
    score: int | None           # 0 to 100
    level: str                  # high, medium, low or n/a
    warning: str
    breakdown: dict[str, float]
    claims: list[ClaimCheck]
    sql_read_back: str | None   # what the SQL asks, in plain English
    sql_read_back_verdict: str | None
    second_query: str | None    # agree, disagree or failed
    second_query_reason: str | None
    sanity: list[str]
    missing_from_answer: list[str]  # values in the query result that the answer left out


class AskResponse(BaseModel):
    question: str
    route: str                  # documents, database, both, none or change
    reason: str
    status: str                 # answered, not_found, refused, needs_clarification, blocked or error
    answer: str
    sources: list[Source]
    sql: SqlResult | None
    verification: Checks | None
    seconds: float


# ------------------------------------------------------------------ the pipeline, as one call
def _to_response(r: RouterResult, v: Verification | None, seconds: float) -> AskResponse:
    sources = [Source(number=i, file=h.chunk.source, section=h.chunk.section, text=h.chunk.text,
                      judge_score=h.judge_score) for i, h in enumerate(r.passages, start=1)]
    sql = None
    if r.sql_result is not None and r.sql_result.sql:
        s = r.sql_result
        sql = SqlResult(sql=s.sql, explanation=s.explanation, columns=s.columns, rows=[list(row) for row in s.rows],
                        row_count=len(s.rows), truncated=s.truncated, elapsed_ms=s.elapsed_ms)
    checks = None
    if v is not None:
        bt, second = v.back_translation, v.second
        checks = Checks(
            score=v.score, level=v.level, warning=v.warning, breakdown=v.breakdown,
            claims=[ClaimCheck(claim=c.claim, cited=c.cited, verdict=c.verdict, reason=c.reason) for c in v.claims],
            sql_read_back=bt.described_as if bt else None, sql_read_back_verdict=bt.verdict if bt else None,
            second_query=second.verdict if second else None, second_query_reason=second.reason if second else None,
            sanity=v.sanity, missing_from_answer=v.missing_from_answer,
        )
    return AskResponse(question=r.question, route=r.route, reason=r.reason, status=r.status, answer=r.answer,
                       sources=sources, sql=sql, verification=checks, seconds=round(seconds, 1))


def run_pipeline(question: str, check: bool) -> AskResponse:
    start = time.monotonic()
    r = answer(question)
    v = verify(r) if check else None
    return _to_response(r, v, time.monotonic() - start)


# ------------------------------------------------------------------ endpoints
@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    """Answer one question and return the answer with its sources, SQL and checks."""
    try:
        return run_pipeline(request.question, request.verify)
    except Exception as error:   # most often: Ollama is not running
        raise HTTPException(status_code=503, detail=f"The answering pipeline failed ({type(error).__name__}).")


@app.post("/ask/stream")
def ask_stream(request: AskRequest) -> StreamingResponse:
    """Same as /ask, but sends each stage as it starts (Server-Sent Events), then the answer."""
    events: queue.Queue = queue.Queue()

    def work() -> None:
        try:
            with listening(lambda stage: events.put(("stage", {"stage": stage}))):
                result = run_pipeline(request.question, request.verify)
            events.put(("answer", result.model_dump()))
        except Exception as error:
            events.put(("error", {"message": f"The answering pipeline failed ({type(error).__name__})."}))
        finally:
            events.put(None)   # end of stream

    threading.Thread(target=work, daemon=True).start()

    def stream():
        while (item := events.get()) is not None:
            kind, data = item
            yield f"event: {kind}\ndata: {json.dumps(data, default=str)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/health")
def health() -> JSONResponse:
    """Is everything the pipeline needs in place? 200 when yes, 503 when something is missing."""
    checks = {"database": DB_PATH.exists(), "search_index": INDEX_FILE.exists()}
    model = load_config()["llm"]["model"]
    try:
        installed = [m.model for m in ollama.list().models]
        checks["ollama"] = True
        checks["model_installed"] = any(name == model or name.startswith(model + ":") for name in installed)
    except Exception:
        checks["ollama"] = False
        checks["model_installed"] = False
    ok = all(checks.values())
    return JSONResponse({"status": "ok" if ok else "degraded", "model": model, "checks": checks},
                        status_code=200 if ok else 503)


# ------------------------------------------------------------------ the web UI
class UiFiles(StaticFiles):
    """Serves the built React app, with cache rules that suit a Vite build."""

    def file_response(self, full_path, stat_result, scope, status_code=200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        if scope["path"].startswith("/assets/"):
            # Vite puts a content hash in these names (index-CY0E5ge0.js): a new build gives new names,
            # so the browser may keep these for a year.
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            # index.html keeps its name, so the browser must ask again each visit, or it may load an old build.
            response.headers["Cache-Control"] = "no-cache"
        return response


UI_NOT_BUILT = """<!doctype html>
<title>Brightcart assistant</title>
<p>The web UI has not been built yet. Start the app with <code>python -m src.serve</code>, which builds it,
or run <code>npm run build</code> in the <code>ui</code> folder and restart the API.</p>
<p>The API itself is running: see <a href="/docs">/docs</a>.</p>
"""


def ui_not_built() -> HTMLResponse:
    return HTMLResponse(UI_NOT_BUILT, status_code=503)


def add_ui(target: FastAPI, dist: Path) -> None:
    """Serves the built UI at /, or a page saying how to build it. Called last, so /ask and /health match first."""
    if (dist / "index.html").exists():
        target.mount("/", UiFiles(directory=dist, html=True), name="ui")
    else:
        target.add_api_route("/", ui_not_built, include_in_schema=False)


add_ui(app, UI_DIST)
