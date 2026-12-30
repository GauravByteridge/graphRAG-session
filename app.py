"""Module 6: terminal interface for the Bank Transaction Network Intelligence Assistant.

    python app.py

Type a question. Commands:
    /examples   show sample questions
    /evidence   show the tool calls and raw graph evidence behind the last answer
    /reset      start a new conversation (clears agent memory)
    /quit       exit
"""
import json
import sys

from src.agent import ask, create_agent, forget_conversation
from src.graph_db import close_driver, run_query
from src.llm import model_name

EXAMPLES = [
    "Which accounts belong to Vikram Rao?",
    "Show the transaction path between Priya Nair and Divya Menon.",
    "Which accounts act as common intermediaries?",
    "Which customers share the same device?",
    "Explain the connections in Rohan Kapoor's transaction network.",
    "Why might Arjun Reddy's network deserve further investigation?",
    "Who shares a device with Rohan Kapoor, and which accounts does that person own?",
]

BANNER = """
Bank Transaction Network Intelligence Assistant  (GraphRAG workshop, synthetic data)
Neo4j graph + Strands agent + Groq {model}
Answers describe patterns that MAY deserve review. They are not findings of fraud.
Commands: /examples  /evidence  /reset  /quit
"""


def startup_check() -> bool:
    """Fail early with a clear message if Neo4j is down or the graph is not loaded."""
    try:
        n = run_query("MATCH (c:Customer) RETURN count(c) AS n")[0]["n"]
    except Exception as exc:
        print(f"Cannot reach Neo4j: {type(exc).__name__}: {exc}")
        print("Start the database and check .env, then run: python -m scripts.check_connection")
        return False
    if n == 0:
        print("The graph is empty. Load it first: python -m src.seed_data")
        return False
    return True


def show_evidence(last: dict | None) -> None:
    if not last:
        print("No answer yet.")
        return
    if last["used_earlier_evidence"]:
        print("The last answer reused evidence retrieved earlier in this conversation "
              "(no new graph query). Use /reset for a clean start.")
    for i, e in enumerate(last["evidence"], 1):
        print(f"\n[{i}] {e['tool']}({e['args']})")
        print(json.dumps(e["result"], indent=1)[:4000])
    g = last["grounding"]
    print(f"\nIDs cited: {g['ids_mentioned']}  unsupported: {g['unsupported_ids'] or 'none'}"
          f"  wrong person: {g['mismatched_ids'] or 'none'}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(BANNER.format(model=model_name()))
    try:
        if not startup_check():
            return 1
        agent = create_agent()
        last = None
        while True:
            try:
                question = input("\nanalyst> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not question:
                continue
            cmd = question.lower()
            if cmd in ("/quit", "/exit", "quit", "exit"):
                break
            if cmd == "/examples":
                print("\n".join(f"  {i}. {q}" for i, q in enumerate(EXAMPLES, 1)))
                continue
            if cmd.isdigit() and 1 <= int(cmd) <= len(EXAMPLES):
                question = EXAMPLES[int(cmd) - 1]
                print(f"  -> {question}")
            elif cmd == "/evidence":
                show_evidence(last)
                continue
            elif cmd == "/reset":
                forget_conversation(agent)
                agent = create_agent()
                last = None
                print("New conversation started.")
                continue

            try:
                last = ask(agent, question)
            except Exception as exc:  # keep the session alive on API or network errors
                print(f"Error: {type(exc).__name__}: {exc}")
                continue
            tools = ", ".join(t["tool"] for t in last["tools_called"]) or (
                "none (answered from evidence retrieved earlier in this conversation)"
                if last["used_earlier_evidence"] else "none")
            print(f"\n{last['answer']}")
            g = last["grounding"]
            flag = ""
            if g["unsupported_ids"]:
                flag += f"  WARNING: IDs not in evidence: {g['unsupported_ids']}"
            for m in g["mismatched_ids"]:
                flag += (f"  WARNING: {m['id']} written next to {m['name_in_answer']}, "
                         f"but the evidence says {m['id']} is {m['name_in_evidence']}")
            print(f"\n  [graph tools used: {tools}]{flag}")
    finally:
        close_driver()
    print("Goodbye.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
