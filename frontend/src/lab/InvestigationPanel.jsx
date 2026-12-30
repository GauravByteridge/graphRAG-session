import { useState, useEffect } from "react";
import { getCheckpoint, setCheckpoint, investigate } from "../api.js";

const PATTERN_LABELS = {
  rapid_multi_hop_chain: "Multi-Hop Chain",
  structuring_indicator: "Structuring Indicator",
};

export default function InvestigationPanel() {
  const [checkpoint, setCheckpointState] = useState(null);
  const [loading, setLoading] = useState(true);
  const [investigating, setInvestigating] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadCheckpoint();
  }, []);

  async function loadCheckpoint() {
    setLoading(true);
    setError(null);
    try {
      const data = await getCheckpoint();
      setCheckpointState(data.checkpoint || null);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSetCheckpoint() {
    setLoading(true);
    setError(null);
    try {
      const cp = await setCheckpoint();
      setCheckpointState(cp);
      setResult(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleInvestigate() {
    setInvestigating(true);
    setError(null);
    try {
      const data = await investigate();
      setResult(data);
    } catch (e) {
      setError(e.message);
      setResult(null);
    } finally {
      setInvestigating(false);
    }
  }

  const patterns = result?.patterns?.patterns_detected || [];
  const summary = result?.patterns?.summary || result?.summary || {};
  const sharedDevices = result?.patterns?.shared_device_connections || [];
  const historicalLinks = result?.patterns?.connections_to_historical_alerts || [];
  const highestSeverity = summary.highest_severity || "none";

  return (
    <div className="lab-manager">
      <div className="lab-manager-header">
        <h2>Investigation Control</h2>
      </div>

      {error && <div className="lab-error">{error}</div>}

      <div className="lab-checkpoint-box">
        <div className="lab-checkpoint-info">
          <h3>Checkpoint</h3>
          {loading ? (
            <p>Loading…</p>
          ) : checkpoint ? (
            <p>
              Set {new Date(checkpoint.timestamp).toLocaleString("en-IN")}
              {checkpoint.description ? ` — ${checkpoint.description}` : ""}
            </p>
          ) : (
            <p className="lab-checkpoint-empty">
              No checkpoint set. Set one to mark the current state as the baseline, then
              create new activity and investigate it.
            </p>
          )}
        </div>
        <div className="lab-manager-actions">
          <button onClick={handleSetCheckpoint} disabled={loading} className="btn-secondary">
            {checkpoint ? "Update Checkpoint" : "Set Checkpoint"}
          </button>
          <button
            onClick={handleInvestigate}
            disabled={!checkpoint || investigating}
            className="btn-primary"
          >
            {investigating ? "Investigating…" : "Run Investigation"}
          </button>
        </div>
      </div>

      {result && (
        <div className="lab-investigation-results">
          <div className="lab-summary-cards">
            <div className="lab-summary-card">
              <div className="lab-summary-number">{summary.total_new_transactions ?? 0}</div>
              <div className="lab-summary-label">New Transactions</div>
            </div>
            <div className="lab-summary-card">
              <div className="lab-summary-number">{summary.patterns_found ?? 0}</div>
              <div className="lab-summary-label">Patterns Found</div>
            </div>
            <div className="lab-summary-card">
              <div className="lab-summary-number">{summary.customers_involved ?? 0}</div>
              <div className="lab-summary-label">Customers Involved</div>
            </div>
            <div className="lab-summary-card">
              <span className={`lab-badge lab-badge-${highestSeverity}`}>
                {highestSeverity}
              </span>
              <div className="lab-summary-label">Highest Severity</div>
            </div>
          </div>

          {result.answer && (
            <div className="lab-answer-box">
              <h4>AI Analysis</h4>
              <p>{result.answer}</p>
            </div>
          )}

          {patterns.length > 0 ? (
            <div className="lab-patterns">
              <h3>Detected Patterns</h3>
              {patterns.map((p, i) => (
                <div key={i} className="lab-pattern-card">
                  <div className="lab-pattern-header">
                    <span className="lab-pattern-type">
                      {PATTERN_LABELS[p.type] || p.type}
                    </span>
                    <span className={`lab-badge lab-badge-${p.severity}`}>{p.severity}</span>
                  </div>

                  <p className="lab-pattern-description">{p.description}</p>

                  {p.indicators?.length > 0 && (
                    <div className="lab-pattern-indicators">
                      {p.indicators.map((ind, j) => (
                        <span key={j} className="lab-chip">
                          {ind}
                        </span>
                      ))}
                    </div>
                  )}

                  {p.accounts && (
                    <div className="lab-pattern-chain">
                      {p.accounts.map((a, j) => (
                        <span key={j}>
                          <span className="lab-chain-step">
                            {a.owner?.name || a.account_id}
                          </span>
                          {j < p.accounts.length - 1 && (
                            <span className="lab-chain-arrow"> → </span>
                          )}
                        </span>
                      ))}
                    </div>
                  )}

                  {p.from_customer && p.to_customer && (
                    <div className="lab-pattern-chain">
                      <span className="lab-chain-step">
                        {p.from_customer.name} ({p.from_account})
                      </span>
                      <span className="lab-chain-arrow"> → </span>
                      <span className="lab-chain-step">
                        {p.to_customer.name} ({p.to_account})
                      </span>
                    </div>
                  )}

                  {p.transactions?.length > 0 && (
                    <table className="lab-pattern-txn-table">
                      <thead>
                        <tr>
                          <th>Transaction</th>
                          <th>Amount</th>
                          <th>Time</th>
                        </tr>
                      </thead>
                      <tbody>
                        {p.transactions.map((t) => (
                          <tr key={t.transaction_id}>
                            <td>{t.transaction_id}</td>
                            <td>₹{Number(t.amount).toLocaleString("en-IN")}</td>
                            <td>{new Date(t.timestamp).toLocaleString("en-IN")}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="lab-empty">
              <p>✅ No suspicious patterns detected in the new activity.</p>
            </div>
          )}

          {sharedDevices.length > 0 && (
            <div className="lab-patterns">
              <h3>Shared Device Connections</h3>
              {sharedDevices.map((d, i) => (
                <div key={i} className="lab-pattern-card">
                  <strong>{d.device?.device_id}</strong> ({d.device?.device_type}) used by{" "}
                  {d.users?.map((u) => u.name).join(", ")}
                </div>
              ))}
            </div>
          )}

          {historicalLinks.length > 0 && (
            <div className="lab-patterns">
              <h3>Connections to Historical Alerts</h3>
              {historicalLinks.map((h, i) => (
                <div key={i} className="lab-pattern-card">
                  <strong>{h.customer?.name}</strong> — {h.investigation?.type} (
                  {h.investigation?.date}): {h.investigation?.description}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
