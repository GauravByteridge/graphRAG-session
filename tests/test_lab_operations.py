"""Unit tests for lab CRUD operations.

These tests require Neo4j to be running but do NOT require GROQ_API_KEY.
All operations work with demo data only.

    pytest tests/test_lab_operations.py -v
"""
import pytest

from src import lab_operations as lab
from src.graph_db import close_driver, run_query


@pytest.fixture(scope="module", autouse=True)
def _driver():
    """Ensure driver is closed after all tests."""
    yield
    close_driver()


@pytest.fixture(autouse=True)
def cleanup():
    """Clean up all demo data before and after each test."""
    # Clean before
    run_query("MATCH (n) WHERE n.demo = true DETACH DELETE n")
    run_query("MATCH (cp:InvestigationCheckpoint {session_id: 'default'}) DELETE cp")
    yield
    # Clean after
    run_query("MATCH (n) WHERE n.demo = true DETACH DELETE n")
    run_query("MATCH (cp:InvestigationCheckpoint {session_id: 'default'}) DELETE cp")


# ========== Customer Tests ==========

def test_create_customer():
    """Test creating a demo customer."""
    customer = lab.create_customer({
        "customer_id": "C901",
        "name": "Test Customer",
        "occupation": "Engineer",
        "business_type": "Tech",
        "risk_level": "low",
        "account_status": "active",
        "investigation_status": "none",
        "historical_alert_count": 0
    })
    assert customer["customer_id"] == "C901"
    assert customer["name"] == "Test Customer"
    assert customer["demo"] is True
    assert "created_at" in customer


def test_get_customer():
    """Test retrieving a customer by ID."""
    lab.create_customer({"customer_id": "C901", "name": "Test", "risk_level": "low"})
    customer = lab.get_customer("C901")
    assert customer is not None
    assert customer["customer_id"] == "C901"


def test_get_nonexistent_customer():
    """Test retrieving a customer that doesn't exist."""
    customer = lab.get_customer("C999")
    assert customer is None


def test_list_customers():
    """Test listing all demo customers."""
    lab.create_customer({"customer_id": "C901", "name": "Test 1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test 2", "risk_level": "high"})
    
    customers = lab.list_customers(demo_only=True)
    assert len(customers) == 2
    assert all(c["demo"] is True for c in customers)


def test_update_customer():
    """Test updating customer fields."""
    lab.create_customer({"customer_id": "C901", "name": "Original", "risk_level": "low"})
    updated = lab.update_customer("C901", {"name": "Updated", "risk_level": "high"})
    
    assert updated["name"] == "Updated"
    assert updated["risk_level"] == "high"


def test_delete_customer():
    """Test deleting a customer."""
    lab.create_customer({"customer_id": "C901", "name": "Test", "risk_level": "low"})
    lab.delete_customer("C901")
    
    customer = lab.get_customer("C901")
    assert customer is None


def test_delete_customer_cascades():
    """Test that deleting a customer also deletes owned accounts and transactions."""
    # Create customer, account, and transaction
    lab.create_customer({"customer_id": "C901", "name": "Test1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test2", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    lab.create_account({"account_id": "A902", "account_type": "savings"}, "C902")
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 1000.0,
        "timestamp": "2025-03-20T10:00:00"
    })
    
    # Delete customer C901
    lab.delete_customer("C901")
    
    # Verify account and transaction are also deleted
    account = lab.get_account("A901")
    assert account is None
    
    transaction = lab.get_transaction("T901")
    assert transaction is None


# ========== Account Tests ==========

def test_create_account():
    """Test creating an account with OWNS relationship."""
    lab.create_customer({"customer_id": "C901", "name": "Test", "risk_level": "low"})
    account = lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    
    assert account["account"]["account_id"] == "A901"
    assert account["account"]["demo"] is True
    assert account["owner_name"] == "Test"


def test_list_accounts_by_customer():
    """Test listing accounts filtered by owner."""
    lab.create_customer({"customer_id": "C901", "name": "Test1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test2", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    lab.create_account({"account_id": "A902", "account_type": "current"}, "C902")
    
    accounts = lab.list_accounts(customer_id="C901")
    assert len(accounts) == 1
    assert accounts[0]["account"]["account_id"] == "A901"


def test_update_account():
    """Test updating account type."""
    lab.create_customer({"customer_id": "C901", "name": "Test", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    
    updated = lab.update_account("A901", {"account_type": "business"})
    assert updated["account"]["account_type"] == "business"


def test_delete_account():
    """Test deleting an account."""
    lab.create_customer({"customer_id": "C901", "name": "Test", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    lab.delete_account("A901")
    
    account = lab.get_account("A901")
    assert account is None


# ========== Transaction Tests ==========

def test_create_transaction():
    """Test creating a transaction (SENT_TO relationship)."""
    lab.create_customer({"customer_id": "C901", "name": "Test1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test2", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    lab.create_account({"account_id": "A902", "account_type": "savings"}, "C902")
    
    transaction = lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 5000.0,
        "timestamp": "2025-03-20T14:30:00"
    })
    
    assert transaction["transaction"]["transaction_id"] == "T901"
    assert transaction["transaction"]["amount"] == 5000.0
    assert transaction["from_customer"]["name"] == "Test1"
    assert transaction["to_customer"]["name"] == "Test2"


def test_list_transactions():
    """Test listing all transactions."""
    lab.create_customer({"customer_id": "C901", "name": "Test1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test2", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    lab.create_account({"account_id": "A902", "account_type": "savings"}, "C902")
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 1000.0,
        "timestamp": "2025-03-20T10:00:00"
    })
    
    transactions = lab.list_transactions()
    assert len(transactions) == 1
    assert transactions[0]["transaction"]["transaction_id"] == "T901"


def test_list_transactions_filtered_by_customer():
    """Test filtering transactions by customer."""
    lab.create_customer({"customer_id": "C901", "name": "Test1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test2", "risk_level": "low"})
    lab.create_customer({"customer_id": "C903", "name": "Test3", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    lab.create_account({"account_id": "A902", "account_type": "savings"}, "C902")
    lab.create_account({"account_id": "A903", "account_type": "savings"}, "C903")
    
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 1000.0,
        "timestamp": "2025-03-20T10:00:00"
    })
    lab.create_transaction({
        "transaction_id": "T902",
        "from_account": "A902",
        "to_account": "A903",
        "amount": 2000.0,
        "timestamp": "2025-03-20T11:00:00"
    })
    
    # Filter by C901 (sent one transaction)
    transactions = lab.list_transactions(customer_id="C901")
    assert len(transactions) == 1
    assert transactions[0]["transaction"]["transaction_id"] == "T901"
    
    # Filter by C902 (received one, sent one)
    transactions = lab.list_transactions(customer_id="C902")
    assert len(transactions) == 2


def test_update_transaction():
    """Test updating transaction amount and timestamp."""
    lab.create_customer({"customer_id": "C901", "name": "Test1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test2", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    lab.create_account({"account_id": "A902", "account_type": "savings"}, "C902")
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 1000.0,
        "timestamp": "2025-03-20T10:00:00"
    })
    
    updated = lab.update_transaction("T901", {"amount": 1500.0})
    assert updated["transaction"]["amount"] == 1500.0


def test_delete_transaction():
    """Test deleting a transaction."""
    lab.create_customer({"customer_id": "C901", "name": "Test1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test2", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    lab.create_account({"account_id": "A902", "account_type": "savings"}, "C902")
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 1000.0,
        "timestamp": "2025-03-20T10:00:00"
    })
    
    lab.delete_transaction("T901")
    transaction = lab.get_transaction("T901")
    assert transaction is None


# ========== Device Tests ==========

def test_create_device():
    """Test creating a device."""
    device = lab.create_device({"device_id": "D901", "device_type": "mobile"})
    assert device["device_id"] == "D901"
    assert device["demo"] is True


def test_link_device_to_customer():
    """Test creating USES relationship."""
    lab.create_customer({"customer_id": "C901", "name": "Test", "risk_level": "low"})
    lab.create_device({"device_id": "D901", "device_type": "mobile"})
    
    result = lab.link_device_to_customer("C901", "D901")
    assert result["customer"]["customer_id"] == "C901"
    assert result["device"]["device_id"] == "D901"


def test_list_devices_shows_users():
    """Test that listing devices includes user count."""
    lab.create_customer({"customer_id": "C901", "name": "Test1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test2", "risk_level": "low"})
    lab.create_device({"device_id": "D901", "device_type": "mobile"})
    
    lab.link_device_to_customer("C901", "D901")
    lab.link_device_to_customer("C902", "D901")
    
    devices = lab.list_devices()
    assert len(devices) == 1
    assert devices[0]["user_count"] == 2


# ========== Checkpoint Tests ==========

def test_set_checkpoint():
    """Test setting investigation checkpoint."""
    checkpoint = lab.set_checkpoint("Test checkpoint")
    assert checkpoint["description"] == "Test checkpoint"
    assert "timestamp" in checkpoint


def test_get_checkpoint():
    """Test retrieving checkpoint."""
    lab.set_checkpoint("Test checkpoint")
    checkpoint = lab.get_checkpoint()
    assert checkpoint is not None
    assert checkpoint["description"] == "Test checkpoint"


def test_get_checkpoint_when_none_set():
    """Test retrieving checkpoint when none exists."""
    checkpoint = lab.get_checkpoint()
    assert checkpoint is None


def test_transactions_since_checkpoint():
    """Test retrieving transactions created after checkpoint."""
    import time
    
    # Create setup
    lab.create_customer({"customer_id": "C901", "name": "Test1", "risk_level": "low"})
    lab.create_customer({"customer_id": "C902", "name": "Test2", "risk_level": "low"})
    lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    lab.create_account({"account_id": "A902", "account_type": "savings"}, "C902")
    
    # Set checkpoint
    lab.set_checkpoint("Before transactions")
    time.sleep(0.1)
    
    # Create new transaction after checkpoint
    lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 1000.0,
        "timestamp": "2025-03-20T10:00:00"
    })
    
    # Query new transactions
    new_txns = lab.get_transactions_since_checkpoint()
    assert len(new_txns) == 1
    assert new_txns[0]["transaction"]["transaction_id"] == "T901"


# ========== Reset Tests ==========

def test_reset_lab_data():
    """Test that reset deletes only demo data."""
    # Create demo data
    lab.create_customer({"customer_id": "C901", "name": "Test", "risk_level": "low"})
    lab.create_device({"device_id": "D901", "device_type": "mobile"})
    
    # Reset
    result = lab.reset_lab_data()
    assert result["deleted_count"] >= 2
    
    # Verify demo data is gone
    customers = lab.list_customers(demo_only=True)
    assert len(customers) == 0


def test_reset_does_not_delete_workshop_data():
    """Test that reset never touches workshop data."""
    # This test assumes workshop data exists (run python -m src.seed_data first)
    # Get workshop customer count before
    workshop_before = run_query("""
        MATCH (c:Customer)
        WHERE c.demo IS NULL OR c.demo = false
        RETURN count(c) AS count
    """)
    before_count = workshop_before[0]["count"] if workshop_before else 0
    
    # Create demo data
    lab.create_customer({"customer_id": "C901", "name": "Test", "risk_level": "low"})
    
    # Reset
    result = lab.reset_lab_data()
    
    # Verify workshop data intact
    workshop_after = run_query("""
        MATCH (c:Customer)
        WHERE c.demo IS NULL OR c.demo = false
        RETURN count(c) AS count
    """)
    after_count = workshop_after[0]["count"] if workshop_after else 0
    
    assert before_count == after_count
    assert result["workshop_customers_remaining"] == after_count
