"""Module 5 check: the Strands agent picks the right graph tool and answers from its results.
    python -m scripts.demo_agent
"""
import sys
import time

from src.agent import ask, create_agent
from src.graph_db import close_driver
from scripts.demo_grounded import FORBIDDEN

# (question, tool the agent is expected to call)
DEMO = [
    ("Which accounts belong to Vikram Rao?", "get_customer_accounts"),
    ("Show the transaction path between Priya Nair and Divya Menon.", "find_transaction_paths"),
    ("Which accounts act as common intermediaries?", "find_common_intermediaries"),
    ("Which customers share the same device?", "find_shared_devices"),
    ("Explain the connections in Rohan Kapoor's transaction network.", "get_customer_network"),
    ("Why might Arjun Reddy's network deserve further investigation?", "get_customer_network"),
    ("Which accounts belong to John Smith?", "get_customer_accounts"),
    # Needs two tools: shared devices first, then the accounts of the people found.
    ("Who shares a device with Rohan Kapoor, and which accounts does that person own?",
     ("find_shared_devices", "get_customer_accounts")),
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    failures = 0
    try:
        for question, expected_tool in DEMO:
            agent = create_agent()  # fresh agent per question: no history carried over
            start = time.perf_counter()
            out = ask(agent, question)
            secs = time.perf_counter() - start
            tools = [t["tool"] for t in out["tools_called"]]
            expected = (expected_tool,) if isinstance(expected_tool, str) else expected_tool
            tools_ok = all(t in tools for t in expected)
            bad = [w for w in FORBIDDEN if w in out["answer"].lower()]
            ok = tools_ok and out["grounding"]["grounded"] and not bad
            failures += not ok
            print(f"\n{'=' * 78}\nQ: {question}\nTools: {out['tools_called']}  ({secs:.1f}s)")
            print(f"{'-' * 78}\n{out['answer']}\n{'-' * 78}")
            print(f"[{'PASS' if ok else 'FAIL'}] expected tools {list(expected)}: "
                  f"{'yes' if tools_ok else 'NO'}, "
                  f"unsupported IDs: {out['grounding']['unsupported_ids'] or 'none'}, "
                  f"forbidden phrases: {bad or 'none'}")
    finally:
        close_driver()
    print(f"\n{'All agent answers passed.' if not failures else f'{failures} answer(s) failed.'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
