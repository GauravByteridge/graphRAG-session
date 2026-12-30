# Live Investigation Lab - Testing Guide

## 🎯 Overview
This guide walks through manual testing of the Live Financial Crime Investigation Lab feature.

## 🚀 Setup

Use the project's own launcher — don't start a second backend/frontend manually on
other ports; a stray `npm run dev` or `uvicorn` process left running outside the
control panel will grab port 5173/8000 first and make the panel's own services fail
with a "port already in use" / "another Vite process" error.

```bash
cd "c:\Byteridge\Technical Sessions\GraphRAG\bank-graphrag-workshop"
run.bat
```

This opens the control panel at **http://127.0.0.1:8090**, where you click **Start All**
(or start "Backend API" and "Frontend dev server" individually). It manages both
processes, writes their output to `.runtime/logs/backend.log` and `.runtime/logs/frontend.log`,
and has a `Logs` view per service in the page itself — check there first if something
doesn't come up.

- Backend (FastAPI + lab API): **http://127.0.0.1:8000**
- Frontend (Vite dev server, hot reload): **http://127.0.0.1:5173**

If you ever do need to run either manually for a one-off test, stop it again afterwards
(close its terminal window) before going back to the control panel — otherwise the next
`Start` click in the panel fails the same way.

## 📋 Test Scenario: Layering Pattern Detection

### Step 1: Access the Lab
1. Open http://localhost:5173 in your browser
2. You should see the existing GraphRAG Q&A interface
3. Navigate to http://localhost:5173/live-investigation
4. You should see the Investigation Lab with 4 tabs: Overview, Customers, Transactions, Investigation

### Step 2: Review Existing Data
1. Click the **Customers** tab
2. You should see a list of existing customers with historical alert counts
3. Click **Overview** tab to see summary statistics

### Step 3: Load Test Scenario
1. Go to **Customers** tab
2. Click **Load Test Scenario** button
3. This creates 4 customers: Rahul Verma, Amit Sharma, Neha Singh, Vikram Rao
4. Each customer gets an account and a device
5. Verify the customer table updates with the new entries

### Step 4: Set Investigation Checkpoint
1. Go to **Investigation** tab
2. Click **Set Checkpoint** button
3. The checkpoint timestamp should display (e.g., "Set at: 15 Jan 2025, 1:00:00 pm")
4. This marks the current state as "known-good" baseline

### Step 5: Create Suspicious Transaction Chain
1. Go to **Transactions** tab
2. Create a layering pattern by creating 3 transactions within 15 minutes:

**Transaction 1: Rahul → Amit**
- From Customer: Select "Rahul Verma"
- To Customer: Select "Amit Sharma"  
- Amount: ₹9,800
- Type: transfer
- Status: completed
- Click **Create Transaction**

**Transaction 2: Amit → Neha**
- From Customer: Select "Amit Sharma"
- To Customer: Select "Neha Singh"
- Amount: ₹9,700
- Type: transfer
- Status: completed
- Click **Create Transaction**

**Transaction 3: Neha → Vikram**
- From Customer: Select "Neha Singh"
- To Customer: Select "Vikram Rao"
- Amount: ₹9,500
- Type: transfer
- Status: completed
- Click **Create Transaction**

5. The transaction timeline should show all 3 transactions

### Step 6: Run Investigation
1. Go to **Investigation** tab
2. Click **Run Investigation** button
3. Wait for analysis to complete (should take 2-5 seconds)

### Step 7: Review Results

**Expected Results:**

1. **Summary Cards:**
   - Patterns Detected: 1
   - New Transactions: 3
   - New Customers: 4

2. **AI Analysis Section:**
   - Should display natural language explanation from the GraphRAG agent
   - Example: "I detected suspicious activity involving a potential layering pattern..."

3. **Pattern Details:**
   - Pattern Type: "MULTI_HOP_LAYERING"
   - Severity: HIGH or CRITICAL (6.0-9.0)
   - Description: Explains the 3-hop transaction chain
   
4. **Transaction Chain Display:**
   - Step 1: Rahul Verma → Amit Sharma (₹9,800)
   - Step 2: Amit Sharma → Neha Singh (₹9,700)
   - Step 3: Neha Singh → Vikram Rao (₹9,500)
   - Each step shows timestamp

5. **Involved Entities:**
   - Customers: 4 names listed
   - Accounts: 4 account IDs
   - Devices: 4 device IDs

6. **Metadata Badges:**
   - Time window (e.g., "15 minutes window")
   - Hops (e.g., "3 hops")
   - Total amount (e.g., "Total: ₹29,000")

## ✅ Additional Test Cases

### Test Case 2: No Suspicious Activity
1. Set a new checkpoint
2. Create 1-2 normal transactions (different customers, varied amounts)
3. Run investigation
4. Expected: "No suspicious patterns detected" message with green checkmark

### Test Case 3: Customer Management
1. Go to Customers tab
2. Click **Add Customer** (manual entry)
3. Fill in details: Name, Email, Phone, PAN, Aadhaar, Status
4. Click **Create**
5. Verify customer appears in table
6. Test Edit and Delete functions

### Test Case 4: Transaction Filters
1. Go to Transactions tab
2. Use the filter dropdown to filter by customer
3. Verify only transactions for that customer appear

### Test Case 5: Routing
1. Click **Back to Q&A** in the lab navigation
2. Verify you return to the original GraphRAG chat interface
3. The chat should still function normally
4. Navigate back to `/live-investigation`

## 🐛 Common Issues

### Backend Returns 500 Error
- Check Neo4j is running: http://localhost:7474
- Verify environment variables in `.env`
- Check backend logs in terminal

### Frontend Shows API Errors
- Verify backend is running on port 8001
- Check `frontend/src/api.js` has correct BASE_URL
- Open browser DevTools > Network tab to see failed requests

### Transactions Not Creating
- Ensure customers have accounts (created automatically with test scenario)
- Check both customers exist in database
- Verify transaction amounts are positive numbers

### No Patterns Detected When Expected
- Ensure checkpoint was set BEFORE creating transactions
- Verify amounts are near threshold (₹9,000-₹9,999)
- Check transactions are within 30-minute window
- Ensure there are 2-4 hops in the chain

## 🎨 UI Elements to Verify

- [ ] Tab navigation works smoothly
- [ ] Loading spinners appear during async operations
- [ ] Error messages display clearly
- [ ] Buttons are disabled when appropriate
- [ ] Tables are scrollable with proper styling
- [ ] Transaction timeline shows chronological order
- [ ] Severity badges have correct colors (Critical=red, High=orange, etc.)
- [ ] Currency formatting shows ₹ symbol and commas
- [ ] Timestamps are in Indian locale format

## 📊 Data Validation

### Database State
Check data was created correctly:
```cypher
// Neo4j Browser: http://localhost:7474

// Count demo entities
MATCH (c:Customer {demo: true}) RETURN count(c);
MATCH (t:Transaction {demo: true}) RETURN count(t);

// View checkpoint
MATCH (cp:InvestigationCheckpoint) RETURN cp;

// View test scenario customers
MATCH (c:Customer {demo: true})
WHERE c.name IN ['Rahul Verma', 'Amit Sharma', 'Neha Singh', 'Vikram Rao']
RETURN c.name, c.email, c.phone;

// View transaction chain
MATCH (from:Customer)-[:OWNS]->(:Account)-[:SENT]->(t:Transaction {demo: true})-[:RECEIVED]->(:Account)<-[:OWNS]-(to:Customer)
WHERE t.timestamp > datetime() - duration('PT1H')
RETURN from.name, t.amount, to.name, t.timestamp
ORDER BY t.timestamp;
```

## 🔄 Reset Test Data
To clean up and start fresh:
```cypher
// Delete all demo entities
MATCH (n {demo: true}) DETACH DELETE n;

// Reset checkpoint
MATCH (cp:InvestigationCheckpoint) DELETE cp;
```

## ✅ Success Criteria
- [ ] Can navigate to lab from main Q&A interface
- [ ] Can create customers via test scenario
- [ ] Can set investigation checkpoint
- [ ] Can create transactions between customers
- [ ] Investigation detects layering pattern correctly
- [ ] Pattern details display with full chain
- [ ] AI explanation generates successfully
- [ ] Can navigate back to main Q&A
- [ ] No console errors in browser DevTools
- [ ] No Python exceptions in backend logs

## 📝 Notes
- All demo data is tagged with `demo: true` property
- Demo data is isolated from workshop Q&A data
- Pattern detection runs entirely on new data since checkpoint
- Severity scoring: Critical (8-10), High (6-8), Medium (4-6), Low (0-4)
