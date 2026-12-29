import type {
  ApiErrorEnvelope,
  AppCategory,
  AuditLogItem,
  AuthUser,
  ChildProfile,
  ChildRequestItem,
  CommandItem,
  CommandStatus,
  CommandType,
  DeleteAllStatus,
  DeviceInfo,
  EnrollmentCodeResponse,
  PolicyDocument,
  PolicySignature,
  PolicySnapshotResponse,
  RemainingLimitSource,
  ReportSummary,
  RuleDecision,
  ScheduleSlot,
  TopUsageItem,
  UserRole,
  WebCategory,
} from '../types/ogk';
import {
  computeNextCommandStatus,
  createInitialDemoState,
  DEMO_CHILD_VIEW_USER,
  type DemoStoreState,
} from '../data/demoFixtures';
import { DOMAIN_CATALOG, PROTECTED_ALLOWLIST_ENTRIES } from '../data/domainCatalog';

export type ApiMode = 'demo' | 'api';

export class OgkApiError extends Error {
  status: number;
  code: string;
  requestId: string;

  constructor(status: number, code: string, message: string, requestId = 'local') {
    super(message);
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

function makeUuid(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = Math.floor(Math.random() * 16);
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function makePairingCode(): string {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let result = '';
  for (let i = 0; i < 8; i += 1) {
    result += chars[Math.floor(Math.random() * chars.length)];
  }
  return result;
}

export interface OgkClient {
  mode: ApiMode;
  setCsrfToken(token: string | null): void;
  getMe(): Promise<AuthUser | null>;
  login(email: string, password: string): Promise<AuthUser>;
  logout(): Promise<void>;
  switchDemoRole?(role: UserRole): Promise<AuthUser>;
  setDemoNetworkError?(enabled: boolean): void;
  getDemoNetworkError?(): boolean;
  simulateDemoCommandTransition?(
    commandId: string,
    targetStatus?: CommandStatus,
  ): Promise<CommandItem>;
  simulateDemoExpiryEnrollmentCode?(code: string): void;
  simulateDemoServerVersionBump?(deviceId: string): void;
  listChildren(): Promise<ChildProfile[]>;
  createChild(input: {
    display_name: string;
    age_band: '6-8' | '9-11' | '12-14';
    timezone: string;
  }): Promise<ChildProfile>;
  updateChild(
    childId: string,
    patch: Partial<Pick<ChildProfile, 'display_name' | 'age_band' | 'timezone' | 'consent_acknowledged_at'>>,
  ): Promise<ChildProfile>;
  listDevices(): Promise<DeviceInfo[]>;
  createEnrollmentCode(childId: string, deviceName: string): Promise<EnrollmentCodeResponse>;
  claimDemoEnrollmentCode?(code: string): Promise<DeviceInfo>;
  revokeDevice(deviceId: string): Promise<void>;
  getPolicy(deviceId: string): Promise<PolicySnapshotResponse>;
  updatePolicy(
    deviceId: string,
    expectedVersion: number,
    policy: PolicyDocument,
  ): Promise<PolicySnapshotResponse>;
  listRequests(): Promise<ChildRequestItem[]>;
  decideRequest(
    requestId: string,
    decision: 'approved' | 'rejected',
  ): Promise<ChildRequestItem>;
  listCommands(deviceId: string): Promise<CommandItem[]>;
  issueCommand(deviceId: string, commandType: CommandType): Promise<CommandItem>;
  getReport(deviceId: string, period: 'daily' | 'weekly', timezone?: string): Promise<ReportSummary>;
  listAuditLogs(): Promise<AuditLogItem[]>;
  getDeleteAllStatus(
    childId: string,
    context?: { commands?: CommandItem[]; hasDevices?: boolean },
  ): Promise<DeleteAllStatus>;
  requestDeleteAllChildData(childId: string): Promise<DeleteAllStatus>;
  completeDemoAgentPurge?(childId: string): Promise<DeleteAllStatus>;
}

const HEARTBEAT_ONLINE_THRESHOLD_MS = 180_000;
const SHA256_REGEX = /^[a-fA-F0-9]{64}$/;
const ZERO_SHA256 = '0'.repeat(64);
const PROTECTED_DOMAINS = PROTECTED_ALLOWLIST_ENTRIES.map((e) => e.domain);

// Match the server's neutral enrollment policy for devices enrolled before v1.
export function initialDevicePolicy(timezone: string): PolicyDocument {
  return {
    timezone, idle_threshold_seconds: 300, manual_lock: false, schedule: [], apps: [],
    quotas: { total_daily_seconds: 86400, weekend_daily_seconds: 86400, category_daily_seconds: {} },
    domains: {
      mode: 'blocklist', hard_block: [], explicit_allow: [], protected_allowlist: [...PROTECTED_DOMAINS],
      restricted_schedule: [], category_rules: [], safesearch_enabled: false, safesearch_verified_by_dns: false,
    },
  };
}

const ERROR_MESSAGES_VI: Record<string, string> = {
  PASSWORD_TOO_SHORT: 'Mật khẩu phải có ít nhất 10 ký tự theo tiêu chuẩn bảo mật F5.1.',
  LOGIN_LOCKED: 'Tài khoản tạm khóa 15 phút do nhập sai mật khẩu quá 5 lần (F5.1).',
  INVALID_CREDENTIALS: 'Email hoặc mật khẩu không đúng.',
  ROLE_FORBIDDEN: 'Vai trò hiện tại không có quyền thực hiện thao tác này.',
  CSRF_REQUIRED: 'Thiếu mã chống giả mạo CSRF (X-CSRF-Token). Vui lòng tải lại trang.',
  CSRF_INVALID: 'Mã CSRF không khớp phiên hiện tại. Vui lòng đăng nhập lại.',
  DEVICE_NOT_FOUND: 'Không tìm thấy thiết bị thuộc quyền sở hữu của bạn.',
  CHILD_NOT_FOUND: 'Không tìm thấy hồ sơ trẻ thuộc quyền sở hữu của bạn.',
  POLICY_NOT_FOUND: 'Thiết bị chưa có chính sách nào được lưu trên máy chủ.',
  POLICY_SCHEMA_INVALID: 'Dữ liệu chính sách không khớp lược đồ hợp đồng v1 (policy.schema.json).',
  VERSION_CONFLICT:
    'Xung đột phiên bản (409 VERSION_CONFLICT): chính sách trên máy chủ đã thay đổi. Hãy tải lại trước khi lưu.',
  REQUEST_ALREADY_DECIDED: 'Yêu cầu này đã được xử lý trước đó, không thể duyệt lại (T09).',
  MANUAL_LOCK_ACTIVE: 'Thiết bị đang ở chế độ khóa thủ công; không thể cấp ngoại lệ ứng dụng.',
  QUOTA_EXCEEDED: 'Thời lượng xin thêm vượt quá hạn mức còn lại của thiết bị.',
  ENROLLMENT_CODE_INVALID: 'Mã ghép thiết bị không hợp lệ hoặc đã hết hạn.',
  ENROLLMENT_RATE_LIMITED: 'Thử sai mã ghép quá nhiều lần, vui lòng chờ 15 phút.',
  COMMAND_ALREADY_EXPIRED: 'Lệnh đã hết hạn trước khi gửi.',
  COMMAND_PAYLOAD_INVALID: 'Tham số lệnh không hợp lệ theo allowlist.',
  WEEK_START_MUST_BE_MONDAY: 'Ngày bắt đầu báo cáo tuần phải là Thứ 2.',
};

function readBrowserCookie(name: string): string | null {
  if (typeof document === 'undefined' || !document.cookie) {
    return null;
  }
  const target = `${encodeURIComponent(name)}=`;
  for (const part of document.cookie.split(';')) {
    const trimmed = part.trim();
    if (trimmed.startsWith(target)) {
      return decodeURIComponent(trimmed.slice(target.length));
    }
  }
  return null;
}

function dedupStrings(items: readonly string[]): string[] {
  return [...new Set(items.map((item) => item.trim().toLowerCase()).filter(Boolean))];
}

function formatJsonSummary(value: unknown): string {
  if (value === null || value === undefined) {
    return '—';
  }
  if (typeof value === 'string') {
    return value;
  }
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

export function getUtcDateIso(now: Date = new Date()): string {
  const y = now.getUTCFullYear();
  const m = String(now.getUTCMonth() + 1).padStart(2, '0');
  const d = String(now.getUTCDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function getUtcMondayIso(now: Date = new Date()): string {
  const copy = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  const day = copy.getUTCDay(); // 0=Sun..6=Sat
  const diffToMonday = day === 0 ? -6 : 1 - day;
  copy.setUTCDate(copy.getUTCDate() + diffToMonday);
  return getUtcDateIso(copy);
}

export function getLocalDateIso(timezone = 'Asia/Ho_Chi_Minh', now: Date = new Date()): string {
  try {
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit',
    }).formatToParts(now);
    const part = (name: Intl.DateTimeFormatPartTypes) => parts.find((p) => p.type === name)!.value;
    return `${part('year')}-${part('month')}-${part('day')}`;
  } catch {
    return getUtcDateIso(now);
  }
}

export function getLocalMondayIso(timezone = 'Asia/Ho_Chi_Minh', now: Date = new Date()): string {
  return getUtcMondayIso(new Date(`${getLocalDateIso(timezone, now)}T00:00:00Z`));
}

/**
 * Serialize Dashboard PolicyDocument into a strict contracts/schemas/policy.schema.json
 * payload (`additionalProperties: false`) accepted by TV1's PUT /api/v1/devices/{id}/policy.
 */
export function serializePolicyForContract(policy: PolicyDocument): Record<string, unknown> {
  const categoryDaily: Record<string, number> = {};
  const allowedCategories: AppCategory[] = ['education', 'entertainment', 'games', 'other'];
  for (const cat of allowedCategories) {
    const val = policy.quotas.category_daily_seconds[cat];
    if (typeof val === 'number' && Number.isFinite(val)) {
      categoryDaily[cat] = Math.max(0, Math.min(86400, Math.round(val)));
    }
  }

  const apps = policy.apps.map((app) => {
    const serialized: Record<string, unknown> = {
      app_id: app.app_id,
      executable_name: app.executable_name.trim(),
      category: app.category,
      decision: app.decision,
    };
    const sha = (app.executable_sha256 ?? '').trim();
    if (sha && sha !== ZERO_SHA256 && SHA256_REGEX.test(sha)) {
      serialized.executable_sha256 = sha.toLowerCase();
    }
    return serialized;
  });

  const schedule = policy.schedule.map((slot) => ({
    day_of_week: slot.day_of_week,
    start: slot.start,
    end: slot.end,
  }));

  const restrictedSchedule = (policy.domains.restricted_schedule ?? []).map((slot) => ({
    day_of_week: slot.day_of_week,
    start: slot.start,
    end: slot.end,
  }));

  const categoryRules = (policy.domains.category_rules ?? []).map((rule) => ({
    category: rule.category,
    decision: rule.decision,
    domains: dedupStrings(rule.domains?.length
      ? rule.domains
      : DOMAIN_CATALOG.filter((entry) => entry.category === rule.category).map((entry) => entry.domain)),
  }));

  return {
    timezone: policy.timezone,
    idle_threshold_seconds: Math.max(0, Math.min(86400, Math.round(policy.idle_threshold_seconds))),
    manual_lock: Boolean(policy.manual_lock),
    schedule,
    quotas: {
      total_daily_seconds: Math.max(0, Math.min(86400, Math.round(policy.quotas.total_daily_seconds))),
      weekend_daily_seconds: Math.max(0, Math.min(86400, Math.round(policy.quotas.weekend_daily_seconds ?? policy.quotas.total_daily_seconds))),
      category_daily_seconds: categoryDaily,
    },
    apps,
    domains: {
      mode: policy.domains.mode,
      hard_block: dedupStrings(policy.domains.hard_block ?? []),
      explicit_allow: dedupStrings(policy.domains.explicit_allow ?? []),
      restricted_schedule: restrictedSchedule,
      safesearch_enabled: Boolean(policy.domains.safesearch_enabled),
      category_rules: categoryRules,
    },
  };
}

export function formatApiErrorDetail(
  status: number,
  path: string,
  parsed: unknown,
): { code: string; message: string; requestId: string } {
  const envelope = parsed as Partial<ApiErrorEnvelope> | null;
  if (envelope?.error) {
    return {
      code: envelope.error.code,
      message: envelope.error.message,
      requestId: envelope.error.request_id,
    };
  }

  const record = parsed as Record<string, unknown> | null;
  if (record && 'detail' in record) {
    const detail = record.detail;
    if (typeof detail === 'string') {
      return {
        code: detail,
        message: ERROR_MESSAGES_VI[detail] ?? `Lỗi máy chủ (${detail}) tại ${path}.`,
        requestId: 'api',
      };
    }
    if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
      const obj = detail as Record<string, unknown>;
      const code = typeof obj.code === 'string' ? obj.code : `HTTP_${status}`;
      if (code === 'VERSION_CONFLICT' && typeof obj.current_version === 'number') {
        return {
          code,
          message: `Phiên bản chính sách trên máy chủ đã tăng lên v${obj.current_version}. Hãy tải lại bản mới nhất trước khi lưu.`,
          requestId: 'api',
        };
      }
      if (code === 'QUOTA_EXCEEDED' && typeof obj.remaining_seconds === 'number') {
        return {
          code,
          message: `Thời lượng xin thêm vượt quá hạn mức còn lại (${Math.floor(obj.remaining_seconds / 60)} phút).`,
          requestId: 'api',
        };
      }
      return {
        code,
        message: ERROR_MESSAGES_VI[code] ?? `Server trả lỗi ${code} (${status}).`,
        requestId: 'api',
      };
    }
    if (Array.isArray(detail)) {
      const first = detail[0] as Record<string, unknown> | undefined;
      const msg = typeof first?.msg === 'string' ? first.msg : 'Dữ liệu gửi lên không hợp lệ.';
      return {
        code: 'VALIDATION_ERROR',
        message: `Dữ liệu không hợp lệ: ${msg}`,
        requestId: 'api',
      };
    }
  }

  return {
    code: `HTTP_${status}`,
    message: `Server trả lỗi HTTP ${status} tại ${path}.`,
    requestId: 'api',
  };
}

interface RawServerPolicySnapshot {
  schema_version: 1;
  device_id: string;
  policy_version: number;
  issued_at: string;
  integrity_tag?: string;
  signature?: PolicySignature;
  policy: {
    timezone: string;
    idle_threshold_seconds: number;
    manual_lock: boolean;
    schedule: ScheduleSlot[];
    quotas: {
      total_daily_seconds: number;
      weekend_daily_seconds?: number;
      category_daily_seconds?: Partial<Record<AppCategory, number>>;
    };
    apps: Array<{
      app_id: string;
      display_name?: string;
      executable_name: string;
      executable_sha256?: string;
      category: AppCategory;
      decision: 'allow' | 'block';
    }>;
    domains: {
      mode: 'blocklist' | 'allowlist';
      hard_block?: string[];
      explicit_allow?: string[];
      protected_allowlist?: string[];
      restricted_schedule?: ScheduleSlot[];
      category_rules?: Array<{
        category: WebCategory;
        decision: RuleDecision;
        domains?: string[];
      }>;
      safesearch_enabled?: boolean;
      safesearch_verified_by_dns?: boolean;
    };
  };
}

function adaptServerPolicySnapshot(raw: RawServerPolicySnapshot): PolicySnapshotResponse {
  const sig = raw.signature;
  const integrityTag =
    raw.integrity_tag ??
    (sig ? `${sig.algorithm}:${sig.key_id}:${sig.value.slice(0, 12)}…` : 'unsigned');

  const rawCategories = raw.policy.domains.category_rules ?? [];
  // Missing categories are not saved rules. Suggestions belong in the editor.
  const categoryRules = rawCategories.map((rule) => ({ ...rule, domains: rule.domains ?? [] }));

  return {
    schema_version: 1,
    device_id: raw.device_id,
    policy_version: raw.policy_version,
    issued_at: raw.issued_at,
    integrity_tag: integrityTag,
    signature: sig,
    policy: {
      timezone: raw.policy.timezone,
      idle_threshold_seconds: raw.policy.idle_threshold_seconds,
      manual_lock: raw.policy.manual_lock,
      schedule: raw.policy.schedule ?? [],
      quotas: {
        total_daily_seconds: raw.policy.quotas.total_daily_seconds,
        weekend_daily_seconds:
          raw.policy.quotas.weekend_daily_seconds ?? raw.policy.quotas.total_daily_seconds,
        category_daily_seconds: { ...raw.policy.quotas.category_daily_seconds },
      },
      apps: (raw.policy.apps ?? []).map((app) => ({
        app_id: app.app_id,
        display_name: app.display_name ?? app.executable_name,
        executable_name: app.executable_name,
        executable_sha256: app.executable_sha256 ?? '',
        category: app.category,
        decision: app.decision,
      })),
      domains: {
        mode: raw.policy.domains.mode,
        hard_block: raw.policy.domains.hard_block ?? [],
        explicit_allow: raw.policy.domains.explicit_allow ?? [],
        protected_allowlist: raw.policy.domains.protected_allowlist ?? PROTECTED_DOMAINS,
        restricted_schedule: raw.policy.domains.restricted_schedule ?? [],
        category_rules: categoryRules,
        safesearch_enabled: raw.policy.domains.safesearch_enabled ?? false,
        safesearch_verified_by_dns: raw.policy.domains.safesearch_verified_by_dns ?? false,
      },
    },
  };
}

/**
 * Real HTTP client targeting TV1's FastAPI endpoints under /api/v1 (same-origin).
 * Sends cookies via credentials: 'include' and attaches X-CSRF-Token on mutations.
 */
export class HttpOgkClient implements OgkClient {
  readonly mode: ApiMode = 'api';
  private csrfToken: string | null = null;

  setCsrfToken(token: string | null): void {
    this.csrfToken = token;
  }

  private resolveCsrfToken(): string | null {
    return this.csrfToken ?? readBrowserCookie('ogk_csrf');
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const method = (init.method ?? 'GET').toUpperCase();
    const headers = new Headers(init.headers);
    if (!headers.has('Accept')) {
      headers.set('Accept', 'application/json');
    }
    if (init.body && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
      const csrf = this.resolveCsrfToken();
      if (csrf) {
        headers.set('X-CSRF-Token', csrf);
      }
    }

    let response: Response;
    try {
      response = await fetch(`/api/v1${path}`, {
        ...init,
        method,
        headers,
        credentials: 'include',
      });
    } catch {
      throw new OgkApiError(
        0,
        'NETWORK_ERROR',
        'Không kết nối được tới OGK-Server (/api/v1). Kiểm tra mạng hoặc backend TV1.',
      );
    }

    const headerCsrf = response.headers.get('X-CSRF-Token');
    if (headerCsrf) {
      this.setCsrfToken(headerCsrf);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    const text = await response.text();
    let parsed: unknown = null;
    try {
      parsed = text ? JSON.parse(text) : null;
    } catch {
      parsed = null;
    }

    if (!response.ok) {
      const errInfo = formatApiErrorDetail(response.status, path, parsed);
      throw new OgkApiError(response.status, errInfo.code, errInfo.message, errInfo.requestId);
    }

    return parsed as T;
  }

  private normalizeAuthUser(raw: {
    id: string;
    email: string;
    role: UserRole;
    child_id?: string | null;
    display_name?: string;
    csrf_token?: string;
  }): AuthUser {
    const csrf = raw.csrf_token ?? this.resolveCsrfToken() ?? '';
    if (csrf) {
      this.setCsrfToken(csrf);
    }
    const fallbackName = raw.email.includes('@') ? raw.email.split('@')[0] : raw.email;
    return {
      id: raw.id,
      email: raw.email,
      display_name: raw.display_name ?? fallbackName,
      role: raw.role,
      child_id: raw.child_id ?? null,
      csrf_token: csrf,
    };
  }

  async getMe(): Promise<AuthUser | null> {
    try {
      const raw = await this.request<{
        id: string;
        email: string;
        role: UserRole;
        child_id?: string | null;
        display_name?: string;
        csrf_token?: string;
      }>('/auth/me');
      return this.normalizeAuthUser(raw);
    } catch (err) {
      if (err instanceof OgkApiError && err.status === 401) {
        return null;
      }
      throw err;
    }
  }

  async login(email: string, password: string): Promise<AuthUser> {
    const raw = await this.request<{
      id: string;
      email: string;
      role: UserRole;
      child_id?: string | null;
      display_name?: string;
      csrf_token?: string;
    }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    return this.normalizeAuthUser(raw);
  }

  async logout(): Promise<void> {
    await this.request<void>('/auth/logout', { method: 'POST' });
    this.setCsrfToken(null);
  }

  async listChildren(): Promise<ChildProfile[]> {
    const raw = await this.request<
      Array<{
        id: string;
        display_name: string;
        age_band?: string | null;
        timezone: string;
        consent_acknowledged_at?: string | null;
        explanation_version?: string;
      }>
    >('/auth/children');
    return raw.map((item) => {
      const band =
        item.age_band === '6-8' || item.age_band === '9-11' || item.age_band === '12-14'
          ? item.age_band
          : '9-11';
      return {
        id: item.id,
        display_name: item.display_name,
        age_band: band,
        timezone: item.timezone,
        consent_acknowledged_at: item.consent_acknowledged_at ?? null,
        explanation_version: item.explanation_version ?? '1.0',
      };
    });
  }

  async createChild(input: {
    display_name: string;
    age_band: '6-8' | '9-11' | '12-14';
    timezone: string;
  }): Promise<ChildProfile> {
    return this.request<ChildProfile>('/children', {
      method: 'POST',
      body: JSON.stringify(input),
    });
  }

  async updateChild(
    childId: string,
    patch: Partial<
      Pick<ChildProfile, 'display_name' | 'age_band' | 'timezone' | 'consent_acknowledged_at'>
    >,
  ): Promise<ChildProfile> {
    return this.request<ChildProfile>(`/children/${childId}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    });
  }

  async listDevices(): Promise<DeviceInfo[]> {
    const raw = await this.request<
      Array<{
        id: string;
        child_id: string;
        name: string;
        last_seen_at: string | null;
        revoked?: boolean;
        revoked_at?: string | null;
        windows_sid?: string | null;
        server_policy_version?: number;
        applied_policy_version?: number | null;
        manual_lock?: boolean;
        clock_suspect?: boolean;
        remaining_seconds_today?: number | null;
        daily_remaining_seconds?: number | null;
        daily_quota_seconds_today?: number | null;
        extra_time_seconds_today?: number;
        used_seconds_today?: number;
        remaining_limit_source?: RemainingLimitSource | null;
      }>
    >('/devices');
    const nowMs = Date.now();
    return raw.map((dev) => {
      const isRevoked = Boolean(dev.revoked || dev.revoked_at);
      const lastSeenMs = dev.last_seen_at ? Date.parse(dev.last_seen_at) : Number.NaN;
      const isOnline =
        !isRevoked && !Number.isNaN(lastSeenMs) && nowMs - lastSeenMs <= HEARTBEAT_ONLINE_THRESHOLD_MS;
      return {
        id: dev.id,
        child_id: dev.child_id,
        name: dev.name,
        windows_sid: dev.windows_sid ?? null,
        connectivity: isOnline ? 'online' : 'offline',
        last_seen_at: dev.last_seen_at ?? '',
        server_policy_version: dev.server_policy_version ?? 0,
        applied_policy_version: dev.applied_policy_version ?? null,
        policy_integrity_status:
          dev.server_policy_version && dev.applied_policy_version === dev.server_policy_version
            ? 'verified'
            : 'pending',
        revoked_at: isRevoked ? (dev.revoked_at ?? dev.last_seen_at ?? new Date().toISOString()) : null,
        remaining_seconds_today:
          typeof dev.remaining_seconds_today === 'number'
            ? Math.max(0, dev.remaining_seconds_today)
            : null,
        daily_remaining_seconds:
          typeof dev.daily_remaining_seconds === 'number'
            ? Math.max(0, dev.daily_remaining_seconds)
            : null,
        daily_quota_seconds_today:
          typeof dev.daily_quota_seconds_today === 'number'
            ? Math.max(0, dev.daily_quota_seconds_today)
            : null,
        extra_time_seconds_today:
          typeof dev.extra_time_seconds_today === 'number'
            ? Math.max(0, dev.extra_time_seconds_today)
            : 0,
        used_seconds_today:
          typeof dev.used_seconds_today === 'number' ? Math.max(0, dev.used_seconds_today) : 0,
        remaining_limit_source: dev.remaining_limit_source ?? null,
        manual_lock: Boolean(dev.manual_lock),
        clock_suspect: Boolean(dev.clock_suspect),
      };
    });
  }

  async createEnrollmentCode(childId: string, deviceName: string): Promise<EnrollmentCodeResponse> {
    // TV1's EnrollmentCodeRequest uses extra="forbid" and accepts ONLY { child_id }.
    const res = await this.request<{ code: string; expires_at: string }>('/enrollment-codes', {
      method: 'POST',
      body: JSON.stringify({ child_id: childId }),
    });
    return {
      code: res.code,
      expires_at: res.expires_at,
      child_id: childId,
      device_name: deviceName.trim() || 'Thiết bị Windows mới',
    };
  }

  revokeDevice(deviceId: string): Promise<void> {
    return this.request<void>(`/devices/${deviceId}/revoke`, { method: 'POST' });
  }

  async getPolicy(deviceId: string): Promise<PolicySnapshotResponse> {
    const raw = await this.request<RawServerPolicySnapshot>(`/devices/${deviceId}/policy`);
    return adaptServerPolicySnapshot(raw);
  }

  async updatePolicy(
    deviceId: string,
    expectedVersion: number,
    policy: PolicyDocument,
  ): Promise<PolicySnapshotResponse> {
    const contractPolicy = serializePolicyForContract(policy);
    const raw = await this.request<RawServerPolicySnapshot>(`/devices/${deviceId}/policy`, {
      method: 'PUT',
      headers: { 'If-Match': `"${expectedVersion}"` },
      body: JSON.stringify({ expected_version: expectedVersion, policy: contractPolicy }),
    });
    return adaptServerPolicySnapshot(raw);
  }

  async listRequests(): Promise<ChildRequestItem[]> {
    const raw = await this.request<Array<Partial<ChildRequestItem>>>('/requests');
    return raw.map((item) => ({
      request_id: item.request_id ?? '',
      device_id: item.device_id ?? '',
      child_name: item.child_name ?? 'Hồ sơ trẻ',
      request_type: item.request_type ?? 'time_extension',
      created_at: item.created_at ?? '',
      reason: item.reason ?? '',
      status: item.status ?? 'pending',
      decided_by: item.decided_by ?? null,
      decided_at: item.decided_at ?? null,
      payload: item.payload ?? {},
      grant_preview: item.grant_preview,
    }));
  }

  async decideRequest(
    requestId: string,
    decision: 'approved' | 'rejected',
  ): Promise<ChildRequestItem> {
    const raw = await this.request<
      Partial<ChildRequestItem> & {
        grant?: { grant_id: string; valid_until: string; scope: Record<string, unknown> } | null;
      }
    >(`/requests/${requestId}/decision`, {
      method: 'POST',
      body: JSON.stringify({ decision }),
    });
    return {
      request_id: raw.request_id ?? requestId,
      device_id: raw.device_id ?? '',
      child_name: raw.child_name ?? 'Hồ sơ trẻ',
      request_type: raw.request_type ?? 'time_extension',
      created_at: raw.created_at ?? '',
      reason: raw.reason ?? '',
      status: raw.status ?? decision,
      decided_by: raw.decided_by ?? null,
      decided_at: raw.decided_at ?? null,
      payload: raw.payload ?? {},
      grant_preview: raw.grant
        ? {
            scope: JSON.stringify(raw.grant.scope),
            valid_until: raw.grant.valid_until,
          }
        : raw.grant_preview,
    };
  }

  async listCommands(deviceId: string): Promise<CommandItem[]> {
    const raw = await this.request<
      Array<{
        command_id: string;
        device_id?: string;
        command_type: CommandType;
        issued_at: string;
        expires_at: string;
        observed_at?: string | null;
        status: CommandStatus;
        result_code?: string | null;
        payload?: Record<string, unknown>;
      }>
    >(`/devices/${deviceId}/commands`);
    return raw.map((cmd) => ({
      command_id: cmd.command_id,
      device_id: cmd.device_id ?? deviceId,
      command_type: cmd.command_type,
      issued_at: cmd.issued_at,
      expires_at: cmd.expires_at,
      observed_at: cmd.observed_at ?? null,
      status: cmd.status,
      result_code: cmd.result_code ?? null,
      payload: cmd.payload ?? {},
    }));
  }

  async issueCommand(deviceId: string, commandType: CommandType): Promise<CommandItem> {
    const commandId = makeUuid();
    const expiresAt = new Date(Date.now() + 5 * 60 * 1000).toISOString();
    const payload: Record<string, unknown> =
      commandType === 'TEMPORARY_TIME_EXEMPTION'
        ? { grant_id: makeUuid(), duration_seconds: 900, scope: 'time_limits' }
        : commandType === 'EXEMPT_UNTIL_LOCAL_DAY_END'
          ? { grant_id: makeUuid(), scope: 'time_limits' }
          : {};

    const raw = await this.request<{
      command_id: string;
      device_id?: string;
      command_type: CommandType;
      issued_at: string;
      expires_at: string;
      observed_at?: string | null;
      status: CommandStatus;
      result_code?: string | null;
      payload?: Record<string, unknown>;
    }>(`/devices/${deviceId}/commands`, {
      method: 'POST',
      body: JSON.stringify({
        command_id: commandId,
        command_type: commandType,
        expires_at: expiresAt,
        payload,
        dedup_key: commandId,
      }),
    });
    return {
      command_id: raw.command_id,
      device_id: raw.device_id ?? deviceId,
      command_type: raw.command_type,
      issued_at: raw.issued_at,
      expires_at: raw.expires_at,
      observed_at: raw.observed_at ?? null,
      status: raw.status,
      result_code: raw.result_code ?? null,
      payload: raw.payload ?? payload,
    };
  }

  async getReport(deviceId: string, period: 'daily' | 'weekly', timezone = 'Asia/Ho_Chi_Minh'): Promise<ReportSummary> {
    const query =
      period === 'weekly'
        ? `device_id=${encodeURIComponent(deviceId)}&week_start=${encodeURIComponent(getLocalMondayIso(timezone))}`
        : `device_id=${encodeURIComponent(deviceId)}&date=${encodeURIComponent(getLocalDateIso(timezone))}`;

    const raw = await this.request<{
      device_id: string;
      period?: 'daily' | 'weekly';
      start_date?: string;
      end_date?: string;
      machine_total_seconds?: number;
      measured_total_seconds?: number;
      estimated_degraded_seconds?: number;
      top_10_apps?: Array<{ app: string; category?: string; seconds: number }>;
      category_breakdown?: Array<{ category: string; seconds: number }>;
      top_10_domains?: Array<{ domain: string; count: number; allowed_count?: number; blocked_count?: number }>;
      top_apps?: TopUsageItem[];
      top_domains?: TopUsageItem[];
      block_counts?: {
        total: number;
        app: number;
        domain: number;
        top_apps?: Array<{ app_id: string; count: number }>;
      };
      request_summary?: { total: number; pending: number; approved: number; rejected: number };
      missing_telemetry?: boolean;
      gaps?: Array<{ observed_at: string; reason_code: string }>;
      weekly_bars?: ReportSummary['weekly_bars'];
      remaining_seconds_today?: number | null;
      daily_remaining_seconds?: number | null;
      daily_quota_seconds_today?: number | null;
      extra_time_seconds_today?: number;
      remaining_limit_source?: RemainingLimitSource | null;
    }>(`/reports/${period}?${query}`);

    const totalMeasured = raw.machine_total_seconds ?? raw.measured_total_seconds ?? 0;
    const appBlockMap = new Map<string, number>(
      (raw.block_counts?.top_apps ?? []).map((item) => [item.app_id, item.count]),
    );

    const topApps: TopUsageItem[] = raw.top_10_apps
      ? raw.top_10_apps.map((item) => ({
          name: item.app,
          category: item.category ?? 'other',
          seconds: item.seconds,
          blocked_count: appBlockMap.get(item.app) ?? 0,
        }))
      : (raw.top_apps ?? []);

    const topDomains: TopUsageItem[] = raw.top_10_domains
      ? raw.top_10_domains.map((item) => ({
          name: item.domain,
          category: 'web',
          seconds: 0,
          allowed_count: item.allowed_count ?? Math.max(0, item.count - (item.blocked_count ?? item.count)),
          blocked_count: item.blocked_count ?? item.count,
        }))
      : (raw.top_domains ?? []);

    const dateLabel =
      raw.start_date && raw.end_date
        ? raw.start_date === raw.end_date
          ? `Ngày ${raw.start_date}`
          : `${raw.start_date} – ${raw.end_date}`
        : period === 'daily'
          ? 'Hôm nay'
          : 'Tuần hiện tại';

    const defaultBars: ReportSummary['weekly_bars'] = raw.weekly_bars ?? [
      {
        label: period === 'daily' ? 'Hôm nay' : 'Tuần',
        date: raw.start_date ?? getLocalDateIso(timezone),
        measured_seconds: totalMeasured,
        estimated_degraded_seconds: raw.estimated_degraded_seconds ?? 0,
      },
    ];

    return {
      device_id: raw.device_id ?? deviceId,
      period,
      date_label: dateLabel,
      measured_total_seconds: totalMeasured,
      estimated_degraded_seconds: raw.estimated_degraded_seconds ?? 0,
      telemetry_gaps_count: raw.gaps?.length ?? (raw.missing_telemetry ? 1 : 0),
      blocked_attempts_count: raw.block_counts?.total ?? 0,
      requests_count: raw.request_summary?.total ?? 0,
      weekly_bars: defaultBars,
      top_apps: topApps,
      top_domains: topDomains,
      category_breakdown: raw.category_breakdown ?? [],
      remaining_seconds_today:
        typeof raw.remaining_seconds_today === 'number'
          ? Math.max(0, raw.remaining_seconds_today)
          : undefined,
      daily_remaining_seconds:
        typeof raw.daily_remaining_seconds === 'number'
          ? Math.max(0, raw.daily_remaining_seconds)
          : undefined,
      daily_quota_seconds_today:
        typeof raw.daily_quota_seconds_today === 'number'
          ? Math.max(0, raw.daily_quota_seconds_today)
          : undefined,
      extra_time_seconds_today:
        typeof raw.extra_time_seconds_today === 'number'
          ? Math.max(0, raw.extra_time_seconds_today)
          : undefined,
      remaining_limit_source: raw.remaining_limit_source ?? undefined,
    };
  }

  async listAuditLogs(): Promise<AuditLogItem[]> {
    const raw = await this.request<
      | AuditLogItem[]
      | {
          items: Array<{
            id: string;
            actor_user_id?: string | null;
            actor_label?: string;
            ip_address?: string | null;
            actor_ip?: string | null;
            action: string;
            resource_type: string;
            resource_id?: string;
            before?: unknown;
            after?: unknown;
            before_summary?: string;
            after_summary?: string;
            created_at: string;
          }>;
        }
    >('/audit');

    const rows = Array.isArray(raw) ? raw : (raw?.items ?? []);
    return rows.map((row) => {
      if ('before_summary' in row && typeof row.before_summary === 'string') {
        return row as AuditLogItem;
      }
      const serverRow = row as {
        id: string;
        actor_user_id?: string | null;
        actor_label?: string;
        ip_address?: string | null;
        actor_ip?: string | null;
        action: string;
        resource_type: string;
        before?: unknown;
        after?: unknown;
        created_at: string;
      };
      return {
        id: serverRow.id,
        actor_label: serverRow.actor_label ?? serverRow.actor_user_id ?? 'Hệ thống',
        actor_ip: serverRow.ip_address ?? serverRow.actor_ip ?? '—',
        action: serverRow.action,
        resource_type: serverRow.resource_type,
        before_summary: formatJsonSummary(serverRow.before),
        after_summary: formatJsonSummary(serverRow.after),
        created_at: serverRow.created_at,
      };
    });
  }

  async getDeleteAllStatus(
    childId: string,
    context?: { commands?: CommandItem[]; hasDevices?: boolean },
  ): Promise<DeleteAllStatus> {
    try {
      const raw = await this.request<{
        items?: Array<{ resource_id?: string; created_at: string; after?: unknown }>;
      }>('/audit?action=child.delete_all&limit=20');
      const match = (raw.items ?? []).find((entry) => entry.resource_id === childId);
      if (match) {
        const deleteCommands = (context?.commands ?? []).filter(
          (cmd) => cmd.command_type === 'DELETE_ALL_DATA',
        );
        const latestDelete = deleteCommands[0];
        if (context?.hasDevices === false || latestDelete?.status === 'executed') {
          return {
            status: 'completed',
            requested_at: match.created_at,
            server_purged: true,
            agent_cache_purged: true,
            message:
              context?.hasDevices === false
                ? 'Hoàn tất: đã xóa toàn bộ dữ liệu trên Server (trẻ chưa có thiết bị ghép).'
                : 'Hoàn tất: đã xóa dữ liệu trên Server và Agent đã xác nhận xóa cache cục bộ (DELETE_ALL_DATA executed).',
          };
        }
        return {
          status: 'server_deleted_pending_agent',
          requested_at: match.created_at,
          server_purged: true,
          agent_cache_purged: false,
          message:
            'Đã ghi nhận xóa dữ liệu trên Server; đang chờ Agent xác nhận lệnh DELETE_ALL_DATA.',
        };
      }
    } catch {
      // Non-fatal: fall through to idle status if audit filter is unavailable.
    }
    return {
      status: 'idle',
      requested_at: null,
      server_purged: false,
      agent_cache_purged: false,
      message: 'Chưa có yêu cầu xóa dữ liệu.',
    };
  }

  async requestDeleteAllChildData(childId: string): Promise<DeleteAllStatus> {
    const res = await this.request<{
      child_id: string;
      status: string;
      agent_cache_status: 'pending' | 'no_devices' | string;
      command_ids: string[];
      deleted_at: string;
    }>(`/children/${childId}/delete-all`, {
      method: 'POST',
    });

    const noDevices = res.agent_cache_status === 'no_devices';
    return {
      status: noDevices ? 'completed' : 'server_deleted_pending_agent',
      requested_at: res.deleted_at,
      server_purged: true,
      agent_cache_purged: noDevices,
      message: noDevices
        ? 'Đã xóa toàn bộ dữ liệu trên Server (trẻ chưa có thiết bị ghép nên không cần lệnh xóa Agent).'
        : `Đã xóa toàn bộ dữ liệu trên Server và đưa ${res.command_ids.length} lệnh DELETE_ALL_DATA vào hàng đợi cho Agent.`,
    };
  }
}

/**
 * Isolated Demo / Fixture Adapter per PHAN_CONG.md:
 * Explicitly labeled on UI, enforces ownership/versioning/atomic transitions/expiry locally
 * while awaiting TV1 backend A03–A10.
 */
export class DemoOgkClient implements OgkClient {
  readonly mode: ApiMode = 'demo';
  private state: DemoStoreState;

  constructor(options?: { startAuthenticated?: boolean }) {
    this.state = createInitialDemoState(options?.startAuthenticated ?? false);
  }

  setCsrfToken(_token: string | null): void {
    // Managed internally in demo store.
  }

  private guardNetwork(): void {
    if (this.state.simulateNetworkError) {
      throw new OgkApiError(
        503,
        'NETWORK_UNAVAILABLE',
        'Mô phỏng lỗi mạng / Server không phản hồi (Demo Test Mode).',
      );
    }
  }

  private requireParentMutation(): AuthUser {
    if (!this.state.currentUser) {
      throw new OgkApiError(401, 'UNAUTHORIZED', 'Phiên đăng nhập đã hết hạn.');
    }
    if (this.state.currentUser.role === 'child-view') {
      throw new OgkApiError(
        403,
        'FORBIDDEN_CHILD_VIEW',
        'Tài khoản child-view chỉ được xem minh bạch, không có quyền thay đổi cấu hình.',
      );
    }
    return this.state.currentUser;
  }

  private recordAudit(
    actor: AuthUser,
    action: string,
    resourceType: string,
    beforeSummary: string,
    afterSummary: string,
  ): void {
    this.state.auditLogs.unshift({
      id: `aud-${makeUuid().slice(0, 8)}`,
      actor_label: actor.display_name,
      actor_ip: '127.0.0.1',
      action,
      resource_type: resourceType,
      before_summary: beforeSummary,
      after_summary: afterSummary,
      created_at: new Date().toISOString(),
    });
  }

  setDemoNetworkError(enabled: boolean): void {
    this.state.simulateNetworkError = enabled;
  }

  getDemoNetworkError(): boolean {
    return this.state.simulateNetworkError;
  }

  async getMe(): Promise<AuthUser | null> {
    this.guardNetwork();
    return this.state.currentUser ? { ...this.state.currentUser } : null;
  }

  async login(email: string, password: string): Promise<AuthUser> {
    this.guardNetwork();
    if (this.state.lockedUntilMs && Date.now() < this.state.lockedUntilMs) {
      throw new OgkApiError(
        429,
        'ACCOUNT_LOCKED',
        'Tài khoản tạm khóa 15 phút do nhập sai mật khẩu 5 lần (F5.1).',
      );
    }
    if (!email.includes('@') || password.length < 10) {
      this.state.failedLoginAttempts += 1;
      if (this.state.failedLoginAttempts >= 5) {
        this.state.lockedUntilMs = Date.now() + 15 * 60 * 1000;
      }
      throw new OgkApiError(
        401,
        'INVALID_CREDENTIALS',
        'Email hoặc mật khẩu không hợp lệ (mật khẩu yêu cầu tối thiểu 10 ký tự).',
      );
    }
    this.state.failedLoginAttempts = 0;
    this.state.lockedUntilMs = null;
    const isChild = email.toLowerCase().includes('tre') || email.toLowerCase().includes('child');
    this.state.currentUser = isChild
      ? { ...DEMO_CHILD_VIEW_USER }
      : {
          id: '00000000-0000-4000-8000-000000000001',
          email,
          display_name: 'Phụ huynh (Demo)',
          role: 'parent',
          csrf_token: 'demo-csrf-token-ogk-v1',
        };
    return { ...this.state.currentUser };
  }

  async logout(): Promise<void> {
    this.guardNetwork();
    this.state.currentUser = null;
  }

  async switchDemoRole(role: UserRole): Promise<AuthUser> {
    this.guardNetwork();
    if (role === 'child-view') {
      this.state.currentUser = { ...DEMO_CHILD_VIEW_USER };
    } else {
      this.state.currentUser = {
        id: '00000000-0000-4000-8000-000000000001',
        email: 'phuhuynh.demo@ogk.local',
        display_name: role === 'admin' ? 'Quản trị gia đình (Demo)' : 'Phụ huynh (Demo)',
        role,
        csrf_token: 'demo-csrf-token-ogk-v1',
      };
    }
    return { ...this.state.currentUser };
  }

  async listChildren(): Promise<ChildProfile[]> {
    this.guardNetwork();
    return structuredClone(this.state.children);
  }

  async createChild(input: {
    display_name: string;
    age_band: '6-8' | '9-11' | '12-14';
    timezone: string;
  }): Promise<ChildProfile> {
    this.guardNetwork();
    const actor = this.requireParentMutation();
    const created: ChildProfile = {
      id: makeUuid(),
      display_name: input.display_name.trim(),
      age_band: input.age_band,
      timezone: input.timezone,
      consent_acknowledged_at: null,
      explanation_version: '1.0',
    };
    this.state.children.push(created);
    this.state.deleteAllByChild[created.id] = {
      status: 'idle',
      requested_at: null,
      server_purged: false,
      agent_cache_purged: false,
      message: 'Chưa có yêu cầu xóa dữ liệu.',
    };
    this.recordAudit(actor, 'CHILD_CREATED', 'child', 'none', created.display_name);
    return structuredClone(created);
  }

  async updateChild(
    childId: string,
    patch: Partial<Pick<ChildProfile, 'display_name' | 'age_band' | 'timezone' | 'consent_acknowledged_at'>>,
  ): Promise<ChildProfile> {
    this.guardNetwork();
    const actor = this.requireParentMutation();
    const target = this.state.children.find((c) => c.id === childId);
    if (!target) {
      throw new OgkApiError(404, 'CHILD_NOT_FOUND', 'Không tìm thấy hồ sơ trẻ.');
    }
    const before = `${target.display_name}, band=${target.age_band}`;
    Object.assign(target, patch);
    const after = `${target.display_name}, band=${target.age_band}`;
    this.recordAudit(actor, 'CHILD_UPDATED', 'child', before, after);
    return structuredClone(target);
  }

  async listDevices(): Promise<DeviceInfo[]> {
    this.guardNetwork();
    return structuredClone(this.state.devices);
  }

  async createEnrollmentCode(childId: string, deviceName: string): Promise<EnrollmentCodeResponse> {
    this.guardNetwork();
    const actor = this.requireParentMutation();
    const expiresAt = new Date(Date.now() + 10 * 60 * 1000).toISOString();
    const code = makePairingCode();
    this.state.enrollmentCodes.unshift({
      code,
      child_id: childId,
      device_name: deviceName.trim() || 'PC-Trẻ-mới',
      expires_at: expiresAt,
      consumed: false,
    });
    this.recordAudit(actor, 'ENROLLMENT_CODE_CREATED', 'enrollment_code', '—', `device=${deviceName}`);
    return { code, expires_at: expiresAt, child_id: childId, device_name: deviceName };
  }

  simulateDemoExpiryEnrollmentCode(code: string): void {
    const entry = this.state.enrollmentCodes.find((c) => c.code === code);
    if (entry) {
      entry.expires_at = new Date(Date.now() - 60 * 1000).toISOString();
    }
  }

  async claimDemoEnrollmentCode(code: string): Promise<DeviceInfo> {
    this.guardNetwork();
    const entry = this.state.enrollmentCodes.find((c) => c.code === code.trim().toUpperCase());
    if (!entry) {
      throw new OgkApiError(404, 'ENROLLMENT_INVALID', 'Mã ghép không tồn tại.');
    }
    if (entry.consumed) {
      throw new OgkApiError(409, 'ENROLLMENT_CONSUMED', 'Mã ghép chỉ dùng một lần và đã được sử dụng (T02).');
    }
    if (new Date(entry.expires_at).getTime() <= Date.now()) {
      throw new OgkApiError(410, 'ENROLLMENT_EXPIRED', 'Mã ghép đã quá hạn 10 phút và bị từ chối (T02).');
    }
    entry.consumed = true;
    const deviceId = makeUuid();
    const nowIso = new Date().toISOString();
    const newDevice: DeviceInfo = {
      id: deviceId,
      child_id: entry.child_id,
      name: entry.device_name,
      windows_sid: 'S-1-5-21-111-222-333-1099',
      connectivity: 'online',
      last_seen_at: nowIso,
      server_policy_version: 1,
      applied_policy_version: 1,
      policy_integrity_status: 'verified',
      revoked_at: null,
      remaining_seconds_today: 7200,
      manual_lock: false,
      clock_suspect: false,
    };
    this.state.devices.push(newDevice);
    const basePolicy = structuredClone(this.state.policies[Object.keys(this.state.policies)[0]]);
    basePolicy.device_id = deviceId;
    basePolicy.policy_version = 1;
    basePolicy.issued_at = nowIso;
    basePolicy.integrity_tag = `hmac-sha256:demo-v1-${deviceId.slice(0, 8)}`;
    this.state.policies[deviceId] = basePolicy;
    this.state.reports[deviceId] = {
      device_id: deviceId,
      period: 'weekly',
      date_label: 'Tuần hiện tại (Thiết bị mới)',
      measured_total_seconds: 0,
      estimated_degraded_seconds: 0,
      telemetry_gaps_count: 0,
      blocked_attempts_count: 0,
      requests_count: 0,
      weekly_bars: [
        { label: 'T2', date: '2026-11-23', measured_seconds: 0, estimated_degraded_seconds: 0 },
        { label: 'T3', date: '2026-11-24', measured_seconds: 0, estimated_degraded_seconds: 0 },
        { label: 'T4', date: '2026-11-25', measured_seconds: 0, estimated_degraded_seconds: 0 },
        { label: 'T5', date: '2026-11-26', measured_seconds: 0, estimated_degraded_seconds: 0 },
        { label: 'T6', date: '2026-11-27', measured_seconds: 0, estimated_degraded_seconds: 0 },
        { label: 'T7', date: '2026-11-28', measured_seconds: 0, estimated_degraded_seconds: 0 },
        { label: 'CN', date: '2026-11-29', measured_seconds: 0, estimated_degraded_seconds: 0 },
      ],
      top_apps: [],
      top_domains: [],
    };
    return structuredClone(newDevice);
  }

  async revokeDevice(deviceId: string): Promise<void> {
    this.guardNetwork();
    const actor = this.requireParentMutation();
    const device = this.state.devices.find((d) => d.id === deviceId);
    if (!device) {
      throw new OgkApiError(404, 'DEVICE_NOT_FOUND', 'Không tìm thấy thiết bị.');
    }
    device.revoked_at = new Date().toISOString();
    device.connectivity = 'offline';
    this.recordAudit(actor, 'DEVICE_REVOKED', 'device', `name=${device.name}, active`, 'revoked=true');
  }

  async getPolicy(deviceId: string): Promise<PolicySnapshotResponse> {
    this.guardNetwork();
    const snap = this.state.policies[deviceId];
    if (!snap) {
      throw new OgkApiError(404, 'POLICY_NOT_FOUND', 'Không tìm thấy policy thiết bị.');
    }
    return structuredClone(snap);
  }

  simulateDemoServerVersionBump(deviceId: string): void {
    const snap = this.state.policies[deviceId];
    if (snap) {
      snap.policy_version += 1;
      snap.issued_at = new Date().toISOString();
      snap.integrity_tag = `hmac-sha256:demo-v${snap.policy_version}-${deviceId.slice(0, 8)}`;
      const dev = this.state.devices.find((d) => d.id === deviceId);
      if (dev) {
        dev.server_policy_version = snap.policy_version;
      }
    }
  }

  async updatePolicy(
    deviceId: string,
    expectedVersion: number,
    policy: PolicyDocument,
  ): Promise<PolicySnapshotResponse> {
    this.guardNetwork();
    const actor = this.requireParentMutation();
    const current = this.state.policies[deviceId];
    if (!current) {
      throw new OgkApiError(404, 'POLICY_NOT_FOUND', 'Không tìm thấy policy thiết bị.');
    }
    if (current.policy_version !== expectedVersion) {
      throw new OgkApiError(
        409,
        'VERSION_CONFLICT',
        `Phiên bản chính sách trên máy chủ đã tăng lên v${current.policy_version} (bản bạn đang sửa là v${expectedVersion}). Hãy tải lại bản mới nhất trước khi lưu.`,
      );
    }

    const nextVersion = current.policy_version + 1;
    const nextSnapshot: PolicySnapshotResponse = {
      schema_version: 1,
      device_id: deviceId,
      policy_version: nextVersion,
      issued_at: new Date().toISOString(),
      integrity_tag: `hmac-sha256:demo-v${nextVersion}-${deviceId.slice(0, 8)}`,
      policy: structuredClone(policy),
    };

    const beforeTotal = current.policy.quotas.total_daily_seconds;
    this.state.policies[deviceId] = nextSnapshot;
    const dev = this.state.devices.find((d) => d.id === deviceId);
    if (dev) {
      dev.server_policy_version = nextVersion;
      if (dev.connectivity === 'online') {
        dev.applied_policy_version = nextVersion;
        dev.policy_integrity_status = 'verified';
      } else {
        dev.policy_integrity_status = 'pending';
      }
    }
    this.recordAudit(
      actor,
      'POLICY_UPDATED',
      'policy',
      `v${expectedVersion}, quota=${beforeTotal}s`,
      `v${nextVersion}, quota=${policy.quotas.total_daily_seconds}s`,
    );
    return structuredClone(nextSnapshot);
  }

  async listRequests(): Promise<ChildRequestItem[]> {
    this.guardNetwork();
    return structuredClone(this.state.requests);
  }

  async decideRequest(
    requestId: string,
    decision: 'approved' | 'rejected',
  ): Promise<ChildRequestItem> {
    this.guardNetwork();
    const actor = this.requireParentMutation();
    const target = this.state.requests.find((r) => r.request_id === requestId);
    if (!target) {
      throw new OgkApiError(404, 'REQUEST_NOT_FOUND', 'Không tìm thấy yêu cầu.');
    }
    if (target.status !== 'pending') {
      throw new OgkApiError(
        409,
        'REQUEST_ALREADY_DECIDED',
        `Yêu cầu đã ở trạng thái "${target.status}", không thể duyệt lại (T09 atomic transition).`,
      );
    }
    target.status = decision;
    target.decided_by = actor.display_name;
    target.decided_at = new Date().toISOString();

    if (decision === 'approved' && target.request_type === 'time_extension' && target.payload.amount_seconds) {
      const dev = this.state.devices.find((d) => d.id === target.device_id);
      if (dev) {
        if (dev.remaining_seconds_today !== null) dev.remaining_seconds_today += target.payload.amount_seconds;
      }
    }

    this.recordAudit(
      actor,
      decision === 'approved' ? 'REQUEST_APPROVED' : 'REQUEST_REJECTED',
      'request',
      'status=pending',
      `status=${decision} (${target.request_id.slice(0, 8)})`,
    );
    return structuredClone(target);
  }

  async listCommands(deviceId: string): Promise<CommandItem[]> {
    this.guardNetwork();
    return structuredClone(this.state.commands.filter((c) => c.device_id === deviceId));
  }

  async issueCommand(deviceId: string, commandType: CommandType): Promise<CommandItem> {
    this.guardNetwork();
    const actor = this.requireParentMutation();
    const now = new Date();
    const expires = new Date(now.getTime() + 3 * 60 * 1000);
    const cmd: CommandItem = {
      command_id: makeUuid(),
      device_id: deviceId,
      command_type: commandType,
      issued_at: now.toISOString(),
      expires_at: expires.toISOString(),
      observed_at: null,
      status: 'queued',
      result_code: null,
      payload:
        commandType === 'TEMPORARY_TIME_EXEMPTION'
          ? { grant_id: makeUuid(), duration_seconds: 900, scope: 'time_limits' }
          : commandType === 'EXEMPT_UNTIL_LOCAL_DAY_END'
            ? { grant_id: makeUuid(), scope: 'time_limits' }
            : {},
    };
    this.state.commands.unshift(cmd);
    this.recordAudit(actor, 'COMMAND_ISSUED', 'command', '—', `${commandType} -> queued`);
    return structuredClone(cmd);
  }

  async simulateDemoCommandTransition(
    commandId: string,
    targetStatus?: CommandStatus,
  ): Promise<CommandItem> {
    this.guardNetwork();
    const cmd = this.state.commands.find((c) => c.command_id === commandId);
    if (!cmd) {
      throw new OgkApiError(404, 'COMMAND_NOT_FOUND', 'Không tìm thấy lệnh.');
    }
    const nowIso = new Date().toISOString();
    if (targetStatus) {
      cmd.status = targetStatus;
      cmd.observed_at = nowIso;
      cmd.result_code =
        targetStatus === 'executed'
          ? cmd.command_type === 'LOCK_SESSION'
            ? 'SESSION_STATE_CONFIRMED'
            : 'COMMAND_APPLIED'
          : targetStatus === 'expired'
            ? 'EXPIRED_ON_AGENT'
            : targetStatus === 'failed'
              ? 'IPC_UNAVAILABLE'
              : 'DELIVERED_TO_AGENT';
    } else {
      const next = computeNextCommandStatus(cmd.command_type, cmd.status);
      cmd.status = next.status;
      cmd.observed_at = nowIso;
      cmd.result_code = next.result_code;
    }

    if (cmd.status === 'executed') {
      const dev = this.state.devices.find((d) => d.id === cmd.device_id);
      if (dev) {
        if (cmd.command_type === 'LOCK_SESSION') {
          dev.manual_lock = true;
        } else if (cmd.command_type === 'CLEAR_MANUAL_LOCK') {
          dev.manual_lock = false;
        }
      }
    }
    return structuredClone(cmd);
  }

  async getReport(deviceId: string, period: 'daily' | 'weekly'): Promise<ReportSummary> {
    this.guardNetwork();
    const base = this.state.reports[deviceId];
    if (!base) {
      throw new OgkApiError(404, 'REPORT_NOT_FOUND', 'Không có báo cáo cho thiết bị.');
    }
    const copy = structuredClone(base);
    copy.period = period;
    if (period === 'daily') {
      const latest = copy.weekly_bars[3] ?? copy.weekly_bars[0];
      copy.date_label = `Hôm nay (${latest.date})`;
      copy.measured_total_seconds = latest.measured_seconds;
      copy.estimated_degraded_seconds = latest.estimated_degraded_seconds;
    }
    return copy;
  }

  async listAuditLogs(): Promise<AuditLogItem[]> {
    this.guardNetwork();
    return structuredClone(this.state.auditLogs);
  }

  async getDeleteAllStatus(childId: string): Promise<DeleteAllStatus> {
    this.guardNetwork();
    return structuredClone(
      this.state.deleteAllByChild[childId] ?? {
        status: 'idle',
        requested_at: null,
        server_purged: false,
        agent_cache_purged: false,
        message: 'Chưa có yêu cầu xóa dữ liệu.',
      },
    );
  }

  async requestDeleteAllChildData(childId: string): Promise<DeleteAllStatus> {
    this.guardNetwork();
    const actor = this.requireParentMutation();
    const nowIso = new Date().toISOString();
    const nextStatus: DeleteAllStatus = {
      status: 'server_deleted_pending_agent',
      requested_at: nowIso,
      server_purged: true,
      agent_cache_purged: false,
      message: 'Đã xóa lịch sử trên Server; đang chờ Agent xác nhận xóa cache/outbox cục bộ.',
    };
    this.state.deleteAllByChild[childId] = nextStatus;

    for (const dev of this.state.devices.filter((d) => d.child_id === childId)) {
      const rep = this.state.reports[dev.id];
      if (rep) {
        rep.measured_total_seconds = 0;
        rep.estimated_degraded_seconds = 0;
        rep.blocked_attempts_count = 0;
        rep.top_apps = [];
        rep.top_domains = [];
        rep.weekly_bars = rep.weekly_bars.map((b) => ({
          ...b,
          measured_seconds: 0,
          estimated_degraded_seconds: 0,
        }));
      }
    }

    this.recordAudit(
      actor,
      'CHILD_DATA_PURGE_REQUESTED',
      'child_data',
      'retained_90d=active',
      'server_purged=true, agent_cache=pending (không lưu chi tiết dữ liệu đã xóa)',
    );
    return structuredClone(nextStatus);
  }

  async completeDemoAgentPurge(childId: string): Promise<DeleteAllStatus> {
    this.guardNetwork();
    const existing = this.state.deleteAllByChild[childId];
    const completed: DeleteAllStatus = {
      status: 'completed',
      requested_at: existing?.requested_at ?? new Date().toISOString(),
      server_purged: true,
      agent_cache_purged: true,
      message: 'Hoàn tất: đã xóa đồng thời dữ liệu trên Server và cache/outbox của Agent (F3.3 / T23).',
    };
    this.state.deleteAllByChild[childId] = completed;
    return structuredClone(completed);
  }
}

export function createOgkClient(
  mode: ApiMode,
  options?: { startAuthenticated?: boolean },
): OgkClient {
  return mode === 'api' ? new HttpOgkClient() : new DemoOgkClient(options);
}
