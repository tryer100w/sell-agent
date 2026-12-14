import { computed, reactive } from 'vue';
import {
  ApiError,
  checkInventory,
  clearContext,
  createSession,
  evaluateCompetitors,
  executeTask,
  getAlerts,
  getBootstrap,
  getFeishuStatus,
  getPlatforms,
  getPublishJobs,
  getSessionRuns,
  getSessions,
  getStores,
  loadContext,
  login as loginRequest,
  logout as logoutRequest,
  pushAlert,
  setContext,
  syncCatalog,
} from '../api/client';

const state = reactive({
  authenticated: false,
  user: null,
  stores: [],
  storeId: '',
  bootstrap: null,
  loading: false,
  bootError: null,
  status: '请先登录',
  roleId: 'selection',
  command: '',
  selectedTaskId: null,
  result: null,
  activeTab: 'result',
  running: false,
  sessions: [],
  activeSessionId: '',
  history: [],
  catalogSync: null,
  alerts: [],
  publishJobs: [],
  platforms: [],
  feishuStatus: null,
});

const roles = computed(() => state.bootstrap?.roles ?? []);
const allTasks = computed(() => state.bootstrap?.tasks ?? []);
const storeInfo = computed(() => state.bootstrap?.store ?? null);
const currentRole = computed(() => roles.value.find(role => role.id === state.roleId) ?? null);
const kpis = computed(() => state.bootstrap?.kpis?.[state.roleId] ?? []);
const tasks = computed(() => allTasks.value.filter(task => task.role === state.roleId));
const permissionSummary = computed(() => state.bootstrap?.permissions?.[state.roleId] ?? null);
const allowedCapabilities = computed(() => new Set(permissionSummary.value?.allowed ?? []));
const deniedCapabilities = computed(() => new Set(permissionSummary.value?.denied ?? []));
const historyItems = computed(() => state.history.map(item => ({
  payload: item.ok
    ? { ok: true, result: { ...item.result, task_name: item.result?.task_name || item.task_id || '任务' } }
    : { ok: false, denied: false, error: item.error || '任务未完成', error_code: item.error_code, command: item.command },
  time: new Date(item.created_at).toLocaleString('zh-CN', { hour12: false }),
  runId: item.id,
})));

function announce(message) {
  state.status = message;
}

function can(capability) {
  return allowedCapabilities.value.has(capability) && !deniedCapabilities.value.has(capability);
}

async function loadBootstrap() {
  state.loading = true;
  state.bootError = null;
  try {
    state.bootstrap = await getBootstrap();
    const user = state.bootstrap.user ?? {};
    state.user = user;
    if (user.role_ids?.length && !user.role_ids.includes(state.roleId)) {
      state.roleId = user.role_ids[0];
    }
    setContext({ roleId: state.roleId, storeId: state.storeId });
    announce(`已连接 API：${state.bootstrap.meta.role_count} 个身份，${state.bootstrap.meta.task_count} 项任务。`);
  } catch (error) {
    state.bootError = error.message || '无法加载后端配置';
    announce(state.bootError);
  } finally {
    state.loading = false;
  }
}

async function loadSessions() {
  try {
    state.sessions = (await getSessions()).sessions ?? [];
    if (state.sessions.length && !state.sessions.some(session => session.id === state.activeSessionId)) {
      state.activeSessionId = '';
      state.history = [];
    }
    if (state.activeSessionId) await refreshHistory();
  } catch (error) {
    announce(`会话列表加载失败：${error.message || error}`);
  }
}

async function selectSession(sessionId) {
  if (!sessionId) return;
  state.activeSessionId = sessionId;
  setContext({ storeId: state.storeId, roleId: state.roleId });
  try {
    state.history = (await getSessionRuns(sessionId)).runs ?? [];
    announce('已载入服务端运行历史。');
  } catch (error) {
    announce(`历史加载失败：${error.message || error}`);
  }
}

async function newSession() {
  try {
    const created = await createSession({ roleId: state.roleId, title: '新会话' });
    state.activeSessionId = created.session.id;
    state.history = [];
    state.result = null;
    await loadSessions();
    announce('已创建新会话。');
  } catch (error) {
    announce(`创建会话失败：${error.message || error}`);
  }
}

async function login({ email, password }) {
  state.loading = true;
  try {
    const payload = await loginRequest({ email, password });
    const firstStore = payload.stores?.[0];
    if (!firstStore) throw new ApiError('账号没有可访问店铺');
    setContext({
      accessToken: payload.access_token,
      refreshToken: payload.refresh_token,
      storeId: firstStore.id,
      roleId: firstStore.role_ids?.[0] || 'selection',
    });
    state.authenticated = true;
    state.user = payload.user;
    state.stores = payload.stores;
    state.storeId = firstStore.id;
    state.roleId = firstStore.role_ids?.[0] || 'selection';
    await Promise.all([loadBootstrap(), loadSessions(), loadIntegrations()]);
    announce(`登录成功，当前店铺：${firstStore.name}。`);
    return true;
  } catch (error) {
    state.bootError = error.message || '登录失败';
    announce(state.bootError);
    return false;
  } finally {
    state.loading = false;
  }
}

async function logout() {
  const saved = loadContext();
  try {
    if (saved.refreshToken) await logoutRequest(saved.refreshToken);
  } catch {
    // 忽略吊销失败，本地会话仍需清理
  }
  clearContext();
  Object.assign(state, {
    authenticated: false,
    user: null,
    stores: [],
    storeId: '',
    bootstrap: null,
    history: [],
    sessions: [],
    activeSessionId: '',
    result: null,
  });
  announce('已退出登录。');
}

async function selectStore(storeId) {
  if (!storeId || storeId === state.storeId) return;
  const store = state.stores.find(item => item.id === storeId);
  if (!store) return;
  state.storeId = storeId;
  state.roleId = store.role_ids?.[0] || state.roleId;
  state.activeSessionId = '';
  state.history = [];
  state.result = null;
  setContext({ storeId, roleId: state.roleId });
  await Promise.all([loadBootstrap(), loadSessions(), loadIntegrations()]);
  announce(`已切换店铺：${store.name}。`);
}

async function restoreSession() {
  const saved = loadContext();
  if (!saved.accessToken || !saved.storeId) {
    state.authenticated = false;
    return false;
  }
  state.authenticated = true;
  state.storeId = saved.storeId;
  state.roleId = saved.roleId || 'selection';
  try {
    state.stores = (await getStores()).stores ?? [];
    await Promise.all([loadBootstrap(), loadSessions(), loadIntegrations()]);
    announce('会话已恢复。');
    return true;
  } catch (error) {
    clearContext();
    state.authenticated = false;
    announce(`会话恢复失败：${error.message || error}`);
    return false;
  }
}

async function switchRole(roleId) {
  if (!roles.value.some(role => role.id === roleId) || roleId === state.roleId) return;
  state.roleId = roleId;
  state.command = '';
  state.selectedTaskId = null;
  state.result = null;
  state.activeTab = 'result';
  state.activeSessionId = '';
  state.history = [];
  setContext({ storeId: state.storeId, roleId });
  await Promise.all([loadBootstrap(), loadSessions()]);
  announce(`已切换身份：${currentRole.value?.name ?? roleId}`);
}

function loadExample(task) {
  state.selectedTaskId = task.id;
  state.command = task.example;
  announce(`已载入「${task.name}」示例指令。`);
}

function setCommand(value) {
  state.command = value;
  state.selectedTaskId = null;
}

function setTab(tab) {
  state.activeTab = tab;
}

function selectHistory(item) {
  state.result = item.payload;
  state.activeTab = 'result';
  announce('已载入历史结果。');
}

async function refreshHistory() {
  if (!state.activeSessionId) return;
  state.history = (await getSessionRuns(state.activeSessionId)).runs ?? [];
}

async function runTask() {
  if (state.running) return;
  const command = state.command.trim();
  if (!command) {
    announce('请输入任务指令，或点击任务卡片载入示例。');
    return;
  }

  state.running = true;
  announce('Agent 执行中…');
  try {
    if (!state.activeSessionId) await newSession();
    const payload = await executeTask({
      sessionId: state.activeSessionId || null,
      roleId: state.roleId,
      command,
      taskId: state.selectedTaskId,
    });
    state.result = payload;
    await refreshHistory();
    announce('任务已完成，结果已写入服务端历史。');
  } catch (error) {
    const data = error instanceof ApiError ? error.data : null;
    state.result = data && data.ok === false
      ? data
      : { ok: false, error_code: 'NETWORK_ERROR', error: error.message || '网络请求失败', command };
    await refreshHistory();
    announce('任务未完成，失败记录已进入历史。');
  } finally {
    state.running = false;
  }
}

async function loadIntegrations() {
  // 各面板独立降级：某个能力不足不应让整块集成状态失效
  const settled = await Promise.allSettled([
    getAlerts({ limit: 10 }),
    can('content:publish') ? getPublishJobs(10) : Promise.resolve({ jobs: [] }),
    getPlatforms(),
    getFeishuStatus(),
  ]);
  const [alerts, jobs, platforms, feishu] = settled.map(item =>
    item.status === 'fulfilled' ? item.value : null,
  );
  state.alerts = alerts?.alerts || [];
  state.publishJobs = jobs?.jobs || [];
  state.platforms = platforms?.platforms || [];
  state.feishuStatus = feishu;
  const failed = settled.filter(item => item.status === 'rejected').length;
  if (failed) announce(`部分集成面板加载失败（${failed} 项），其余状态正常。`);
}

async function runCatalogSync(payload = {}) {
  try {
    const result = await syncCatalog(payload);
    state.catalogSync = result.sync;
    announce(result.queued ? `同步任务已入队：${result.job_id}` : `数据同步完成：${result.sync?.source || 'unknown'} · ${result.sync?.records || 0} 条`);
    return result;
  } catch (error) {
    announce(`数据同步失败：${error.message || error}`);
    return null;
  }
}

async function runCompetitorEvaluation(autoPush = false) {
  try {
    const result = await evaluateCompetitors(autoPush);
    state.alerts = (await getAlerts({ limit: 10 })).alerts || [];
    announce(`竞品评估完成：触发 ${result.evaluation?.triggered?.length || 0} 条`);
    return result;
  } catch (error) {
    announce(`竞品评估失败：${error.message || error}`);
    return null;
  }
}

async function runInventoryCheck(autoPush = false) {
  try {
    const result = await checkInventory(autoPush);
    state.alerts = (await getAlerts({ limit: 10 })).alerts || [];
    announce(`库存检查完成：${result.check?.checked || 0} 个 SKU`);
    return result;
  } catch (error) {
    announce(`库存检查失败：${error.message || error}`);
    return null;
  }
}

async function resendAlert(alertId) {
  try {
    await pushAlert(alertId);
    state.alerts = (await getAlerts({ limit: 10 })).alerts || [];
    announce('告警已重新推送。');
  } catch (error) {
    announce(`推送失败：${error.message || error}`);
  }
}

export const store = {
  state,
  roles,
  allTasks,
  storeInfo,
  currentRole,
  kpis,
  tasks,
  permissionSummary,
  historyItems,
  allowedCapabilities,
  can,
  login,
  logout,
  restoreSession,
  selectStore,
  switchRole,
  loadBootstrap,
  loadSessions,
  selectSession,
  newSession,
  loadExample,
  setCommand,
  setTab,
  selectHistory,
  runTask,
  loadIntegrations,
  runCatalogSync,
  runCompetitorEvaluation,
  runInventoryCheck,
  resendAlert,
  announce,
};
