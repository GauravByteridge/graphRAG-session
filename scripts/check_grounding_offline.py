"""Module 4 offline check (no Groq key needed): the grounding checker catches invented IDs.
    python -m scripts.check_grounding_offline
"""
from src import retrieval as r
from src.graph_db import close_driver
from src.llm import check_grounding


def main() -> int:
    try:
        evidence = r.get_customer_accounts("Vikram Rao")
    finally:
        close_driver()
    cases = [
        ("Vikram Rao (C005) owns A007 and A008.", True),
        ("Vikram Rao (C005) owns A007, A008 and A099.", False),   # A099 does not exist
        ("A007 received T014 from Priya.", False),                # T014 not in this evidence
        ("No IDs mentioned at all.", True),
    ]
    failures = 0
    for text, expected in cases:
        g = check_grounding(text, evidence)
        ok = g["grounded"] == expected
        failures += not ok
        print(f"[{'PASS' if ok else 'FAIL'}] grounded={g['grounded']} "
              f"unsupported={g['unsupported_ids']}  <- {text!r}")
    print("Grounding checker OK." if not failures else f"{failures} case(s) failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
