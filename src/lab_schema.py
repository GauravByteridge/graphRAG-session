"""Lab schema setup: constraints for new node types and initial migration.

Run once to add lab-specific constraints to Neo4j. Safe to run multiple times (IF NOT EXISTS).
Does not modify existing workshop data.

Usage:
    python -m src.lab_schema
"""
from src.graph_db import close_driver, run_query


def create_constraints() -> None:
    """Create uniqueness constraints for lab entities."""
    constraints = [
        # Existing workshop constraints (safe to rerun)
        "CREATE CONSTRAINT customer_id IF NOT EXISTS FOR (c:Customer) REQUIRE c.customer_id IS UNIQUE",
        "CREATE CONSTRAINT account_id IF NOT EXISTS FOR (a:Account) REQUIRE a.account_id IS UNIQUE",
        "CREATE CONSTRAINT device_id IF NOT EXISTS FOR (d:Device) REQUIRE d.device_id IS UNIQUE",
        # New lab constraints
        "CREATE CONSTRAINT business_id IF NOT EXISTS FOR (b:Business) REQUIRE b.business_id IS UNIQUE",
        "CREATE CONSTRAINT investigation_id IF NOT EXISTS FOR (i:Investigation) REQUIRE i.investigation_id IS UNIQUE",
        "CREATE CONSTRAINT indicator_id IF NOT EXISTS FOR (r:RiskIndicator) REQUIRE r.indicator_id IS UNIQUE",
    ]
    for stmt in constraints:
        run_query(stmt)
        print(f"✓ {stmt.split()[2]}")


def create_demo_property_index() -> None:
    """Create index on demo property for fast filtering of lab data."""
    try:
        run_query("CREATE INDEX demo_node_index IF NOT EXISTS FOR (n:Customer) ON (n.demo)")
        run_query("CREATE INDEX demo_account_index IF NOT EXISTS FOR (n:Account) ON (n.demo)")
        run_query("CREATE INDEX demo_device_index IF NOT EXISTS FOR (n:Device) ON (n.demo)")
        print("✓ Created demo property indexes")
    except Exception as e:
        print(f"Note: Index creation (indexes may already exist): {e}")


def verify_workshop_data_intact() -> dict:
    """Verify workshop data exists and is not marked as demo."""
    result = run_query("""
        MATCH (c:Customer)
        WHERE c.demo IS NULL OR c.demo = false
        RETURN count(c) AS workshop_customers
    """)
    workshop_count = result[0]["workshop_customers"] if result else 0
    
    lab_result = run_query("""
        MATCH (c:Customer {demo: true})
        RETURN count(c) AS lab_customers
    """)
    lab_count = lab_result[0]["lab_customers"] if lab_result else 0
    
    return {
        "workshop_customers": workshop_count,
        "lab_customers": lab_count,
        "workshop_data_safe": workshop_count >= 10  # Original workshop has 10 customers
    }


def main() -> int:
    try:
        print("Setting up Investigation Lab schema...")
        print()
        
        print("Step 1: Creating constraints...")
        create_constraints()
        print()
        
        print("Step 2: Creating demo property indexes...")
        create_demo_property_index()
        print()
        
        print("Step 3: Verifying workshop data integrity...")
        status = verify_workshop_data_intact()
        print(f"  Workshop customers: {status['workshop_customers']}")
        print(f"  Lab customers: {status['lab_customers']}")
        
        if status['workshop_data_safe']:
            print("  ✓ Workshop data is intact")
        else:
            print("  ⚠ Warning: Workshop data may not be loaded. Run: python -m src.seed_data")
        print()
        
        print("✅ Lab schema setup complete!")
        return 0
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1
    finally:
        close_driver()


if __name__ == "__main__":
    raise SystemExit(main())
