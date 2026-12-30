"""Module 3: graph retrieval functions.

Each function runs parameterized Cypher against Neo4j and returns plain Python
dicts and lists (JSON-friendly). This output is the "evidence" that later
modules pass to the LLM. Functions never guess: if nothing is found they say so.

Customers can be given by ID ("C005") or by full or partial name ("Vikram").
"""
from src.graph_db import run_query

MAX_HOPS_LIMIT = 6  # keeps variable-length path queries cheap


def resolve_customer(query: str) -> dict:
    """Find one customer by ID or name. Returns {"customer": {...}} or {"error": ...}."""
    if not query or not query.strip():
        return {"error": "No customer name or ID was given."}
    rows = run_query(
        """
        MATCH (c:Customer)
        WHERE c.customer_id = toUpper($q)
           OR toLower(c.name) CONTAINS toLower($q)
        RETURN c.customer_id AS customer_id, c.name AS name, c.risk_level AS risk_level
        ORDER BY customer_id
        """,
        {"q": query.strip()},
    )
    if not rows:
        return {"error": f"No customer matches '{query}'."}
    if len(rows) > 1:
        exact = [r for r in rows if r["customer_id"] == query.strip().upper()
                 or r["name"].lower() == query.strip().lower()]
        if len(exact) == 1:
            return {"customer": exact[0]}
        return {"error": f"'{query}' matches several customers.", "candidates": rows}
    return {"customer": rows[0]}


def get_customer_accounts(customer: str) -> dict:
    """Which accounts belong to a customer?"""
    found = resolve_customer(customer)
    if "error" in found:
        return found
    accounts = run_query(
        """
        MATCH (c:Customer {customer_id: $cid})-[:OWNS]->(a:Account)
        RETURN a.account_id AS account_id, a.account_type AS account_type,
               COUNT { (a)-[:SENT_TO]->() } AS transfers_sent,
               COUNT { ()-[:SENT_TO]->(a) } AS transfers_received
        ORDER BY account_id
        """,
        {"cid": found["customer"]["customer_id"]},
    )
    return {"customer": found["customer"], "accounts": accounts}


def find_transaction_paths(from_customer: str, to_customer: str, max_hops: int = 4,
                           limit: int = 10, chronological_only: bool = True) -> dict:
    """Money paths from any account of one customer to any account of another.

    By default only paths where every hop happens after the previous one are returned,
    because money cannot flow along a path that goes backwards in time.
    """
    src, dst = resolve_customer(from_customer), resolve_customer(to_customer)
    for found in (src, dst):
        if "error" in found:
            return found
    # Variable-length bounds cannot be Cypher parameters, so validate and clamp the int.
    hops = max(1, min(int(max_hops), MAX_HOPS_LIMIT))
    rows = run_query(
        f"""
        MATCH (:Customer {{customer_id: $src}})-[:OWNS]->(a1:Account)
        MATCH (:Customer {{customer_id: $dst}})-[:OWNS]->(a2:Account)
        MATCH p = (a1)-[:SENT_TO*1..{hops}]->(a2)
        WHERE all(n IN nodes(p) WHERE single(m IN nodes(p) WHERE m = n))  // no account visited twice
          AND (NOT $chronological_only OR all(i IN range(1, length(p) - 1)
               WHERE relationships(p)[i - 1].timestamp < relationships(p)[i].timestamp))
        RETURN length(p) AS hops,
               [n IN nodes(p) | {{
                   account_id: n.account_id,
                   owner_id: head([(o:Customer)-[:OWNS]->(n) | o.customer_id]),
                   owner: head([(o:Customer)-[:OWNS]->(n) | o.name])
               }}] AS accounts,
               [r IN relationships(p) | {{
                   transaction_id: r.transaction_id,
                   amount: r.amount,
                   timestamp: toString(r.timestamp)
               }}] AS transactions
        ORDER BY hops, transactions[0].timestamp
        LIMIT $limit
        """,
        {"src": src["customer"]["customer_id"], "dst": dst["customer"]["customer_id"],
         "limit": int(limit), "chronological_only": bool(chronological_only)},
    )
    for row in rows:
        times = [t["timestamp"] for t in row["transactions"]]
        # True when each hop happened after the previous one (money could really flow along it).
        row["chronological"] = times == sorted(times)
    return {
        "from_customer": src["customer"],
        "to_customer": dst["customer"],
        "max_hops": hops,
        "chronological_only": bool(chronological_only),
        "paths_found": len(rows),
        "paths": rows,
    }


def find_common_intermediaries(min_senders: int = 3) -> dict:
    """Accounts that receive money from several other customers and pass it on."""
    rows = run_query(
        """
        MATCH (owner:Customer)-[:OWNS]->(hub:Account)
        MATCH (sender:Customer)-[:OWNS]->(:Account)-[tin:SENT_TO]->(hub)
        WHERE sender <> owner
        WITH owner, hub,
             collect(DISTINCT {customer_id: sender.customer_id, name: sender.name}) AS senders,
             count(tin) AS inbound_count, sum(tin.amount) AS inbound_total
        WHERE size(senders) >= $min_senders
        MATCH (hub)-[tout:SENT_TO]->(:Account)<-[:OWNS]-(receiver:Customer)
        WHERE receiver <> owner
        RETURN hub.account_id AS account_id, hub.account_type AS account_type,
               owner.customer_id AS owner_id, owner.name AS owner,
               owner.risk_level AS owner_risk_level,
               senders, inbound_count, inbound_total,
               collect(DISTINCT {customer_id: receiver.customer_id, name: receiver.name}) AS receivers,
               count(tout) AS outbound_count, sum(tout.amount) AS outbound_total
        ORDER BY size(senders) DESC, inbound_total DESC
        """,
        {"min_senders": int(min_senders)},
    )
    return {"min_senders": int(min_senders), "intermediaries": rows}


def find_shared_devices(customer: str | None = None) -> dict:
    """Devices used by more than one customer, optionally only those involving one customer."""
    cid = None
    if customer:
        found = resolve_customer(customer)
        if "error" in found:
            return found
        cid = found["customer"]["customer_id"]
    rows = run_query(
        """
        MATCH (c:Customer)-[:USES]->(d:Device)
        WITH d, collect({customer_id: c.customer_id, name: c.name,
                         risk_level: c.risk_level}) AS users
        WHERE size(users) > 1
          AND ($cid IS NULL OR any(u IN users WHERE u.customer_id = $cid))
        RETURN d.device_id AS device_id, d.device_type AS device_type, users
        ORDER BY size(users) DESC, device_id
        """,
        {"cid": cid},
    )
    return {"filter_customer": cid, "shared_devices": rows}


MAX_RECENT_LIMIT = 50


def get_recent_transactions(limit: int = 10, customer: str | None = None) -> dict:
    """The most recent transfers by transaction time, newest first.

    Covers both the workshop graph and Investigation Lab data (the `demo` flag tells them
    apart), optionally only transfers sent or received by one customer.
    """
    cid = None
    if customer:
        found = resolve_customer(customer)
        if "error" in found:
            return found
        cid = found["customer"]["customer_id"]
    n = max(1, min(int(limit), MAX_RECENT_LIMIT))
    rows = run_query(
        """
        // Separate MATCH clauses: a single pattern can't reuse one OWNS relationship, which
        // would silently drop any transfer whose source and destination are the same account.
        MATCH (src:Account)-[t:SENT_TO]->(dst:Account)
        MATCH (sc:Customer)-[:OWNS]->(src)
        MATCH (rc:Customer)-[:OWNS]->(dst)
        WITH sc, src, t, dst, rc
        WHERE $cid IS NULL OR sc.customer_id = $cid OR rc.customer_id = $cid
        RETURN t.transaction_id AS transaction_id, t.amount AS amount,
               toString(t.timestamp) AS timestamp,
               toString(t.created_at) AS recorded_at,
               src.account_id AS from_account, sc.customer_id AS from_customer_id,
               sc.name AS from_customer,
               dst.account_id AS to_account, rc.customer_id AS to_customer_id,
               rc.name AS to_customer,
               coalesce(t.demo, false) AS lab_data
        ORDER BY t.timestamp DESC
        LIMIT $limit
        """,
        {"cid": cid, "limit": n},
    )
    return {"filter_customer": cid, "limit": n, "transactions_found": len(rows),
            "transactions": rows}


def detect_new_suspicious_patterns() -> dict:
    """
    Analyze transactions created after the investigation checkpoint for suspicious patterns.
    
    Returns patterns, multi-hop chains, connections to historical alerts, and shared devices.
    Use this for investigation lab when asked about new or recent suspicious activity.
    """
    from src.lab_investigation import detect_new_suspicious_patterns as detect
    return detect()


def get_customer_network(customer: str, near_threshold_min: int = 9000,
                         threshold: int = 10000) -> dict:
    """Everything directly connected to one customer, plus simple review indicators.

    Used for "explain the connections" and "why might this deserve investigation".
    """
    found = get_customer_accounts(customer)
    if "error" in found:
        return found
    cid = found["customer"]["customer_id"]
    params = {"cid": cid, "lo": near_threshold_min, "hi": threshold}

    # Each transaction appears once. 'internal' = between two of the customer's own accounts.
    transfers = run_query(
        """
        MATCH (:Customer {customer_id: $cid})-[:OWNS]->(a:Account)
        WITH collect(a) AS own
        MATCH (sc:Customer)-[:OWNS]->(src:Account)-[t:SENT_TO]->(dst:Account)<-[:OWNS]-(dc:Customer)
        WHERE src IN own OR dst IN own
        WITH t, src, dst, sc, dc,
             CASE WHEN src IN own AND dst IN own THEN 'internal'
                  WHEN src IN own THEN 'out' ELSE 'in' END AS direction
        RETURN t.transaction_id AS transaction_id, direction,
               src.account_id AS from_account,
               sc.customer_id AS from_customer_id, sc.name AS from_customer,
               dst.account_id AS to_account,
               dc.customer_id AS to_customer_id, dc.name AS to_customer,
               CASE direction WHEN 'out' THEN dc.customer_id WHEN 'in' THEN sc.customer_id END
                   AS counterparty_id,
               CASE direction WHEN 'out' THEN dc.name WHEN 'in' THEN sc.name END AS counterparty,
               CASE direction WHEN 'out' THEN dc.risk_level WHEN 'in' THEN sc.risk_level END
                   AS counterparty_risk_level,
               t.amount AS amount, toString(t.timestamp) AS timestamp
        ORDER BY timestamp
        """,
        params,
    )
    cycles = run_query(
        """
        MATCH (:Customer {customer_id: $cid})-[:OWNS]->(a:Account)
        MATCH p = (a)-[:SENT_TO*2..4]->(b:Account)
        WHERE (b)<-[:OWNS]-(:Customer {customer_id: $cid})
        WITH p, [r IN relationships(p) | r.timestamp] AS times
        // money must move forward in time at every hop to count as a real round trip
        WHERE all(i IN range(1, size(times) - 1) WHERE times[i - 1] < times[i])
        RETURN [n IN nodes(p) | {
                   account_id: n.account_id,
                   owner_id: head([(o:Customer)-[:OWNS]->(n) | o.customer_id]),
                   owner: head([(o:Customer)-[:OWNS]->(n) | o.name])
               }] AS accounts,
               [r IN relationships(p) | {
                   transaction_id: r.transaction_id, amount: r.amount,
                   timestamp: toString(r.timestamp)
               }] AS transactions
        """,
        params,
    )
    shared = find_shared_devices(cid)["shared_devices"]
    near_threshold = [t for t in transfers if params["lo"] <= t["amount"] < params["hi"]]

    return {
        "customer": found["customer"],
        "accounts": found["accounts"],
        "transfers": transfers,
        "shared_devices": shared,
        "indicators": {
            "circular_flows": cycles,
            "near_threshold_transfers": near_threshold,
            "near_threshold_range": [params["lo"], params["hi"]],
            "high_risk_counterparties": [
                {"customer_id": cp_id, "name": name} for cp_id, name in sorted(
                    {(t["counterparty_id"], t["counterparty"]) for t in transfers
                     if t["counterparty_risk_level"] == "high"})
            ],
        },
    }
