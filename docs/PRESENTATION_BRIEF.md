# Presentation brief: Bank Transaction Network Intelligence Assistant (GraphRAG)

Paste this whole file into ChatGPT with a request such as:
"Using this brief, write a 15-minute presentation script with slide titles, speaker notes, and live demo steps."

Facts below were read from the live Neo4j database (`test`) and the source code on 30 Dec 2026.
All data is synthetic. Detected patterns are investigation leads, not proof of fraud.

---

## 1. What the project is

A GraphRAG demo for a bank's financial-crime analysts. Transactions, customers, accounts and
devices are stored as a graph in Neo4j. An AI agent answers plain-English questions by running
fixed graph queries and then writing an answer only from what the queries returned. A
grounding check verifies every ID in the answer against that evidence.

It has two parts:

| Part | URL | What it does |
|---|---|---|
| Q&A chat | `http://127.0.0.1:5173/` | Ask questions about the workshop graph in plain English |
| Live Financial Crime Investigation Lab | `http://127.0.0.1:5173/live-investigation` | Create customers, accounts and transfers live; set a checkpoint; detect suspicious patterns in the new activity; get an AI explanation |

A control panel at `http://127.0.0.1:8090` (started by `run.bat`) starts and stops the backend
and frontend, edits `.env`, and shows logs.

## 2. Technology stack and AI model

| Layer | Technology |
|---|---|
| Graph database | Neo4j (Desktop), database `test`, Cypher |
| Backend API | Python, FastAPI, Uvicorn (port 8000) |
| AI agent framework | Strands Agents |
| LLM | Groq, model `openai/gpt-oss-120b` (switchable to `openai/gpt-oss-20b`), temperature 0.2, reasoning effort low |
| Frontend | React + Vite (port 5173), React Router (2 routes) |

## 3. Graph data model

### Node labels (6)

| Label | Count | Properties |
|---|---|---|
| `Customer` | 18 (10 workshop, 8 lab) | `customer_id`, `name`, `risk_level` (low/medium/high). Lab customers also have `occupation`, `business_type`, `account_status`, `investigation_status`, `historical_alert_count`, `demo`, `created_at` |
| `Account` | 19 (15 workshop, 4 lab) | `account_id`, `account_type` (savings/current/business), lab: `demo`, `created_at` |
| `Device` | 8 | `device_id`, `device_type` (mobile/laptop/tablet/desktop) |
| `Investigation` | 3 (lab history) | `investigation_id`, `type`, `status`, `date`, `description`, `demo` |
| `RiskIndicator` | 3 (lab history) | `indicator_id`, `type`, `severity`, `description`, `demo` |
| `InvestigationCheckpoint` | 1 | `timestamp`, `description`, `session_id` (the lab's "known-good baseline" marker) |

A `Business` label is defined (unique `business_id` constraint) but has no nodes yet.

### Relationship types (6)

| Pattern | Count | Properties |
|---|---|---|
| `(:Customer)-[:OWNS]->(:Account)` | 19 | none |
| `(:Customer)-[:USES]->(:Device)` | 11 | none |
| `(:Account)-[:SENT_TO]->(:Account)` | 34 (28 workshop, 6 lab) | `transaction_id`, `amount`, `timestamp`, lab: `demo`, `created_at` |
| `(:Customer)-[:HAS_ALERT]->(:Investigation)` | 4 | `date` |
| `(:Investigation)-[:INVOLVES]->(:Customer)` | 4 | none |
| `(:Investigation)-[:HAS_INDICATOR]->(:RiskIndicator)` | 3 | none |

Key design point: **a transaction is a `SENT_TO` relationship, not a node.** A money trail is then
a plain path, e.g. `(a)-[:SENT_TO*2..4]->(b)`, which is what makes multi-hop questions one query.

Lab data is marked `demo: true`, so it can be reset without touching the workshop data.

## 4. Workshop data (seeded by `python -m src.seed_data`)

### Customers and accounts

| Customer | Name | Risk | Accounts | Device |
|---|---|---|---|---|
| C001 | Aarav Mehta | low | A001 savings, A002 current | D001 |
| C002 | Priya Nair | low | A003 savings | D002 |
| C003 | Rohan Kapoor | medium | A004 current, A005 business | D003, D006 |
| C004 | Sneha Iyer | low | A006 savings | D004 |
| C005 | Vikram Rao | high | A007 business, A008 current | D005 |
| C006 | Ananya Das | medium | A009 savings | D006 |
| C007 | Karan Malhotra | high | A010 current | D005 |
| C008 | Meera Joshi | low | A011 savings | D007 |
| C009 | Arjun Reddy | medium | A012 business, A013 current | D005 |
| C010 | Divya Menon | low | A014 savings, A015 current | D008 |

Shared devices: **D005** (mobile) used by Vikram Rao, Karan Malhotra and Arjun Reddy;
**D006** (laptop) used by Rohan Kapoor and Ananya Das.

### Planted patterns (the demo's "story")

| ID | Pattern | Where | Transactions |
|---|---|---|---|
| P1 | Common intermediary (fan-in, fan-out): four unrelated customers each send 4,700 to 4,950 to one business account within one hour; it forwards 9,500 and 9,400 soon after | A007 (Vikram Rao). Senders A001, A003, A006, A011. Receivers A010, A012 | T008 to T013 (10 Mar 2025) |
| P2 | Rapid multi-hop chain: 4 hops in about 2 hours, amount shrinking each hop (9,800 to 9,200) | A003 Priya Nair → A007 Vikram Rao → A010 Karan Malhotra → A012 Arjun Reddy → A015 Divya Menon | T014 to T017 (12 Mar 2025) |
| P3 | Circular flow + shared device: money leaves Rohan Kapoor, passes through Ananya Das, returns within a day; both use laptop D006 | A004 → A009 → A005 → A004 | T018 to T020 (15 to 16 Mar 2025) |
| P4 | Shared device across high/medium-risk customers who also sit on the P2 chain | D005: Vikram Rao, Karan Malhotra, Arjun Reddy | device links |
| P5 | Repeated just-below-threshold transfers (possible structuring below 10,000): three transfers of 9,850 to 9,900 in 45 minutes | A013 Arjun Reddy → A008 Vikram Rao | T021 to T023 (18 Mar 2025) |

T001 to T007 and T024 to T028 are ordinary background activity, so the patterns don't stand out trivially.

## 5. Investigation Lab data (seeded by `python -m src.lab_seed_historical`)

### Lab customers (all `demo: true`)

| ID | Name | Risk | Occupation | Investigation status | Account |
|---|---|---|---|---|---|
| C201 | Rahul Verma | high | Import/Export Business | under review | A201 |
| C202 | Amit Sharma | low | Small Business Owner | none | A202 |
| C203 | Neha Singh | low | Consultant | none | A203 |
| C204 | Karan Patel | medium | Retail Business | under review | — |
| C205 | Priya Mehta | low | Salaried | none | — |
| C206 | Vikram Rao | high | Trading Business | monitoring | A206 |
| C207 | Sneha Kapoor | low | Freelancer | none | — |
| C208 | Arjun Malhotra | low | Business Owner | none | — |

Accounts A201, A202, A203 and A206 are created by the lab's **Load 4-Customer Scenario** button.

### Historical investigations (pre-seeded)

| ID | Type | Status | Date | Involves | Indicator |
|---|---|---|---|---|---|
| INV001 | unusual_activity | closed | 15 Feb 2025 | Rahul Verma | rapid_sequence (medium): multiple transactions within a short window |
| INV002 | shared_device | monitoring | 1 Mar 2025 | Priya Mehta, Sneha Kapoor | device_sharing (high): multiple high-risk customers on one device |
| INV003 | pattern | closed | 10 Mar 2025 | Amit Sharma | structuring (medium): multiple transactions just below the reporting threshold |

### The demo scenario (layering chain)

Rahul Verma → Amit Sharma → Neha Singh → Vikram Rao, with ₹9,800, ₹9,700 and ₹9,500 a few
minutes apart. Rahul and Vikram have prior alerts, which the investigation shows as context.

## 6. The AI agent's tools (what the chat can answer)

The agent does not write its own Cypher. It picks one of these fixed, parameterized queries:

| Tool | Answers questions like |
|---|---|
| `get_customer_accounts` | Which accounts belong to Vikram Rao? |
| `find_transaction_paths` | Show the money path between Priya Nair and Divya Menon (time-ordered, up to 6 hops) |
| `find_common_intermediaries` | Which accounts act as common intermediaries / hubs? |
| `find_shared_devices` | Which customers share the same device? |
| `get_customer_network` | Why might Arjun Reddy's network deserve review? (round trips, near-threshold amounts, high-risk counterparties) |
| `get_recent_transactions` | Which is the latest transaction? (newest first, optional customer filter) |
| `detect_new_suspicious_activity` | Has any new suspicious activity appeared since the checkpoint? (lab) |

Grounding check: after each answer, every customer/account/transaction ID it mentions is
matched against the retrieved evidence. The UI shows a green chip if all IDs are found, and a
red warning if an ID is missing from the evidence or written next to the wrong customer.

## 7. Investigation Lab detection rules (`src/lab_investigation.py`)

Only transfers saved after the checkpoint are analyzed.

1. **Multi-hop chain:** 2 to 4 transfers forming a time-ordered path, no account repeated, and
   either completed within 30 minutes or with at least 2 amounts between ₹9,000 and ₹9,999.
2. **Structuring indicator:** at least 2 transfers between the same pair of accounts, each between ₹9,000 and ₹9,999.

Severity points: hops (2 → +1, 3+ → +2), repeated transfers (2 → +1, 3+ → +2), time window
(≤30 min → +1, ≤15 min → +2), near-threshold amounts (2 → +1, 3+ → +2).
**High ≥ 5, medium 3 to 4, low below 3.** Shared devices and historical alerts are shown as context.

The detection is deterministic Cypher; the LLM only writes the explanation. That keeps the
findings repeatable and auditable.

## 8. Suggested live demo flow

1. Q&A chat: "Which accounts belong to Vikram Rao?" (simple lookup, show evidence panel)
2. "Show the transaction path between Priya Nair and Divya Menon." (P2, 4 hops)
3. "Which accounts act as common intermediaries?" (P1, A007)
4. "Which customers share the same device?" (P4/D005 and D006)
5. "Why might Rohan Kapoor's network deserve further investigation?" (P3 circular flow + shared laptop)
6. Open the Lab → Customers → Load 4-Customer Scenario.
7. Investigation → Set Checkpoint.
8. Transactions → create Rahul → Amit (₹9,800), Amit → Neha (₹9,700), Neha → Vikram (₹9,500), 5 minutes apart.
9. Investigation → Run Investigation → show the high-severity chain, the indicators, and the AI explanation.
10. Back in chat: "Which is the latest transaction?"

## 9. Why a graph (talking points)

- A money trail is a path. In a graph it's one pattern (`SENT_TO*2..4`); in SQL it needs a self-join per hop.
- Plain RAG (vector search over text) can't find a path through transfers, because no document describes it.
- The LLM can only describe retrieved evidence, and the grounding check flags any invented ID.

## 10. Honest limitations (good for Q&A)

- The chat only answers what its 7 tools cover; it doesn't write arbitrary Cypher (text-to-Cypher was avoided for safety and accuracy).
- Detection rules are hand-written thresholds; they won't find patterns nobody wrote a rule for.
- Each chat answer needs an LLM call (a few seconds).
- Single-analyst workshop: one global checkpoint, no authentication.
