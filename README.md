# Bank Transaction Network Intelligence Assistant (GraphRAG workshop)

Workshop: *Beyond Traditional RAG: Building Intelligent Enterprise Applications with Graph AI and Knowledge Graphs*.

A terminal application where an investigation analyst asks questions about customers, accounts, transactions and devices. Neo4j retrieves the relationships with Cypher, and an LLM explains only the retrieved evidence. All data is synthetic. The app flags patterns that may deserve review. It never claims fraud or money laundering is proven.

Flow: question -> Strands agent -> Python tool -> parameterized Cypher -> Neo4j -> graph evidence -> Groq LLM -> grounded answer.

## Status

| Module | Topic | Status |
|---|---|---|
| 1 | Project setup and Neo4j connectivity | Done |
| 2 | Schema and synthetic data | Done |
| 3 | Graph retrieval functions | Not started |
| 4 | Groq grounded answers | Not started |
| 5 | Strands agent tools | Not started |
| 6 | Terminal interface and demo tests | Not started |

## Setup (Module 1)

Requires Python 3.10+ and a running Neo4j 5.x.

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

Community and Enterprise editions both work. The project uses the default `neo4j` database (set `NEO4J_DATABASE` in `.env` to change it).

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

## Layout

```
src/config.py               settings from .env
src/graph_db.py             Neo4j driver and run_query()
src/seed_data.py            constraints and synthetic dataset
scripts/check_connection.py
scripts/verify_graph.py     counts and planted-pattern checks
docs/DATA_PATTERNS.md       what was planted and why
```
