"""API checks for the React frontend's backend (api/server.py). No server needs to be running.

    pytest tests/test_api.py
"""
import os

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from api.server import app

load_dotenv()
client = TestClient(app)
needs_groq = pytest.mark.skipif(not os.getenv("GROQ_API_KEY"), reason="GROQ_API_KEY not set")


def test_health_reports_loaded_graph():
    body = client.get("/api/health").json()
    assert body["neo4j"] == "ok" and body["customers"] == 10


def test_examples():
    assert len(client.get("/api/examples").json()) == 7


@pytest.mark.parametrize("payload", [{}, {"question": ""}, {"question": "x" * 1001}])
def test_ask_rejects_invalid_input(payload):
    assert client.post("/api/ask", json=payload).status_code == 422


@pytest.mark.llm
@needs_groq
def test_conversation_with_follow_up_and_reset():
    r1 = client.post("/api/ask", json={"question": "Why might Arjun Reddy's network deserve further investigation?"}).json()
    sid = r1["session_id"]
    assert [t["tool"] for t in r1["tools_called"]] == ["get_customer_network"]
    assert r1["grounding"]["grounded"] and r1["evidence"]

    # Same session: the follow-up can rely on earlier evidence and must still be grounded.
    r2 = client.post("/api/ask", json={"question": "Which of those counterparties share a device with him?",
                                       "session_id": sid}).json()
    assert r2["session_id"] == sid
    assert r2["grounding"]["grounded"], r2["grounding"]["unsupported_ids"]

    assert client.post("/api/reset", json={"session_id": sid}).json() == {"ok": True}
    r3 = client.post("/api/ask", json={"question": "Which accounts belong to Vikram Rao?",
                                       "session_id": sid}).json()
    assert r3["session_id"] != sid   # old session is gone, a new one was started
