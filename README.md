# Bank Transaction Network Intelligence Assistant (GraphRAG workshop)

Workshop: *Beyond Traditional RAG: Building Intelligent Enterprise Applications with Graph AI and Knowledge Graphs*.

A terminal application where an investigation analyst asks questions about customers, accounts, transactions and devices. Neo4j retrieves the relationships with Cypher, and an LLM explains only the retrieved evidence. All data is synthetic. The app flags patterns that may deserve review. It never claims fraud or money laundering is proven.

Flow: question -> Strands agent -> Python tool -> parameterized Cypher -> Neo4j -> graph evidence -> Groq LLM -> grounded answer.

## Status

| Module | Topic | Status |
|---|---|---|
| 1 | Project setup and Neo4j connectivity | Done |
| 2 | Schema and synthetic data | Not started |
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

## Layout

```
src/config.py            settings from .env
src/graph_db.py          Neo4j driver and run_query()
scripts/check_connection.py
```
