import { beforeEach, describe, expect, it, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';

vi.mock('../src/api/client', () => ({
  ApiError: class ApiError extends Error {
    constructor(message, options = {}) {
      super(message);
      this.name = 'ApiError';
      this.status = options.status || 0;
      this.data = options.data || null;
      this.errorCode = this.data?.error_code || '';
    }
  },
  checkInventory: vi.fn(),
  clearContext: vi.fn(),
  createSession: vi.fn(),
  evaluateCompetitors: vi.fn(),
  executeTask: vi.fn(),
  getAlerts: vi.fn(),
  getBootstrap: vi.fn(),
  getFeishuStatus: vi.fn(),
  getPlatforms: vi.fn(),
  getPublishJobs: vi.fn(),
  getSessionRuns: vi.fn(),
  getSessions: vi.fn(),
  getStores: vi.fn(),
  loadContext: vi.fn(),
  login: vi.fn(),
  logout: vi.fn(),
  pushAlert: vi.fn(),
  setContext: vi.fn(),
  syncCatalog: vi.fn(),
}));

import App from '../src/App.vue';
import {
  ApiError, createSession, executeTask, getAlerts, getBootstrap, getFeishuStatus,
  getPlatforms, getPublishJobs, getSessionRuns, getSessions, getStores, loadContext,
  syncCatalog,
} from '../src/api/client';
import { store } from '../src/stores/opsStore';

function makeRole(id, name, glyph, tagline, accent, short) {
  return { id, name, glyph, tagline, accent, short, permissions: [], denied: [] };
}

function makeTask(id, name, role, example = `执行${name}`) {
  return { id, name, role, permission: 'data:read', description: `${name}描述`, example };
}

const bootstrapFixture = {
  ok: true,
  store: { id: 'store_sgyc', name: '拾光衣橱旗舰店', platform: '多平台', category: '女装', period: '当前周期' },
  user: { id: 'u_ops', display_name: '阿欢', role_ids: ['selection', 'goods', 'content', 'service', 'growth'], role_id: 'selection' },
  roles: [
    makeRole('selection', '选品运营', '选', '采集 · 候选 · 趋势', '#ff6b35', '负责选品'),
    makeRole('goods', '商品运营', '品', '商品 · 库存 · 活动', '#e8b84b', '负责商品'),
    makeRole('content', '内容运营', '文', '文案 · 主图 · 发布', '#c792ea', '负责内容'),
    makeRole('service', '客服运营', '客', '应答 · 物流 · 售后', '#4fd1a5', '负责客服'),
    makeRole('growth', '数据投放运营', '增', '数据 · 漏斗 · ROI', '#6ea8ff', '负责增长'),
  ],
  kpis: { selection: [{ label: '采集商品', value: '1,280', delta: '+18.6%', tone: 'up' }] },
  tasks: [
    makeTask('market-sync', '京东淘宝数据同步', 'selection', '同步京东淘宝选品数据'),
    makeTask('selection-candidates', '选品候选池生成', 'selection', '生成选品候选池'),
    makeTask('apparel-trend', '服饰趋势报告', 'selection', '生成趋势报告'),
    makeTask('competitor-watch', '竞品价格监控', 'selection', '监控竞品价格'),
    makeTask('goods-status', '商品上下架管理', 'goods', '把 F1006 上架'),
    makeTask('inventory-alert', '库存监控与预警', 'goods', '监控库存'),
    makeTask('size-break-alert', '尺码断码监控', 'goods', '检查尺码断码风险'),
  ],
  permissions: {
    selection: { role: '选品运营', allowed: ['market:read', 'catalog:sync', 'competitor:read', 'selection:write', 'alert:push', 'content:publish'], denied: ['goods:write'] },
    goods: { role: '商品运营', allowed: ['goods:write', 'stock:read', 'stock:write', 'alert:push'], denied: ['content:publish', 'catalog:sync'] },
  },
  meta: { role_count: 5, task_count: 24, api_version: 'v1' },
};

const successPayload = {
  ok: true,
  run_id: 'run_1',
  result: {
    task_id: 'market-sync', task_name: '京东淘宝数据同步', role_id: 'selection', role_name: '选品运营',
    command: '同步京东淘宝选品数据', executed_at: '2026-12-12T20:30:00+08:00',
    title: '京东 / 淘宝选品数据同步', subtitle: '店铺：旗舰店',
    verdict: { label: '数据已入库', tone: 'good', text: '已写库。' },
    metrics: [{ label: '采集商品', value: '4', note: 'seed' }],
    sections: [{ title: '采集结果', type: 'table', headers: ['平台', '商品ID'], rows: [['京东', 'JD100234']] }],
    warnings: [], actions: [], trace: [{ label: 'catalog.sync_market_data', detail: 'records=4', state: 'done', duration_ms: 12 }],
    confidence: '高', data_sources: ['seed'], run_id: 'run_1',
  },
};

function resetStore() {
  Object.assign(store.state, {
    authenticated: true, user: { id: 'u_ops' },
    stores: [{ id: 'store_sgyc', name: '拾光衣橱旗舰店', role_ids: ['selection', 'goods'] }],
    storeId: 'store_sgyc', bootstrap: bootstrapFixture, loading: false, bootError: null,
    status: '', roleId: 'selection', command: '', selectedTaskId: null, result: null,
    activeTab: 'result', running: false, sessions: [], activeSessionId: '', history: [],
    catalogSync: null, alerts: [], publishJobs: [], platforms: [], feishuStatus: null,
  });
}

describe('App.vue v3', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    resetStore();
    loadContext.mockReturnValue({ accessToken: 'token', storeId: 'store_sgyc', roleId: 'selection' });
    getStores.mockResolvedValue({ stores: store.state.stores });
    getBootstrap.mockResolvedValue(bootstrapFixture);
    getSessions.mockResolvedValue({ sessions: [] });
    getSessionRuns.mockResolvedValue({ runs: [] });
    createSession.mockResolvedValue({ ok: true, session: { id: 'sess_test' } });
    executeTask.mockResolvedValue(successPayload);
    getAlerts.mockResolvedValue({ alerts: [{ id: 'ALT-1', type: 'competitor', severity: '紧急', sku: 'F1001', title: '竞品降价', message: '价差 12%', status: 'pushed' }] });
    getPublishJobs.mockResolvedValue({ jobs: [{ id: 'PB-1', platform: 'xiaohongshu', status: 'published', platform_note_id: 'XHS-TEST-1' }] });
    getPlatforms.mockResolvedValue({ platforms: [{ id: 'xiaohongshu', name: '小红书', enabled: true, note: '首期平台' }] });
    getFeishuStatus.mockResolvedValue({ platform: '飞书', configured: false, mode: 'test' });
    syncCatalog.mockResolvedValue({ ok: true, sync: { source: 'seed', records: 4, platform: '京东' } });
  });

  it('renders roles, tasks and integration panels', async () => {
    const wrapper = mount(App);
    await flushPromises();
    expect(wrapper.findAll('.role-item')).toHaveLength(5);
    expect(wrapper.findAll('.task-card')).toHaveLength(4);
    expect(wrapper.text()).toContain('京东淘宝数据同步');
    expect(wrapper.text()).toContain('外部集成状态');
    expect(wrapper.text()).toContain('竞品降价');
    expect(wrapper.text()).toContain('XHS-TEST-1');
  });

  it('switches role and gates capabilities', async () => {
    const wrapper = mount(App);
    await flushPromises();
    await wrapper.findAll('.role-item')[1].trigger('click');
    await flushPromises();
    expect(store.state.roleId).toBe('goods');
    expect(wrapper.findAll('.task-card')).toHaveLength(3);
    expect(wrapper.find('.integration-panel .icon-btn').attributes('disabled')).toBeDefined();
  });

  it('executes task and shows real trace', async () => {
    const wrapper = mount(App);
    await flushPromises();
    await wrapper.findAll('.task-run')[0].trigger('click');
    await flushPromises();
    expect(executeTask).toHaveBeenCalledTimes(1);
    expect(executeTask.mock.calls[0][0]).toMatchObject({
      roleId: 'selection', taskId: 'market-sync', sessionId: 'sess_test',
    });
    expect(wrapper.find('.result-head h2').text()).toBe('京东 / 淘宝选品数据同步');
    await wrapper.findAll('.result-tab')[1].trigger('click');
    expect(wrapper.text()).toContain('catalog.sync_market_data');
  });

  it('loads history from server', async () => {
    getSessionRuns.mockResolvedValue({
      runs: [{ id: 'run_1', ok: true, result: successPayload.result, task_id: 'market-sync', command: '同步数据', created_at: '2026-12-12T20:30:00+08:00' }],
    });
    store.state.activeSessionId = 'sess_test';
    const wrapper = mount(App);
    await flushPromises();
    expect(wrapper.text()).toContain('服务端运行历史');
    expect(wrapper.findAll('.history-item')).toHaveLength(1);
  });

  it('renders permission denial result', async () => {
    const denied = {
      ok: false, denied: true, error_code: 'CAPABILITY_DENIED',
      error: '「周期性经营报告」需要能力 report:write，当前身份未被授权。',
      command: '生成周报',
    };
    executeTask.mockRejectedValueOnce(new ApiError(denied.error, { status: 403, data: denied }));
    const wrapper = mount(App);
    await flushPromises();
    await wrapper.find('.command-row input').setValue('生成周报');
    await wrapper.find('.run-btn').trigger('click');
    await flushPromises();
    expect(wrapper.find('.error-mark').text()).toBe('权限拦截');
  });
});
