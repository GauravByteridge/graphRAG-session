"""Module 2 check: confirm the seeded graph has the expected size and planted patterns.
    python -m scripts.verify_graph
"""
from src.graph_db import close_driver, run_query
from src.seed_data import summary

EXPECTED = {
    "nodes": {"Account": 15, "Customer": 10, "Device": 8},
    "relationships": {"OWNS": 15, "SENT_TO": 28, "USES": 11},
}

CHECKS = [
    (
        "P1 A007 receives from 5 transfers and sends 3",
        """MATCH (a:Account {account_id: 'A007'})
           RETURN COUNT { ()-[:SENT_TO]->(a) } AS inbound,
                  COUNT { (a)-[:SENT_TO]->() } AS outbound""",
        lambda r: r[0]["inbound"] == 5 and r[0]["outbound"] == 3,
    ),
    (
        "P2 4-hop chain A003 -> A015 exists",
        """MATCH p = (:Account {account_id: 'A003'})-[:SENT_TO*4]->(:Account {account_id: 'A015'})
           RETURN count(p) AS paths""",
        lambda r: r[0]["paths"] >= 1,
    ),
    (
        "P3 3-step cycle returns to A004",
        """MATCH p = (a:Account {account_id: 'A004'})-[:SENT_TO*3]->(a)
           RETURN count(p) AS cycles""",
        lambda r: r[0]["cycles"] == 1,
    ),
    (
        "P3 C003 and C006 share device D006",
        """MATCH (:Customer {customer_id: 'C003'})-[:USES]->(d:Device)<-[:USES]-(:Customer {customer_id: 'C006'})
           RETURN collect(d.device_id) AS devices""",
        lambda r: r[0]["devices"] == ["D006"],
    ),
    (
        "P4 device D005 used by C005, C007, C009",
        """MATCH (c:Customer)-[:USES]->(:Device {device_id: 'D005'})
           RETURN collect(c.customer_id) AS customers""",
        lambda r: sorted(r[0]["customers"]) == ["C005", "C007", "C009"],
    ),
    (
        "P5 3 transfers A013 -> A008 between 9,000 and 9,999",
        """MATCH (:Account {account_id: 'A013'})-[t:SENT_TO]->(:Account {account_id: 'A008'})
           WHERE 9000 <= t.amount < 10000
           RETURN count(t) AS n""",
        lambda r: r[0]["n"] == 3,
    ),
]


def main() -> int:
    failures = 0
    try:
        s = summary()
        ok = s == EXPECTED
        failures += not ok
        print(f"[{'PASS' if ok else 'FAIL'}] counts {s}")
        for name, cypher, check in CHECKS:
            ok = check(run_query(cypher))
            failures += not ok
            print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    finally:
        close_driver()
    print("All checks passed." if not failures else f"{failures} check(s) failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
