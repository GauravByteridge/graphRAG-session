"""Load settings from environment variables (.env file for local development)."""
import os

from dotenv import load_dotenv

load_dotenv()


def get_neo4j_settings() -> dict:
    """Return Neo4j connection settings. Raises if the password is missing."""
    password = os.getenv("NEO4J_PASSWORD")
    if not password:
        raise RuntimeError("NEO4J_PASSWORD is not set. Copy .env.example to .env and fill it in.")
    return {
        "uri": os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        "user": os.getenv("NEO4J_USER", "neo4j"),
        "password": password,
        "database": os.getenv("NEO4J_DATABASE", "neo4j"),
    }
