"""FastAPI endpoints for Investigation Lab.

RESTful CRUD API for customers, accounts, devices, transactions, businesses,
and investigation operations.

All operations work with demo data only (demo: true).
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from src import lab_operations as lab

router = APIRouter(prefix="/api/lab", tags=["lab"])


# ========== Request/Response Models ==========

class CustomerCreate(BaseModel):
    customer_id: str = Field(pattern=r"^C\d{3}$")
    name: str = Field(min_length=1, max_length=100)
    occupation: str = ""
    business_type: str = ""
    risk_level: str = Field(default="low", pattern=r"^(low|medium|high)$")
    account_status: str = Field(default="active", pattern=r"^(active|inactive|suspended)$")
    investigation_status: str = Field(default="none", pattern=r"^(none|under review|monitoring|closed)$")
    historical_alert_count: int = Field(default=0, ge=0)


class CustomerUpdate(BaseModel):
    name: str | None = None
    occupation: str | None = None
    business_type: str | None = None
    risk_level: str | None = Field(default=None, pattern=r"^(low|medium|high)$")
    account_status: str | None = None
    investigation_status: str | None = None
    historical_alert_count: int | None = Field(default=None, ge=0)


class AccountCreate(BaseModel):
    account_id: str = Field(pattern=r"^A\d{3}$")
    account_type: str = Field(default="savings", pattern=r"^(savings|current|business)$")
    owner_id: str = Field(pattern=r"^C\d{3}$")


class AccountUpdate(BaseModel):
    account_type: str = Field(pattern=r"^(savings|current|business)$")


class TransactionCreate(BaseModel):
    transaction_id: str = Field(pattern=r"^T\d{3}$")
    from_account: str = Field(pattern=r"^A\d{3}$")
    to_account: str = Field(pattern=r"^A\d{3}$")
    amount: float = Field(gt=0)
    timestamp: str  # ISO 8601 datetime

    @model_validator(mode="after")
    def accounts_must_differ(self):
        if self.from_account == self.to_account:
            raise ValueError("From and To account must be different (no self-transfers).")
        return self


class TransactionUpdate(BaseModel):
    amount: float | None = Field(default=None, gt=0)
    timestamp: str | None = None


class DeviceCreate(BaseModel):
    device_id: str = Field(pattern=r"^D\d{3}$")
    device_type: str = Field(default="mobile", pattern=r"^(mobile|laptop|tablet|desktop)$")


class DeviceLink(BaseModel):
    customer_id: str = Field(pattern=r"^C\d{3}$")
    device_id: str = Field(pattern=r"^D\d{3}$")


class BusinessCreate(BaseModel):
    business_id: str = Field(pattern=r"^B\d{3}$")
    name: str = Field(min_length=1, max_length=200)
    business_type: str = ""
    registration_number: str = ""
    operator_id: str = Field(pattern=r"^C\d{3}$")


class BusinessUpdate(BaseModel):
    name: str | None = None
    business_type: str | None = None
    registration_number: str | None = None


class CheckpointCreate(BaseModel):
    description: str = Field(default="Manual investigation checkpoint", max_length=500)


class ResetResponse(BaseModel):
    deleted_count: int
    workshop_customers_remaining: int
    workshop_data_safe: bool


# ========== Customer Endpoints ==========

@router.get("/customers")
def list_customers_endpoint():
    """List all demo customers."""
    return lab.list_customers(demo_only=True)


@router.post("/customers")
def create_customer_endpoint(data: CustomerCreate):
    """Create a new demo customer."""
    try:
        return lab.create_customer(data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/customers/{customer_id}")
def get_customer_endpoint(customer_id: str):
    """Get a single demo customer by ID."""
    customer = lab.get_customer(customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")
    return customer


@router.put("/customers/{customer_id}")
def update_customer_endpoint(customer_id: str, data: CustomerUpdate):
    """Update a demo customer."""
    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    
    try:
        result = lab.update_customer(customer_id, updates)
        if not result:
            raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/customers/{customer_id}")
def delete_customer_endpoint(customer_id: str):
    """Delete a demo customer and all related data (cascade)."""
    try:
        lab.delete_customer(customer_id)
        return {"ok": True, "deleted": customer_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ========== Account Endpoints ==========

@router.get("/accounts")
def list_accounts_endpoint(customer_id: str | None = None):
    """List all demo accounts, optionally filtered by owner."""
    return lab.list_accounts(customer_id)


@router.post("/accounts")
def create_account_endpoint(data: AccountCreate):
    """Create a new demo account with OWNS relationship."""
    try:
        return lab.create_account(data.model_dump(), data.owner_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/accounts/{account_id}")
def get_account_endpoint(account_id: str):
    """Get a single demo account by ID."""
    account = lab.get_account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account {account_id} not found")
    return account


@router.put("/accounts/{account_id}")
def update_account_endpoint(account_id: str, data: AccountUpdate):
    """Update a demo account."""
    try:
        result = lab.update_account(account_id, data.model_dump())
        if not result:
            raise HTTPException(status_code=404, detail=f"Account {account_id} not found")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/accounts/{account_id}")
def delete_account_endpoint(account_id: str):
    """Delete a demo account and all related transactions."""
    try:
        lab.delete_account(account_id)
        return {"ok": True, "deleted": account_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ========== Transaction Endpoints ==========

@router.get("/transactions")
def list_transactions_endpoint(
    customer_id: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None
):
    """List all demo transactions with optional filters."""
    return lab.list_transactions(customer_id, from_date, to_date)


@router.post("/transactions")
def create_transaction_endpoint(data: TransactionCreate):
    """Create a new demo transaction (SENT_TO relationship)."""
    try:
        return lab.create_transaction(data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/transactions/{transaction_id}")
def get_transaction_endpoint(transaction_id: str):
    """Get a single demo transaction by ID."""
    transaction = lab.get_transaction(transaction_id)
    if not transaction:
        raise HTTPException(status_code=404, detail=f"Transaction {transaction_id} not found")
    return transaction


@router.put("/transactions/{transaction_id}")
def update_transaction_endpoint(transaction_id: str, data: TransactionUpdate):
    """Update a demo transaction (amount and/or timestamp)."""
    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    
    try:
        result = lab.update_transaction(transaction_id, updates)
        if not result:
            raise HTTPException(status_code=404, detail=f"Transaction {transaction_id} not found")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/transactions/{transaction_id}")
def delete_transaction_endpoint(transaction_id: str):
    """Delete a demo transaction."""
    try:
        lab.delete_transaction(transaction_id)
        return {"ok": True, "deleted": transaction_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ========== Device Endpoints ==========

@router.get("/devices")
def list_devices_endpoint():
    """List all demo devices."""
    return lab.list_devices()


@router.post("/devices")
def create_device_endpoint(data: DeviceCreate):
    """Create a new demo device."""
    try:
        return lab.create_device(data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/devices/{device_id}")
def delete_device_endpoint(device_id: str):
    """Delete a demo device and all USES relationships."""
    try:
        lab.delete_device(device_id)
        return {"ok": True, "deleted": device_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/device-usage")
def link_device_endpoint(data: DeviceLink):
    """Create USES relationship between customer and device."""
    try:
        return lab.link_device_to_customer(data.customer_id, data.device_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/device-usage/{customer_id}/{device_id}")
def unlink_device_endpoint(customer_id: str, device_id: str):
    """Remove USES relationship between customer and device."""
    try:
        lab.unlink_device(customer_id, device_id)
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ========== Business Endpoints ==========

@router.get("/businesses")
def list_businesses_endpoint():
    """List all demo businesses."""
    return lab.list_businesses()


@router.post("/businesses")
def create_business_endpoint(data: BusinessCreate):
    """Create a new demo business with OPERATES relationship."""
    try:
        return lab.create_business(data.model_dump(), data.operator_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/businesses/{business_id}")
def update_business_endpoint(business_id: str, data: BusinessUpdate):
    """Update a demo business."""
    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    
    try:
        result = lab.update_business(business_id, updates)
        if not result:
            raise HTTPException(status_code=404, detail=f"Business {business_id} not found")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/businesses/{business_id}")
def delete_business_endpoint(business_id: str):
    """Delete a demo business and all OPERATES relationships."""
    try:
        lab.delete_business(business_id)
        return {"ok": True, "deleted": business_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ========== Historical Alerts ==========

@router.get("/historical-alerts")
def get_historical_alerts_endpoint(customer_id: str | None = None):
    """Get historical investigations, optionally filtered by customer."""
    if customer_id:
        query = """
            MATCH (i:Investigation {demo: true})-[:INVOLVES]->(c:Customer {customer_id: $customer_id, demo: true})
            OPTIONAL MATCH (i)-[:HAS_INDICATOR]->(ind:RiskIndicator)
            OPTIONAL MATCH (i)-[:INVOLVES]->(involved:Customer)
            WITH i, collect(DISTINCT ind {.*}) AS indicators, collect(DISTINCT involved {.customer_id, .name}) AS involved_customers
            RETURN i {.*} AS investigation, indicators, involved_customers
            ORDER BY i.date DESC
        """
        from src.graph_db import run_query
        return run_query(query, {"customer_id": customer_id})
    else:
        query = """
            MATCH (i:Investigation {demo: true})
            OPTIONAL MATCH (i)-[:HAS_INDICATOR]->(ind:RiskIndicator)
            OPTIONAL MATCH (i)-[:INVOLVES]->(c:Customer)
            WITH i, collect(DISTINCT ind {.*}) AS indicators, collect(DISTINCT c {.customer_id, .name}) AS involved_customers
            RETURN i {.*} AS investigation, indicators, involved_customers
            ORDER BY i.date DESC
        """
        from src.graph_db import run_query
        return run_query(query)


# ========== Checkpoint Operations ==========

@router.post("/checkpoint")
def set_checkpoint_endpoint(data: CheckpointCreate):
    """Set or update the investigation checkpoint to now."""
    try:
        return lab.set_checkpoint(data.description)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/checkpoint")
def get_checkpoint_endpoint():
    """Get the current investigation checkpoint."""
    checkpoint = lab.get_checkpoint()
    if not checkpoint:
        return {"checkpoint": None, "message": "No checkpoint set"}
    return {"checkpoint": checkpoint}


@router.get("/transactions-since-checkpoint")
def get_new_transactions_endpoint():
    """Get all transactions created after the checkpoint."""
    checkpoint = lab.get_checkpoint()
    if not checkpoint:
        raise HTTPException(status_code=400, detail="No checkpoint set. Set a baseline first.")
    
    return {
        "checkpoint": checkpoint,
        "transactions": lab.get_transactions_since_checkpoint()
    }


class InvestigateRequest(BaseModel):
    question: str = Field(default="Has any new suspicious financial activity emerged in our customer network?", max_length=1000)


@router.post("/investigate")
def investigate_endpoint(req: InvestigateRequest):
    """
    Run investigation on new activity using GraphRAG agent.
    
    Analyzes transactions created after checkpoint, detects patterns, and provides
    natural language explanation from the agent.
    """
    from src import lab_investigation
    from src.agent import ask, create_agent
    import threading
    
    # Check checkpoint exists
    checkpoint = lab.get_checkpoint()
    if not checkpoint:
        raise HTTPException(
            status_code=400,
            detail="No investigation checkpoint set. Set a baseline first."
        )
    
    # Get pattern detection results
    try:
        patterns = lab_investigation.detect_new_suspicious_patterns()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pattern detection failed: {str(e)}")
    
    # If no new transactions, return early
    if patterns.get("summary", {}).get("total_new_transactions", 0) == 0:
        return {
            "checkpoint": checkpoint,
            "patterns": patterns,
            "answer": "No new transactions have been created since the last investigation checkpoint.",
            "tools_called": [],
            "evidence": [],
            "grounding": {"grounded": True, "ids_mentioned": [], "unsupported_ids": []},
            "used_earlier_evidence": False
        }
    
    # Use agent to generate natural language explanation
    _lab_agent_lock = threading.Lock()
    _lab_agent = None
    
    with _lab_agent_lock:
        if _lab_agent is None:
            _lab_agent = create_agent()
        
        try:
            result = ask(_lab_agent, req.question)
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Agent error: {str(e)}")
    
    # Enrich response with pattern data
    result["checkpoint"] = checkpoint
    result["patterns"] = patterns
    result["summary"] = patterns.get("summary", {})
    
    return result


# ========== Reset Operations ==========

@router.post("/reset-lab", response_model=ResetResponse)
def reset_lab_endpoint():
    """Delete ALL demo data. NEVER touches workshop data."""
    try:
        result = lab.reset_lab_data()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== Scenario Loading ==========

@router.post("/load-scenario")
def load_scenario_endpoint():
    """Load the predefined 4-customer investigation scenario."""
    try:
        # Create 4 customers for the scenario
        customers = [
            {"customer_id": "C201", "name": "Rahul Verma", "occupation": "Import/Export Business", 
             "business_type": "Trading", "risk_level": "high", "investigation_status": "under review", 
             "historical_alert_count": 1},
            {"customer_id": "C202", "name": "Amit Sharma", "occupation": "Small Business Owner",
             "business_type": "Retail", "risk_level": "low", "investigation_status": "none", 
             "historical_alert_count": 0},
            {"customer_id": "C203", "name": "Neha Singh", "occupation": "Consultant",
             "business_type": "Services", "risk_level": "low", "investigation_status": "none", 
             "historical_alert_count": 0},
            {"customer_id": "C206", "name": "Vikram Rao", "occupation": "Trading Business",
             "business_type": "Trading", "risk_level": "high", "investigation_status": "monitoring", 
             "historical_alert_count": 1},
        ]
        
        # Create 4 accounts (one per customer)
        accounts = [
            {"account_id": "A201", "account_type": "current", "owner_id": "C201"},
            {"account_id": "A202", "account_type": "savings", "owner_id": "C202"},
            {"account_id": "A203", "account_type": "current", "owner_id": "C203"},
            {"account_id": "A206", "account_type": "business", "owner_id": "C206"},
        ]
        
        created_customers = []
        created_accounts = []
        
        for c in customers:
            try:
                result = lab.create_customer(c)
                created_customers.append(result)
            except Exception:
                # Customer might already exist, that's okay
                pass
        
        for a in accounts:
            try:
                result = lab.create_account(a, a["owner_id"])
                created_accounts.append(result)
            except Exception:
                # Account might already exist, that's okay
                pass
        
        return {
            "scenario": "4-customer-chain",
            "customers": created_customers or lab.list_customers(),
            "accounts": created_accounts or lab.list_accounts(),
            "message": "Scenario loaded. Create transactions manually: Rahul→Amit→Neha→Vikram"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
