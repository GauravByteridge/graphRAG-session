"""Manual test of lab functionality - quick verification."""
import sys
from src import lab_operations as lab
from src import lab_investigation
from src.graph_db import close_driver, run_query

print("=" * 60)
print("LAB BACKEND MANUAL TEST")
print("=" * 60)

try:
    # Clean slate
    print("\n1. Cleaning test data...")
    run_query("MATCH (n) WHERE n.demo = true DETACH DELETE n")
    run_query("MATCH (cp:InvestigationCheckpoint {session_id: 'default'}) DELETE cp")
    print("   ✓ Clean")
    
    # Test customer creation
    print("\n2. Creating test customers...")
    c1 = lab.create_customer({
        "customer_id": "C901",
        "name": "Test Customer 1",
        "occupation": "Engineer",
        "risk_level": "low",
        "account_status": "active",
        "investigation_status": "none",
        "historical_alert_count": 0
    })
    c2 = lab.create_customer({
        "customer_id": "C902",
        "name": "Test Customer 2",
        "occupation": "Trader",
        "risk_level": "high",
        "account_status": "active",
        "investigation_status": "none",
        "historical_alert_count": 0
    })
    print(f"   ✓ Created: {c1['name']}, {c2['name']}")
    
    # Test account creation
    print("\n3. Creating accounts...")
    a1 = lab.create_account({"account_id": "A901", "account_type": "savings"}, "C901")
    a2 = lab.create_account({"account_id": "A902", "account_type": "current"}, "C902")
    print(f"   ✓ Created: {a1['account']['account_id']}, {a2['account']['account_id']}")
    
    # Test transaction creation
    print("\n4. Creating transaction...")
    t1 = lab.create_transaction({
        "transaction_id": "T901",
        "from_account": "A901",
        "to_account": "A902",
        "amount": 9800.0,
        "timestamp": "2025-03-20T14:00:00"
    })
    print(f"   ✓ Created: {t1['transaction']['transaction_id']} - ₹{t1['transaction']['amount']}")
    
    # Test checkpoint
    print("\n5. Setting investigation checkpoint...")
    import time
    time.sleep(0.1)
    cp = lab.set_checkpoint("Test checkpoint")
    print(f"   ✓ Checkpoint set at {cp['timestamp']}")
    
    # Create new transaction after checkpoint
    print("\n6. Creating new transaction (after checkpoint)...")
    time.sleep(0.1)
    t2 = lab.create_transaction({
        "transaction_id": "T902",
        "from_account": "A902",
        "to_account": "A901",
        "amount": 9700.0,
        "timestamp": "2025-03-20T14:05:00"
    })
    print(f"   ✓ Created: {t2['transaction']['transaction_id']} - ₹{t2['transaction']['amount']}")
    
    # Test investigation detection
    print("\n7. Running investigation detection...")
    result = lab_investigation.detect_new_suspicious_patterns()
    
    if "error" in result:
        print(f"   ✗ Error: {result['error']}")
    else:
        summary = result['summary']
        print(f"   ✓ New transactions: {summary['total_new_transactions']}")
        print(f"   ✓ Patterns detected: {summary['patterns_found']}")
        print(f"   ✓ Highest severity: {summary['highest_severity']}")
        print(f"   ✓ Customers involved: {summary['customers_involved']}")
    
    # Test list operations
    print("\n8. Testing list operations...")
    customers = lab.list_customers(demo_only=True)
    transactions = lab.list_transactions()
    print(f"   ✓ Total customers: {len(customers)}")
    print(f"   ✓ Total transactions: {len(transactions)}")
    
    # Test reset
    print("\n9. Testing safe reset...")
    # First check workshop data exists
    workshop = run_query("""
        MATCH (c:Customer)
        WHERE c.demo IS NULL OR c.demo = false
        RETURN count(c) AS count
    """)
    workshop_count = workshop[0]["count"] if workshop else 0
    print(f"   Workshop customers before reset: {workshop_count}")
    
    reset_result = lab.reset_lab_data()
    print(f"   ✓ Deleted {reset_result['deleted_count']} demo nodes")
    print(f"   ✓ Workshop customers after reset: {reset_result['workshop_customers_remaining']}")
    print(f"   ✓ Workshop data safe: {reset_result['workshop_data_safe']}")
    
    if workshop_count != reset_result['workshop_customers_remaining']:
        print("   ✗ WARNING: Workshop data was affected!")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("✅ ALL TESTS PASSED")
    print("=" * 60)
    sys.exit(0)

except Exception as e:
    print(f"\n❌ TEST FAILED: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
finally:
    close_driver()
