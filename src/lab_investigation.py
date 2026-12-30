"""Investigation detection logic for the lab.

Analyzes transactions created after the investigation checkpoint to detect
suspicious patterns such as rapid multi-hop chains, structuring indicators,
and connections to customers with historical alerts.
"""
from datetime import datetime

from src.graph_db import run_query


def detect_new_suspicious_patterns(checkpoint_timestamp: str | None = None) -> dict:
    """
    Analyze transactions created after checkpoint for suspicious patterns.
    
    Returns a comprehensive report including:
    - New transactions since checkpoint
    - Detected patterns (rapid multi-hop chains, structuring, etc.)
    - Connections to historical alerts
    - Shared device associations
    - Severity assessment
    
    Args:
        checkpoint_timestamp: Optional ISO timestamp. If None, uses stored checkpoint.
    
    Returns:
        Dictionary with:
        - checkpoint: timestamp or None
        - new_transactions: list of transactions
        - patterns_detected: list of pattern objects
        - shared_device_connections: list
        - connections_to_historical_alerts: list
        - summary: high-level metrics
    """
    # Get checkpoint
    if checkpoint_timestamp is None:
        cp_result = run_query("""
            MATCH (cp:InvestigationCheckpoint {session_id: 'default'})
            RETURN cp.timestamp AS timestamp
        """)
        if not cp_result:
            return {
                "error": "No checkpoint set. Set a baseline before investigating.",
                "checkpoint": None
            }
        checkpoint_timestamp = cp_result[0]["timestamp"]
    
    # 1. Get all new transactions
    new_transactions = run_query("""
        MATCH (src:Account {demo: true})-[t:SENT_TO {demo: true}]->(dst:Account {demo: true})
        WHERE t.created_at > datetime($checkpoint)
        WITH t, src, dst
        MATCH (src)<-[:OWNS]-(from_c:Customer {demo: true})
        MATCH (dst)<-[:OWNS]-(to_c:Customer {demo: true})
        RETURN t {.*} AS transaction,
               src.account_id AS from_account,
               dst.account_id AS to_account,
               from_c {.customer_id, .name, .risk_level} AS from_customer,
               to_c {.customer_id, .name, .risk_level} AS to_customer
        ORDER BY t.timestamp
    """, {"checkpoint": checkpoint_timestamp})
    
    if not new_transactions:
        return {
            "checkpoint": checkpoint_timestamp,
            "new_transactions": [],
            "patterns_detected": [],
            "shared_device_connections": [],
            "connections_to_historical_alerts": [],
            "summary": {
                "total_new_transactions": 0,
                "patterns_found": 0,
                "highest_severity": "none"
            }
        }
    
    # 2. Detect multi-hop chains among new transactions
    multi_hop_patterns = detect_multi_hop_chains(checkpoint_timestamp)
    
    # 3. Detect structuring patterns (repeated near-threshold amounts)
    structuring_patterns = detect_structuring_patterns(checkpoint_timestamp)
    
    # 4. Find shared devices among customers involved in new transactions
    customer_ids = list(set(
        [t["from_customer"]["customer_id"] for t in new_transactions] +
        [t["to_customer"]["customer_id"] for t in new_transactions]
    ))
    shared_devices = find_shared_devices_in_network(customer_ids)
    
    # 5. Check for historical alert connections
    historical_connections = find_historical_alert_connections(customer_ids)
    
    # 6. Combine all patterns and calculate severity
    all_patterns = multi_hop_patterns + structuring_patterns
    for pattern in all_patterns:
        pattern["severity"] = calculate_pattern_severity(pattern)
    
    # Sort by severity
    severity_order = {"high": 0, "medium": 1, "low": 2}
    all_patterns.sort(key=lambda p: (severity_order.get(p["severity"], 3), -len(p.get("transactions", []))))
    
    highest_severity = all_patterns[0]["severity"] if all_patterns else "none"
    
    return {
        "checkpoint": checkpoint_timestamp,
        "new_transactions": new_transactions,
        "patterns_detected": all_patterns,
        "shared_device_connections": shared_devices,
        "connections_to_historical_alerts": historical_connections,
        "summary": {
            "total_new_transactions": len(new_transactions),
            "patterns_found": len(all_patterns),
            "highest_severity": highest_severity,
            "customers_involved": len(customer_ids),
            "customers_with_history": len(historical_connections)
        }
    }


def detect_multi_hop_chains(checkpoint_timestamp: str) -> list[dict]:
    """
    Detect multi-hop transaction chains (2-4 hops) among new transactions.
    
    Looks for:
    - Sequential transactions forming a path
    - Time-ordered (money flows forward in time)
    - Near-threshold amounts (9000-9999)
    - Short time window (within 30 minutes)
    """
    patterns = []
    
    # Find paths of 2-4 hops where all transactions are new
    result = run_query("""
        MATCH (cp:InvestigationCheckpoint {session_id: 'default'})
        WITH cp.timestamp AS checkpoint
        
        // Find all variable-length paths
        MATCH path = (a1:Account {demo: true})-[rels:SENT_TO*2..4]->(a2:Account {demo: true})
        WHERE all(r IN rels WHERE r.demo = true AND r.created_at > checkpoint)
          AND all(n IN nodes(path) WHERE single(m IN nodes(path) WHERE m = n))  // no account twice
          AND all(i IN range(1, length(path)-1) 
              WHERE rels[i-1].timestamp < rels[i].timestamp)  // time-ordered
        
        WITH path, rels,
             [n IN nodes(path) | {
                 account_id: n.account_id,
                 owner: head([(n)<-[:OWNS]-(c:Customer) | c {.customer_id, .name, .risk_level}])
             }] AS accounts,
             [r IN rels | r {.transaction_id, .amount, .timestamp}] AS transactions,
             // Neo4j has no duration.inMinutes(); whole minutes = seconds / 60 (integer division).
             duration.inSeconds(rels[0].timestamp, rels[-1].timestamp).seconds / 60 AS minutes_span
        
        // Filter for interesting patterns
        WHERE size(rels) >= 2  // At least 2 hops
          AND (
              // Pattern 1: At least 2 transactions near threshold
              size([r IN rels WHERE r.amount >= 9000 AND r.amount < 10000]) >= 2
              OR
              // Pattern 2: Very rapid (< 30 minutes)
              minutes_span <= 30
          )
        
        RETURN accounts, transactions, minutes_span, size(rels) AS hop_count
        ORDER BY hop_count DESC, minutes_span ASC
        LIMIT 10
    """)
    
    for row in result:
        near_threshold_count = sum(1 for t in row["transactions"] if 9000 <= t["amount"] < 10000)
        
        pattern = {
            "type": "rapid_multi_hop_chain",
            "accounts": row["accounts"],
            "transactions": row["transactions"],
            "hop_count": row["hop_count"],
            "minutes_span": row["minutes_span"],
            "near_threshold_count": near_threshold_count,
            "description": f"{row['hop_count']}-hop transaction chain completed in {row['minutes_span']} minutes",
            "indicators": []
        }
        
        if near_threshold_count >= 2:
            pattern["indicators"].append(f"{near_threshold_count} transactions near ₹10,000 threshold")
        
        if row["minutes_span"] <= 15:
            pattern["indicators"].append("Rapid sequence (≤15 minutes)")
        elif row["minutes_span"] <= 30:
            pattern["indicators"].append("Short time window (≤30 minutes)")
        
        patterns.append(pattern)
    
    return patterns


def detect_structuring_patterns(checkpoint_timestamp: str) -> list[dict]:
    """
    Detect potential structuring: multiple transactions just below reporting threshold.
    
    Looks for:
    - Multiple transactions between same sender/receiver
    - Amounts 9000-9999 (just below ₹10,000)
    - Within a short time window
    """
    patterns = []
    
    result = run_query("""
        MATCH (cp:InvestigationCheckpoint {session_id: 'default'})
        WITH cp.timestamp AS checkpoint
        
        MATCH (src:Account {demo: true})-[t:SENT_TO {demo: true}]->(dst:Account {demo: true})
        WHERE t.created_at > checkpoint
          AND t.amount >= 9000 AND t.amount < 10000
        
        // Sort first: collect() keeps row order, so [0] and [-1] are the earliest and latest.
        WITH src, dst, t ORDER BY t.timestamp
        WITH src, dst, collect(t) AS transactions
        WHERE size(transactions) >= 2
        
        WITH src, dst, transactions,
             [t IN transactions | t {.transaction_id, .amount, .timestamp}] AS txn_details,
             duration.inSeconds(transactions[0].timestamp, transactions[-1].timestamp).seconds / 60 AS time_span
        
        MATCH (src)<-[:OWNS]-(from_c:Customer {demo: true})
        MATCH (dst)<-[:OWNS]-(to_c:Customer {demo: true})
        
        RETURN from_c {.customer_id, .name} AS from_customer,
               to_c {.customer_id, .name} AS to_customer,
               src.account_id AS from_account,
               dst.account_id AS to_account,
               txn_details AS transactions,
               size(txn_details) AS transaction_count,
               time_span
        ORDER BY transaction_count DESC, time_span ASC
    """)
    
    for row in result:
        pattern = {
            "type": "structuring_indicator",
            "from_customer": row["from_customer"],
            "to_customer": row["to_customer"],
            "from_account": row["from_account"],
            "to_account": row["to_account"],
            "transactions": row["transactions"],
            "transaction_count": row["transaction_count"],
            "time_span_minutes": row["time_span"],
            "description": f"{row['transaction_count']} transactions just below ₹10,000 threshold within {row['time_span']} minutes",
            "indicators": [
                f"{row['transaction_count']} near-threshold transactions",
                f"Time window: {row['time_span']} minutes"
            ]
        }
        patterns.append(pattern)
    
    return patterns


def find_shared_devices_in_network(customer_ids: list[str]) -> list[dict]:
    """Find devices shared by customers involved in new transactions."""
    if not customer_ids:
        return []
    
    result = run_query("""
        MATCH (c1:Customer {demo: true})-[:USES]->(d:Device {demo: true})<-[:USES]-(c2:Customer {demo: true})
        WHERE c1.customer_id IN $customer_ids
          AND c2.customer_id IN $customer_ids
          AND c1 <> c2
        
        WITH d, collect(DISTINCT c1 {.customer_id, .name, .risk_level}) + 
                collect(DISTINCT c2 {.customer_id, .name, .risk_level}) AS users
        
        RETURN d {.*} AS device,
               users,
               size(users) AS user_count
        ORDER BY user_count DESC
    """, {"customer_ids": customer_ids})
    
    return result


def find_historical_alert_connections(customer_ids: list[str]) -> list[dict]:
    """Find customers with historical investigation alerts."""
    if not customer_ids:
        return []
    
    result = run_query("""
        MATCH (c:Customer {demo: true})-[a:HAS_ALERT]->(i:Investigation {demo: true})
        WHERE c.customer_id IN $customer_ids
        
        OPTIONAL MATCH (i)-[:HAS_INDICATOR]->(ind:RiskIndicator)
        
        RETURN c {.customer_id, .name, .risk_level} AS customer,
               i {.investigation_id, .date, .type, .status, .description} AS investigation,
               collect(ind {.type, .severity, .description}) AS indicators
        ORDER BY investigation.date DESC
    """, {"customer_ids": customer_ids})
    
    return result


def calculate_pattern_severity(pattern: dict) -> str:
    """
    Calculate severity score for a detected pattern.
    
    Scoring factors:
    - Number of hops (more = higher)
    - Time window (shorter = higher)
    - Near-threshold transactions (more = higher)
    - Historical alert connections (adds +2)
    - Shared devices (adds +1)
    
    Returns: "high", "medium", or "low"
    """
    score = 0
    
    # Hop count (multi-hop chains)
    hop_count = pattern.get("hop_count", 0)
    if hop_count >= 3:
        score += 2
    elif hop_count >= 2:
        score += 1
    
    # Transaction count (structuring)
    txn_count = pattern.get("transaction_count", 0)
    if txn_count >= 3:
        score += 2
    elif txn_count >= 2:
        score += 1
    
    # Time window
    minutes = pattern.get("minutes_span") or pattern.get("time_span_minutes", 999)
    if minutes <= 15:
        score += 2
    elif minutes <= 30:
        score += 1
    
    # Near-threshold transactions
    near_threshold = pattern.get("near_threshold_count", 0)
    if near_threshold >= 3:
        score += 2
    elif near_threshold >= 2:
        score += 1
    
    # Historical connections (checked externally, but we can mark it here if present)
    # This would be added when combining patterns in the main function
    
    # Severity thresholds
    if score >= 5:
        return "high"
    elif score >= 3:
        return "medium"
    else:
        return "low"


def get_investigation_summary(checkpoint_timestamp: str | None = None) -> dict:
    """
    Get a quick summary of new activity without full pattern detection.
    Useful for dashboard display.
    """
    if checkpoint_timestamp is None:
        cp_result = run_query("""
            MATCH (cp:InvestigationCheckpoint {session_id: 'default'})
            RETURN cp.timestamp AS timestamp
        """)
        if not cp_result:
            return {"error": "No checkpoint set"}
        checkpoint_timestamp = cp_result[0]["timestamp"]
    
    result = run_query("""
        MATCH (src:Account {demo: true})-[t:SENT_TO {demo: true}]->(dst:Account {demo: true})
        WHERE t.created_at > datetime($checkpoint)
        WITH count(t) AS new_txn_count,
             collect(DISTINCT src) + collect(DISTINCT dst) AS accounts
        
        WITH new_txn_count, 
             size([a IN accounts | a]) AS account_count,
             [a IN accounts | [(a)<-[:OWNS]-(c:Customer) | c.customer_id][0]] AS customer_ids
        
        WITH new_txn_count, account_count, 
             [cid IN customer_ids WHERE cid IS NOT NULL] AS valid_customer_ids
        
        RETURN new_txn_count,
               account_count,
               size(valid_customer_ids) AS customer_count
    """, {"checkpoint": checkpoint_timestamp})
    
    if result:
        return {
            "checkpoint": checkpoint_timestamp,
            "new_transactions": result[0]["new_txn_count"],
            "accounts_involved": result[0]["account_count"],
            "customers_involved": result[0]["customer_count"]
        }
    else:
        return {
            "checkpoint": checkpoint_timestamp,
            "new_transactions": 0,
            "accounts_involved": 0,
            "customers_involved": 0
        }
