# Bank Transaction Network Intelligence Assistant (GraphRAG workshop)

Workshop: *Beyond Traditional RAG: Building Intelligent Enterprise Applications with Graph AI and Knowledge Graphs*.

An investigation assistant for bank analysts, built on a Neo4j Knowledge Graph of synthetic customers, accounts, transactions and devices. Analysts ask questions in plain English and the assistant answers only from relationships that Neo4j actually retrieved. It flags patterns that may deserve review and never claims fraud or money laundering is proven.

There are two ways to use it, both backed by the same agent:

- **Terminal app** (`app.py`): questions, numbered examples, `/evidence` to see the raw graph data behind an answer.
- **React web UI** (`frontend/` + `api/server.py`): chat in the browser, graph IDs highlighted, a grounding badge on every answer, and an expandable "Graph evidence" panel.

A Windows **control panel** (`run.bat`) starts both, edits `.env`, and runs checks and tasks from one page.

Flow: question -> Strands agent -> Python tool -> parameterized Cypher -> Neo4j -> graph evidence -> Groq LLM -> grounded answer -> grounding check.

**Participants: start with [docs/PARTICIPANT_GUIDE.md](docs/PARTICIPANT_GUIDE.md)** (setup, step-by-step commands, exercises, troubleshooting).

## Requirements

| Tool | Version | Needed for |
|---|---|---|
| Python | 3.10+ (3.12 or 3.13 install fastest; 3.14 works but some packages build slowly) | everything |
| Neo4j | 5.x (Desktop, Community or Enterprise), running | everything |
| Groq API key | free tier is enough (https://console.groq.com/keys) | LLM answers |
| Node.js | 18+ | React web UI only |

## Launch commands

All commands run from the project folder. They call the venv's Python directly, so the venv does not need to be activated (see [Windows PowerShell notes](#windows-powershell-notes)).

| What | Command | Then open |
|---|---|---|
| One-click setup + control panel (Windows) | `.\run.bat` (or double-click it) | http://127.0.0.1:8090 → **Start all** → http://127.0.0.1:5173 |
| Control panel (any OS) | `.venv\Scripts\python.exe -m devops.panel` | http://127.0.0.1:8090 |
| Terminal app | `.venv\Scripts\python.exe app.py` | (in the terminal) |
| Web UI, single process (after `npm run build` in `frontend/`) | `.venv\Scripts\python.exe -m uvicorn api.server:app --port 8000` | http://localhost:8000 |
| Web UI, development (two terminals) | terminal 1: `.venv\Scripts\python.exe -m uvicorn api.server:app --port 8000`<br>terminal 2: `cd frontend; npm.cmd install; npm.cmd run dev` | http://localhost:5173 |
| Check Neo4j | `.venv\Scripts\python.exe -m scripts.check_connection` | |
| Load / reload the graph | `.venv\Scripts\python.exe -m src.seed_data` (add `--reset` to reload from scratch) | |
| Tests without LLM calls | `.venv\Scripts\python.exe -m pytest -m "not llm"` | |
| All tests (uses Groq) | `.venv\Scripts\python.exe -m pytest` | |

On macOS/Linux use `.venv/bin/python` instead of `.venv\Scripts\python.exe`, and `npm` instead of `npm.cmd`.

## Quick start (manual)

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env                        # then fill in the values below
.venv\Scripts\python.exe -m scripts.check_connection
.venv\Scripts\python.exe -m src.seed_data
.venv\Scripts\python.exe app.py
```

## Configuration (`.env`)

Copy `.env.example` to `.env` and fill it in, or use the Environment form in the control panel. `.env` is git-ignored and must never be committed.

| Variable | Required | Default if missing | Description |
|---|---|---|---|
| `NEO4J_URI` | no | `bolt://localhost:7687` | Neo4j Bolt URL (`bolt://`, `neo4j://`, or `+s` variants for TLS) |
| `NEO4J_USER` | no | `neo4j` | Neo4j user name |
| `NEO4J_PASSWORD` | **yes** | none (the app stops with a clear message) | Neo4j password |
| `NEO4J_DATABASE` | no | `neo4j` | Database for the workshop graph. `.env.example` uses `test` (create it in Neo4j Desktop/Enterprise). **Neo4j Community allows only one user database: use `neo4j`.** |
| `GROQ_API_KEY` | **yes** for LLM answers | none | Groq API key. Graph and retrieval scripts work without it |
| `GROQ_MODEL` | no | `openai/gpt-oss-120b` | `openai/gpt-oss-120b` (better answers) or `openai/gpt-oss-20b` (faster) |
| `GROQ_REASONING_EFFORT` | no | `low` | `low`, `medium` or `high`. Higher is slower |
| `PANEL_PORT` | no | `8090` | Control panel port. Set it in the shell, not in `.env` |

After changing `.env`, restart the backend (control panel: **Restart**) or the terminal app so the new values are loaded.

## Windows PowerShell notes

- **`Activate.ps1` is blocked** ("running scripts is disabled on this system"): you don't need it. Call `.venv\Scripts\python.exe` directly as shown above. To allow activation for the current window only, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then `.venv\Scripts\Activate.ps1`.
- **`npm` is blocked** for the same reason (it is `npm.ps1`): use `npm.cmd install` and `npm.cmd run dev`, or run them from `cmd`.
- **Separate commands with `;`**, not `&&`, in Windows PowerShell 5.1.
- **Running `run.bat` from PowerShell**: type `.\run.bat` (the `.\` is required).
- **Unicode output**: the scripts switch their output to UTF-8 themselves. If your own scripts print LLM answers and fail with `UnicodeEncodeError`, add `sys.stdout.reconfigure(encoding="utf-8")`.

## Control panel (`run.bat`)

Double-click `run.bat`. The first run creates `.venv`, installs the Python and npm packages, and creates `.env` from `.env.example`. Then it opens the **control panel** at http://127.0.0.1:8090:

| Panel section | What you can do |
|---|---|
| Start all / Stop all | Start or stop the backend and the React dev server together |
| Services | Start / stop / restart the backend API (port 8000) and the React dev server (port 5173), see status, PID and uptime, open each app |
| Environment | Edit `.env` in a form (Neo4j URI, user, password, database, Groq key, model, reasoning effort). Secrets are masked and never sent back to the browser; leave a secret empty to keep it. A `.env.bak` is written on every save |
| Test Neo4j / Test Groq | Check the connection and credentials (the Groq test lists models, so it uses no tokens) |
| Tasks | Load or reset the graph, verify patterns, run tests, run the agent demo, `npm install`, build the frontend, `pip install` |
| Logs | Live output of any service or task |

The panel is for local use: it listens on 127.0.0.1 only, rejects other Host headers, requires a per-session token for every API call, and runs only a fixed list of commands. Closing the panel window (or Ctrl+C) stops everything it started. Logs are written to `.runtime/logs/` (git-ignored).

## Status

The sections below follow the build order, one module per Git commit (`git log --oneline`). To see the project at any stage, check out that commit.

| Module | Topic | Status |
|---|---|---|
| 1 | Project setup and Neo4j connectivity | Done |
| 2 | Schema and synthetic data | Done |
| 3 | Graph retrieval functions | Done |
| 4 | Groq grounded answers | Done |
| 5 | Strands agent tools | Done |
| 6 | Terminal interface and demo tests | Done |
| 7 | React web UI and FastAPI backend | Done |
| 8 | Control panel and launcher | Done |
| 9 | Grounding hardening (customer IDs in evidence, wrong-person check, retry) | Done |

## Setup (Module 1)

Requires Python 3.10+ (3.12 or 3.13 install fastest) and a running Neo4j 5.x.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then edit .env with your Neo4j password
python -m scripts.check_connection
```

Expected output:

```
Connected to Neo4j Kernel 5.26.34 (enterprise)
Nodes currently in the database: 0
```

The workshop loads its data into a database named `test` (`NEO4J_DATABASE=test` in `.env`). In Neo4j Desktop or Enterprise, create it with **Create database**. Neo4j Community allows only one user database, so there set `NEO4J_DATABASE=neo4j`. If the variable is missing, the code falls back to `neo4j`.

## Load the Knowledge Graph (Module 2)

```powershell
python -m src.seed_data            # safe to rerun: MERGE plus uniqueness constraints
python -m src.seed_data --reset    # removes only Customer/Account/Device nodes, then reloads
python -m scripts.verify_graph
```

Expected output:

```
Nodes:         {'Account': 15, 'Customer': 10, 'Device': 8}
Relationships: {'OWNS': 15, 'SENT_TO': 28, 'USES': 11}
...
All checks passed.
```

Graph model:

```
(:Customer {customer_id, name, risk_level})-[:OWNS]->(:Account {account_id, account_type})
(:Customer)-[:USES]->(:Device {device_id, device_type})
(:Account)-[:SENT_TO {transaction_id, amount, timestamp}]->(:Account)
```

Each transaction is a `SENT_TO` relationship carrying `transaction_id`, `amount` and `timestamp`, so a money trail is a direct path query. The planted demo patterns are listed in [docs/DATA_PATTERNS.md](docs/DATA_PATTERNS.md).

## Graph retrieval (Module 3)

`src/retrieval.py` holds the functions that later become agent tools. Each runs parameterized Cypher and returns JSON-friendly evidence. Customers can be named by ID (`C005`) or name (`Vikram`).

| Function | Answers | Cypher idea |
|---|---|---|
| `get_customer_accounts(customer)` | Which accounts belong to a customer? | `(c)-[:OWNS]->(a)` |
| `find_transaction_paths(from, to, max_hops=4)` | Show the money path between two customers | `(a1)-[:SENT_TO*1..4]->(a2)`, no repeated accounts, hops in time order |
| `find_common_intermediaries(min_senders=3)` | Which accounts act as common intermediaries? | fan-in from several customers, then fan-out |
| `find_shared_devices(customer=None)` | Which customers share a device? | `(c1)-[:USES]->(d)<-[:USES]-(c2)` |
| `get_customer_network(customer)` | Explain a customer's connections / why review them | transfers, shared devices, time-ordered round trips, near-threshold amounts |

```powershell
python -m scripts.demo_retrieval          # 12 PASS lines
python -m scripts.demo_retrieval --show   # also prints the evidence JSON
```

## Grounded answers with Groq (Module 4)

`src/llm.py` sends the question plus the retrieved evidence JSON to Groq. The model is `GROQ_MODEL`: `openai/gpt-oss-120b` by default, or `openai/gpt-oss-20b` for faster answers. It runs with low temperature, `reasoning_effort=low`, and `include_reasoning=False`, so only the final answer comes back. The system prompt allows only facts from the evidence, requires ID citations copied from the evidence (never guessed), requires transaction IDs whenever a specific transfer is mentioned, and forbids claiming fraud is proven. The retrieval evidence carries each person's customer ID next to their name, so the model never has to guess one.

`check_grounding()` then checks every answer:

- `unsupported_ids`: customer, account, device or transaction IDs in the answer that are not in the evidence (exact match).
- `mismatched_ids`: a real customer ID written next to the wrong person, e.g. "Vikram Rao (C008)" when the evidence says C008 is Meera Joshi.

The terminal app prints a WARNING and the web UI shows a red badge for either case.

Set `GROQ_API_KEY` in `.env` (get a key at https://console.groq.com/keys), then:

```powershell
python -m scripts.check_grounding_offline   # no key needed: 4 PASS lines
python -m scripts.demo_grounded             # 7 questions, each answer checked for invented IDs
```

The last demo question asks about a customer who does not exist, to show the model saying "not found" instead of inventing accounts.

Each answer is checked automatically for IDs that are not in the evidence, accusation phrases, and currency symbols (the data has no currency). Read the answers too: the first prompt version passed the ID check but still misread facts ("all amounts increasing" when they were not, a made-up "$" currency). Rules 3 to 5 in the system prompt were added to fix exactly those errors. Automated checks catch invented IDs; they do not catch every wrong sentence.

## Strands investigation agent (Module 5)

`src/agent.py` wraps the five retrieval functions as Strands `@tool`s. Strands builds each tool's schema from its type hints and docstring. The agent uses Groq through Strands' OpenAI-compatible provider (`base_url=https://api.groq.com/openai/v1`, same `GROQ_MODEL`).

- The agent decides which tool(s) to call. Each tool still runs fixed, parameterized Cypher; the LLM never writes Cypher.
- It can chain tools: "Who shares a device with Rohan Kapoor, and which accounts does that person own?" calls `find_shared_devices`, then `get_customer_accounts("C006")`.
- Every tool result is logged, and `check_grounding()` checks the final answer against exactly that evidence.
- Groq occasionally rejects a tool call that the model formatted badly (`Failed to parse tool call arguments as JSON`). `ask()` retries that one error once, after removing the failed partial turn from the conversation; any other error is reported unchanged.

```powershell
python -m scripts.demo_agent    # 8 questions: expected tool called, no invented IDs, no accusations
```

## Terminal app and tests (Module 6)

```powershell
python app.py
```

```
analyst> /examples            list the demo questions; type 1-7 to ask one
analyst> 6                    "Why might Arjun Reddy's network deserve further investigation?"
analyst> Which of those counterparties share a device with him?     (follow-up, uses memory)
analyst> /evidence            tool calls + raw graph JSON behind the last answer
analyst> /reset               new conversation
analyst> /quit
```

After each answer the app prints the graph tools used. If an answer cites an ID that was never retrieved in the conversation, it prints a WARNING. Follow-up questions may be answered from evidence retrieved earlier in the same conversation; the app says so, and grounding is checked against all evidence retrieved since the last `/reset`.

```powershell
.venv\Scripts\python.exe -m pytest -m "not llm"   # 33 graph, retrieval, grounding, retry, API and control-panel tests, ~7 s, no API key
.venv\Scripts\python.exe -m pytest                # all 43, including agent answers, a scripted app session and an API conversation (~25 s, uses Groq)
```

## React frontend (optional)

A browser UI over the same agent. The React app never talks to Neo4j or Groq directly: it calls a small FastAPI backend (`api/server.py`), which keeps the keys on the server.

```
React (frontend/) --/api--> FastAPI (api/server.py) --> Strands agent --> Cypher tools --> Neo4j
                                                    \--> Groq
```

Development (two terminals, needs Node.js 18+):

```powershell
.venv\Scripts\python.exe -m uvicorn api.server:app --port 8000   # terminal 1, from the project root
cd frontend; npm.cmd install; npm.cmd run dev                     # terminal 2, then open http://localhost:5173
```

Single process (after building once):

```powershell
cd frontend; npm.cmd install; npm.cmd run build; cd ..
.venv\Scripts\python.exe -m uvicorn api.server:app --port 8000   # open http://localhost:8000
```

Or use the control panel (`run.bat`): **Start all** runs both the backend and the dev server.

The UI shows each answer with graph IDs highlighted, the tools the agent called, a grounding badge (green when every cited ID is in the retrieved evidence, red otherwise), and an expandable panel with the raw graph evidence. "New conversation" clears the agent's memory.

Workshop scope: local use by one analyst. No authentication, conversations are kept in memory, and questions are processed one at a time.

## Layout

```
src/config.py               settings from .env
src/graph_db.py             Neo4j driver and run_query()
src/seed_data.py            constraints and synthetic dataset
src/retrieval.py            graph retrieval functions (the GraphRAG "R")
src/llm.py                  Groq call with grounding rules, plus check_grounding()
src/agent.py                Strands agent: retrieval functions exposed as tools
app.py                      terminal interface
api/server.py               FastAPI backend for the React frontend
run.bat                     one-click launcher (Windows): setup + control panel
devops/panel.py             control panel backend: services, .env editor, tasks, logs
devops/static/index.html    control panel UI
frontend/                   React (Vite) UI: src/App.jsx, src/Answer.jsx, src/api.js
tests/test_demo_scenarios.py   pytest suite for the demo scenarios
tests/test_api.py           API tests for the frontend backend
tests/test_panel.py         control panel security and .env editing tests
tests/test_agent_retry.py   retry-once behaviour for malformed Groq tool calls
pytest.ini                  test config ("llm" marker)
scripts/check_connection.py
scripts/verify_graph.py     counts and planted-pattern checks
scripts/demo_retrieval.py   retrieval checks on the demo questions
scripts/check_grounding_offline.py   grounding checker test (no API key)
scripts/demo_grounded.py    retrieval -> Groq for the demo questions
scripts/demo_agent.py       agent picks the tools for the demo questions
docs/DATA_PATTERNS.md       what was planted and why
docs/PARTICIPANT_GUIDE.md   participant setup, walkthrough, exercises, troubleshooting
```
