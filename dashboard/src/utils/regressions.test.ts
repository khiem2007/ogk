import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { afterEach, expect, it, vi } from 'vitest';
import { DemoOgkClient, HttpOgkClient, getLocalDateIso, getLocalMondayIso, initialDevicePolicy, serializePolicyForContract } from '../api/client';
import { DOMAIN_CATALOG } from '../data/domainCatalog';
import { OverviewPage } from '../pages/OverviewPage';
import { ReportsPage } from '../pages/ReportsPage';
import { formatDuration, formatRemainingTime, validateScheduleSlots } from './validation';
import { buildReportCsv, escapeCsvCell } from './reportExport';
import { getEffectiveDomainAccess, setDomainAccessPermission } from './webFilter';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it('creates a neutral first policy only when the device still has version zero', async () => {
  const policy = initialDevicePolicy('Asia/Bangkok');
  vi.stubGlobal('fetch', vi.fn(async (url: string, options: RequestInit) => {
    expect(url).toContain('/devices/old/policy');
    expect(options.method).toBe('PUT');
    expect(new Headers(options.headers).get('If-Match')).toBe('"0"');
    expect(JSON.parse(String(options.body))).toMatchObject({
      expected_version: 0,
      policy: { timezone: 'Asia/Bangkok', manual_lock: false, schedule: [], apps: [],
        domains: { category_rules: [], hard_block: [], safesearch_enabled: false } },
    });
    return new Response(JSON.stringify({ device_id: 'old', policy_version: 1, policy }));
  }));
  expect((await new HttpOgkClient().updatePolicy('old', 0, policy)).policy_version).toBe(1);
});

it('uses the child calendar at the UTC Sunday / local Monday boundary', async () => {
  const now = new Date('2026-12-13T18:17:00Z');
  expect(getLocalDateIso('Asia/Ho_Chi_Minh', now)).toBe('2026-12-14');
  expect(getLocalMondayIso('Asia/Ho_Chi_Minh', now)).toBe('2026-12-14');
  expect(getLocalMondayIso('America/New_York', now)).toBe('2026-12-07');
  vi.useFakeTimers();
  vi.setSystemTime(now);
  const urls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    urls.push(url);
    return new Response(JSON.stringify({ device_id: 'd1', machine_total_seconds: 526 }));
  }));
  const client = new HttpOgkClient();
  await client.getReport('d1', 'daily', 'Asia/Ho_Chi_Minh');
  await client.getReport('d1', 'weekly', 'Asia/Ho_Chi_Minh');
  expect(urls[0]).toContain('date=2026-12-14');
  expect(urls[1]).toContain('week_start=2026-12-14');
});

it('fills selected category domains from the shared catalog before saving', async () => {
  const demo = new DemoOgkClient({ startAuthenticated: true });
  const [device] = await demo.listDevices();
  const snapshot = await demo.getPolicy(device.id);
  snapshot.policy.domains.category_rules = [{ category: 'social', decision: 'block', domains: [] }];
  const serialized = serializePolicyForContract(snapshot.policy) as { domains: { category_rules: Array<{ domains: string[] }> } };
  expect(serialized.domains.category_rules[0].domains).toEqual(DOMAIN_CATALOG.filter((entry) => entry.category === 'social').map((entry) => entry.domain));
  expect(serialized.domains.category_rules[0].domains.length).toBeGreaterThan(0);
  expect(DOMAIN_CATALOG.every((entry) => !entry.sourceNote.includes('?'))).toBe(true);
});

it('does not turn absent server rules into saved defaults or zero remaining time', async () => {
  const demo = new DemoOgkClient({ startAuthenticated: true });
  const [device] = await demo.listDevices();
  const serverDeviceWithoutQuota = { ...device, remaining_seconds_today: undefined };
  const snapshot = await demo.getPolicy(device.id);
  snapshot.policy.domains.category_rules = [];
  snapshot.policy.quotas.category_daily_seconds = {};
  vi.stubGlobal('fetch', vi.fn(async (url: string) => new Response(JSON.stringify(url.endsWith('/policy') ? snapshot : [serverDeviceWithoutQuota]))));
  const client = new HttpOgkClient();
  const actual = await client.getPolicy(device.id);
  expect(actual.policy.domains.category_rules).toEqual([]);
  expect(actual.policy.quotas.category_daily_seconds).toEqual({});
  expect((await client.listDevices())[0].remaining_seconds_today).toBeNull();
});

it('uses daily category usage for entertainment remaining even while viewing a weekly report', async () => {
  const demo = new DemoOgkClient({ startAuthenticated: true });
  const [device] = await demo.listDevices();
  const [child] = await demo.listChildren();
  const snapshot = await demo.getPolicy(device.id);
  snapshot.policy.quotas.category_daily_seconds.entertainment = 3600;
  const report = await demo.getReport(device.id, 'weekly');
  const daily = { ...report, period: 'daily' as const, measured_total_seconds: 526, category_breakdown: [{ category: 'entertainment', seconds: 600 }] };
  const html = renderToStaticMarkup(createElement(OverviewPage, {
    child, device, policySnapshot: snapshot, report, dailyReport: daily, requests: [], onGoToRequests: () => {},
  }));
  expect(html).toContain(formatDuration(3000));
  expect(html).toContain(formatDuration(526));
});

it('accepts the final 23:30-23:59 matrix slot in schedule validation', () => {
  const res = validateScheduleSlots([{ day_of_week: 0, start: '23:30', end: '23:59' }]);
  expect(res.valid).toBe(true);
  expect(res.errors).toHaveLength(0);
});

it('falls back safely when getLocalDateIso receives an invalid timezone', () => {
  const now = new Date('2026-12-14T10:00:00Z');
  expect(getLocalDateIso('Not/A_Timezone', now)).toBe('2026-12-14');
});

it('marks delete-all status completed once DELETE_ALL_DATA command is executed', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
    items: [{ resource_id: 'c1', created_at: '2026-12-22T08:00:00Z', after: { status: 'server_data_deleted' } }],
  }))));
  const client = new HttpOgkClient();
  const completed = await client.getDeleteAllStatus('c1', {
    hasDevices: true,
    commands: [{
      command_id: 'cmd-1',
      device_id: 'd1',
      command_type: 'DELETE_ALL_DATA',
      issued_at: '2026-12-22T08:00:00Z',
      expires_at: '2026-12-23T08:00:00Z',
      observed_at: '2026-12-22T08:00:05Z',
      status: 'executed',
      result_code: 'APPLIED',
      payload: {},
    }],
  });
  expect(completed.status).toBe('completed');
  expect(completed.agent_cache_purged).toBe(true);
});

it('toggles website access permission cleanly on and off without conflicting lists', () => {
  const base = initialDevicePolicy('Asia/Ho_Chi_Minh').domains;

  // facebook.com defaults to blocked (6-11 social catalog) when no social rule exists
  expect(getEffectiveDomainAccess('facebook.com', base).status).toBe('blocked');

  // Turn ON (allow) -> added to explicit_allow, absent from hard_block
  const allowed1 = setDomainAccessPermission(base, 'facebook.com', 'allow');
  expect(allowed1.hard_block).not.toContain('facebook.com');
  expect(allowed1.explicit_allow).toContain('facebook.com');
  expect(getEffectiveDomainAccess('facebook.com', allowed1).status).toBe('allowed');

  // Turn OFF (block again) -> moved to hard_block and removed from explicit_allow
  const blocked2 = setDomainAccessPermission(allowed1, 'facebook.com', 'block');
  expect(blocked2.hard_block).toContain('facebook.com');
  expect(blocked2.explicit_allow).not.toContain('facebook.com');
  expect(getEffectiveDomainAccess('facebook.com', blocked2).status).toBe('blocked');

  // Turn ON again -> works repeatedly
  const allowed2 = setDomainAccessPermission(blocked2, 'facebook.com', 'allow');
  expect(allowed2.hard_block).not.toContain('facebook.com');
  expect(allowed2.explicit_allow).toContain('facebook.com');
  expect(getEffectiveDomainAccess('facebook.com', allowed2).status).toBe('allowed');

  // Protected Allowlist domain can never be turned off
  const protectedAttempt = setDomainAccessPermission(base, 'tongdai111.vn', 'block');
  expect(protectedAttempt.hard_block).not.toContain('tongdai111.vn');
  expect(getEffectiveDomainAccess('tongdai111.vn', protectedAttempt).status).toBe('protected');
});

it('maps audit ip_address, actor_label, and policy before/after diff from the server API (F4.3)', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
    items: [
      {
        id: 'audit-1',
        actor_user_id: 'u1',
        actor_label: 'parent@example.test (parent)',
        ip_address: '198.51.100.77',
        actor_ip: '198.51.100.77',
        action: 'policy.updated',
        resource_type: 'policy',
        before: { policy_version: 1, manual_lock: false },
        after: { policy_version: 2, manual_lock: true },
        created_at: '2026-12-29T08:00:00Z',
      },
    ],
  }))));
  const client = new HttpOgkClient();
  const logs = await client.listAuditLogs();
  expect(logs).toHaveLength(1);
  expect(logs[0].actor_label).toBe('parent@example.test (parent)');
  expect(logs[0].actor_ip).toBe('198.51.100.77');
  expect(logs[0].before_summary).toContain('"manual_lock":false');
  expect(logs[0].after_summary).toContain('"manual_lock":true');
});

it('maps allowed_count and blocked_count in top_10_domains from the report API (F3.2)', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
    device_id: 'd1',
    machine_total_seconds: 900,
    top_10_domains: [
      { domain: 'hcm.edu.vn', count: 5, allowed_count: 5, blocked_count: 0 },
      { domain: 'tiktok.com', count: 3, allowed_count: 0, blocked_count: 3 },
    ],
  }))));
  const client = new HttpOgkClient();
  const report = await client.getReport('d1', 'daily', 'Asia/Ho_Chi_Minh');
  expect(report.top_domains).toEqual([
    { name: 'hcm.edu.vn', category: 'web', seconds: 0, allowed_count: 5, blocked_count: 0 },
    { name: 'tiktok.com', category: 'web', seconds: 0, allowed_count: 0, blocked_count: 3 },
  ]);
});

it('builds UTF-8 BOM CSV reports and neutralizes spreadsheet formula injection (F3 export)', async () => {
  const demo = new DemoOgkClient({ startAuthenticated: true });
  const [device] = await demo.listDevices();
  const [child] = await demo.listChildren();
  const report = await demo.getReport(device.id, 'weekly');
  const csv = buildReportCsv(
    {
      ...report,
      top_domains: [
        { name: 'hcm.edu.vn', category: 'education', seconds: 0, allowed_count: 7, blocked_count: 0 },
        { name: '=CMD()', category: 'web', seconds: 0, allowed_count: 0, blocked_count: 2 },
      ],
    },
    { ...child, display_name: '+Evil, "Child"' },
  );
  expect(csv.startsWith('\uFEFF')).toBe(true);
  expect(escapeCsvCell('=1+1')).toBe("'=1+1");
  expect(csv).toContain(`"'+Evil, ""Child"" (${report.date_label})"`);
  expect(csv).toContain('Top_Domain,hcm.edu.vn,education,0,7,0');
  expect(csv).toContain("Top_Domain,'=CMD(),web,0,0,2");
});

it('synchronizes remaining time across server API, Parent OverviewPage, and Child ReportsPage', async () => {
  const demo = new DemoOgkClient({ startAuthenticated: true });
  const [baseDevice] = await demo.listDevices();
  const [child] = await demo.listChildren();
  const snapshot = await demo.getPolicy(baseDevice.id);
  const serverDevice = {
    ...baseDevice,
    remaining_seconds_today: 295,
    daily_remaining_seconds: 4200,
    daily_quota_seconds_today: 5400,
    extra_time_seconds_today: 900,
    used_seconds_today: 1200,
    remaining_limit_source: 'schedule' as const,
  };
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify([serverDevice]))));
  const client = new HttpOgkClient();
  const [loadedDevice] = await client.listDevices();
  expect(loadedDevice.remaining_seconds_today).toBe(295);
  expect(loadedDevice.daily_remaining_seconds).toBe(4200);
  expect(loadedDevice.extra_time_seconds_today).toBe(900);
  expect(loadedDevice.remaining_limit_source).toBe('schedule');

  const daily = {
    ...(await demo.getReport(baseDevice.id, 'daily')),
    measured_total_seconds: 1200,
    remaining_seconds_today: 295,
    daily_remaining_seconds: 4200,
    daily_quota_seconds_today: 5400,
    extra_time_seconds_today: 900,
    remaining_limit_source: 'schedule' as const,
  };

  const parentHtml = renderToStaticMarkup(createElement(OverviewPage, {
    child,
    device: loadedDevice,
    policySnapshot: snapshot,
    report: daily,
    dailyReport: daily,
    requests: [],
    onGoToRequests: () => {},
  }));
  const childHtml = renderToStaticMarkup(createElement(ReportsPage, {
    child,
    device: loadedDevice,
    policySnapshot: snapshot,
    dailyReport: daily,
    report: daily,
    auditLogs: [],
    deleteStatus: {
      status: 'idle',
      requested_at: null,
      server_purged: false,
      agent_cache_purged: false,
      message: '',
    },
    period: 'daily',
    isChildView: true,
    isDemoMode: false,
    onPeriodChange: () => {},
    onRequestDeleteAll: async () => {},
  }));

  expect(formatRemainingTime(295)).toBe('4p 55s');
  expect(formatRemainingTime(45)).toBe('45s');
  for (const html of [parentHtml, childHtml]) {
    expect(html).toContain('4p 55s');
    expect(html).toContain('(+15p gia hạn)');
    expect(html).toContain('Hạn mức ngày còn 1g 10p');
  }
});
