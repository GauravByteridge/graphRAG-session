// Small wrapper around the FastAPI backend (api/server.py).

async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || `HTTP ${res.status}`);
  return body;
}

export const getHealth = () => request("/api/health");
export const getExamples = () => request("/api/examples");
export const askQuestion = (question, sessionId) =>
  request("/api/ask", {
    method: "POST",
    body: JSON.stringify({ question, session_id: sessionId }),
  });
export const resetSession = (sessionId) =>
  request("/api/reset", { method: "POST", body: JSON.stringify({ session_id: sessionId }) });
