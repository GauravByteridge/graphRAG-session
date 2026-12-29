"""Thin Neo4j access layer. All Cypher in this project runs through run_query()."""
from neo4j import GraphDatabase

from src.config import get_neo4j_settings

_driver = None


def get_driver():
    """Create the driver once and reuse it."""
    global _driver
    if _driver is None:
        s = get_neo4j_settings()
        _driver = GraphDatabase.driver(s["uri"], auth=(s["user"], s["password"]))
    return _driver


def run_query(cypher: str, params: dict | None = None) -> list[dict]:
    """Run a parameterized Cypher query and return rows as dictionaries."""
    database = get_neo4j_settings()["database"]
    records, _, _ = get_driver().execute_query(
        cypher, parameters_=params or {}, database_=database
    )
    return [r.data() for r in records]


def close_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None
