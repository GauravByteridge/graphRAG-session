import { useState } from "react";
import { createTransaction, deleteTransaction, createAccount } from "../api.js";

export default function TransactionManager({ transactions, customers, accounts, onUpdate }) {
  const [creating, setCreating] = useState(false);
  const [creatingAccount, setCreatingAccount] = useState(false);
  const [formData, setFormData] = useState({});
  const [accountFormData, setAccountFormData] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  function startCreate() {
    const nextId = transactions.length > 0 
      ? `T9${String(transactions.length + 1).padStart(2, '0')}`
      : "T901";
    
    const now = new Date();
    const timestamp = now.toISOString().slice(0, 16); // YYYY-MM-DDTHH:mm
    
    setCreating(true);
    setFormData({
      transaction_id: nextId,
      from_account: "",
      to_account: "",
      amount: "",
      timestamp
    });
  }

  function startCreateAccount() {
    const nextId = accounts.length > 0
      ? `A9${String(accounts.length + 1).padStart(2, '0')}`
      : "A901";
    
    setCreatingAccount(true);
    setAccountFormData({
      account_id: nextId,
      account_type: "savings",
      owner_id: ""
    });
  }

  async function handleCreateAccount() {
    setLoading(true);
    setError(null);
    try {
      await createAccount(accountFormData);
      setCreatingAccount(false);
      setAccountFormData({});
      onUpdate();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleCreate() {
    setLoading(true);
    setError(null);
    try {
      await createTransaction(formData);
      setCreating(false);
      setFormData({});
      onUpdate();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleDelete(id) {
    if (!confirm("Delete this transaction?")) return;
    
    setLoading(true);
    setError(null);
    try {
      await deleteTransaction(id);
      onUpdate();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  // Picking the To account first and then the same From account would slip past the
  // filtered To dropdown, so check the pair explicitly too.
  const sameAccount = Boolean(formData.from_account) && formData.from_account === formData.to_account;

  // Group transactions by customer for better display
  const sortedTransactions = [...transactions].sort((a, b) => 
    new Date(b.transaction.timestamp) - new Date(a.transaction.timestamp)
  );

  return (
    <div className="lab-manager">
      <div className="lab-manager-header">
        <h2>Transaction Management</h2>
        <div className="lab-manager-actions">
          <button onClick={startCreateAccount} disabled={loading} className="btn-secondary">
            + New Account
          </button>
          <button onClick={startCreate} disabled={loading} className="btn-primary">
            + New Transaction
          </button>
        </div>
      </div>

      {error && <div className="lab-error">{error}</div>}

      {creatingAccount && (
        <div className="lab-form-card">
          <h3>Create Account</h3>
          <div className="lab-form">
            <div className="lab-form-row">
              <label>
                Account ID:
                <input 
                  type="text" 
                  value={accountFormData.account_id || ""} 
                  onChange={(e) => setAccountFormData({...accountFormData, account_id: e.target.value})}
                  pattern="A\d{3}"
                  placeholder="A201"
                  required
                />
              </label>
              <label>
                Account Type:
                <select 
                  value={accountFormData.account_type || "savings"} 
                  onChange={(e) => setAccountFormData({...accountFormData, account_type: e.target.value})}
                >
                  <option value="savings">Savings</option>
                  <option value="current">Current</option>
                  <option value="business">Business</option>
                </select>
              </label>
              <label>
                Owner:
                <select 
                  value={accountFormData.owner_id || ""} 
                  onChange={(e) => setAccountFormData({...accountFormData, owner_id: e.target.value})}
                  required
                >
                  <option value="">Select customer...</option>
                  {customers.map(c => (
                    <option key={c.customer_id} value={c.customer_id}>
                      {c.customer_id} - {c.name}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="lab-form-actions">
              <button onClick={() => setCreatingAccount(false)} disabled={loading}>Cancel</button>
              <button 
                onClick={handleCreateAccount} 
                disabled={loading || !accountFormData.owner_id}
                className="btn-primary"
              >
                {loading ? "Creating..." : "Create Account"}
              </button>
            </div>
          </div>
        </div>
      )}

      {creating && (
        <div className="lab-form-card">
          <h3>Create Transaction</h3>
          <div className="lab-form">
            <div className="lab-form-row">
              <label>
                Transaction ID:
                <input 
                  type="text" 
                  value={formData.transaction_id || ""} 
                  onChange={(e) => setFormData({...formData, transaction_id: e.target.value})}
                  pattern="T\d{3}"
                  placeholder="T901"
                  required
                />
              </label>
              <label>
                Amount (₹):
                <input 
                  type="number" 
                  value={formData.amount || ""} 
                  onChange={(e) => setFormData({...formData, amount: parseFloat(e.target.value)})}
                  min="0"
                  step="0.01"
                  placeholder="9800"
                  required
                />
              </label>
              <label>
                Date & Time:
                <input 
                  type="datetime-local" 
                  value={formData.timestamp || ""} 
                  onChange={(e) => setFormData({...formData, timestamp: e.target.value})}
                  required
                />
              </label>
            </div>

            <div className="lab-form-row">
              <label>
                From Account:
                <select 
                  value={formData.from_account || ""} 
                  onChange={(e) => setFormData({...formData, from_account: e.target.value})}
                  required
                >
                  <option value="">Select account...</option>
                  {accounts.map(a => (
                    <option key={a.account.account_id} value={a.account.account_id}>
                      {a.account.account_id} - {a.owner?.name || "Unknown"} ({a.account.account_type})
                    </option>
                  ))}
                </select>
              </label>
              <label>
                To Account:
                <select 
                  value={formData.to_account || ""} 
                  onChange={(e) => setFormData({...formData, to_account: e.target.value})}
                  required
                >
                  <option value="">Select account...</option>
                  {accounts
                    .filter(a => a.account.account_id !== formData.from_account)
                    .map(a => (
                      <option key={a.account.account_id} value={a.account.account_id}>
                        {a.account.account_id} - {a.owner?.name || "Unknown"} ({a.account.account_type})
                      </option>
                    ))}
                </select>
              </label>
            </div>

            {sameAccount && (
              <div className="lab-error">From and To account must be different.</div>
            )}

            <div className="lab-form-actions">
              <button onClick={() => setCreating(false)} disabled={loading}>Cancel</button>
              <button 
                onClick={handleCreate} 
                disabled={loading || !formData.from_account || !formData.to_account || !formData.amount || sameAccount}
                className="btn-primary"
              >
                {loading ? "Creating..." : "Create Transaction"}
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="lab-transaction-list">
        <h3>Transaction Timeline</h3>
        {sortedTransactions.map((t) => {
          const txn = t.transaction;
          const nearThreshold = txn.amount >= 9000 && txn.amount < 10000;
          
          return (
            <div key={txn.transaction_id} className={`lab-transaction-item ${nearThreshold ? 'lab-transaction-flagged' : ''}`}>
              <div className="lab-transaction-header">
                <span className="lab-transaction-id">{txn.transaction_id}</span>
                <span className="lab-transaction-amount">₹{txn.amount.toLocaleString()}</span>
                <span className="lab-transaction-time">
                  {new Date(txn.timestamp).toLocaleString()}
                </span>
                {nearThreshold && <span className="lab-badge lab-badge-warn">Near ₹10k</span>}
              </div>
              <div className="lab-transaction-flow">
                <span className="lab-transaction-from">
                  {t.from_customer?.name} ({t.from_account})
                </span>
                <span className="lab-transaction-arrow">→</span>
                <span className="lab-transaction-to">
                  {t.to_customer?.name} ({t.to_account})
                </span>
              </div>
              <button 
                onClick={() => handleDelete(txn.transaction_id)} 
                disabled={loading}
                className="lab-transaction-delete"
              >
                Delete
              </button>
            </div>
          );
        })}
      </div>

      {transactions.length === 0 && (
        <div className="lab-empty">
          <p>No transactions yet. Create accounts first, then add transactions.</p>
        </div>
      )}
    </div>
  );
}
