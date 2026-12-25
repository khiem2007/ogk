/**
 * dashboard/e2e/03-schedule-policy.spec.ts
 * ========================================
 * T03: Schedule 7x48 matrix (336 cells), validation, save version bump & 409 conflict.
 */
import { test, expect } from './fixtures';

test.describe('T03 — Schedule 7×48 & Policy Versioning', () => {
  test('T03a: renders 336 matrix cells, rejects cross-midnight & overlap, saves new version', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: 'Ứng dụng & Khung giờ' }).click();
    await expect(page.getByRole('grid', { name: /Ma trận lịch 7 ngày nhân 48 slot/i })).toBeVisible();

    const cells = page.locator('.matrix-cell');
    await expect(cells).toHaveCount(336);

    // Cross-midnight slot must be rejected
    await page.getByLabel('Giờ bắt đầu').fill('22:00');
    await page.getByLabel('Giờ kết thúc').fill('06:00');
    await page.getByRole('button', { name: 'Thêm khung giờ' }).click();
    await expect(page.getByRole('alert')).toContainText('qua nửa đêm');

    // Overlapping slot on Monday (default 08:00-20:00) must be rejected
    await page.getByLabel('Giờ bắt đầu').fill('18:00');
    await page.getByLabel('Giờ kết thúc').fill('21:00');
    await page.getByRole('button', { name: 'Thêm khung giờ' }).click();
    await expect(page.getByRole('alert')).toContainText('bị trùng');

    // Valid non-overlapping slot on Monday 20:30-21:30 succeeds and saves v3 -> v4
    await page.getByLabel('Giờ bắt đầu').fill('20:30');
    await page.getByLabel('Giờ kết thúc').fill('21:30');
    await page.getByRole('button', { name: 'Thêm khung giờ' }).click();
    await expect(page.getByRole('alert')).toContainText('Đã thêm khung');

    await page.getByRole('button', { name: /Lưu chính sách \(từ v3\)/i }).click();
    await expect(page.getByRole('button', { name: /Lưu chính sách \(từ v4\)/i })).toBeVisible();
  });

  test('T03b: stale policy save triggers 409 VERSION_CONFLICT without overwriting', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: 'Ứng dụng & Khung giờ' }).click();
    await expect(page.getByRole('button', { name: /Lưu chính sách \(từ v3\)/i })).toBeVisible();

    await page.getByRole('button', { name: /test 409 Conflict/i }).click();
    await expect(page.getByRole('alert')).toContainText('409 VERSION_CONFLICT');

    // Attempting to save from stale v3 must return conflict error
    await page.getByRole('button', { name: /Lưu chính sách \(từ v3\)/i }).click();
    await expect(page.getByRole('alert')).toContainText('đã tăng lên v4');
  });
});
