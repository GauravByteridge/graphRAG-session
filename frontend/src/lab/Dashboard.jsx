import { useState, useEffect } from "react";
import CustomerManager from "./CustomerManager.jsx";
import TransactionManager from "./TransactionManager.jsx";
import InvestigationPanel from "./InvestigationPanel.jsx";
import { listCustomers, listAccounts, listTransactions } from "../api.js";

export default function Dashboard() {
  const [customers, setCustomers] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("overview");

  useEffect(() => {
    loadData();
  }, []);

  async function loadData() {
    setLoading(true);
    try {
      const [c, a, t] = await Promise.all([
        listCustomers(),
        listAccounts(),
        listTransactions()
      ]);
      setCustomers(c);
      setAccounts(a);
      setTransactions(t);
    } catch (e) {
      console.error("Failed to load data:", e);
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return <div className="loading-spinner">Loading investigation lab data...</div>;
  }

  return (
    <div className="lab-dashboard">
      <div className="dashboard-tabs">
        <button 
          className={activeTab === "overview" ? "tab-button active" : "tab-button"} 
          onClick={() => setActiveTab("overview")}
        >
          Overview
        </button>
        <button 
          className={activeTab === "customers" ? "tab-button active" : "tab-button"} 
          onClick={() => setActiveTab("customers")}
        >
          Customers ({customers.length})
        </button>
        <button 
          className={activeTab === "transactions" ? "tab-button active" : "tab-button"} 
          onClick={() => setActiveTab("transactions")}
        >
          Transactions ({transactions.length})
        </button>
        <button 
          className={activeTab === "investigate" ? "tab-button active" : "tab-button"} 
          onClick={() => setActiveTab("investigate")}
        >
          Investigation
        </button>
      </div>

      {activeTab === "overview" && (
        <div className="manager-container">
          <div className="manager-header">
            <h2>📊 Investigation Lab Overview</h2>
          </div>
          <div className="results-summary">
            <div className="summary-card">
              <div className="summary-number">{customers.length}</div>
              <div className="summary-label">Demo Customers</div>
            </div>
            <div className="summary-card">
              <div className="summary-number">{accounts.length}</div>
              <div className="summary-label">Accounts</div>
            </div>
            <div className="summary-card">
              <div className="summary-number">{transactions.length}</div>
              <div className="summary-label">Transactions</div>
            </div>
            <div className="summary-card">
              <div className="summary-number">{customers.filter(c => c.historical_alert_count > 0).length}</div>
              <div className="summary-label">With Historical Alerts</div>
            </div>
          </div>

          <div style={{ marginTop: '24px' }}>
            <h3 style={{ marginBottom: '16px', fontSize: '16px', color: '#102a43' }}>Quick Actions</h3>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
              <button onClick={() => setActiveTab("customers")} className="btn btn-primary">
                👥 Manage Customers
              </button>
              <button onClick={() => setActiveTab("transactions")} className="btn btn-primary">
                💸 Create Transactions
              </button>
              <button onClick={() => setActiveTab("investigate")} className="btn btn-investigate">
                🚨 Run Investigation
              </button>
            </div>
          </div>
        </div>
      )}

      {activeTab === "customers" && (
        <CustomerManager 
          customers={customers} 
          onUpdate={loadData}
        />
      )}

      {activeTab === "transactions" && (
        <TransactionManager 
          transactions={transactions}
          customers={customers}
          accounts={accounts}
          onUpdate={loadData}
        />
      )}

      {activeTab === "investigate" && (
        <InvestigationPanel />
      )}
    </div>
  );
}
