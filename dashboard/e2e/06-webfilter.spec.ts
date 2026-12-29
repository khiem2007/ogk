/**
 * dashboard/e2e/06-webfilter.spec.ts
 * ==================================
 * T11: Web Filter 6 categories, >= 200 catalog entries, NT6 protected allowlist & SafeSearch.
 */
import { test, expect } from './fixtures';

test.describe('T11 — Web Filter, Protected Allowlist & SafeSearch', () => {
  test('distinguishes a pending change from the saved category rule', async ({ authedPage: page }) => {
    await page.getByRole('button', { name: 'Lọc web' }).click();
    const row = page.getByRole('row').filter({ hasText: 'Mạng xã hội' }).filter({ has: page.getByRole('button', { name: 'Cho phép' }) });
    await row.getByRole('button', { name: 'Cho phép' }).click();
    await expect(row).toContainText('Thay đổi chưa lưu');
    await page.getByRole('button', { name: /Lưu cấu hình lọc web/ }).click();
    await expect(row).not.toContainText('Thay đổi chưa lưu');
  });
  test('T11a: loads >= 200 catalog domains across 6 categories with search & filter', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: 'Lọc web' }).click();
    await expect(page.getByRole('heading', { name: /Bảng phân loại tên miền \(220 mục \/ 6 nhóm\)/i })).toBeVisible();

    await page.getByLabel('Tìm kiếm trong bảng phân loại').fill('khanacademy');
    await expect(page.getByRole('cell', { name: 'khanacademy.org', exact: true })).toBeVisible();

    await page.getByLabel('Tìm kiếm trong bảng phân loại').fill('dns.google');
    await expect(page.getByRole('cell', { name: 'dns.google', exact: true })).toBeVisible();

    await page.getByLabel('Tìm kiếm trong bảng phân loại').fill('');
    await page.getByLabel('Lọc theo nhóm').selectOption('education');
    await expect(page.getByText(/Đang hiển thị/i)).toBeVisible();
  });

  test('T11b: NT6 protected allowlist (tongdai111.vn) is locked and cannot be added to hard_block', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: 'Lọc web' }).click();
    await expect(page.getByText('tongdai111.vn').first()).toBeVisible();

    await page.getByLabel('Danh sách đích').selectOption('hard_block');
    await page.getByLabel('Tên miền tùy chỉnh').fill('tongdai111.vn');
    await page.getByRole('button', { name: 'Thêm miền' }).click();

    await expect(page.getByRole('alert')).toContainText('Protected Allowlist (NT6');
  });

  test('T11c: SafeSearch displays honest unverified DNS warning until lab verification', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: 'Lọc web' }).click();
    const checkbox = page.getByRole('checkbox');
    await expect(checkbox).toBeChecked();
    await expect(page.getByText(/Chưa xác nhận thực tế/i)).toBeVisible();
    await expect(page.getByText(/nslookup/i).first()).toBeVisible();
  });
});
