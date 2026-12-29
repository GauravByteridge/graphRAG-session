"""Module 2: banking Knowledge Graph schema and synthetic data.

All data is invented for the workshop. See docs/DATA_PATTERNS.md for the patterns
that were planted on purpose.

Graph model
  (:Customer {customer_id, name, risk_level})
  (:Account  {account_id, account_type})
  (:Device   {device_id, device_type})
  (:Customer)-[:OWNS]->(:Account)
  (:Customer)-[:USES]->(:Device)
  (:Account)-[:SENT_TO {transaction_id, amount, timestamp}]->(:Account)

Each money transfer is stored as a SENT_TO relationship carrying the transaction
properties, so multi-hop paths are plain relationship traversals.

Run from the project root:
    python -m src.seed_data           # create or update (safe to rerun)
    python -m src.seed_data --reset   # delete workshop data first, then load
"""
import sys

from src.graph_db import close_driver, run_query

CUSTOMERS = [
    {"customer_id": "C001", "name": "Aarav Mehta", "risk_level": "low"},
    {"customer_id": "C002", "name": "Priya Nair", "risk_level": "low"},
    {"customer_id": "C003", "name": "Rohan Kapoor", "risk_level": "medium"},
    {"customer_id": "C004", "name": "Sneha Iyer", "risk_level": "low"},
    {"customer_id": "C005", "name": "Vikram Rao", "risk_level": "high"},
    {"customer_id": "C006", "name": "Ananya Das", "risk_level": "medium"},
    {"customer_id": "C007", "name": "Karan Malhotra", "risk_level": "high"},
    {"customer_id": "C008", "name": "Meera Joshi", "risk_level": "low"},
    {"customer_id": "C009", "name": "Arjun Reddy", "risk_level": "medium"},
    {"customer_id": "C010", "name": "Divya Menon", "risk_level": "low"},
]

# (account_id, account_type, owner customer_id)
ACCOUNTS = [
    ("A001", "savings", "C001"), ("A002", "current", "C001"),
    ("A003", "savings", "C002"),
    ("A004", "current", "C003"), ("A005", "business", "C003"),
    ("A006", "savings", "C004"),
    ("A007", "business", "C005"), ("A008", "current", "C005"),
    ("A009", "savings", "C006"),
    ("A010", "current", "C007"),
    ("A011", "savings", "C008"),
    ("A012", "business", "C009"), ("A013", "current", "C009"),
    ("A014", "savings", "C010"), ("A015", "current", "C010"),
]

DEVICES = [
    {"device_id": "D001", "device_type": "mobile"},
    {"device_id": "D002", "device_type": "mobile"},
    {"device_id": "D003", "device_type": "laptop"},
    {"device_id": "D004", "device_type": "tablet"},
    {"device_id": "D005", "device_type": "mobile"},   # shared by C005, C007, C009
    {"device_id": "D006", "device_type": "laptop"},   # shared by C003, C006
    {"device_id": "D007", "device_type": "desktop"},
    {"device_id": "D008", "device_type": "mobile"},
]

# (customer_id, device_id)
DEVICE_USAGE = [
    ("C001", "D001"), ("C002", "D002"), ("C003", "D003"), ("C004", "D004"),
    ("C005", "D005"), ("C007", "D005"), ("C009", "D005"),   # pattern P4
    ("C003", "D006"), ("C006", "D006"),                     # pattern P3
    ("C008", "D007"), ("C010", "D008"),
]

# (transaction_id, from_account, to_account, amount, ISO timestamp)
TRANSACTIONS = [
    # Background activity
    ("T001", "A002", "A006", 1200, "2025-03-01T09:15:00"),
    ("T002", "A006", "A011", 450, "2025-03-02T11:00:00"),
    ("T003", "A014", "A002", 2500, "2025-03-03T14:30:00"),
    ("T004", "A011", "A014", 300, "2025-03-04T10:05:00"),
    ("T005", "A015", "A001", 800, "2025-03-05T16:45:00"),
    ("T006", "A008", "A013", 5000, "2025-03-06T12:00:00"),
    ("T007", "A002", "A015", 150, "2025-03-07T18:20:00"),
    # P1: fan-in to intermediary A007, then fan-out
    ("T008", "A001", "A007", 4800, "2025-03-10T09:05:00"),
    ("T009", "A003", "A007", 4900, "2025-03-10T09:20:00"),
    ("T010", "A006", "A007", 4700, "2025-03-10T09:40:00"),
    ("T011", "A011", "A007", 4950, "2025-03-10T10:00:00"),
    ("T012", "A007", "A010", 9500, "2025-03-10T11:15:00"),
    ("T013", "A007", "A012", 9400, "2025-03-10T11:30:00"),
    # P2: rapid multi-hop chain A003 -> A007 -> A010 -> A012 -> A015
    ("T014", "A003", "A007", 9800, "2025-03-12T08:00:00"),
    ("T015", "A007", "A010", 9600, "2025-03-12T08:40:00"),
    ("T016", "A010", "A012", 9400, "2025-03-12T09:25:00"),
    ("T017", "A012", "A015", 9200, "2025-03-12T10:10:00"),
    # P3: circular flow A004 -> A009 -> A005 -> A004
    ("T018", "A004", "A009", 15000, "2025-03-15T10:00:00"),
    ("T019", "A009", "A005", 14800, "2025-03-15T13:00:00"),
    ("T020", "A005", "A004", 14500, "2025-03-16T09:00:00"),
    # P5: repeated just-below-10,000 transfers within 45 minutes
    ("T021", "A013", "A008", 9900, "2025-03-18T14:00:00"),
    ("T022", "A013", "A008", 9900, "2025-03-18T14:20:00"),
    ("T023", "A013", "A008", 9850, "2025-03-18T14:45:00"),
    # Background activity
    ("T024", "A009", "A006", 600, "2025-03-20T10:30:00"),
    ("T025", "A014", "A011", 1100, "2025-03-21T15:10:00"),
    ("T026", "A005", "A002", 3200, "2025-03-22T11:45:00"),
    ("T027", "A010", "A013", 2000, "2025-03-23T17:00:00"),
    ("T028", "A012", "A008", 7000, "2025-03-25T12:30:00"),
]

CONSTRAINTS = [
    "CREATE CONSTRAINT customer_id IF NOT EXISTS FOR (c:Customer) REQUIRE c.customer_id IS UNIQUE",
    "CREATE CONSTRAINT account_id IF NOT EXISTS FOR (a:Account) REQUIRE a.account_id IS UNIQUE",
    "CREATE CONSTRAINT device_id IF NOT EXISTS FOR (d:Device) REQUIRE d.device_id IS UNIQUE",
]


def reset() -> None:
    """Delete only the workshop labels, never anything else in the database."""
    run_query("MATCH (n) WHERE n:Customer OR n:Account OR n:Device DETACH DELETE n")


def load() -> None:
    for stmt in CONSTRAINTS:
        run_query(stmt)

    run_query(
        """
        UNWIND $rows AS row
        MERGE (c:Customer {customer_id: row.customer_id})
        SET c.name = row.name, c.risk_level = row.risk_level
        """,
        {"rows": CUSTOMERS},
    )
    run_query(
        """
        UNWIND $rows AS row
        MERGE (a:Account {account_id: row.account_id})
        SET a.account_type = row.account_type
        WITH a, row
        MATCH (c:Customer {customer_id: row.owner})
        MERGE (c)-[:OWNS]->(a)
        """,
        {"rows": [{"account_id": a, "account_type": t, "owner": o} for a, t, o in ACCOUNTS]},
    )
    run_query(
        """
        UNWIND $rows AS row
        MERGE (d:Device {device_id: row.device_id})
        SET d.device_type = row.device_type
        """,
        {"rows": DEVICES},
    )
    run_query(
        """
        UNWIND $rows AS row
        MATCH (c:Customer {customer_id: row.customer_id})
        MATCH (d:Device {device_id: row.device_id})
        MERGE (c)-[:USES]->(d)
        """,
        {"rows": [{"customer_id": c, "device_id": d} for c, d in DEVICE_USAGE]},
    )
    run_query(
        """
        UNWIND $rows AS row
        MATCH (src:Account {account_id: row.src})
        MATCH (dst:Account {account_id: row.dst})
        MERGE (src)-[t:SENT_TO {transaction_id: row.transaction_id}]->(dst)
        SET t.amount = row.amount, t.timestamp = datetime(row.ts)
        """,
        {
            "rows": [
                {"transaction_id": t, "src": s, "dst": d, "amount": amt, "ts": ts}
                for t, s, d, amt, ts in TRANSACTIONS
            ]
        },
    )


def summary() -> dict:
    nodes = run_query(
        "MATCH (n) WHERE n:Customer OR n:Account OR n:Device "
        "RETURN labels(n)[0] AS label, count(*) AS count ORDER BY label"
    )
    rels = run_query(
        "MATCH ()-[r]->() WHERE type(r) IN ['OWNS', 'USES', 'SENT_TO'] "
        "RETURN type(r) AS type, count(*) AS count ORDER BY type"
    )
    return {
        "nodes": {r["label"]: r["count"] for r in nodes},
        "relationships": {r["type"]: r["count"] for r in rels},
    }


def main() -> int:
    try:
        if "--reset" in sys.argv:
            reset()
            print("Removed existing Customer, Account and Device nodes.")
        load()
        s = summary()
        print("Nodes:        ", s["nodes"])
        print("Relationships:", s["relationships"])
        return 0
    finally:
        close_driver()


if __name__ == "__main__":
    raise SystemExit(main())
