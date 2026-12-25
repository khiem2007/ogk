/**
 * dashboard/e2e/02-children-pairing.spec.ts
 * =========================================
 * T02: Child profile isolation, 8-char enrollment code, expiry & one-time use.
 */
import { test, expect } from './fixtures';

test.describe('T02 — Children & Device Pairing', () => {
  test('edit a child profile without creating a duplicate', async ({ authedPage: page }) => {
    await page.getByRole('button', { name: 'Trẻ & Thiết bị' }).click();
    await page.getByRole('button', { name: 'Sửa hồ sơ' }).click();
    await page.getByLabel('Tên hồ sơ trẻ', { exact: true }).fill('Bé Lan sửa');
    await page.getByLabel('Múi giờ IANA').fill('Invalid/Zone');
    await page.getByRole('button', { name: 'Lưu hồ sơ' }).click();
    await expect(page.getByRole('alert')).toContainText('Múi giờ không hợp lệ');
    await page.getByLabel('Múi giờ IANA').fill('Asia/Bangkok');
    await page.getByRole('button', { name: 'Lưu hồ sơ' }).click();
    await expect(page.getByRole('listitem').filter({ hasText: 'Bé Lan sửa' })).toContainText('Asia/Bangkok');
  });
  test('T02a: create child profile and generate 8-char enrollment code', async ({ authedPage: page }) => {
    await page.getByRole('button', { name: 'Trẻ & Thiết bị' }).click();
    await expect(page.getByRole('heading', { name: 'Hồ sơ trẻ trong gia đình' })).toBeVisible();

    await page.getByLabel('Tên hồ sơ trẻ mới').fill('Bé Lan (E2E)');
    await page.getByRole('button', { name: 'Tạo hồ sơ trẻ' }).click();
    await expect(page.getByRole('alert')).toContainText('Đã tạo hồ sơ trẻ mới');
    await expect(page.getByRole('listitem').filter({ hasText: 'Bé Lan (E2E)' })).toBeVisible();

    await page.getByLabel('Tên thiết bị cần ghép').fill('PC-E2E-01');
    await page.getByRole('button', { name: 'Tạo mã ghép' }).click();

    const alertText = await page.getByRole('alert').textContent();
    expect(alertText).toMatch(/[A-HJ-NP-Z2-9]{8}/);
  });

  test('T02b: expired enrollment code is rejected with clear error', async ({ authedPage: page }) => {
    await page.getByRole('button', { name: 'Trẻ & Thiết bị' }).click();
    await page.getByRole('button', { name: 'Tạo mã ghép' }).click();

    await page.getByRole('button', { name: 'Đánh dấu mã hết hạn' }).click();
    await expect(page.getByRole('alert')).toContainText('hết hạn');

    await page.getByRole('button', { name: 'Mô phỏng Agent ghép bằng mã' }).click();
    await expect(page.getByRole('alert')).toContainText('quá hạn 10 phút');
  });

  test('T02c: valid enrollment code succeeds once and rejects replay', async ({ authedPage: page }) => {
    await page.getByRole('button', { name: 'Trẻ & Thiết bị' }).click();
    await page.getByLabel('Tên thiết bị cần ghép').fill('PC-OneTime-E2E');
    await page.getByRole('button', { name: 'Tạo mã ghép' }).click();

    await page.getByRole('button', { name: 'Mô phỏng Agent ghép bằng mã' }).click();
    await expect(page.getByRole('alert')).toContainText('Ghép thiết bị thành công');
    await expect(page.getByRole('cell', { name: /PC-OneTime-E2E/ })).toBeVisible();

    // Replay same code must be rejected (T02 one-time consumption)
    await page.getByRole('button', { name: 'Mô phỏng Agent ghép bằng mã' }).click();
    await expect(page.getByRole('alert')).toContainText('chỉ dùng một lần');
  });
});
