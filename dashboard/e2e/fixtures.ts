/**
 * dashboard/e2e/fixtures.ts
 * =========================
 * Shared Playwright fixtures cho OGK E2E suite (C09).
 *
 * `authedPage`: mở Dashboard ở chế độ Demo, xác thực qua form Login thật
 * (mật khẩu >= 10 ký tự), và chờ shell/sidebar hiển thị đầy đủ trước khi trả về.
 */

import { test as base, expect, type Page } from '@playwright/test';

export { expect };

type OgkFixtures = {
  authedPage: Page;
};

export const test = base.extend<OgkFixtures>({
  authedPage: async ({ page }, use) => {
    await page.goto('/');
    const passwordInput = page.locator('input[type="password"]');
    await expect(passwordInput).toBeVisible({ timeout: 10_000 });
    await passwordInput.fill('demo-password-ok');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
    await expect(page.getByRole('navigation')).toBeVisible({ timeout: 10_000 });
    await use(page);
  },
});
