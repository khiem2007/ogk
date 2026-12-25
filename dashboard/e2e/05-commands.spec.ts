/**
 * dashboard/e2e/05-commands.spec.ts
 * =================================
 * T10: Command lifecycle (queued -> delivered -> executed | expired | failed).
 * C06 invariant: NEVER show a "success/executed" toast before agent ACK `executed`.
 */
import { test, expect } from './fixtures';

test.describe('T10 — Remote Commands & ACK Invariants', () => {
  test('T10a: LOCK_SESSION enters queued first without premature success toast', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: 'Điều khiển từ xa' }).click();
    await expect(page.getByRole('heading', { name: /Điều khiển từ xa/i })).toBeVisible();

    await page.getByRole('button', { name: 'Khóa máy ngay' }).click();

    const statusBanner = page.getByRole('status');
    await expect(statusBanner).toContainText('trạng thái: queued');
    await expect(statusBanner).toContainText('CHƯA thực thi');
    await expect(statusBanner).not.toContainText(/thành công/i);

    const firstRow = page.locator('tbody tr').first();
    await expect(firstRow).toContainText('LOCK_SESSION');
    await expect(firstRow).toContainText(/queued|Đang chờ/i);
    await expect(firstRow).toContainText('Chưa có ACK');
  });

  test('T10b: delivered != executed; ACK executed confirms LOCK_SESSION and sets manual lock', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: 'Điều khiển từ xa' }).click();
    await page.getByRole('button', { name: 'Khóa máy ngay' }).click();

    const firstRow = page.locator('tbody tr').first();
    await firstRow.getByRole('button', { name: 'Agent nhận (delivered)' }).click();
    await expect(firstRow).toContainText('DELIVERED_TO_AGENT');
    await expect(firstRow).not.toContainText('SESSION_STATE_CONFIRMED');

    await firstRow.getByRole('button', { name: 'ACK executed' }).click();
    await expect(firstRow).toContainText('SESSION_STATE_CONFIRMED');
  });

  test('T10c: command can transition distinctly to expired and failed', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: 'Điều khiển từ xa' }).click();

    await page.getByRole('button', { name: 'Gửi lệnh nghỉ 15p' }).click();
    const expiredRow = page.locator('tbody tr').first();
    await expiredRow.getByRole('button', { name: 'Hết hạn' }).click();
    await expect(expiredRow).toContainText('EXPIRED_ON_AGENT');

    await page.getByRole('button', { name: 'Gửi lệnh hủy khóa' }).click();
    const failedRow = page.locator('tbody tr').first();
    await failedRow.getByRole('button', { name: 'Thất bại' }).click();
    await expect(failedRow).toContainText('IPC_UNAVAILABLE');
  });
});
