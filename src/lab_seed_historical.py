"""Seed historical investigation data for the lab demonstration.

Creates 3 historical investigation records with risk indicators, involving demo customers.
Safe to run multiple times (uses MERGE).

Usage:
    python -m src.lab_seed_historical
"""
from src.graph_db import close_driver, run_query


HISTORICAL_INVESTIGATIONS = [
    {
        "investigation_id": "INV001",
        "date": "2025-02-15T10:00:00",
        "type": "unusual_activity",
        "status": "closed",
        "description": "Unusual transaction activity detected involving rapid sequence of transfers",
        "involves_customers": ["C201"],  # Rahul Verma
        "indicators": [
            {
                "indicator_id": "IND001",
                "type": "rapid_sequence",
                "severity": "medium",
                "description": "Multiple transactions within short time window"
            }
        ]
    },
    {
        "investigation_id": "INV002",
        "date": "2025-03-01T14:30:00",
        "type": "shared_device",
        "status": "monitoring",
        "description": "Shared device association requiring review",
        "involves_customers": ["C205", "C207"],  # Vikram Rao, Karan Patel
        "indicators": [
            {
                "indicator_id": "IND002",
                "type": "device_sharing",
                "severity": "high",
                "description": "Multiple high-risk customers using same device"
            }
        ]
    },
    {
        "investigation_id": "INV003",
        "date": "2025-03-10T09:00:00",
        "type": "pattern",
        "status": "closed",
        "description": "Unusual transaction pattern requiring review (amounts near threshold)",
        "involves_customers": ["C202"],  # Amit Sharma
        "indicators": [
            {
                "indicator_id": "IND003",
                "type": "structuring",
                "severity": "medium",
                "description": "Multiple transactions just below reporting threshold"
            }
        ]
    }
]


DEMO_CUSTOMERS = [
    {"customer_id": "C201", "name": "Rahul Verma", "occupation": "Import/Export Business", 
     "business_type": "Trading", "risk_level": "high", "account_status": "active", 
     "investigation_status": "under review", "historical_alert_count": 1},
    
    {"customer_id": "C202", "name": "Amit Sharma", "occupation": "Small Business Owner",
     "business_type": "Retail", "risk_level": "low", "account_status": "active",
     "investigation_status": "none", "historical_alert_count": 1},
    
    {"customer_id": "C203", "name": "Neha Singh", "occupation": "Consultant",
     "business_type": "Services", "risk_level": "low", "account_status": "active",
     "investigation_status": "none", "historical_alert_count": 0},
    
    {"customer_id": "C204", "name": "Karan Patel", "occupation": "Retail Business",
     "business_type": "Retail", "risk_level": "medium", "account_status": "active",
     "investigation_status": "under review", "historical_alert_count": 0},
    
    {"customer_id": "C205", "name": "Priya Mehta", "occupation": "Salaried",
     "business_type": "Professional", "risk_level": "low", "account_status": "active",
     "investigation_status": "none", "historical_alert_count": 0},
    
    {"customer_id": "C206", "name": "Vikram Rao", "occupation": "Trading Business",
     "business_type": "Trading", "risk_level": "high", "account_status": "active",
     "investigation_status": "monitoring", "historical_alert_count": 1},
    
    {"customer_id": "C207", "name": "Sneha Kapoor", "occupation": "Freelancer",
     "business_type": "Services", "risk_level": "low", "account_status": "active",
     "investigation_status": "none", "historical_alert_count": 0},
    
    {"customer_id": "C208", "name": "Arjun Malhotra", "occupation": "Business Owner",
     "business_type": "Manufacturing", "risk_level": "low", "account_status": "active",
     "investigation_status": "none", "historical_alert_count": 0},
]


def seed_demo_customers() -> None:
    """Create the 8 demo customers."""
    for customer in DEMO_CUSTOMERS:
        run_query("""
            MERGE (c:Customer {customer_id: $customer_id})
            SET c.name = $name,
                c.occupation = $occupation,
                c.business_type = $business_type,
                c.risk_level = $risk_level,
                c.account_status = $account_status,
                c.investigation_status = $investigation_status,
                c.historical_alert_count = $historical_alert_count,
                c.demo = true,
                c.created_at = coalesce(c.created_at, datetime())
        """, customer)
    print(f"✓ Seeded {len(DEMO_CUSTOMERS)} demo customers")


def seed_historical_investigations() -> None:
    """Create historical investigation nodes with indicators and customer links."""
    for inv in HISTORICAL_INVESTIGATIONS:
        # Create investigation node
        run_query("""
            MERGE (i:Investigation {investigation_id: $investigation_id})
            SET i.date = datetime($date),
                i.type = $type,
                i.status = $status,
                i.description = $description,
                i.demo = true
        """, {
            "investigation_id": inv["investigation_id"],
            "date": inv["date"],
            "type": inv["type"],
            "status": inv["status"],
            "description": inv["description"]
        })
        
        # Create risk indicators and link to investigation
        for indicator in inv["indicators"]:
            run_query("""
                MERGE (r:RiskIndicator {indicator_id: $indicator_id})
                SET r.type = $type,
                    r.severity = $severity,
                    r.description = $description,
                    r.demo = true
                WITH r
                MATCH (i:Investigation {investigation_id: $investigation_id})
                MERGE (i)-[:HAS_INDICATOR]->(r)
            """, {
                **indicator,
                "investigation_id": inv["investigation_id"]
            })
        
        # Link investigation to involved customers
        for customer_id in inv["involves_customers"]:
            run_query("""
                MATCH (i:Investigation {investigation_id: $investigation_id})
                MATCH (c:Customer {customer_id: $customer_id, demo: true})
                MERGE (i)-[:INVOLVES]->(c)
                MERGE (c)-[a:HAS_ALERT {date: datetime($date)}]->(i)
            """, {
                "investigation_id": inv["investigation_id"],
                "customer_id": customer_id,
                "date": inv["date"]
            })
    
    print(f"✓ Seeded {len(HISTORICAL_INVESTIGATIONS)} historical investigations")


def verify_seeding() -> dict:
    """Verify historical data was seeded correctly."""
    result = run_query("""
        MATCH (i:Investigation {demo: true})
        OPTIONAL MATCH (i)-[:HAS_INDICATOR]->(r:RiskIndicator)
        OPTIONAL MATCH (i)-[:INVOLVES]->(c:Customer)
        WITH i, count(DISTINCT r) AS indicator_count, count(DISTINCT c) AS customer_count
        RETURN count(i) AS investigation_count,
               sum(indicator_count) AS total_indicators,
               sum(customer_count) AS total_customer_links
    """)
    
    customers = run_query("""
        MATCH (c:Customer {demo: true})-[:HAS_ALERT]->()
        RETURN count(c) AS customers_with_alerts
    """)
    
    return {
        "investigations": result[0]["investigation_count"] if result else 0,
        "indicators": result[0]["total_indicators"] if result else 0,
        "customer_links": result[0]["total_customer_links"] if result else 0,
        "customers_with_alerts": customers[0]["customers_with_alerts"] if customers else 0
    }


def main() -> int:
    try:
        print("Seeding historical investigation data...")
        print()
        
        print("Step 1: Creating demo customers...")
        seed_demo_customers()
        print()
        
        print("Step 2: Creating historical investigations...")
        seed_historical_investigations()
        print()
        
        print("Step 3: Verifying seeded data...")
        status = verify_seeding()
        print(f"  Investigations: {status['investigations']}")
        print(f"  Risk Indicators: {status['indicators']}")
        print(f"  Customer Links: {status['customer_links']}")
        print(f"  Customers with Alerts: {status['customers_with_alerts']}")
        print()
        
        print("✅ Historical data seeding complete!")
        print()
        print("Note: This data is marked with demo: true and can be safely reset")
        print("      without affecting workshop data.")
        return 0
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    finally:
        close_driver()


if __name__ == "__main__":
    raise SystemExit(main())
