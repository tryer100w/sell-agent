const API_BASE = '';
const API_V1 = '/api/v1';
const STORAGE_KEY = 'ops.v3.session';

export class ApiError extends Error {
  constructor(message, { status = 0, data = null, errorCode = '' } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
    this.errorCode = errorCode || data?.error_code || '';
  }
}

const context = {
  accessToken: '',
  refreshToken: '',
  storeId: '',
  roleId: '',
};

export function setContext(next = {}) {
  Object.assign(context, next);
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(context));
  } catch {
    // 隐私模式下忽略持久化失败
  }
}

export function loadContext() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
    Object.assign(context, saved);
  } catch {
    // 忽略损坏的本地缓存
  }
  return { ...context };
}

export function clearContext() {
  Object.assign(context, { accessToken: '', refreshToken: '', storeId: '', roleId: '' });
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // 忽略
  }
}

export function currentContext() {
  return { ...context };
}

function authHeaders() {
  const headers = {};
  if (context.accessToken) headers.Authorization = `Bearer ${context.accessToken}`;
  if (context.storeId) headers['X-Store-Id'] = context.storeId;
  if (context.roleId) headers['X-Role-Id'] = context.roleId;
  return headers;
}

async function parse(response) {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

async function request(path, options = {}, { auth = true, retry = true } = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(auth ? authHeaders() : {}),
      ...(options.headers || {}),
    },
    ...options,
  });

  if (response.status === 401 && retry && auth && context.refreshToken) {
    try {
      const refreshed = await refreshTokens(context.refreshToken);
      setContext({ accessToken: refreshed.access_token, refreshToken: refreshed.refresh_token });
      return request(path, options, { auth, retry: false });
    } catch {
      clearContext();
    }
  }

  const data = await parse(response);
  if (!response.ok) {
    throw new ApiError(data?.error || `请求失败（${response.status}）`, {
      status: response.status,
      data,
    });
  }
  return data;
}

export function login({ email, password }) {
  return request(`${API_V1}/auth/login`, { method: 'POST', body: JSON.stringify({ email, password }) }, { auth: false });
}

export function refreshTokens(refreshToken) {
  return request(`${API_V1}/auth/refresh`, { method: 'POST', body: JSON.stringify({ refresh_token: refreshToken }) }, { auth: false, retry: false });
}

export function logout(refreshToken) {
  return request(`${API_V1}/auth/logout`, { method: 'POST', body: JSON.stringify({ refresh_token: refreshToken }) }, { auth: false });
}

export function getMe() {
  return request(`${API_V1}/auth/me`);
}

export function getStores() {
  return request(`${API_V1}/stores`);
}

export function getBootstrap() {
  return request(`${API_V1}/bootstrap`);
}

export function executeTask({ sessionId = null, roleId, command, taskId = null, dryRun = false }) {
  return request(`${API_V1}/tasks/execute`, {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, role_id: roleId, command, task_id: taskId, dry_run: dryRun }),
  });
}

export function syncCatalog({ platform = '京东', keyword = '服饰', limit = 50 } = {}) {
  return request(`${API_V1}/catalog/sync`, { method: 'POST', body: JSON.stringify({ platform, keyword, limit }) });
}

export function getCatalogCandidates(limit = 50) {
  return request(`${API_V1}/catalog/candidates?limit=${limit}`);
}

export function getAlerts(params = {}) {
  const query = new URLSearchParams(params).toString();
  return request(`${API_V1}/alerts${query ? `?${query}` : ''}`);
}

export function evaluateCompetitors(autoPush = false) {
  return request(`${API_V1}/alerts/evaluate-competitors?auto_push=${autoPush}`, { method: 'POST' });
}

export function pushAlert(alertId) {
  return request(`${API_V1}/alerts/${encodeURIComponent(alertId)}/push`, { method: 'POST' });
}

export function checkInventory(autoPush = false, promotionFactor = 1.0) {
  return request(`${API_V1}/inventory/check?auto_push=${autoPush}&promotion_factor=${promotionFactor}`, { method: 'POST' });
}

export function getPublishJobs(limit = 50) {
  return request(`${API_V1}/content/jobs?limit=${limit}`);
}

export function getPlatforms() {
  return request(`${API_V1}/content/platforms`);
}

export function getFeishuStatus() {
  return request(`${API_V1}/integrations/feishu/status`);
}

export function getHealth() {
  return request(`${API_V1}/health`, {}, { auth: false });
}

export function getSessions() {
  return request(`${API_V1}/sessions`);
}

export function createSession({ roleId, title = '' }) {
  return request(`${API_V1}/sessions`, { method: 'POST', body: JSON.stringify({ role_id: roleId, title }) });
}

export function getSessionRuns(sessionId) {
  return request(`${API_V1}/sessions/${encodeURIComponent(sessionId)}/runs`);
}

export function getSessionContext(sessionId) {
  return request(`${API_V1}/sessions/${encodeURIComponent(sessionId)}/context`);
}

export function getMemoryItems() {
  return request(`${API_V1}/memory-items`);
}

export function upsertMemoryItem(payload) {
  return request(`${API_V1}/memory-items`, { method: 'POST', body: JSON.stringify(payload) });
}
