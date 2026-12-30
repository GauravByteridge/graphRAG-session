"""Thin Neo4j access layer. All Cypher in this project runs through run_query()."""
from neo4j import GraphDatabase
from neo4j.time import Date, DateTime, Duration, Time

from src.config import get_neo4j_settings

_driver = None
_TEMPORAL_TYPES = (DateTime, Date, Time, Duration)


def get_driver():
    """Create the driver once and reuse it."""
    global _driver
    if _driver is None:
        s = get_neo4j_settings()
        _driver = GraphDatabase.driver(s["uri"], auth=(s["user"], s["password"]))
    return _driver


def _jsonify(value):
    """Recursively convert Neo4j temporal types (DateTime/Date/Time/Duration) to ISO
    strings. These are driver-native classes, not subclasses of datetime.datetime, so
    without this FastAPI's jsonable_encoder serializes their private __dict__ instead
    of a readable value."""
    if isinstance(value, _TEMPORAL_TYPES):
        return str(value)
    if isinstance(value, dict):
        return {k: _jsonify(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonify(v) for v in value]
    return value


def run_query(cypher: str, params: dict | None = None) -> list[dict]:
    """Run a parameterized Cypher query and return rows as dictionaries."""
    database = get_neo4j_settings()["database"]
    records, _, _ = get_driver().execute_query(
        cypher, parameters_=params or {}, database_=database
    )
    return [_jsonify(r.data()) for r in records]


def close_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None
