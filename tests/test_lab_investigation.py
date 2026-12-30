"""Tests for lab investigation detection logic.

These tests create synthetic transaction patterns and verify detection.
No LLM calls required.

    pytest tests/test_lab_investigation.py -v
"""
import time

import pytest

from src import lab_investigation, lab_operations as lab
from src.graph_db import close_driver, run_query


@pytest.fixture(scope="module", autouse=True)
def _driver():
    """Ensure driver is closed after all tests."""
    yield
    close_driver()


@pytest.fixture(autouse=True)
def cleanup():
    """Clean up all demo data before and after each test."""
    run_query("MATCH (n) WHERE n.demo = true DETACH DELETE n")
    run_query("MATCH (cp:InvestigationCheckpoint {session_id: 'default'}) DELETE cp")
    yield
    run_query("MATCH (n) WHERE n.demo = true DETACH DELETE n")
    run_query("MATCH (cp:InvestigationCheckpoint {session_id: 'default'}) DELETE cp")


def setup_4_customer_chain():
    """Create 4 customers and accounts for testing."""
    customers = [
        {"customer_id": "C901", "name": "Test Customer 1", "risk_level": "high"},
        {"customer_id": "C902", "name": "Test Customer 2", "risk_level": "low"},
        {"customer_id": "C903", "name": "Test Customer 3", "risk_level": "low"},
        {"customer_id": "C904", "name": "Test Customer 4", "risk_level": "high"},
    ]
    
    accounts = [
        ("A901", "current", "C901"),
        ("A902", "savings", "C902"),
        ("A903", "current", "C903"),
        ("A904", "business", "C904"),
    ]
    
    for c in customers:
        lab.create_customer(c)
    
    for acc_id, acc_type, owner in accounts:
        lab.create_account({"account_id": acc_id, "account_type": acc_type}, owner)
    
    return customers, accounts


def test_no_patterns_when_no_checkpoint():
    """Test that detection fails gracefully when no checkpoint is set."""
    result = lab_investigation.detect_new_suspicious_patterns()
    assert "error" in result
    assert "checkpoint" in result["error"].lower()


def test_no_patterns_when_no_new_transactions():
    """Test that no patterns are detected when no new transactions exist."""
    setup_4_customer_chain()
    
    # Set checkpoint
    lab.set_checkpoint("Test checkpoint")
    
    # Don't create any transactions
    result = lab_investigation.detect_new_suspicious_patterns()
    
    assert result["new_transactions"] == []
    assert result["patterns_detected"] == []
    assert result["summary"]["total_new_transactions"] == 0


def test_transactions_before_checkpoint_not_detected():
    """Test that transactions created before checkpoint are not flagged."""
    setup_4_customer_chain()
    
    # Create transaction
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 9800.0,
        "timestamp": "2025-03-20T10:00:00"
    })
    
    time.sleep(0.1)
    
    # Set checkpoint AFTER transaction
    lab.set_checkpoint("After transaction")
    
    # Detection should find nothing
    result = lab_investigation.detect_new_suspicious_patterns()
    assert result["summary"]["total_new_transactions"] == 0


def test_detect_rapid_multi_hop_chain():
    """Test detection of rapid multi-hop transaction chain."""
    setup_4_customer_chain()
    
    # Set checkpoint first
    lab.set_checkpoint("Before transactions")
    time.sleep(0.1)
    
    # Create 3-hop chain with near-threshold amounts within 15 minutes
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 9800.0,
        "timestamp": "2025-03-20T14:00:00"
    })
    
    lab.create_transaction({
        "transaction_id": "T902",
        "from_account": "A902",
        "to_account": "A903",
        "amount": 9700.0,
        "timestamp": "2025-03-20T14:08:00"
    })
    
    lab.create_transaction({
        "transaction_id": "T903",
        "from_account": "A903",
        "to_account": "A904",
        "amount": 9500.0,
        "timestamp": "2025-03-20T14:14:00"
    })
    
    # Detect patterns
    result = lab_investigation.detect_new_suspicious_patterns()
    
    assert result["summary"]["total_new_transactions"] == 3
    assert result["summary"]["patterns_found"] >= 1
    
    # Find the multi-hop pattern
    multi_hop_patterns = [p for p in result["patterns_detected"] if p["type"] == "rapid_multi_hop_chain"]
    assert len(multi_hop_patterns) >= 1
    
    pattern = multi_hop_patterns[0]
    assert pattern["hop_count"] == 3
    assert pattern["minutes_span"] <= 15
    assert pattern["near_threshold_count"] == 3
    assert pattern["severity"] in ["medium", "high"]


def test_detect_structuring_pattern():
    """Test detection of structuring: multiple near-threshold transactions."""
    setup_4_customer_chain()
    
    lab.set_checkpoint("Before transactions")
    time.sleep(0.1)
    
    # Create 3 transactions between same sender/receiver, all near threshold
    for i, amount in enumerate([9900, 9850, 9800], start=1):
        lab.create_transaction({
            "transaction_id": f"T90{i}",
            "from_account": "A901",
            "to_account": "A902",
            "amount": float(amount),
            "timestamp": f"2025-03-20T14:{i*10:02d}:00"
        })
    
    result = lab_investigation.detect_new_suspicious_patterns()
    
    assert result["summary"]["total_new_transactions"] == 3
    
    # Should detect structuring pattern
    structuring = [p for p in result["patterns_detected"] if p["type"] == "structuring_indicator"]
    assert len(structuring) >= 1
    
    pattern = structuring[0]
    assert pattern["transaction_count"] == 3
    assert pattern["time_span_minutes"] <= 30


def test_severity_calculation():
    """Test that severity is calculated correctly."""
    setup_4_customer_chain()
    
    lab.set_checkpoint("Before transactions")
    time.sleep(0.1)
    
    # Create high-severity pattern: 3-hop, rapid, all near threshold
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 9800.0,
        "timestamp": "2025-03-20T14:00:00"
    })
    
    lab.create_transaction({
        "transaction_id": "T902",
        "from_account": "A902",
        "to_account": "A903",
        "amount": 9700.0,
        "timestamp": "2025-03-20T14:05:00"
    })
    
    lab.create_transaction({
        "transaction_id": "T903",
        "from_account": "A903",
        "to_account": "A904",
        "amount": 9500.0,
        "timestamp": "2025-03-20T14:10:00"
    })
    
    result = lab_investigation.detect_new_suspicious_patterns()
    
    # Should have high or medium severity due to combination of factors
    highest_severity = result["summary"]["highest_severity"]
    assert highest_severity in ["medium", "high"]


def test_shared_device_detection():
    """Test detection of shared devices among customers in network."""
    setup_4_customer_chain()
    
    # Create shared device
    lab.create_device({"device_id": "D901", "device_type": "mobile"})
    lab.link_device_to_customer("C901", "D901")
    lab.link_device_to_customer("C904", "D901")
    
    lab.set_checkpoint("Before transactions")
    time.sleep(0.1)
    
    # Create transaction involving these customers
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A904",
        "amount": 5000.0,
        "timestamp": "2025-03-20T14:00:00"
    })
    
    result = lab_investigation.detect_new_suspicious_patterns()
    
    # Should detect shared device
    assert len(result["shared_device_connections"]) >= 1
    shared_device = result["shared_device_connections"][0]
    assert shared_device["device"]["device_id"] == "D901"
    assert shared_device["user_count"] == 2


def test_historical_alert_connection():
    """Test detection of connections to customers with historical alerts."""
    setup_4_customer_chain()
    
    # Create historical investigation for C901
    run_query("""
        MERGE (i:Investigation {investigation_id: 'INV999', demo: true})
        SET i.date = datetime('2025-02-01T10:00:00'),
            i.type = 'test_alert',
            i.status = 'closed',
            i.description = 'Test historical alert'
        
        WITH i
        MATCH (c:Customer {customer_id: 'C901', demo: true})
        MERGE (c)-[:HAS_ALERT {date: i.date}]->(i)
        MERGE (i)-[:INVOLVES]->(c)
    """)
    
    lab.set_checkpoint("Before transactions")
    time.sleep(0.1)
    
    # Create transaction involving C901
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 5000.0,
        "timestamp": "2025-03-20T14:00:00"
    })
    
    result = lab_investigation.detect_new_suspicious_patterns()
    
    # Should detect historical connection
    assert len(result["connections_to_historical_alerts"]) >= 1
    historical = result["connections_to_historical_alerts"][0]
    assert historical["customer"]["customer_id"] == "C901"
    assert historical["investigation"]["investigation_id"] == "INV999"


def test_investigation_summary():
    """Test quick summary without full pattern detection."""
    setup_4_customer_chain()
    
    lab.set_checkpoint("Before transactions")
    time.sleep(0.1)
    
    # Create 2 transactions
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 1000.0,
        "timestamp": "2025-03-20T14:00:00"
    })
    
    lab.create_transaction({
        "transaction_id": "T902",
        "from_account": "A902",
        "to_account": "A903",
        "amount": 2000.0,
        "timestamp": "2025-03-20T14:05:00"
    })
    
    summary = lab_investigation.get_investigation_summary()
    
    assert summary["new_transactions"] == 2
    assert summary["customers_involved"] >= 2
    assert summary["accounts_involved"] >= 2


def test_multiple_patterns_sorted_by_severity():
    """Test that multiple patterns are sorted with highest severity first."""
    setup_4_customer_chain()
    
    lab.set_checkpoint("Before transactions")
    time.sleep(0.1)
    
    # Create both a chain and structuring pattern
    # Chain (should be higher severity)
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 9800.0,
        "timestamp": "2025-03-20T14:00:00"
    })
    lab.create_transaction({
        "transaction_id": "T902",
        "from_account": "A902",
        "to_account": "A903",
        "amount": 9700.0,
        "timestamp": "2025-03-20T14:08:00"
    })
    
    # Structuring (lower amounts, same pair)
    lab.create_transaction({
        "transaction_id": "T903",
        "from_account": "A903",
        "to_account": "A904",
        "amount": 9500.0,
        "timestamp": "2025-03-20T14:20:00"
    })
    lab.create_transaction({
        "transaction_id": "T904",
        "from_account": "A903",
        "to_account": "A904",
        "amount": 9400.0,
        "timestamp": "2025-03-20T14:25:00"
    })
    
    result = lab_investigation.detect_new_suspicious_patterns()
    
    # Should have multiple patterns
    assert len(result["patterns_detected"]) >= 2
    
    # First pattern should have highest severity
    severities = [p["severity"] for p in result["patterns_detected"]]
    assert severities[0] in ["high", "medium"]
