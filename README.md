# Bank Transaction Network Intelligence Assistant (GraphRAG workshop)

Workshop: *Beyond Traditional RAG: Building Intelligent Enterprise Applications with Graph AI and Knowledge Graphs*.

A terminal application where an investigation analyst asks questions about customers, accounts, transactions and devices. Neo4j retrieves the relationships with Cypher, and an LLM explains only the retrieved evidence. All data is synthetic. The app flags patterns that may deserve review. It never claims fraud or money laundering is proven.

Flow: question -> Strands agent -> Python tool -> parameterized Cypher -> Neo4j -> graph evidence -> Groq LLM -> grounded answer.

**Participants: start with [docs/PARTICIPANT_GUIDE.md](docs/PARTICIPANT_GUIDE.md)** (setup, step-by-step commands, exercises, troubleshooting).

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env          # set NEO4J_PASSWORD, NEO4J_DATABASE, GROQ_API_KEY
python -m scripts.check_connection
python -m src.seed_data
python app.py
```

The sections below follow the build order, one module per Git commit (`git log --oneline`). To see the project at any stage, check out that commit.

## Status

| Module | Topic | Status |
|---|---|---|
| 1 | Project setup and Neo4j connectivity | Done |
| 2 | Schema and synthetic data | Done |
| 3 | Graph retrieval functions | Done |
| 4 | Groq grounded answers | Done |
| 5 | Strands agent tools | Done |
| 6 | Terminal interface and demo tests | Done |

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

`src/llm.py` sends the question plus the retrieved evidence JSON to Groq. The model is `GROQ_MODEL`: `openai/gpt-oss-120b` by default, or `openai/gpt-oss-20b` for faster answers. It runs with low temperature, `reasoning_effort=low`, and `include_reasoning=False`, so only the final answer comes back. The system prompt allows only facts from the evidence, requires ID citations, and forbids claiming fraud is proven. `check_grounding()` then flags any customer, account, device or transaction ID in the answer that is not in the evidence.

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
pytest -m "not llm"    # 15 graph, retrieval and API tests, ~3 s, no API key needed
pytest                 # all 25, including agent answers, a scripted app session and an API conversation (~20 s, uses Groq)
```

## React frontend (optional)

A browser UI over the same agent. The React app never talks to Neo4j or Groq directly: it calls a small FastAPI backend (`api/server.py`), which keeps the keys on the server.

```
React (frontend/) --/api--> FastAPI (api/server.py) --> Strands agent --> Cypher tools --> Neo4j
                                                    \--> Groq
```

Development (two terminals, needs Node.js 18+):

```powershell
uvicorn api.server:app --port 8000          # terminal 1, from the project root
cd frontend; npm install; npm run dev       # terminal 2, then open http://localhost:5173
```

Single process (after building once):

```powershell
cd frontend; npm install; npm run build; cd ..
uvicorn api.server:app --port 8000          # open http://localhost:8000
```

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
frontend/                   React (Vite) UI: src/App.jsx, src/Answer.jsx, src/api.js
tests/test_demo_scenarios.py   pytest suite for the demo scenarios
tests/test_api.py           API tests for the frontend backend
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
