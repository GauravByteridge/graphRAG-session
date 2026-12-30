"""CRUD operations for Investigation Lab entities.

All operations work with demo data only (demo: true).
Never modifies workshop data.
"""
from datetime import datetime
from typing import Any

from src.graph_db import run_query


# ========== Customer Operations ==========

def create_customer(data: dict[str, Any]) -> dict:
    """Create a demo customer with extended properties."""
    result = run_query("""
        CREATE (c:Customer {
            customer_id: $customer_id,
            name: $name,
            occupation: $occupation,
            business_type: $business_type,
            risk_level: $risk_level,
            account_status: $account_status,
            investigation_status: $investigation_status,
            historical_alert_count: $historical_alert_count,
            demo: true,
            created_at: datetime()
        })
        RETURN c {.*} AS customer
    """, {
        "customer_id": data["customer_id"],
        "name": data["name"],
        "occupation": data.get("occupation", ""),
        "business_type": data.get("business_type", ""),
        "risk_level": data.get("risk_level", "low"),
        "account_status": data.get("account_status", "active"),
        "investigation_status": data.get("investigation_status", "none"),
        "historical_alert_count": data.get("historical_alert_count", 0),
    })
    return result[0]["customer"] if result else {}


def get_customer(customer_id: str) -> dict | None:
    """Get a single demo customer by ID."""
    result = run_query("""
        MATCH (c:Customer {customer_id: $id, demo: true})
        RETURN c {.*} AS customer
    """, {"id": customer_id})
    return result[0]["customer"] if result else None


def list_customers(demo_only: bool = True) -> list[dict]:
    """List all customers. If demo_only=True, only lab customers."""
    if demo_only:
        result = run_query("""
            MATCH (c:Customer {demo: true})
            OPTIONAL MATCH (c)-[:OWNS]->(a:Account {demo: true})
            OPTIONAL MATCH (c)-[:USES]->(d:Device {demo: true})
            WITH c, count(DISTINCT a) AS account_count, count(DISTINCT d) AS device_count
            RETURN c {.*, account_count: account_count, device_count: device_count} AS customer
            ORDER BY c.customer_id
        """)
    else:
        result = run_query("""
            MATCH (c:Customer)
            OPTIONAL MATCH (c)-[:OWNS]->(a:Account)
            WITH c, count(a) AS account_count
            RETURN c {.*, account_count: account_count} AS customer
            ORDER BY c.customer_id
        """)
    return [r["customer"] for r in result]


def update_customer(customer_id: str, data: dict[str, Any]) -> dict:
    """Update a demo customer. Only updates provided fields."""
    # Build SET clause dynamically
    set_fields = []
    params = {"id": customer_id}
    
    updatable_fields = ["name", "occupation", "business_type", "risk_level", 
                       "account_status", "investigation_status", "historical_alert_count"]
    
    for field in updatable_fields:
        if field in data:
            set_fields.append(f"c.{field} = ${field}")
            params[field] = data[field]
    
    if not set_fields:
        return get_customer(customer_id) or {}
    
    result = run_query(f"""
        MATCH (c:Customer {{customer_id: $id, demo: true}})
        SET {', '.join(set_fields)}
        RETURN c {{.*}} AS customer
    """, params)
    return result[0]["customer"] if result else {}


def delete_customer(customer_id: str) -> None:
    """Delete a demo customer and all related data (cascade)."""
    run_query("""
        MATCH (c:Customer {customer_id: $id, demo: true})
        OPTIONAL MATCH (c)-[:OWNS]->(a:Account {demo: true})
        OPTIONAL MATCH (a)-[t:SENT_TO {demo: true}]-()
        OPTIONAL MATCH (c)-[r:USES|OPERATES|HAS_ALERT]-()
        DETACH DELETE c, a
        DELETE t, r
    """, {"id": customer_id})


# ========== Account Operations ==========

def create_account(data: dict[str, Any], owner_id: str) -> dict:
    """Create a demo account and link to owner via OWNS relationship."""
    result = run_query("""
        MATCH (c:Customer {customer_id: $owner_id, demo: true})
        CREATE (a:Account {
            account_id: $account_id,
            account_type: $account_type,
            demo: true,
            created_at: datetime()
        })
        CREATE (c)-[:OWNS]->(a)
        RETURN a {.*} AS account, c.name AS owner_name
    """, {
        "account_id": data["account_id"],
        "account_type": data.get("account_type", "savings"),
        "owner_id": owner_id
    })
    return result[0] if result else {}


def get_account(account_id: str) -> dict | None:
    """Get a single demo account by ID with owner info."""
    result = run_query("""
        MATCH (a:Account {account_id: $id, demo: true})
        OPTIONAL MATCH (c:Customer {demo: true})-[:OWNS]->(a)
        RETURN a {.*} AS account, c {.customer_id, .name} AS owner
    """, {"id": account_id})
    return result[0] if result else None


def list_accounts(customer_id: str | None = None) -> list[dict]:
    """List all demo accounts, optionally filtered by owner."""
    if customer_id:
        result = run_query("""
            MATCH (c:Customer {customer_id: $customer_id, demo: true})-[:OWNS]->(a:Account {demo: true})
            WITH a, c
            OPTIONAL MATCH (a)-[t:SENT_TO {demo: true}]-()
            WITH a, c, count(t) AS transaction_count
            RETURN a {.*, transaction_count: transaction_count} AS account, 
                   c {.customer_id, .name} AS owner
            ORDER BY a.account_id
        """, {"customer_id": customer_id})
    else:
        result = run_query("""
            MATCH (a:Account {demo: true})
            OPTIONAL MATCH (c:Customer {demo: true})-[:OWNS]->(a)
            OPTIONAL MATCH (a)-[t:SENT_TO {demo: true}]-()
            WITH a, c, count(t) AS transaction_count
            RETURN a {.*, transaction_count: transaction_count} AS account,
                   c {.customer_id, .name} AS owner
            ORDER BY a.account_id
        """)
    return result


def update_account(account_id: str, data: dict[str, Any]) -> dict:
    """Update a demo account. Only account_type can be updated."""
    result = run_query("""
        MATCH (a:Account {account_id: $id, demo: true})
        SET a.account_type = $account_type
        OPTIONAL MATCH (c:Customer {demo: true})-[:OWNS]->(a)
        RETURN a {.*} AS account, c {.customer_id, .name} AS owner
    """, {"id": account_id, "account_type": data.get("account_type", "savings")})
    return result[0] if result else {}


def delete_account(account_id: str) -> None:
    """Delete a demo account and all related transactions."""
    run_query("""
        MATCH (a:Account {account_id: $id, demo: true})
        OPTIONAL MATCH (a)-[t:SENT_TO {demo: true}]-()
        DELETE t, a
    """, {"id": account_id})


# ========== Transaction Operations ==========

def create_transaction(data: dict[str, Any]) -> dict:
    """Create a transaction (SENT_TO relationship) between two demo accounts."""
    if data["from_account"] == data["to_account"]:
        raise ValueError("From and To account must be different (no self-transfers).")
    result = run_query("""
        MATCH (src:Account {account_id: $from_account, demo: true})
        MATCH (dst:Account {account_id: $to_account, demo: true})
        CREATE (src)-[t:SENT_TO {
            transaction_id: $transaction_id,
            amount: $amount,
            timestamp: datetime($timestamp),
            demo: true,
            created_at: datetime()
        }]->(dst)
        WITH t, src, dst
        MATCH (src)<-[:OWNS]-(from_c:Customer {demo: true})
        MATCH (dst)<-[:OWNS]-(to_c:Customer {demo: true})
        RETURN t {.*} AS transaction,
               src.account_id AS from_account,
               dst.account_id AS to_account,
               from_c {.customer_id, .name} AS from_customer,
               to_c {.customer_id, .name} AS to_customer
    """, {
        "transaction_id": data["transaction_id"],
        "from_account": data["from_account"],
        "to_account": data["to_account"],
        "amount": float(data["amount"]),
        "timestamp": data["timestamp"]
    })
    return result[0] if result else {}


def get_transaction(transaction_id: str) -> dict | None:
    """Get a single demo transaction by ID."""
    result = run_query("""
        MATCH (src:Account {demo: true})-[t:SENT_TO {transaction_id: $id, demo: true}]->(dst:Account {demo: true})
        MATCH (src)<-[:OWNS]-(from_c:Customer {demo: true})
        MATCH (dst)<-[:OWNS]-(to_c:Customer {demo: true})
        RETURN t {.*} AS transaction,
               src.account_id AS from_account,
               dst.account_id AS to_account,
               from_c {.customer_id, .name} AS from_customer,
               to_c {.customer_id, .name} AS to_customer
    """, {"id": transaction_id})
    return result[0] if result else None


def list_transactions(
    customer_id: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None
) -> list[dict]:
    """List all demo transactions with optional filters."""
    conditions = ["src.demo = true", "dst.demo = true", "t.demo = true"]
    params = {}
    
    if customer_id:
        conditions.append("(from_c.customer_id = $customer_id OR to_c.customer_id = $customer_id)")
        params["customer_id"] = customer_id
    
    if from_date:
        conditions.append("t.timestamp >= datetime($from_date)")
        params["from_date"] = from_date
    
    if to_date:
        conditions.append("t.timestamp <= datetime($to_date)")
        params["to_date"] = to_date
    
    where_clause = " AND ".join(conditions)
    
    result = run_query(f"""
        MATCH (src:Account)-[t:SENT_TO]->(dst:Account)
        WHERE {where_clause}
        MATCH (src)<-[:OWNS]-(from_c:Customer {{demo: true}})
        MATCH (dst)<-[:OWNS]-(to_c:Customer {{demo: true}})
        RETURN t {{.*}} AS transaction,
               src.account_id AS from_account,
               dst.account_id AS to_account,
               from_c {{.customer_id, .name}} AS from_customer,
               to_c {{.customer_id, .name}} AS to_customer
        ORDER BY t.timestamp DESC
    """, params)
    return result


def update_transaction(transaction_id: str, data: dict[str, Any]) -> dict:
    """Update a demo transaction. Only amount and timestamp can be updated."""
    set_fields = []
    params = {"id": transaction_id}
    
    if "amount" in data:
        set_fields.append("t.amount = $amount")
        params["amount"] = float(data["amount"])
    
    if "timestamp" in data:
        set_fields.append("t.timestamp = datetime($timestamp)")
        params["timestamp"] = data["timestamp"]
    
    if not set_fields:
        return get_transaction(transaction_id) or {}
    
    result = run_query(f"""
        MATCH (src:Account {{demo: true}})-[t:SENT_TO {{transaction_id: $id, demo: true}}]->(dst:Account {{demo: true}})
        SET {', '.join(set_fields)}
        WITH t, src, dst
        MATCH (src)<-[:OWNS]-(from_c:Customer {{demo: true}})
        MATCH (dst)<-[:OWNS]-(to_c:Customer {{demo: true}})
        RETURN t {{.*}} AS transaction,
               src.account_id AS from_account,
               dst.account_id AS to_account,
               from_c {{.customer_id, .name}} AS from_customer,
               to_c {{.customer_id, .name}} AS to_customer
    """, params)
    return result[0] if result else {}


def delete_transaction(transaction_id: str) -> None:
    """Delete a demo transaction."""
    run_query("""
        MATCH ()-[t:SENT_TO {transaction_id: $id, demo: true}]-()
        DELETE t
    """, {"id": transaction_id})


# ========== Device Operations ==========

def create_device(data: dict[str, Any]) -> dict:
    """Create a demo device."""
    result = run_query("""
        CREATE (d:Device {
            device_id: $device_id,
            device_type: $device_type,
            demo: true,
            created_at: datetime()
        })
        RETURN d {.*} AS device
    """, {
        "device_id": data["device_id"],
        "device_type": data.get("device_type", "mobile")
    })
    return result[0]["device"] if result else {}


def list_devices() -> list[dict]:
    """List all demo devices with usage count."""
    result = run_query("""
        MATCH (d:Device {demo: true})
        OPTIONAL MATCH (c:Customer {demo: true})-[:USES]->(d)
        WITH d, collect(c {.customer_id, .name}) AS users
        RETURN d {.*, user_count: size(users), users: users} AS device
        ORDER BY d.device_id
    """)
    return [r["device"] for r in result]


def link_device_to_customer(customer_id: str, device_id: str) -> dict:
    """Create USES relationship between customer and device."""
    result = run_query("""
        MATCH (c:Customer {customer_id: $customer_id, demo: true})
        MATCH (d:Device {device_id: $device_id, demo: true})
        MERGE (c)-[r:USES]->(d)
        RETURN c {.customer_id, .name} AS customer, d {.*} AS device
    """, {"customer_id": customer_id, "device_id": device_id})
    return result[0] if result else {}


def unlink_device(customer_id: str, device_id: str) -> None:
    """Remove USES relationship between customer and device."""
    run_query("""
        MATCH (c:Customer {customer_id: $customer_id, demo: true})-[r:USES]->(d:Device {device_id: $device_id, demo: true})
        DELETE r
    """, {"customer_id": customer_id, "device_id": device_id})


def delete_device(device_id: str) -> None:
    """Delete a demo device and all USES relationships."""
    run_query("""
        MATCH (d:Device {device_id: $id, demo: true})
        DETACH DELETE d
    """, {"id": device_id})


# ========== Business Operations ==========

def create_business(data: dict[str, Any], operator_id: str) -> dict:
    """Create a demo business and link to operator via OPERATES relationship."""
    result = run_query("""
        MATCH (c:Customer {customer_id: $operator_id, demo: true})
        CREATE (b:Business {
            business_id: $business_id,
            name: $name,
            business_type: $business_type,
            registration_number: $registration_number,
            demo: true,
            created_at: datetime()
        })
        CREATE (c)-[:OPERATES]->(b)
        RETURN b {.*} AS business, c {.customer_id, .name} AS operator
    """, {
        "business_id": data["business_id"],
        "name": data["name"],
        "business_type": data.get("business_type", ""),
        "registration_number": data.get("registration_number", ""),
        "operator_id": operator_id
    })
    return result[0] if result else {}


def list_businesses() -> list[dict]:
    """List all demo businesses with operator info."""
    result = run_query("""
        MATCH (b:Business {demo: true})
        OPTIONAL MATCH (c:Customer {demo: true})-[:OPERATES]->(b)
        RETURN b {.*} AS business, 
               collect(c {.customer_id, .name}) AS operators
        ORDER BY b.business_id
    """)
    return result


def update_business(business_id: str, data: dict[str, Any]) -> dict:
    """Update a demo business."""
    set_fields = []
    params = {"id": business_id}
    
    updatable_fields = ["name", "business_type", "registration_number"]
    for field in updatable_fields:
        if field in data:
            set_fields.append(f"b.{field} = ${field}")
            params[field] = data[field]
    
    if not set_fields:
        result = run_query("""
            MATCH (b:Business {business_id: $id, demo: true})
            OPTIONAL MATCH (c:Customer {demo: true})-[:OPERATES]->(b)
            RETURN b {.*} AS business, collect(c {.customer_id, .name}) AS operators
        """, {"id": business_id})
        return result[0] if result else {}
    
    result = run_query(f"""
        MATCH (b:Business {{business_id: $id, demo: true}})
        SET {', '.join(set_fields)}
        WITH b
        OPTIONAL MATCH (c:Customer {{demo: true}})-[:OPERATES]->(b)
        RETURN b {{.*}} AS business, collect(c {{.customer_id, .name}}) AS operators
    """, params)
    return result[0] if result else {}


def delete_business(business_id: str) -> None:
    """Delete a demo business and all OPERATES relationships."""
    run_query("""
        MATCH (b:Business {business_id: $id, demo: true})
        DETACH DELETE b
    """, {"id": business_id})


# ========== Checkpoint Operations ==========

def set_checkpoint(description: str = "Manual investigation checkpoint") -> dict:
    """Set or update the investigation checkpoint to now."""
    result = run_query("""
        MERGE (cp:InvestigationCheckpoint {session_id: 'default'})
        SET cp.timestamp = datetime(),
            cp.description = $desc
        RETURN cp {.*} AS checkpoint
    """, {"desc": description})
    return result[0]["checkpoint"] if result else {}


def get_checkpoint() -> dict | None:
    """Get current investigation checkpoint or None if not set."""
    result = run_query("""
        MATCH (cp:InvestigationCheckpoint {session_id: 'default'})
        RETURN cp {.*} AS checkpoint
    """)
    return result[0]["checkpoint"] if result else None


def get_transactions_since_checkpoint() -> list[dict]:
    """Return all demo transactions created after the investigation checkpoint."""
    result = run_query("""
        MATCH (cp:InvestigationCheckpoint {session_id: 'default'})
        MATCH (src:Account {demo: true})-[t:SENT_TO {demo: true}]->(dst:Account {demo: true})
        WHERE t.created_at > cp.timestamp
        WITH t, src, dst
        MATCH (src)<-[:OWNS]-(from_c:Customer {demo: true})
        MATCH (dst)<-[:OWNS]-(to_c:Customer {demo: true})
        RETURN t {.*} AS transaction,
               src.account_id AS from_account,
               dst.account_id AS to_account,
               from_c {.customer_id, .name} AS from_customer,
               to_c {.customer_id, .name} AS to_customer
        ORDER BY t.timestamp
    """)
    return result


# ========== Reset Operations ==========

def reset_lab_data() -> dict:
    """Delete ALL demo data. NEVER touches workshop data."""
    # Count before deletion
    before = run_query("""
        MATCH (n) WHERE n.demo = true
        RETURN count(n) AS count
    """)
    before_count = before[0]["count"] if before else 0
    
    # Delete all demo nodes and relationships
    run_query("""
        MATCH (n) WHERE n.demo = true
        DETACH DELETE n
    """)
    
    # Also delete checkpoint
    run_query("""
        MATCH (cp:InvestigationCheckpoint {session_id: 'default'})
        DELETE cp
    """)
    
    # Verify workshop data intact
    workshop = run_query("""
        MATCH (c:Customer)
        WHERE c.demo IS NULL OR c.demo = false
        RETURN count(c) AS count
    """)
    workshop_count = workshop[0]["count"] if workshop else 0
    
    return {
        "deleted_count": before_count,
        "workshop_customers_remaining": workshop_count,
        "workshop_data_safe": workshop_count >= 10
    }
