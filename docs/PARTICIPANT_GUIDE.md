# Participant guide

**Beyond Traditional RAG: Building Intelligent Enterprise Applications with Graph AI and Knowledge Graphs**

You will run a small GraphRAG application, in the terminal or in a React browser UI, that helps a bank investigation analyst explore how customers, accounts, transactions and devices are connected. Neo4j finds the relationships, and an LLM explains only what the graph returned.

All data is synthetic. The assistant points out patterns that **may deserve review**. It never says fraud or money laundering is proven.

---

## 1. Before the session (15 minutes)

You need:

| Tool | Version | Check |
|---|---|---|
| Python | 3.10 to 3.13 recommended (3.14 works but installs slowly) | `python --version` |
| Git | any recent | `git --version` |
| Node.js | 18+ (only for the optional React UI) | `node --version` |
| Neo4j | 5.x: Neo4j Desktop, Community or Enterprise | Neo4j Browser opens at http://localhost:7474 |
| Groq API key | free tier is enough | https://console.groq.com/keys |

Install the project **before** the session; the agent SDK takes a few minutes:

```powershell
git clone <repository-url> bank-graphrag-workshop
cd bank-graphrag-workshop
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

**Shortcut on Windows:** double-click `run.bat`. It does the install for you and opens a control panel at http://127.0.0.1:8090 where you fill in the settings below, test the Neo4j and Groq connections, load the graph, and start the backend and frontend with one click. The manual steps below do the same thing by hand.

## 2. Configure

```powershell
copy .env.example .env               # macOS/Linux: cp .env.example .env
```

Edit `.env` (or use the Environment form in the control panel):

| Variable | Value |
|---|---|
| `NEO4J_PASSWORD` | your Neo4j password |
| `NEO4J_DATABASE` | `test` on Neo4j Desktop/Enterprise (create it with **Create database**). On **Community** use `neo4j`, because Community allows only one user database. |
| `GROQ_API_KEY` | your Groq key |
| `GROQ_MODEL` | `openai/gpt-oss-120b` (default) or `openai/gpt-oss-20b` (faster) |

Never commit `.env`. It is already in `.gitignore`.

## 3. Build it up, module by module

Each step has one command and a result you can check.

| Step | Command | You should see |
|---|---|---|
| 1. Connect to Neo4j | `python -m scripts.check_connection` | `Connected to Neo4j Kernel 5.x` |
| 2. Load the graph | `python -m src.seed_data` | 10 customers, 15 accounts, 8 devices, 28 transfers |
| 2. Check planted patterns | `python -m scripts.verify_graph` | `All checks passed.` |
| 3. Graph retrieval (no LLM) | `python -m scripts.demo_retrieval --show` | 12 PASS lines and the evidence JSON |
| 4. Grounded answers | `python -m scripts.demo_grounded` | 7 answers, each `[PASS]` |
| 5. Agent chooses tools | `python -m scripts.demo_agent` | 8 answers with the tools used |
| 6. Run the assistant | `python app.py` | the `analyst>` prompt |
| 6. Run all tests | `pytest` | all tests pass |
| Optional: browser UI | `uvicorn api.server:app --port 8000`, then in `frontend/`: `npm install`, `npm run dev` | http://localhost:5173 |

The seed script is safe to rerun. `python -m src.seed_data --reset` reloads from scratch and deletes only Customer, Account and Device nodes.

## 4. Use the assistant

```
analyst> /examples
analyst> 6
analyst> Which of those counterparties share a device with him?
analyst> /evidence
analyst> /reset
analyst> /quit
```

Questions to try:

- Which accounts belong to Vikram Rao?
- Show the transaction path between Priya Nair and Divya Menon.
- Which accounts act as common intermediaries?
- Which customers share the same device?
- Explain the connections in Rohan Kapoor's transaction network.
- Why might Arjun Reddy's network deserve further investigation?
- Who shares a device with Rohan Kapoor, and which accounts does that person own?
- Which accounts belong to John Smith? (does not exist: watch it say so)

The patterns hidden in the data are listed in [DATA_PATTERNS.md](DATA_PATTERNS.md). Try to find them with the assistant before you read it.

## 5. How it works

```
question
  -> Strands agent (Groq GPT-OSS) picks a tool
  -> Python tool runs fixed, parameterized Cypher
  -> Neo4j returns relationships and paths (the evidence)
  -> the LLM writes an answer from that evidence only
  -> check_grounding() flags any ID in the answer that was never retrieved
```

| File | What it does |
|---|---|
| `src/graph_db.py` | one Neo4j driver; `run_query(cypher, params)` |
| `src/seed_data.py` | constraints and synthetic data (MERGE, safe to rerun) |
| `src/retrieval.py` | the five graph queries: accounts, paths, intermediaries, shared devices, network |
| `src/llm.py` | grounding rules (system prompt), Groq call, `check_grounding()` |
| `src/agent.py` | retrieval functions as Strands `@tool`s; evidence log |
| `app.py` | terminal interface |

Things to notice:

1. **The graph does the relationship work.** "Follow the money four hops, in time order" is one Cypher pattern: `(a1)-[:SENT_TO*1..4]->(a2)`. Vector search alone cannot do this.
2. **The LLM never writes Cypher.** It picks from fixed, tested queries, so the database access is predictable and safe from injection.
3. **Grounding is checked in code, not only requested in the prompt.** Even so, read the answers: a model can cite real IDs and still misdescribe them (for example, putting a transfer from another day into a "same day" group).

## 6. Exercises (if time allows)

1. **New question type.** Add a retrieval function `find_large_transfers(min_amount)` in `src/retrieval.py`, expose it as a tool in `src/agent.py`, and ask "Which transfers were above 10,000?"
2. **Change the threshold.** `get_customer_network` flags 9,000 to 9,999. Make the agent pass a different range and see which customers appear.
3. **Plant a new pattern.** Add a shared device or a new round trip in `src/seed_data.py`, rerun the seed, and check that the assistant finds it.
4. **Compare models.** Set `GROQ_MODEL=openai/gpt-oss-20b` and rerun `python -m scripts.demo_agent`. Compare speed and answer quality.
5. **Break the grounding.** Remove rule 1 from `SYSTEM_PROMPT` in `src/llm.py` and ask about a customer who does not exist. Does `check_grounding()` catch it?

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| `ServiceUnavailable` / connection refused | Start the database in Neo4j Desktop. Check `NEO4J_URI`. |
| `Database does not exist` | Create the `test` database, or set `NEO4J_DATABASE=neo4j` (required on Community). |
| `NEO4J_PASSWORD is not set` | Create `.env` from `.env.example`. |
| `The graph is empty` | `python -m src.seed_data` |
| `GROQ_API_KEY is not set` | Add it to `.env`. |
| `429 Too Many Requests` from Groq | Free-tier rate limit: wait a minute or switch to `openai/gpt-oss-20b`. |
| `UnicodeEncodeError` on Windows | Already handled in the scripts; if you write your own, call `sys.stdout.reconfigure(encoding="utf-8")`. |
| `pip install` is very slow | Use Python 3.12 or 3.13; some dependencies have no prebuilt 3.14 packages yet. |
| PowerShell: "running scripts is disabled on this system" (`Activate.ps1` or `npm`) | Skip activation and call `.venv\Scripts\python.exe` directly; use `npm.cmd` instead of `npm`. Or run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` for the current window. |
| `run.bat` is "not recognized" in PowerShell | Type `.\run.bat` (PowerShell needs the `.\`). |
| `APIError: Failed to parse tool call arguments as JSON` | Groq rejected a badly formatted tool call. The app already retries once automatically; if it still appears, ask the question again. |
| Answers don't reflect a `.env` change | Restart the backend (control panel: **Restart**) or the terminal app. |
