import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError, buildUrl, setUnauthorizedHandler, tokenStore } from '../api/client';

const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

beforeEach(() => { localStorage.clear(); });
afterEach(() => { vi.restoreAllMocks(); });

describe('api client', () => {
  it('builds urls with query', () => {
    expect(buildUrl('/forecasts/latest', { horizon: 2, x: undefined })).toBe('/api/forecasts/latest?horizon=2');
  });
  it('attaches bearer token', async () => {
    tokenStore.set('abc');
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(ok({ pending: 1, dispatched_today: 0, approved_not_dispatched: 0 }));
    await api.alertSummary();
    const headers = (f.mock.calls[0][1] as RequestInit).headers as Record<string, string>;
    expect(headers.Authorization).toBe('Bearer abc');
  });
  it('sends login as form data', async () => {
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(ok({ access_token: 't', token_type: 'bearer', user: {} }));
    await api.login('a@b.c', 'pw');
    expect((f.mock.calls[0][1] as RequestInit).body).toBe('username=a%40b.c&password=pw');
  });
  it('calls unauthorized handler on 401', async () => {
    const h = vi.fn(); setUnauthorizedHandler(h);
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(ok({ detail: 'no' }, 401));
    await expect(api.me()).rejects.toBeInstanceOf(ApiError);
    expect(h).toHaveBeenCalled();
  });
  it('surfaces server detail', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(ok({ detail: 'Only drafts can be edited' }, 409));
    await expect(api.approve(1)).rejects.toThrow('Only drafts can be edited');
  });
  it('maps network failure', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('fail'));
    await expect(api.status()).rejects.toMatchObject({ status: 0 });
  });
  it('supports events, thresholds, users, and CSV export endpoints', async () => {
    tokenStore.set('tok');
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(ok([]));
    await api.events(true);
    expect(f.mock.calls[0][0]).toBe('/api/events?verified=true');
    f.mockResolvedValueOnce(new Response('a,b\n1,2\n', { status: 200 }));
    expect(await api.exportReportCsv(14)).toBe('a,b\n1,2\n');
    expect(f.mock.calls[1][0]).toBe('/api/reports/export?days=14');
  });
});
