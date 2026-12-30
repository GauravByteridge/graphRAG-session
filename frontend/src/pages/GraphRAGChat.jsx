import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { askQuestion, getExamples, getHealth, resetSession } from "../api.js";
import Answer from "../Answer.jsx";

function Evidence({ items }) {
  if (!items.length) return null;
  return (
    <details className="evidence">
      <summary>Graph evidence ({items.length} tool call{items.length > 1 ? "s" : ""})</summary>
      {items.map((e, i) => (
        <div key={i} className="evidence-item">
          <code>
            {e.tool}({Object.entries(e.args).map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(", ")})
          </code>
          <pre>{JSON.stringify(e.result, null, 2)}</pre>
        </div>
      ))}
    </details>
  );
}

function Message({ m }) {
  if (m.role === "user") return <div className="msg user">{m.text}</div>;
  if (m.role === "error") return <div className="msg error">Error: {m.text}</div>;
  const g = m.grounding;
  return (
    <div className="msg assistant">
      <Answer text={m.answer} />
      <div className="meta">
        {m.tools_called.length ? (
          m.tools_called.map((t, i) => <span key={i} className="chip tool">{t.tool}</span>)
        ) : (
          <span className="chip muted">
            {m.used_earlier_evidence ? "no new query: used earlier evidence" : "no tool called"}
          </span>
        )}
        {g.grounded && (
          <span className="chip ok">✓ {g.ids_mentioned.length} IDs, all found in graph evidence</span>
        )}
        {g.unsupported_ids.length > 0 && (
          <span className="chip warn">⚠ IDs not in evidence: {g.unsupported_ids.join(", ")}</span>
        )}
        {(g.mismatched_ids || []).map((x) => (
          <span key={x.id} className="chip warn">
            ⚠ {x.id} written next to {x.name_in_answer}; evidence says {x.id} is {x.name_in_evidence}
          </span>
        ))}
        <span className="chip muted">{m.seconds.toFixed(1)} s</span>
      </div>
      <Evidence items={m.evidence} />
    </div>
  );
}

export default function GraphRAGChat() {
  const [health, setHealth] = useState(null);
  const [examples, setExamples] = useState([]);
  const [messages, setMessages] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef(null);

  useEffect(() => {
    getHealth().then(setHealth).catch((e) => setHealth({ neo4j: "error", detail: e.message }));
    getExamples().then(setExamples).catch(() => setExamples([]));
  }, []);

  // Block body on purpose: an effect must return nothing or a cleanup function.
  // Recent Chrome returns a Promise from scrollIntoView, which React would try to call.
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function send(question) {
    const q = question.trim();
    if (!q || busy) return;
    setInput("");
    setMessages((ms) => [...ms, { role: "user", text: q }]);
    setBusy(true);
    const start = performance.now();
    try {
      const r = await askQuestion(q, sessionId);
      setSessionId(r.session_id);
      setMessages((ms) => [...ms, { role: "assistant", ...r, seconds: (performance.now() - start) / 1000 }]);
    } catch (e) {
      setMessages((ms) => [...ms, { role: "error", text: e.message }]);
    } finally {
      setBusy(false);
    }
  }

  async function newConversation() {
    if (sessionId) await resetSession(sessionId).catch(() => {});
    setSessionId(null);
    setMessages([]);
  }

  const healthy = health?.neo4j === "ok" && health.customers > 0;

  return (
    <div className="layout">
      <aside>
        <h1>Bank Transaction Network<br />Intelligence Assistant</h1>
        <p className="sub">GraphRAG workshop · synthetic data</p>
        <div className={`status ${healthy ? "ok" : "bad"}`}>
          {health == null
            ? "Checking backend…"
            : healthy
              ? `Neo4j connected · ${health.customers} customers`
              : health.neo4j === "ok"
                ? "Graph is empty: run python -m src.seed_data"
                : `Backend/Neo4j problem: ${health.detail || "unreachable"}`}
          {health?.model && <div className="model">{health.model}</div>}
        </div>
        <h2>Try a question</h2>
        {examples.map((q) => (
          <button key={q} className="example" disabled={busy} onClick={() => send(q)}>{q}</button>
        ))}
        <button className="reset" onClick={newConversation} disabled={busy}>New conversation</button>
        <p className="disclaimer">
          Answers describe patterns that <b>may deserve review</b>. They are not findings of fraud.
        </p>
        
        <footer className="lab-link">
          <Link to="/live-investigation">→ Live Investigation Lab</Link>
        </footer>
      </aside>

      <main>
        <div className="thread">
          {messages.length === 0 && (
            <div className="empty">
              <p>Ask about customers, accounts, transfers and devices.</p>
              <p className="flow">question → Strands agent → Cypher tool → Neo4j → evidence → Groq → grounded answer</p>
            </div>
          )}
          {messages.map((m, i) => <Message key={i} m={m} />)}
          {busy && <div className="msg assistant thinking">Querying the graph…</div>}
          <div ref={bottom} />
        </div>
        <form className="composer" onSubmit={(e) => { e.preventDefault(); send(input); }}>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="e.g. Why might Arjun Reddy's network deserve further investigation?"
            maxLength={1000}
            disabled={busy}
          />
          <button type="submit" disabled={busy || !input.trim()}>Ask</button>
        </form>
      </main>
    </div>
  );
}
