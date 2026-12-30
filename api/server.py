"""HTTP API for the React frontend. A thin layer over the same Strands agent that app.py uses.

    uvicorn api.server:app --port 8000

Endpoints
    GET  /api/health     Neo4j status, graph size, model name
    GET  /api/examples   demo questions
    POST /api/ask        {"question": str, "session_id": str | null} -> answer + evidence
    POST /api/reset      {"session_id": str} -> forget that conversation

If frontend/dist exists (after `npm run build`), it is served at http://localhost:8000/.

Workshop scope: local, single analyst, no authentication. Sessions live in memory, and
requests run one at a time because the agent's evidence log is shared.
"""
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import EXAMPLES
from src.agent import ask, create_agent, forget_conversation
from src.graph_db import run_query
from src.llm import model_name

app = FastAPI(title="Bank Transaction Network Intelligence Assistant")

# Include Investigation Lab router
from api.investigation import router as lab_router
app.include_router(lab_router)

MAX_SESSIONS = 50
_sessions: dict[str, object] = {}   # session_id -> Strands Agent (keeps conversation memory)
_lock = threading.Lock()            # one question at a time (shared evidence log)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    session_id: str | None = None


class ResetRequest(BaseModel):
    session_id: str


@app.get("/api/health")
def health() -> dict:
    try:
        n = run_query("MATCH (c:Customer) RETURN count(c) AS n")[0]["n"]
        return {"neo4j": "ok", "customers": n, "model": model_name()}
    except Exception as exc:
        return {"neo4j": "error", "detail": f"{type(exc).__name__}: {exc}", "model": model_name()}


@app.get("/api/examples")
def examples() -> list[str]:
    return EXAMPLES


@app.post("/api/ask")
def ask_question(req: AskRequest) -> dict:
    with _lock:
        sid = req.session_id if req.session_id in _sessions else None
        if sid is None:
            if len(_sessions) >= MAX_SESSIONS:   # drop the oldest conversation
                oldest = next(iter(_sessions))
                forget_conversation(_sessions.pop(oldest))
            sid = uuid.uuid4().hex
            _sessions[sid] = create_agent()
        try:
            result = ask(_sessions[sid], req.question.strip())
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"{type(exc).__name__}: {exc}")
    return {"session_id": sid, **result}


@app.post("/api/reset")
def reset(req: ResetRequest) -> dict:
    with _lock:
        agent = _sessions.pop(req.session_id, None)
        if agent is not None:
            forget_conversation(agent)
    return {"ok": True}


# Serve the built React app, if present (production-style single process).
#
# The frontend now has client-side routes (React Router: "/" and "/live-investigation").
# A plain StaticFiles mount at "/" serves index.html for "/" but 404s on a hard refresh
# or direct navigation to "/live-investigation", since it looks for a literal file by
# that name. Mounting assets separately and falling back to index.html for every other
# unmatched path (after the /api/* routes above have already had first chance to match)
# lets the browser-side router take over instead.
_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if _DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="frontend-assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str) -> FileResponse:
        return FileResponse(_DIST / "index.html")
