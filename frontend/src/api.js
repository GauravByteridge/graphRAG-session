// Small wrapper around the FastAPI backend (api/server.py).

async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    // FastAPI validation errors (422) return detail as a list of {msg, ...}.
    const detail = Array.isArray(body.detail)
      ? body.detail.map((d) => d.msg.replace(/^Value error, /, "")).join("; ")
      : body.detail;
    throw new Error(detail || `HTTP ${res.status}`);
  }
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

// Lab API functions
export const listCustomers = () => request("/api/lab/customers");
export const createCustomer = (data) => request("/api/lab/customers", { 
  method: "POST", body: JSON.stringify(data) 
});
export const updateCustomer = (id, data) => request(`/api/lab/customers/${id}`, { 
  method: "PUT", body: JSON.stringify(data) 
});
export const deleteCustomer = (id) => request(`/api/lab/customers/${id}`, { method: "DELETE" });

export const listAccounts = (customerId = null) => 
  request(`/api/lab/accounts${customerId ? `?customer_id=${customerId}` : ""}`);
export const createAccount = (data) => request("/api/lab/accounts", { 
  method: "POST", body: JSON.stringify(data) 
});
export const deleteAccount = (id) => request(`/api/lab/accounts/${id}`, { method: "DELETE" });

export const listTransactions = (params = {}) => {
  const query = new URLSearchParams(params).toString();
  return request(`/api/lab/transactions${query ? `?${query}` : ""}`);
};
export const createTransaction = (data) => request("/api/lab/transactions", { 
  method: "POST", body: JSON.stringify(data) 
});
export const deleteTransaction = (id) => request(`/api/lab/transactions/${id}`, { method: "DELETE" });

export const getCheckpoint = () => request("/api/lab/checkpoint");
export const setCheckpoint = (description) => request("/api/lab/checkpoint", { 
  method: "POST", body: JSON.stringify({ description }) 
});

export const investigate = (question) => request("/api/lab/investigate", { 
  method: "POST", body: JSON.stringify({ question }) 
});

export const loadScenario = () => request("/api/lab/load-scenario", { method: "POST" });
export const resetLab = () => request("/api/lab/reset-lab", { method: "POST" });
