"""DevOps control panel: run the backend and frontend, edit .env, run checks and tasks.

    run.bat                      (Windows one-click launcher)
    python -m devops.panel       (any OS, from the project root, inside the venv)

Opens http://127.0.0.1:8090. Local use only:
- listens on 127.0.0.1, and rejects requests whose Host header is not the panel's own address
  (protects against DNS rebinding)
- every /api call needs a random token created at startup and embedded in the page
  (a malicious website cannot read it, so it cannot drive the panel)
- runs only the fixed commands defined below, never arbitrary input
- secret values (passwords, API keys) are never sent to the browser

This module deliberately does not import src.*: those modules load .env into os.environ,
which would leak stale values into the processes the panel starts.
"""
import atexit
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
EXAMPLE_PATH = ROOT / ".env.example"
LOG_DIR = ROOT / ".runtime" / "logs"
STATIC = Path(__file__).resolve().parent / "static"
PY = sys.executable                      # the venv Python that runs the panel
NPM = "npm.cmd" if os.name == "nt" else "npm"
PANEL_PORT = int(os.getenv("PANEL_PORT", "8090"))
TOKEN = secrets.token_urlsafe(24)
ALLOWED_HOSTS = {f"127.0.0.1:{PANEL_PORT}", f"localhost:{PANEL_PORT}"}

# ---------------------------------------------------------------- environment schema
ENV_FIELDS = [
    # key, label, kind, help
    ("NEO4J_URI", "Neo4j URI", "text", "bolt://localhost:7687"),
    ("NEO4J_USER", "Neo4j user", "text", "Usually neo4j"),
    ("NEO4J_PASSWORD", "Neo4j password", "secret", "Leave empty to keep the current value"),
    ("NEO4J_DATABASE", "Neo4j database", "text", "test (Desktop/Enterprise) or neo4j (Community)"),
    ("GROQ_API_KEY", "Groq API key", "secret", "Leave empty to keep the current value"),
    ("GROQ_MODEL", "Groq model", "choice", "120b = better answers, 20b = faster"),
    ("GROQ_REASONING_EFFORT", "Reasoning effort", "choice", "low is fastest"),
]
CHOICES = {
    "GROQ_MODEL": ["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
    "GROQ_REASONING_EFFORT": ["low", "medium", "high"],
}
VALIDATORS = {
    "NEO4J_URI": re.compile(r"^(bolt|neo4j)(\+s|\+ssc)?://[\w.\-]+(:\d+)?/?$"),
    "NEO4J_USER": re.compile(r"^[\w.@\-]{1,100}$"),
    "NEO4J_DATABASE": re.compile(r"^[A-Za-z][A-Za-z0-9.\-]{0,62}$"),
}
FIELD_KEYS = [f[0] for f in ENV_FIELDS]
SECRET_KEYS = {f[0] for f in ENV_FIELDS if f[2] == "secret"}


def read_env() -> dict:
    return {k: (v or "") for k, v in dotenv_values(ENV_PATH).items()} if ENV_PATH.exists() else {}


def _format_value(value: str) -> str:
    if re.search(r"[\s#\"'\\]", value):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return value


def write_env(updates: dict) -> None:
    """Update KEY=value lines in place (keeping comments and order), append new keys, keep a .env.bak."""
    if ENV_PATH.exists():
        old = ENV_PATH.read_text(encoding="utf-8")
        (ENV_PATH.parent / ".env.bak").write_text(old, encoding="utf-8")
        lines = old.splitlines()
    elif EXAMPLE_PATH.exists():
        lines = EXAMPLE_PATH.read_text(encoding="utf-8").splitlines()
    else:
        lines = []
    done = set()
    for i, line in enumerate(lines):
        m = re.match(r"^\s*([A-Z_][A-Z0-9_]*)\s*=", line)
        if m and m.group(1) in updates:
            lines[i] = f"{m.group(1)}={_format_value(updates[m.group(1)])}"
            done.add(m.group(1))
    lines += [f"{k}={_format_value(v)}" for k, v in updates.items() if k not in done]
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def child_env() -> dict:
    """Environment for started processes: the .env keys are removed so each child reads .env fresh."""
    env = {k: v for k, v in os.environ.items() if k not in FIELD_KEYS}
    env.update({"PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1",
                "FORCE_COLOR": "0", "BROWSER": "none"})
    return env


# ---------------------------------------------------------------- process management
def _make_kill_on_close_job():
    """Windows only: a Job Object that kills every process in it when the panel exits for any
    reason (Ctrl+C, closed window, crash). Child processes started later by npm or uvicorn
    join the job automatically. Returns a function that adds a PID to the job."""
    if os.name != "nt":
        return lambda pid: None
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ("Read", "Write", "Other", "ReadB", "WriteB", "OtherB")]

    class EXTENDED(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    job = k32.CreateJobObjectW(None, None)
    info = EXTENDED()
    info.Basic.LimitFlags = 0x2000                     # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not job or not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
        return lambda pid: None                        # fall back to atexit cleanup only

    def attach(pid: int) -> None:
        handle = k32.OpenProcess(0x0001 | 0x0100, False, pid)   # PROCESS_TERMINATE | PROCESS_SET_QUOTA
        if handle:
            k32.AssignProcessToJobObject(job, handle)
            k32.CloseHandle(handle)

    return attach


_attach_to_job = _make_kill_on_close_job()


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


class Managed:
    """A long-running service or a one-shot job started from a fixed command line."""

    def __init__(self, name, label, args, cwd=ROOT, port=None, kind="job", url=None, group="Tasks"):
        self.name, self.label, self.args, self.cwd = name, label, args, cwd
        self.port, self.kind, self.url, self.group = port, kind, url, group
        self.proc = None
        self.started_at = None
        self.finished_at = None
        self.exit_code = None
        self.stopped_by_user = False
        self.log_path = LOG_DIR / f"{name}.log"
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self) -> None:
        with self._lock:
            if self.running:
                raise HTTPException(409, f"{self.label} is already running")
            if self.port and port_open(self.port):
                raise HTTPException(409, f"Port {self.port} is already in use by another process. "
                                         f"Stop it first (or stop the other copy of the app).")
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            log = open(self.log_path, "w", encoding="utf-8")
            log.write(f"$ {' '.join(self.args)}\n")
            log.flush()
            flags = 0
            if os.name == "nt":
                flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
            try:
                self.proc = subprocess.Popen(self.args, cwd=self.cwd, stdout=log, stderr=subprocess.STDOUT,
                                             stdin=subprocess.DEVNULL, env=child_env(), creationflags=flags)
            except FileNotFoundError as exc:
                log.write(f"Cannot start: {exc}\n")
                log.close()
                raise HTTPException(500, f"Cannot start {self.label}: {exc}")
            _attach_to_job(self.proc.pid)
            self.started_at, self.finished_at, self.exit_code = time.time(), None, None
            self.stopped_by_user = False
            threading.Thread(target=self._wait, args=(self.proc, log), daemon=True).start()

    def _wait(self, proc, log) -> None:
        code = proc.wait()
        log.write(f"\n[process exited with code {code}]\n")
        log.close()
        if proc is self.proc:
            self.exit_code, self.finished_at = code, time.time()

    def stop(self) -> None:
        with self._lock:
            if not self.running:
                return
            self.stopped_by_user = True
            if os.name == "nt":   # kill the whole tree (npm -> node -> esbuild, uvicorn workers)
                subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"],
                               capture_output=True)
            else:
                self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def state(self) -> str:
        if self.running:
            if self.kind == "service" and self.port and not port_open(self.port):
                return "starting"
            return "running"
        if self.exit_code is None:
            return "external" if self.kind == "service" and self.port and port_open(self.port) else "idle"
        if self.kind == "service":
            return "stopped" if self.stopped_by_user else "crashed"
        return "succeeded" if self.exit_code == 0 else "failed"

    def info(self) -> dict:
        end = time.time() if self.running else self.finished_at
        return {
            "name": self.name, "label": self.label, "kind": self.kind, "group": self.group,
            "state": self.state(), "pid": self.proc.pid if self.running else None,
            "port": self.port, "url": self.url, "exit_code": self.exit_code,
            "started_at": self.started_at,
            "duration": round(end - self.started_at, 1) if self.started_at and end else None,
            "command": " ".join(self.args),
        }

    def tail(self, lines: int = 300) -> str:
        if not self.log_path.exists():
            return ""
        with open(self.log_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 200_000))
            text = f.read().decode("utf-8", errors="replace")
        return "\n".join(ANSI.sub("", text).splitlines()[-lines:])


SERVICES = {
    s.name: s for s in [
        Managed("backend", "Backend API (FastAPI)",
                [PY, "-m", "uvicorn", "api.server:app", "--host", "127.0.0.1", "--port", "8000"],
                port=8000, kind="service", url="http://127.0.0.1:8000", group="Services"),
        Managed("frontend", "Frontend dev server (Vite + React)",
                [NPM, "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173", "--strictPort"],
                cwd=ROOT / "frontend", port=5173, kind="service", url="http://127.0.0.1:5173",
                group="Services"),
    ]
}
JOBS = {
    j.name: j for j in [
        Managed("check_connection", "Check Neo4j connection", [PY, "-m", "scripts.check_connection"],
                group="Graph"),
        Managed("seed", "Load graph (safe to rerun)", [PY, "-m", "src.seed_data"], group="Graph"),
        Managed("reseed", "Reset and reload graph", [PY, "-m", "src.seed_data", "--reset"], group="Graph"),
        Managed("verify", "Verify planted patterns", [PY, "-m", "scripts.verify_graph"], group="Graph"),
        Managed("tests_fast", "Tests without LLM", [PY, "-m", "pytest", "-q", "-m", "not llm",
                                                    "-p", "no:cacheprovider"], group="Quality"),
        Managed("tests_all", "All tests (uses Groq)", [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                group="Quality"),
        Managed("demo_agent", "Agent demo (8 questions)", [PY, "-m", "scripts.demo_agent"], group="Quality"),
        Managed("build_frontend", "Build frontend", [NPM, "run", "build"], cwd=ROOT / "frontend",
                group="Build"),
        Managed("npm_install", "npm install", [NPM, "install", "--no-fund", "--no-audit"],
                cwd=ROOT / "frontend", group="Build"),
        Managed("pip_install", "pip install -r requirements.txt",
                [PY, "-m", "pip", "install", "--disable-pip-version-check", "-r", "requirements.txt"],
                group="Build"),
    ]
}
ALL = {**SERVICES, **JOBS}


@atexit.register
def _stop_everything() -> None:
    for m in ALL.values():
        try:
            m.stop()
        except Exception:
            pass


# ---------------------------------------------------------------- web app
app = FastAPI(title="GraphRAG workshop control panel", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.headers.get("host", "") not in ALLOWED_HOSTS:
        return JSONResponse({"detail": "Invalid host"}, status_code=400)
    if request.url.path.startswith("/api/") and not secrets.compare_digest(
            request.headers.get("x-panel-token", ""), TOKEN):
        return JSONResponse({"detail": "Missing or invalid panel token"}, status_code=401)
    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text(encoding="utf-8").replace("__PANEL_TOKEN__", TOKEN)


@app.get("/api/status")
def status() -> dict:
    env = read_env()
    missing = [k for k in ("NEO4J_PASSWORD", "GROQ_API_KEY") if not env.get(k)]
    return {
        "services": [s.info() for s in SERVICES.values()],
        "jobs": [j.info() for j in JOBS.values()],
        "env": {"exists": ENV_PATH.exists(), "missing": missing},
        "frontend_built": (ROOT / "frontend" / "dist" / "index.html").exists(),
        "node_modules": (ROOT / "frontend" / "node_modules").exists(),
    }


def _mask(value: str) -> str:
    return "" if not value else ("•" * 6 + value[-4:] if len(value) > 8 else "•" * 6)


@app.get("/api/env")
def get_env() -> dict:
    env = read_env()
    fields = []
    for key, label, kind, help_text in ENV_FIELDS:
        value = env.get(key, "")
        fields.append({
            "key": key, "label": label, "kind": kind, "help": help_text,
            "choices": CHOICES.get(key),
            "value": "" if kind == "secret" else value,
            "is_set": bool(value), "hint": _mask(value) if kind == "secret" else None,
        })
    return {"path": str(ENV_PATH), "exists": ENV_PATH.exists(), "fields": fields}


class EnvUpdate(BaseModel):
    values: dict[str, str]


@app.put("/api/env")
def put_env(body: EnvUpdate) -> dict:
    updates = {}
    for key, value in body.values.items():
        if key not in FIELD_KEYS:
            raise HTTPException(400, f"Unknown setting: {key}")
        value = value.strip()
        if key in SECRET_KEYS and value == "":
            continue                     # empty secret = keep the current value
        if "\n" in value or "\r" in value or len(value) > 500:
            raise HTTPException(400, f"{key}: invalid value")
        if key in CHOICES and value not in CHOICES[key]:
            raise HTTPException(400, f"{key}: choose one of {CHOICES[key]}")
        if key in VALIDATORS and not VALIDATORS[key].match(value):
            raise HTTPException(400, f"{key}: invalid format")
        updates[key] = value
    if updates:
        write_env(updates)
    restart = SERVICES["backend"].running
    return {"saved": sorted(updates), "restart_backend": restart}


@app.post("/api/services/{name}/{action}")
def service_action(name: str, action: str) -> dict:
    svc = SERVICES.get(name)
    if svc is None or action not in ("start", "stop", "restart"):
        raise HTTPException(404, "Unknown service or action")
    if action in ("stop", "restart"):
        svc.stop()
        if action == "restart":
            for _ in range(30):           # wait for the port to be released
                if not (svc.port and port_open(svc.port)):
                    break
                time.sleep(0.2)
    if action in ("start", "restart"):
        if name == "frontend" and not (ROOT / "frontend" / "node_modules").exists():
            raise HTTPException(409, "Run 'npm install' first (Build section).")
        svc.start()
    return svc.info()


@app.post("/api/start-all")
def start_all() -> dict:
    started = []
    for name in ("backend", "frontend"):
        svc = SERVICES[name]
        if not svc.running and not (svc.port and port_open(svc.port)):
            if name == "frontend" and not (ROOT / "frontend" / "node_modules").exists():
                continue
            svc.start()
            started.append(name)
    return {"started": started}


@app.post("/api/stop-all")
def stop_all() -> dict:
    for svc in SERVICES.values():
        svc.stop()
    return {"ok": True}


@app.post("/api/jobs/{name}/run")
def run_job(name: str) -> dict:
    job = JOBS.get(name)
    if job is None:
        raise HTTPException(404, "Unknown task")
    job.start()
    return job.info()


@app.get("/api/logs/{name}")
def logs(name: str, lines: int = 300) -> dict:
    m = ALL.get(name)
    if m is None:
        raise HTTPException(404, "Unknown log")
    return {"name": name, "text": m.tail(max(10, min(lines, 2000)))}


@app.post("/api/check/neo4j")
def check_neo4j() -> dict:
    from neo4j import GraphDatabase
    env = read_env()
    try:
        with GraphDatabase.driver(env.get("NEO4J_URI", "bolt://localhost:7687"),
                                  auth=(env.get("NEO4J_USER", "neo4j"), env.get("NEO4J_PASSWORD", "")),
                                  connection_timeout=5) as driver:
            driver.verify_connectivity()
            db = env.get("NEO4J_DATABASE", "neo4j")
            recs, _, _ = driver.execute_query(
                "MATCH (c:Customer) RETURN count(c) AS customers", database_=db)
            n = recs[0]["customers"]
        return {"ok": True, "message": f"Connected to database '{db}', {n} customers loaded"
                                       + ("" if n else " (graph is empty: run 'Load graph')")}
    except Exception as exc:
        return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}


@app.post("/api/check/groq")
def check_groq() -> dict:
    import httpx
    env = read_env()
    key, model = env.get("GROQ_API_KEY", ""), env.get("GROQ_MODEL", "openai/gpt-oss-120b")
    if not key:
        return {"ok": False, "message": "GROQ_API_KEY is not set"}
    try:   # listing models is free: no tokens used
        r = httpx.get("https://api.groq.com/openai/v1/models",
                      headers={"Authorization": f"Bearer {key}"}, timeout=10)
        if r.status_code == 401:
            return {"ok": False, "message": "Groq rejected the API key (401)"}
        r.raise_for_status()
        ids = {m["id"] for m in r.json().get("data", [])}
        if model not in ids:
            return {"ok": False, "message": f"Key works, but model '{model}' is not available to it"}
        return {"ok": True, "message": f"Key works, model '{model}' is available"}
    except Exception as exc:
        return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}


def main() -> None:
    import uvicorn
    url = f"http://127.0.0.1:{PANEL_PORT}"
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print(f"Control panel: {url}   (Ctrl+C to stop the panel and everything it started)")
    uvicorn.run(app, host="127.0.0.1", port=PANEL_PORT, log_level="warning")


if __name__ == "__main__":
    main()
