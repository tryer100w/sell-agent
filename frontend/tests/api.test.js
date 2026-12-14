import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  ApiError,
  clearContext,
  createSession,
  executeTask,
  getBootstrap,
  getSessionRuns,
  login,
  setContext,
} from '../src/api/client';

function mockResponse(data, ok = true, status = 200) {
  return { ok, status, json: async () => data };
}

describe('v3 API client', () => {
  beforeEach(() => {
    global.fetch = vi.fn();
    clearContext();
  });

  it('logs in through /api/v1/auth/login', async () => {
    const payload = { ok: true, access_token: 'a', refresh_token: 'r', stores: [], user: {} };
    global.fetch.mockResolvedValueOnce(mockResponse(payload));
    const data = await login({ email: 'ops@example.com', password: 'Ops@2026!' });
    const [url, options] = global.fetch.mock.calls[0];
    expect(url).toBe('/api/v1/auth/login');
    expect(options.method).toBe('POST');
    expect(JSON.parse(options.body)).toEqual({ email: 'ops@example.com', password: 'Ops@2026!' });
    expect(data).toEqual(payload);
  });

  it('sends Authorization, store and role headers', async () => {
    setContext({ accessToken: 'token-1', storeId: 'store_sgyc', roleId: 'goods' });
    global.fetch.mockResolvedValueOnce(mockResponse({ ok: true }));
    await getBootstrap();
    const [, options] = global.fetch.mock.calls[0];
    expect(options.headers.Authorization).toBe('Bearer token-1');
    expect(options.headers['X-Store-Id']).toBe('store_sgyc');
    expect(options.headers['X-Role-Id']).toBe('goods');
    expect(global.fetch.mock.calls[0][0]).toBe('/api/v1/bootstrap');
  });

  it('posts execute payload with snake_case fields', async () => {
    global.fetch.mockResolvedValueOnce(mockResponse({ ok: true, result: {} }));
    await executeTask({ sessionId: 'sess_1', roleId: 'goods', command: '检查库存', taskId: 'inventory-alert', dryRun: true });
    const [url, options] = global.fetch.mock.calls[0];
    expect(url).toBe('/api/v1/tasks/execute');
    expect(JSON.parse(options.body)).toEqual({
      session_id: 'sess_1',
      role_id: 'goods',
      command: '检查库存',
      task_id: 'inventory-alert',
      dry_run: true,
    });
  });

  it('creates sessions and reads server-side runs', async () => {
    global.fetch.mockResolvedValueOnce(mockResponse({ ok: true, session: { id: 'sess_2' } }));
    await createSession({ roleId: 'goods' });
    expect(global.fetch.mock.calls[0][0]).toBe('/api/v1/sessions');

    global.fetch.mockResolvedValueOnce(mockResponse({ runs: [] }));
    await getSessionRuns('sess_2');
    expect(global.fetch.mock.calls[1][0]).toBe('/api/v1/sessions/sess_2/runs');
  });

  it('throws ApiError with server error payload', async () => {
    const errorBody = { ok: false, error_code: 'CAPABILITY_DENIED', error: '无权限' };
    global.fetch.mockResolvedValueOnce(mockResponse(errorBody, false, 403));
    await expect(executeTask({ roleId: 'content', command: '同步数据' }))
      .rejects.toMatchObject({ name: 'ApiError', status: 403, data: errorBody, errorCode: 'CAPABILITY_DENIED' });
    expect(ApiError).toBeDefined();
  });
});
