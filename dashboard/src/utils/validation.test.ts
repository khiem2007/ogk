import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  DemoOgkClient,
  formatApiErrorDetail,
  getUtcMondayIso,
  HttpOgkClient,
  OgkApiError,
  serializePolicyForContract,
} from '../api/client';
import { DOMAIN_CATALOG, PROTECTED_ALLOWLIST_ENTRIES, WEB_CATEGORY_META } from '../data/domainCatalog';
import { normalizeDomainInput, validateScheduleSlots } from './validation';

describe('Schedule 7x48 validation (C04 / POLICY_RULES)', () => {
  it('accepts non-overlapping half-hour intervals', () => {
    const res = validateScheduleSlots([
      { day_of_week: 0, start: '08:00', end: '11:30' },
      { day_of_week: 0, start: '14:00', end: '20:00' },
      { day_of_week: 6, start: '09:00', end: '21:00' },
    ]);
    expect(res.valid).toBe(true);
    expect(res.errors).toHaveLength(0);
  });

  it('rejects cross-midnight schedules', () => {
    const res = validateScheduleSlots([{ day_of_week: 1, start: '22:00', end: '06:00' }]);
    expect(res.valid).toBe(false);
    expect(res.errors[0]).toContain('qua nửa đêm');
  });

  it('rejects overlapping intervals on the same day', () => {
    const res = validateScheduleSlots([
      { day_of_week: 2, start: '08:00', end: '12:00' },
      { day_of_week: 2, start: '11:30', end: '14:00' },
    ]);
    expect(res.valid).toBe(false);
    expect(res.errors[0]).toContain('bị trùng');
  });

  it('rejects empty intervals', () => {
    const res = validateScheduleSlots([{ day_of_week: 3, start: '10:00', end: '10:00' }]);
    expect(res.valid).toBe(false);
    expect(res.errors[0]).toContain('rỗng');
  });
});

describe('Domain catalog & normalization (C08 / F2.3 / NT6)', () => {
  it('contains at least 200 unique safe entries across all 6 PDF categories', () => {
    expect(DOMAIN_CATALOG.length).toBeGreaterThanOrEqual(200);
    const uniqueDomains = new Set(DOMAIN_CATALOG.map((d) => d.domain));
    expect(uniqueDomains.size).toBe(DOMAIN_CATALOG.length);

    const categoriesPresent = new Set(DOMAIN_CATALOG.map((d) => d.category));
    for (const key of Object.keys(WEB_CATEGORY_META)) {
      expect(categoriesPresent.has(key as keyof typeof WEB_CATEGORY_META)).toBe(true);
    }
    expect(DOMAIN_CATALOG.every((entry) => entry.sourceNote.trim().length > 0)).toBe(true);
  });

  it('includes NT6 protected allowlist domains', () => {
    const domains = new Set(DOMAIN_CATALOG.map((d) => d.domain));
    for (const p of PROTECTED_ALLOWLIST_ENTRIES) {
      expect(domains.has(p.domain)).toBe(true);
      expect(p.protected).toBe(true);
    }
    expect(domains.has('tongdai111.vn')).toBe(true);
  });

  it('normalizes domain input and rejects URLs with paths', () => {
    expect(normalizeDomainInput('  Example.Test. ')).toBe('example.test');
    expect(normalizeDomainInput('https://example.test/path')).toBeNull();
  });
});

describe('DemoOgkClient contract invariants (C03–C07)', () => {
  it('starts unauthenticated by default and enforces password >= 10 chars + lockout', async () => {
    const client = new DemoOgkClient();
    expect(await client.getMe()).toBeNull();

    for (let i = 0; i < 5; i += 1) {
      await expect(client.login('phuhuynh@ogk.local', 'short')).rejects.toMatchObject({
        status: 401,
        code: 'INVALID_CREDENTIALS',
      });
    }
    await expect(client.login('phuhuynh@ogk.local', 'valid-password-123')).rejects.toMatchObject({
      status: 429,
      code: 'ACCOUNT_LOCKED',
    });
  });

  it('rejects stale policy updates with 409 VERSION_CONFLICT', async () => {
    const client = new DemoOgkClient({ startAuthenticated: true });
    const devs = await client.listDevices();
    const snap = await client.getPolicy(devs[0].id);

    client.simulateDemoServerVersionBump(devs[0].id);

    await expect(
      client.updatePolicy(devs[0].id, snap.policy_version, snap.policy),
    ).rejects.toMatchObject({
      status: 409,
      code: 'VERSION_CONFLICT',
    });
  });

  it('enforces one-time request decision and blocks child-view mutations', async () => {
    const client = new DemoOgkClient({ startAuthenticated: true });
    const pending = (await client.listRequests()).find((r) => r.status === 'pending')!;
    const approved = await client.decideRequest(pending.request_id, 'approved');
    expect(approved.status).toBe('approved');

    await expect(client.decideRequest(pending.request_id, 'rejected')).rejects.toBeInstanceOf(
      OgkApiError,
    );

    await client.switchDemoRole('child-view');
    await expect(client.issueCommand(pending.device_id, 'LOCK_SESSION')).rejects.toMatchObject({
      status: 403,
      code: 'FORBIDDEN_CHILD_VIEW',
    });
  });
});

describe('HttpOgkClient alignment with TV1 FastAPI backend (A03–A09)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('computes Monday week_start for every day of the week', () => {
    expect(getUtcMondayIso(new Date('2026-12-03T10:00:00Z'))).toBe('2026-11-30'); // Thursday
    expect(getUtcMondayIso(new Date('2026-11-30T00:00:00Z'))).toBe('2026-11-30'); // Monday
    expect(getUtcMondayIso(new Date('2026-12-06T23:59:00Z'))).toBe('2026-11-30'); // Sunday
  });

  it('serializes policy strictly for contracts/schemas/policy.schema.json (no extra keys)', async () => {
    const demo = new DemoOgkClient({ startAuthenticated: true });
    const devs = await demo.listDevices();
    const snap = await demo.getPolicy(devs[0].id);
    const serialized = serializePolicyForContract(snap.policy);

    expect(Object.keys(serialized).sort()).toEqual([
      'apps',
      'domains',
      'idle_threshold_seconds',
      'manual_lock',
      'quotas',
      'schedule',
      'timezone',
    ]);
    expect(Object.keys(serialized.quotas as Record<string, unknown>).sort()).toEqual([
      'category_daily_seconds',
      'total_daily_seconds',
      'weekend_daily_seconds',
    ]);
    expect(serialized.quotas).toMatchObject({ weekend_daily_seconds: snap.policy.quotas.weekend_daily_seconds });
    const domains = serialized.domains as Record<string, unknown>;
    expect('protected_allowlist' in domains).toBe(false);
    expect('safesearch_verified_by_dns' in domains).toBe(false);
    const firstApp = (serialized.apps as Array<Record<string, unknown>>)[0];
    expect('display_name' in firstApp).toBe(false);
  });

  it('parses FastAPI detail strings and structured 409 VERSION_CONFLICT errors', () => {
    const conflict = formatApiErrorDetail(409, '/devices/x/policy', {
      detail: { code: 'VERSION_CONFLICT', current_version: 7 },
    });
    expect(conflict.code).toBe('VERSION_CONFLICT');
    expect(conflict.message).toContain('v7');

    const locked = formatApiErrorDetail(429, '/auth/login', { detail: 'LOGIN_LOCKED' });
    expect(locked.code).toBe('LOGIN_LOCKED');
    expect(locked.message).toContain('15 phút');
  });

  it('captures X-CSRF-Token on login and calls TV1 real routes/payloads', async () => {
    const calls: Array<{ url: string; method: string; headers: Headers; body?: string }> = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = (init?.method ?? 'GET').toUpperCase();
      const headers = new Headers(init?.headers);
      calls.push({ url, method, headers, body: init?.body ? String(init.body) : undefined });

      if (url === '/api/v1/auth/login') {
        return new Response(
          JSON.stringify({ id: 'u1', email: 'parent@example.test', role: 'parent', child_id: null }),
          { status: 200, headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': 'csrf-abc' } },
        );
      }
      if (url === '/api/v1/auth/children') {
        return new Response(
          JSON.stringify([{ id: 'c1', display_name: 'Minh', age_band: '9-11', timezone: 'Asia/Ho_Chi_Minh' }]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url === '/api/v1/enrollment-codes') {
        return new Response(
          JSON.stringify({ code: 'ABCD2345', expires_at: '2026-12-03T09:00:00Z' }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url === '/api/v1/devices/d1/commands' && method === 'POST') {
        return new Response(
          JSON.stringify({
            schema_version: 1,
            command_id: '11111111-1111-4111-8111-111111111111',
            command_type: 'TEMPORARY_TIME_EXEMPTION',
            issued_at: '2026-12-03T08:00:00Z',
            expires_at: '2026-12-03T08:05:00Z',
            payload: { grant_id: '22222222-2222-4222-8222-222222222222', duration_seconds: 900, scope: 'time_limits' },
            status: 'queued',
          }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.startsWith('/api/v1/reports/weekly?')) {
        return new Response(
          JSON.stringify({
            device_id: 'd1',
            period: 'weekly',
            start_date: '2026-11-30',
            end_date: '2026-12-06',
            machine_total_seconds: 3600,
            top_10_apps: [{ app: 'Scratch', seconds: 2400 }],
            top_10_domains: [{ domain: 'blocked.example.test', count: 2 }],
            block_counts: { total: 2, app: 0, domain: 2, top_apps: [] },
            request_summary: { total: 1, pending: 1, approved: 0, rejected: 0 },
            missing_telemetry: false,
            gaps: [],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url === '/api/v1/audit') {
        return new Response(
          JSON.stringify({
            items: [
              {
                id: 'a1',
                actor_user_id: 'u1',
                device_id: 'd1',
                action: 'policy.updated',
                resource_type: 'policy',
                resource_id: 'p1',
                before: { version: 1 },
                after: { version: 2 },
                created_at: '2026-12-03T08:00:00Z',
              },
            ],
            next_cursor: null,
            has_next: false,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url === '/api/v1/children/c1/delete-all') {
        return new Response(
          JSON.stringify({
            child_id: 'c1',
            status: 'server_data_deleted',
            agent_cache_status: 'pending',
            command_ids: ['cmd-del-1'],
            deleted_at: '2026-12-03T08:10:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response(JSON.stringify({ detail: 'NOT_FOUND' }), { status: 404 });
    });
    vi.stubGlobal('fetch', fetchMock);

    const client = new HttpOgkClient();
    const user = await client.login('parent@example.test', 'valid-password-123');
    expect(user.csrf_token).toBe('csrf-abc');
    expect(user.display_name).toBe('parent');

    const children = await client.listChildren();
    expect(children).toHaveLength(1);
    expect(children[0].display_name).toBe('Minh');

    const enrollment = await client.createEnrollmentCode('c1', 'PC-Test');
    expect(enrollment.code).toBe('ABCD2345');
    const enrollCall = calls.find((c) => c.url === '/api/v1/enrollment-codes')!;
    expect(enrollCall.headers.get('X-CSRF-Token')).toBe('csrf-abc');
    expect(JSON.parse(enrollCall.body!)).toEqual({ child_id: 'c1' });

    const cmd = await client.issueCommand('d1', 'TEMPORARY_TIME_EXEMPTION');
    expect(cmd.status).toBe('queued');
    const cmdCall = calls.find((c) => c.url === '/api/v1/devices/d1/commands')!;
    const cmdPayload = JSON.parse(cmdCall.body!);
    expect(cmdPayload.expires_at).toBeTruthy();
    expect(cmdPayload.payload.duration_seconds).toBe(900);
    expect(cmdPayload.payload.scope).toBe('time_limits');

    const report = await client.getReport('d1', 'weekly');
    expect(report.measured_total_seconds).toBe(3600);
    expect(report.top_apps[0].name).toBe('Scratch');
    expect(report.top_domains[0].blocked_count).toBe(2);
    const repCall = calls.find((c) => c.url.startsWith('/api/v1/reports/weekly?'))!;
    expect(repCall.url).toContain('week_start=');

    const audits = await client.listAuditLogs();
    expect(audits).toHaveLength(1);
    expect(audits[0].after_summary).toContain('"version":2');

    const del = await client.requestDeleteAllChildData('c1');
    expect(del.status).toBe('server_deleted_pending_agent');
    expect(del.server_purged).toBe(true);
  });
});
