"""Module 3 check: run each retrieval function on a demo question and verify the evidence.
    python -m scripts.demo_retrieval            # pass/fail summary
    python -m scripts.demo_retrieval --show     # also print the JSON evidence
"""
import json
import sys

from src.graph_db import close_driver
from src import retrieval as r

SHOW = "--show" in sys.argv


def show(title: str, data: dict) -> None:
    if SHOW:
        print(f"\n--- {title}\n{json.dumps(data, indent=2)}")


def main() -> int:
    results = []

    def check(name: str, ok: bool) -> None:
        results.append(ok)
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")

    try:
        d = r.get_customer_accounts("Vikram")
        show("Accounts of Vikram", d)
        check("Vikram Rao owns A007 and A008",
              [a["account_id"] for a in d["accounts"]] == ["A007", "A008"])

        d = r.find_transaction_paths("Priya Nair", "Divya Menon")
        show("Paths Priya -> Divya", d)
        routes = [[a["account_id"] for a in p["accounts"]] for p in d["paths"]]
        check("Priya -> Divya includes the 4-hop chain A003-A007-A010-A012-A015",
              ["A003", "A007", "A010", "A012", "A015"] in routes)
        check("Priya -> Divya returns only time-ordered paths (4 of 6)",
              d["paths_found"] == 4 and all(p["chronological"] for p in d["paths"]))
        check("Disabling the time filter returns all 6 paths",
              r.find_transaction_paths("C002", "C010", chronological_only=False)["paths_found"] == 6)

        d = r.find_common_intermediaries()
        show("Common intermediaries", d)
        check("A007 is the top intermediary with 4 senders",
              d["intermediaries"][0]["account_id"] == "A007"
              and len(d["intermediaries"][0]["senders"]) == 4)

        d = r.find_shared_devices()
        show("Shared devices", d)
        check("Shared devices are D005 (3 users) and D006 (2 users)",
              [(x["device_id"], len(x["users"])) for x in d["shared_devices"]]
              == [("D005", 3), ("D006", 2)])

        d = r.get_customer_network("Rohan Kapoor")
        show("Network of Rohan Kapoor", d)
        check("Rohan Kapoor has the A004 -> A009 -> A005 -> A004 round trip",
              any([a["account_id"] for a in c["accounts"]] == ["A004", "A009", "A005", "A004"]
                  for c in d["indicators"]["circular_flows"]))
        check("Rohan's internal transfer T020 is listed once, as 'internal'",
              [t["direction"] for t in d["transfers"] if t["transaction_id"] == "T020"]
              == ["internal"])
        check("Low-risk Aarav Mehta has no circular flows (background cycles are not time-ordered)",
              r.get_customer_network("Aarav")["indicators"]["circular_flows"] == [])

        d = r.get_customer_network("C009")
        show("Network of Arjun Reddy", d)
        check("Arjun Reddy has 3 near-threshold transfers (T021-T023) plus chain hops",
              {"T021", "T022", "T023"}
              <= {t["transaction_id"] for t in d["indicators"]["near_threshold_transfers"]})

        check("Unknown customer returns an error, not invented data",
              "error" in r.get_customer_accounts("Nobody Here"))
        check("Injection-style input is treated as plain text",
              "error" in r.get_customer_accounts("x' OR 1=1 //"))
    finally:
        close_driver()

    failed = results.count(False)
    print("All retrieval checks passed." if not failed else f"{failed} check(s) failed.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
