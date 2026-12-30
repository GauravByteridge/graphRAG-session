import { Link } from "react-router-dom";
import Dashboard from "../lab/Dashboard.jsx";

export default function InvestigationLab() {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <nav className="lab-nav">
        <h1>🏦 Apex National Bank – Financial Crime Investigation Lab</h1>
        <Link to="/" className="nav-link">← Back to Q&A</Link>
      </nav>
      
      <div style={{ flex: 1, overflow: 'auto' }}>
        <Dashboard />
      </div>
      
      <div style={{ padding: '12px 24px', background: '#fff3dc', borderTop: '1px solid #fce3a0', fontSize: '13px', color: '#52606d' }}>
        <strong style={{ color: '#8a5a00' }}>Important:</strong> All data in this lab is synthetic and created for demonstration purposes only. 
        Detected patterns are investigation leads, not proof of financial crime. No real customers or transactions are represented.
      </div>
    </div>
  );
}
