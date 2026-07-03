const BASE = {
  cbs: import.meta.env.VITE_CBS_URL || "http://localhost:8001",
  featureStore: import.meta.env.VITE_FEATURE_STORE_URL || "http://localhost:8010",
  modelService: import.meta.env.VITE_MODEL_SERVICE_URL || "http://localhost:8020",
  agentCore: import.meta.env.VITE_AGENT_CORE_URL || "http://localhost:8030",
  nbaEngine: import.meta.env.VITE_NBA_ENGINE_URL || "http://localhost:8031",
  outreach: import.meta.env.VITE_OUTREACH_URL || "http://localhost:8040",
  losGateway: import.meta.env.VITE_LOS_GATEWAY_URL || "http://localhost:8041",
  governance: import.meta.env.VITE_GOVERNANCE_URL || "http://localhost:8060",
};

async function call(method, url, body) {
  const resp = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const json = await resp.json().catch(() => ({ status: "FAILURE", message: `HTTP ${resp.status}` }));
  if (json.status && json.status !== "SUCCESS") {
    throw new Error(json.message || json.errorCode || "request failed");
  }
  return json.data !== undefined ? json.data : json;
}

const get = (url) => call("GET", url);
const post = (url, body) => call("POST", url, body || {});

export const api = {
  base: BASE,

  // sandbox-cbs
  listCustomers: (limit = 50, q = "") =>
    get(`${BASE.cbs}/api/v1/customers?limit=${limit}${q ? `&q=${encodeURIComponent(q)}` : ""}`),

  // feature-store
  getRegistry: () => get(`${BASE.featureStore}/registry`),
  getFeatures: (customerId) => get(`${BASE.featureStore}/features/${customerId}`),
  materialize: (customerId) => post(`${BASE.featureStore}/materialize/${customerId}`),
  getConsent: (customerId) => get(`${BASE.featureStore}/consent/${customerId}`),
  requestConsent: (customerId) => post(`${BASE.featureStore}/consent/request/${customerId}`),
  approveConsent: (customerId) => post(`${BASE.featureStore}/consent/approve/${customerId}`),
  revokeConsent: (customerId) => post(`${BASE.featureStore}/consent/revoke/${customerId}`),

  // model-service
  score: (customerId) => post(`${BASE.modelService}/score/${customerId}`),
  scoreBatch: (customerIds) => post(`${BASE.modelService}/score/batch`, customerIds),
  getModels: () => get(`${BASE.modelService}/models`),

  // agent-core
  runAgent: (customerId) => post(`${BASE.agentCore}/agent/run/${customerId}`),
  runAgentBatch: (customerIds) => post(`${BASE.agentCore}/agent/run-batch`, { customer_ids: customerIds }),
  getActivity: (customerId, limit = 50) =>
    get(`${BASE.agentCore}/agent/activity?limit=${limit}${customerId ? `&customer_id=${customerId}` : ""}`),
  getLearningSummary: () => get(`${BASE.agentCore}/agent/learning-summary`),

  // outreach
  getFeed: (customerId, limit = 100) =>
    get(`${BASE.outreach}/feed?limit=${limit}${customerId ? `&customer_id=${customerId}` : ""}`),
  simulateResponse: (eventId, response = "CLICKED") =>
    post(`${BASE.outreach}/simulate-response/${eventId}`, { response }),

  // los-gateway
  createApplication: (payload) => post(`${BASE.losGateway}/application`, payload),
  advanceApplication: (applicationId) => post(`${BASE.losGateway}/application/${applicationId}/advance`),
  getApplication: (applicationId) => get(`${BASE.losGateway}/application/${applicationId}`),
  listApplications: (customerId) =>
    get(`${BASE.losGateway}/applications${customerId ? `?customer_id=${customerId}` : ""}`),

  // governance
  getModelRegistry: () => get(`${BASE.governance}/registry`),
  getAudit: (customerId, limit = 100) =>
    get(`${BASE.governance}/audit?limit=${limit}${customerId ? `&customer_id=${customerId}` : ""}`),
  getAuditRecord: (auditId) => get(`${BASE.governance}/audit/${auditId}`),
  getDataAccess: (customerId) =>
    get(`${BASE.governance}/data-access${customerId ? `?customer_id=${customerId}` : ""}`),
  getHitlQueue: (status = "PENDING") => get(`${BASE.governance}/hitl/queue?status=${status}`),
  resolveHitl: (hitlId, action, actor, comment) =>
    post(`${BASE.governance}/hitl/${hitlId}/${action}`, { actor, comment }),
  runDrift: (injectShift = false) => post(`${BASE.governance}/drift/run`, { inject_shift: injectShift }),
  getDriftLatest: () => get(`${BASE.governance}/drift/latest`),
  runFairness: () => post(`${BASE.governance}/fairness/run`),
  getFairnessLatest: () => get(`${BASE.governance}/fairness/latest`),
};
