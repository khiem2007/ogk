/**
 * dashboard/e2e/01-login.spec.ts
 * ==============================
 * T01: Login validation, mode switch, valid login/logout, child-view quick entry.
 */
import { test, expect } from '@playwright/test';

test.describe('T01 — Login & Session Flow', () => {
  test('T01a: password shorter than 10 chars is rejected and stays on login page', async ({ page }) => {
    await page.goto('/');
    const passwordInput = page.locator('input[type="password"]');
    await expect(passwordInput).toBeVisible();

    await passwordInput.fill('short');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();

    await expect(page.getByRole('alert')).toContainText('ít nhất 10 ký tự');
    await expect(passwordInput).toBeVisible();
    await expect(page.getByRole('navigation')).toHaveCount(0);
  });

  test('T01b: mode switch toggles between Demo and real API server cleanly', async ({ page }) => {
    await page.goto('/');
    const switchBtn = page.getByRole('button', { name: /Chuyển sang API Server thật/i });
    await expect(switchBtn).toBeVisible();
    await switchBtn.click();

    await expect(page.getByText('Chế độ API Server thật (/api/v1, cookie HttpOnly + CSRF).')).toBeVisible();
    await page.getByRole('button', { name: /Chuyển sang Chế độ Demo/i }).click();
    await expect(page.getByText(/Chế độ Demo \/ Fixture/i).first()).toBeVisible();
  });

  test('T01c: valid demo login reaches Overview and logout returns to Login', async ({ page }) => {
    await page.goto('/');
    await page.locator('input[type="password"]').fill('demo-password-ok');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();

    await expect(page.getByRole('navigation')).toBeVisible();
    await expect(page.getByRole('heading', { name: /Tổng quan — Bé An/i })).toBeVisible();

    await page.getByRole('button', { name: 'Đăng xuất' }).click();
    await expect(page.locator('input[type="password"]')).toBeVisible();
  });

  test('T01d: child-view quick login opens read-only transparency view', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: /Vào vai trò Trẻ xem/i }).click();

    await expect(page.getByRole('status')).toContainText('Chế độ xem của trẻ');
    await expect(page.getByRole('heading', { name: /Hôm nay em đã dùng gì/i })).toBeVisible();
  });
});
