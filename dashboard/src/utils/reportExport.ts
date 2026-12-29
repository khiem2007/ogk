import type { ChildProfile, ReportSummary } from '../types/ogk';

/**
 * Escape a single CSV cell per RFC 4180 while neutralizing spreadsheet formula
 * injection (leading =, +, -, @, tab, CR).
 */
export function escapeCsvCell(value: string | number | null | undefined): string {
  const raw = value === null || value === undefined ? '' : String(value);
  const safe = /^[=+\-@\t\r]/.test(raw) ? `'${raw}` : raw;
  if (/[",\r\n]/.test(safe)) {
    return `"${safe.replace(/"/g, '""')}"`;
  }
  return safe;
}

/**
 * Build a UTF-8 BOM CSV summary of a daily/weekly report for F3 export.
 */
export function buildReportCsv(report: ReportSummary, child: ChildProfile): string {
  const lines: string[] = [];
  const row = (cells: Array<string | number | null | undefined>) =>
    lines.push(cells.map(escapeCsvCell).join(','));

  row(['Muc', 'Ten', 'Nhom', 'Thoi_luong_giay', 'Luot_cho_phep', 'Luot_bi_chan']);
  row([
    'Tong_quan',
    `${child.display_name} (${report.date_label})`,
    report.period,
    report.measured_total_seconds,
    0,
    report.blocked_attempts_count,
  ]);

  for (const bar of report.weekly_bars) {
    row(['Ngay', `${bar.label} (${bar.date})`, 'measured', bar.measured_seconds, 0, 0]);
  }
  for (const app of report.top_apps.slice(0, 10)) {
    row(['Top_App', app.name, app.category, app.seconds, 0, app.blocked_count]);
  }
  for (const dom of report.top_domains.slice(0, 10)) {
    row([
      'Top_Domain',
      dom.name,
      dom.category,
      dom.seconds,
      dom.allowed_count ?? 0,
      dom.blocked_count,
    ]);
  }
  return `\uFEFF${lines.join('\r\n')}\r\n`;
}

export function triggerCsvDownload(filename: string, csvContent: string): void {
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
