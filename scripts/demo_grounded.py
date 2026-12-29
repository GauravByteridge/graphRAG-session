"""Module 4 check: retrieval -> Groq for each demo question, with a grounding check.

Here the retrieval function for each question is chosen by hand. In Module 5 the
Strands agent chooses it.
    python -m scripts.demo_grounded
"""
import sys

from src import retrieval as r
from src.graph_db import close_driver
from src.llm import answer_from_evidence, check_grounding, get_client, model_name

DEMO = [
    ("Which accounts belong to Vikram Rao?",
     lambda: r.get_customer_accounts("Vikram Rao")),
    ("Show the transaction path between Priya Nair and Divya Menon.",
     lambda: r.find_transaction_paths("Priya Nair", "Divya Menon")),
    ("Which accounts act as common intermediaries?",
     lambda: r.find_common_intermediaries()),
    ("Which customers share the same device?",
     lambda: r.find_shared_devices()),
    ("Explain the connections in Rohan Kapoor's transaction network.",
     lambda: r.get_customer_network("Rohan Kapoor")),
    ("Why might Arjun Reddy's network deserve further investigation?",
     lambda: r.get_customer_network("Arjun Reddy")),
    # Negative case: the graph has nothing, so the model must say so.
    ("Which accounts belong to John Smith?",
     lambda: r.get_customer_accounts("John Smith")),
]

# Accusations, plus currencies (the synthetic data has none, so any currency is invented).
FORBIDDEN = ["is fraud", "committed fraud", "proven", "is money laundering", "guilty",
             "$", "usd", "inr", "€", "£", "₹"]


def main() -> int:
    # Windows consoles default to cp1252; LLM answers often contain Unicode characters.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    failures = 0
    print(f"Model: {model_name()}")
    try:
        get_client()
    except RuntimeError as exc:
        print(f"Cannot run: {exc}")
        return 1
    try:
        for question, retrieve in DEMO:
            evidence = retrieve()
            answer = answer_from_evidence(question, evidence)
            g = check_grounding(answer, evidence)
            bad_words = [w for w in FORBIDDEN if w in answer.lower()]
            ok = g["grounded"] and not bad_words
            failures += not ok
            print(f"\n{'=' * 78}\nQ: {question}\n{'-' * 78}\n{answer}\n{'-' * 78}")
            print(f"[{'PASS' if ok else 'FAIL'}] IDs cited: {len(g['ids_mentioned'])}, "
                  f"unsupported: {g['unsupported_ids'] or 'none'}, "
                  f"forbidden phrases: {bad_words or 'none'}")
    finally:
        close_driver()
    print(f"\n{'All answers grounded.' if not failures else f'{failures} answer(s) failed.'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
