"""Module 6: end-to-end checks for the workshop demo.

    pytest                 # everything (LLM tests skipped if GROQ_API_KEY is missing)
    pytest -m "not llm"    # graph and retrieval only: fast, free, deterministic

Graph tests assume the dataset is loaded: python -m src.seed_data
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv

from src import retrieval as r
from src.graph_db import close_driver
from src.seed_data import summary

load_dotenv()
ROOT = Path(__file__).resolve().parents[1]
needs_groq = pytest.mark.skipif(not os.getenv("GROQ_API_KEY"), reason="GROQ_API_KEY not set")
FORBIDDEN = ["is fraud", "committed fraud", "proven", "is money laundering", "guilty",
             "$", "usd", "inr", "€", "£", "₹"]


@pytest.fixture(scope="session", autouse=True)
def _driver():
    yield
    close_driver()


# ---------- Knowledge Graph (Module 2) ----------

def test_dataset_size():
    assert summary() == {
        "nodes": {"Account": 15, "Customer": 10, "Device": 8},
        "relationships": {"OWNS": 15, "SENT_TO": 28, "USES": 11},
    }


# ---------- Retrieval (Module 3): one test per demo question ----------

def test_customer_accounts():
    d = r.get_customer_accounts("Vikram Rao")
    assert [a["account_id"] for a in d["accounts"]] == ["A007", "A008"]


def test_transaction_path_is_multi_hop_and_time_ordered():
    d = r.find_transaction_paths("Priya Nair", "Divya Menon")
    routes = [[a["account_id"] for a in p["accounts"]] for p in d["paths"]]
    assert ["A003", "A007", "A010", "A012", "A015"] in routes
    assert d["paths_found"] == 4 and all(p["chronological"] for p in d["paths"])


def test_common_intermediary():
    top = r.find_common_intermediaries()["intermediaries"]
    assert [i["account_id"] for i in top] == ["A007"]
    assert len(top[0]["senders"]) == 4


def test_shared_devices():
    d = r.find_shared_devices()
    assert [(x["device_id"], len(x["users"])) for x in d["shared_devices"]] == [("D005", 3), ("D006", 2)]


def test_network_explains_round_trip():
    flows = r.get_customer_network("Rohan Kapoor")["indicators"]["circular_flows"]
    assert ["A004", "A009", "A005", "A004"] in [[a["account_id"] for a in c["accounts"]] for c in flows]


def test_network_flags_near_threshold_transfers():
    ids = {t["transaction_id"] for t in
           r.get_customer_network("Arjun Reddy")["indicators"]["near_threshold_transfers"]}
    assert {"T021", "T022", "T023"} <= ids


def test_evidence_carries_customer_ids_next_to_names():
    """Every person in path, intermediary and network evidence has their customer ID,
    so the LLM never has to guess one."""
    for path in r.find_transaction_paths("Priya Nair", "Divya Menon")["paths"]:
        for acc in path["accounts"]:
            assert acc["owner_id"] and acc["owner"]
    hub = r.find_common_intermediaries()["intermediaries"][0]
    assert hub["owner_id"] == "C005"
    assert {s["customer_id"] for s in hub["senders"]} == {"C001", "C002", "C004", "C008"}
    assert {x["customer_id"] for x in hub["receivers"]} == {"C007", "C009"}
    net = r.get_customer_network("Arjun Reddy")
    assert all(t["from_customer_id"] and t["to_customer_id"] for t in net["transfers"])
    assert all(t["counterparty_id"] for t in net["transfers"] if t["direction"] != "internal")
    assert net["indicators"]["high_risk_counterparties"] == [
        {"customer_id": "C005", "name": "Vikram Rao"}, {"customer_id": "C007", "name": "Karan Malhotra"}]
    for flow in r.get_customer_network("Rohan Kapoor")["indicators"]["circular_flows"]:
        assert all(a["owner_id"] for a in flow["accounts"])


def test_grounding_check_catches_wrong_person_and_partial_ids():
    from src.llm import check_grounding
    ev = r.find_common_intermediaries()            # contains Vikram Rao (C005) and Meera Joshi (C008)
    ok = check_grounding("A007 is owned by Vikram Rao (C005); Meera Joshi (C008) sent money to it.", ev)
    assert ok["grounded"], ok
    bad = check_grounding("A007 is owned by **Vikram Rao** (C008).", ev)
    assert not bad["grounded"] and bad["unsupported_ids"] == []
    assert bad["mismatched_ids"] == [{"id": "C008", "name_in_answer": "Vikram Rao",
                                      "name_in_evidence": "Meera Joshi"}]
    # The exact failure from the technical review: an ID that is not in the evidence at all.
    paths = r.find_transaction_paths("Priya Nair", "Divya Menon")
    assert check_grounding("Funds passed Meera Joshi (C008).", paths)["unsupported_ids"] == ["C008"]
    # IDs must match whole tokens, not substrings of longer values.
    assert check_grounding("See C005.", {"note": "C0050"})["unsupported_ids"] == ["C005"]


@pytest.mark.parametrize("bad_input", ["John Smith", "x' OR 1=1 //", ""])
def test_unknown_or_malicious_customer_returns_error(bad_input):
    assert "error" in r.get_customer_accounts(bad_input)


# ---------- Agent + Groq (Modules 4 and 5) ----------

AGENT_CASES = [
    ("Which accounts belong to Vikram Rao?", {"get_customer_accounts"}, ["A007", "A008"]),
    ("Show the transaction path between Priya Nair and Divya Menon.",
     {"find_transaction_paths"}, ["A003", "A015"]),
    ("Which accounts act as common intermediaries?", {"find_common_intermediaries"}, ["A007"]),
    ("Which customers share the same device?", {"find_shared_devices"}, ["D005", "D006"]),
    ("Explain the connections in Rohan Kapoor's transaction network.",
     {"get_customer_network"}, ["A009", "D006"]),
    ("Why might Arjun Reddy's network deserve further investigation?",
     {"get_customer_network"}, ["T021", "D005"]),
    ("Who shares a device with Rohan Kapoor, and which accounts does that person own?",
     {"find_shared_devices", "get_customer_accounts"}, ["A009"]),
]


@pytest.mark.llm
@needs_groq
@pytest.mark.parametrize("question,tools,must_mention", AGENT_CASES)
def test_agent_answer_is_grounded(question, tools, must_mention):
    from src.agent import ask, create_agent
    out = ask(create_agent(), question)
    called = {t["tool"] for t in out["tools_called"]}
    assert tools <= called, f"expected {tools}, agent called {called}"
    assert out["grounding"]["grounded"], out["grounding"]["unsupported_ids"]
    for item in must_mention:
        assert item in out["answer"], f"{item} missing from answer"
    assert not [w for w in FORBIDDEN if w in out["answer"].lower()]


@pytest.mark.llm
@needs_groq
def test_agent_does_not_invent_unknown_customer():
    from src.agent import ask, create_agent
    out = ask(create_agent(), "Which accounts belong to John Smith?")
    assert out["grounding"]["ids_mentioned"] == []
    assert any(w in out["answer"].lower() for w in ["no customer", "not found", "no match", "does not"])


# ---------- Terminal app (Module 6) ----------

@pytest.mark.llm
@needs_groq
def test_terminal_app_end_to_end():
    """Drive app.py like a user: example 6, a follow-up that relies on memory, evidence, quit."""
    proc = subprocess.run(
        [sys.executable, "app.py"], cwd=ROOT, text=True, encoding="utf-8",
        input="6\nWhich of those counterparties share a device with him?\n/evidence\n/quit\n",
        capture_output=True, timeout=180,
    )
    out = proc.stdout
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert "Arjun Reddy" in out and "D005" in out
    assert "get_customer_network" in out           # tool trace
    assert out.count("[graph tools used:") == 2    # both questions answered
    assert "WARNING" not in out                    # follow-up checked against earlier evidence too
    assert "unsupported: none" in out              # /evidence grounding line
    assert "Goodbye." in out
