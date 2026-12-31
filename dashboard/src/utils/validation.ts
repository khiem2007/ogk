import type {
  DeviceInfo,
  PolicySnapshotResponse,
  RemainingLimitSource,
  ReportSummary,
  ScheduleSlot,
} from '../types/ogk';

export const DAY_LABELS = [
  'Thứ 2',
  'Thứ 3',
  'Thứ 4',
  'Thứ 5',
  'Thứ 6',
  'Thứ 7',
  'Chủ nhật',
] as const;

const TIME_PATTERN = /^(?:[01][0-9]|2[0-3]):(?:00|30)$/;
const END_TIME_PATTERN = /^(?:(?:[01][0-9]|2[0-3]):(?:00|30)|23:59)$/;

export function timeToMinutes(hhmm: string): number {
  const [hoursText, minutesText] = hhmm.split(':');
  return Number(hoursText) * 60 + Number(minutesText);
}

export function minutesToTime(totalMinutes: number): string {
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`;
}

export interface ScheduleValidationResult {
  valid: boolean;
  errors: string[];
}

/**
 * Validate 7x48 half-open schedule slots [start, end) per docs/design/POLICY_RULES.md:
 * - No empty slots (start >= end rejected)
 * - No cross-midnight slots (must split into two frames across days)
 * - No overlapping intervals on the same day
 * - Only 30-minute boundary resolution (00 / 30)
 */
export function validateScheduleSlots(slots: ScheduleSlot[]): ScheduleValidationResult {
  const errors: string[] = [];
  const byDay = new Map<number, ScheduleSlot[]>();

  for (const slot of slots) {
    if (slot.day_of_week < 0 || slot.day_of_week > 6) {
      errors.push(`Thứ không hợp lệ: ${slot.day_of_week}.`);
      continue;
    }
    if (!TIME_PATTERN.test(slot.start) || !END_TIME_PATTERN.test(slot.end)) {
      errors.push(
        `${DAY_LABELS[slot.day_of_week]}: giờ phải đúng bội số 30 phút HH:00 hoặc HH:30 (hoặc kết thúc 23:59) (${slot.start}–${slot.end}).`,
      );
      continue;
    }
    const startMinutes = timeToMinutes(slot.start);
    const endMinutes = timeToMinutes(slot.end);

    if (startMinutes > endMinutes) {
      errors.push(
        `${DAY_LABELS[slot.day_of_week]} (${slot.start}–${slot.end}): Không cho phép khung giờ qua nửa đêm; hãy tách thành 2 khung riêng.`,
      );
      continue;
    }
    if (startMinutes === endMinutes) {
      errors.push(
        `${DAY_LABELS[slot.day_of_week]} (${slot.start}–${slot.end}): Khung giờ rỗng không hợp lệ.`,
      );
      continue;
    }

    const dayList = byDay.get(slot.day_of_week) ?? [];
    dayList.push(slot);
    byDay.set(slot.day_of_week, dayList);
  }

  for (const [day, daySlots] of byDay.entries()) {
    const sorted = [...daySlots].sort(
      (a, b) => timeToMinutes(a.start) - timeToMinutes(b.start),
    );
    for (let i = 1; i < sorted.length; i += 1) {
      const prev = sorted[i - 1];
      const curr = sorted[i];
      if (timeToMinutes(curr.start) < timeToMinutes(prev.end)) {
        errors.push(
          `${DAY_LABELS[day]}: Khung ${prev.start}–${prev.end} bị trùng với ${curr.start}–${curr.end}.`,
        );
      }
    }
  }

  return { valid: errors.length === 0, errors };
}

export function normalizeDomainInput(raw: string): string | null {
  const trimmed = raw.trim().toLowerCase().replace(/\.+$/, '');
  if (!trimmed || trimmed.length > 253) {
    return null;
  }
  const domainRegex =
    /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$/;
  return domainRegex.test(trimmed) ? trimmed : null;
}

export function formatDuration(seconds: number): string {
  const clamped = Math.max(0, Math.floor(seconds));
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  if (hours > 0) {
    return `${hours}g ${minutes}p`;
  }
  return `${minutes}p`;
}

/**
 * Format remaining time with second-level precision in the <= 10 minute warning
 * window so Dashboard matches Tray's HH:MM:SS countdown without rounding < 1m to 0p.
 */
export function formatRemainingTime(seconds: number): string {
  const clamped = Math.max(0, Math.floor(seconds));
  if (clamped === 0) {
    return '0p';
  }
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  const secs = clamped % 60;
  if (hours > 0) {
    return `${hours}g ${minutes}p`;
  }
  if (clamped <= 600 && secs > 0) {
    return minutes > 0 ? `${minutes}p ${String(secs).padStart(2, '0')}s` : `${secs}s`;
  }
  return `${minutes}p`;
}

export function describeRemainingLimitSource(source?: RemainingLimitSource | null): string | null {
  switch (source) {
    case 'manual_lock':
      return 'Đang khóa thủ công';
    case 'outside_schedule':
      return 'Ngoài khung giờ được phép';
    case 'schedule':
      return 'Theo mốc kết thúc khung giờ';
    case 'time_exemption':
      return 'Đang miễn trừ tạm thời';
    case 'category_quota':
      return 'Theo hạn mức nhóm ứng dụng';
    case 'grace':
      return 'Đang trong 60 giây lưu bài';
    case 'daily_quota':
      return 'Theo hạn mức ngày';
    default:
      return null;
  }
}

export interface SyncedRemainingTime {
  remainingSeconds: number | null;
  dailyRemainingSeconds: number | null;
  dailyQuotaSeconds: number | null;
  extraTimeSeconds: number;
  usedSeconds: number;
  limitSource: RemainingLimitSource | null;
}

export function resolveSyncedRemainingTime(
  device: DeviceInfo | null,
  policySnapshot: PolicySnapshotResponse | null,
  dailyReport: ReportSummary | null,
  todayWeekday: number,
): SyncedRemainingTime {
  const quotas = policySnapshot?.policy.quotas;
  const fallbackBaseQuota =
    todayWeekday >= 5
      ? (quotas?.weekend_daily_seconds ?? quotas?.total_daily_seconds ?? null)
      : (quotas?.total_daily_seconds ?? null);

  const usedSeconds =
    dailyReport?.measured_total_seconds ??
    (typeof device?.used_seconds_today === 'number' ? device.used_seconds_today : 0);

  const extraTimeSeconds =
    typeof dailyReport?.extra_time_seconds_today === 'number'
      ? dailyReport.extra_time_seconds_today
      : typeof device?.extra_time_seconds_today === 'number'
        ? device.extra_time_seconds_today
        : 0;

  const dailyQuotaSeconds =
    typeof dailyReport?.daily_quota_seconds_today === 'number'
      ? dailyReport.daily_quota_seconds_today
      : typeof device?.daily_quota_seconds_today === 'number'
        ? device.daily_quota_seconds_today
        : fallbackBaseQuota !== null
          ? fallbackBaseQuota + extraTimeSeconds
          : null;

  const dailyRemainingSeconds =
    typeof dailyReport?.daily_remaining_seconds === 'number'
      ? dailyReport.daily_remaining_seconds
      : typeof device?.daily_remaining_seconds === 'number'
        ? device.daily_remaining_seconds
        : dailyQuotaSeconds !== null
          ? Math.max(0, dailyQuotaSeconds - usedSeconds)
          : null;

  const remainingSeconds =
    typeof dailyReport?.remaining_seconds_today === 'number'
      ? dailyReport.remaining_seconds_today
      : typeof device?.remaining_seconds_today === 'number'
        ? device.remaining_seconds_today
        : dailyRemainingSeconds;

  const limitSource: RemainingLimitSource | null =
    dailyReport?.remaining_limit_source ??
    device?.remaining_limit_source ??
    (device?.manual_lock ? 'manual_lock' : remainingSeconds !== null ? 'daily_quota' : null);

  return {
    remainingSeconds,
    dailyRemainingSeconds,
    dailyQuotaSeconds,
    extraTimeSeconds,
    usedSeconds,
    limitSource,
  };
}

export function formatTimeShort(isoString: string): string {
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return isoString;
  }
  return parsed.toLocaleString('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
    day: '2-digit',
    month: '2-digit',
  });
}
