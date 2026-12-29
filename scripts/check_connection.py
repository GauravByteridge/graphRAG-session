"""Module 1 check: can Python reach Neo4j? Run from the project root:
    python -m scripts.check_connection
"""
from src.graph_db import close_driver, get_driver, run_query


def main() -> int:
    try:
        get_driver().verify_connectivity()
        row = run_query(
            "CALL dbms.components() YIELD name, versions, edition "
            "RETURN name, versions[0] AS version, edition"
        )[0]
        count = run_query("MATCH (n) RETURN count(n) AS nodes")[0]["nodes"]
        print(f"Connected to {row['name']} {row['version']} ({row['edition']})")
        print(f"Nodes currently in the database: {count}")
        return 0
    except Exception as exc:  # workshop-friendly: show the cause, not a stack trace
        print(f"Connection FAILED: {type(exc).__name__}: {exc}")
        return 1
    finally:
        close_driver()


if __name__ == "__main__":
    raise SystemExit(main())
