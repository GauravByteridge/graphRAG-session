import { useState } from "react";
import { createCustomer, updateCustomer, deleteCustomer, loadScenario } from "../api.js";

export default function CustomerManager({ customers, onUpdate }) {
  const [editing, setEditing] = useState(null);
  const [creating, setCreating] = useState(false);
  const [formData, setFormData] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function handleLoadScenario() {
    if (!confirm("Load the 4-customer investigation scenario? This will create Rahul, Amit, Neha, and Vikram with their accounts.")) return;
    
    setLoading(true);
    setError(null);
    try {
      await loadScenario();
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
      await createCustomer(formData);
      setCreating(false);
      setFormData({});
      onUpdate();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleUpdate(id) {
    setLoading(true);
    setError(null);
    try {
      await updateCustomer(id, formData);
      setEditing(null);
      setFormData({});
      onUpdate();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleDelete(id) {
    if (!confirm("Delete this customer? This will also delete all their accounts and transactions.")) return;
    
    setLoading(true);
    setError(null);
    try {
      await deleteCustomer(id);
      onUpdate();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  function startCreate() {
    setCreating(true);
    setEditing(null);
    setFormData({
      customer_id: `C2${String(customers.length + 1).padStart(2, '0')}`,
      name: "",
      occupation: "",
      business_type: "",
      risk_level: "low",
      account_status: "active",
      investigation_status: "none",
      historical_alert_count: 0
    });
  }

  function startEdit(customer) {
    setEditing(customer.customer_id);
    setCreating(false);
    setFormData(customer);
  }

  return (
    <div className="lab-manager">
      <div className="lab-manager-header">
        <h2>Customer Management</h2>
        <div className="lab-manager-actions">
          <button onClick={handleLoadScenario} disabled={loading} className="btn-secondary">
            Load 4-Customer Scenario
          </button>
          <button onClick={startCreate} disabled={loading || creating} className="btn-primary">
            + New Customer
          </button>
        </div>
      </div>

      {error && <div className="lab-error">{error}</div>}

      {(creating || editing) && (
        <div className="lab-form-card">
          <h3>{creating ? "Create Customer" : `Edit ${formData.name}`}</h3>
          <div className="lab-form">
            <div className="lab-form-row">
              <label>
                Customer ID:
                <input 
                  type="text" 
                  value={formData.customer_id || ""} 
                  onChange={(e) => setFormData({...formData, customer_id: e.target.value})}
                  pattern="C\d{3}"
                  placeholder="C201"
                  disabled={editing}
                  required
                />
              </label>
              <label>
                Name:
                <input 
                  type="text" 
                  value={formData.name || ""} 
                  onChange={(e) => setFormData({...formData, name: e.target.value})}
                  placeholder="Full Name"
                  required
                />
              </label>
            </div>
            
            <div className="lab-form-row">
              <label>
                Occupation:
                <input 
                  type="text" 
                  value={formData.occupation || ""} 
                  onChange={(e) => setFormData({...formData, occupation: e.target.value})}
                  placeholder="e.g. Business Owner"
                />
              </label>
              <label>
                Business Type:
                <input 
                  type="text" 
                  value={formData.business_type || ""} 
                  onChange={(e) => setFormData({...formData, business_type: e.target.value})}
                  placeholder="e.g. Trading"
                />
              </label>
            </div>

            <div className="lab-form-row">
              <label>
                Risk Level:
                <select 
                  value={formData.risk_level || "low"} 
                  onChange={(e) => setFormData({...formData, risk_level: e.target.value})}
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </select>
              </label>
              <label>
                Investigation Status:
                <select 
                  value={formData.investigation_status || "none"} 
                  onChange={(e) => setFormData({...formData, investigation_status: e.target.value})}
                >
                  <option value="none">None</option>
                  <option value="under review">Under Review</option>
                  <option value="monitoring">Monitoring</option>
                  <option value="closed">Closed</option>
                </select>
              </label>
            </div>

            <div className="lab-form-actions">
              <button onClick={() => { setCreating(false); setEditing(null); }} disabled={loading}>
                Cancel
              </button>
              <button 
                onClick={() => creating ? handleCreate() : handleUpdate(editing)} 
                disabled={loading || !formData.customer_id || !formData.name}
                className="btn-primary"
              >
                {loading ? "Saving..." : (creating ? "Create" : "Save")}
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="lab-customer-grid">
        {customers.map((customer) => (
          <div key={customer.customer_id} className="lab-customer-card">
            <div className="lab-customer-header">
              <h3>
                {customer.name}
                {customer.historical_alert_count > 0 && (
                  <span className="lab-badge lab-badge-warn">⚠ {customer.historical_alert_count}</span>
                )}
              </h3>
              <span className={`lab-badge lab-badge-${customer.risk_level}`}>
                {customer.risk_level} risk
              </span>
            </div>
            
            <div className="lab-customer-details">
              <p><strong>ID:</strong> {customer.customer_id}</p>
              <p><strong>Occupation:</strong> {customer.occupation || "—"}</p>
              <p><strong>Business:</strong> {customer.business_type || "—"}</p>
              <p><strong>Status:</strong> {customer.investigation_status}</p>
              <p><strong>Accounts:</strong> {customer.account_count || 0}</p>
            </div>

            <div className="lab-customer-actions">
              <button onClick={() => startEdit(customer)} disabled={loading}>Edit</button>
              <button onClick={() => handleDelete(customer.customer_id)} disabled={loading} className="btn-danger">
                Delete
              </button>
            </div>
          </div>
        ))}
      </div>

      {customers.length === 0 && (
        <div className="lab-empty">
          <p>No customers yet. Load the scenario or create customers manually.</p>
        </div>
      )}
    </div>
  );
}
