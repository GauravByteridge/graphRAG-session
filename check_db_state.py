"""Quick database state check."""
from src.graph_db import run_query, close_driver

try:
    demo = run_query("MATCH (n) WHERE n.demo = true RETURN count(n) AS count")
    workshop = run_query("MATCH (n:Customer) WHERE n.demo IS NULL OR n.demo = false RETURN count(n) AS count")
    
    print(f"Demo nodes: {demo[0]['count']}")
    print(f"Workshop customers: {workshop[0]['count']}")
    
    if workshop[0]['count'] >= 10:
        print("✓ Workshop data intact")
    else:
        print("⚠ Workshop data may not be loaded")
finally:
    close_driver()
