/**
 * dashboard/e2e/08-live-api.spec.ts
 * =================================
 * Live integration E2E against TV1's REAL FastAPI server (/api/v1) + SQLite + Ed25519 + CSRF.
 * Chạy khi VITE_API_MODE=api và FastAPI server đang lắng nghe ở 127.0.0.1:8000.
 */
import { test, expect } from '@playwright/test';

test.describe('Live API Integration (Dashboard ↔ TV1 FastAPI /api/v1)', () => {
  test('Full parent + child-view flow against real FastAPI backend', async ({ page }) => {
    await page.goto('/');

    // 1. Login thật qua POST /api/v1/auth/login (Argon2id + HttpOnly cookie + CSRF)
    await expect(page.getByText('Chế độ API Server thật (/api/v1, cookie HttpOnly + CSRF).')).toBeVisible();
    await page.locator('input[name="email"]').fill('parent@ogk.local');
    await page.locator('input[name="password"]').fill('parent-password-123');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();

    await expect(page.getByRole('navigation')).toBeVisible({ timeout: 10_000 });
    await expect(page.getByRole('heading', { name: /Tổng quan — Bé Minh \(Live API\)/i })).toBeVisible();
    await expect(page.getByRole('alert')).toHaveCount(0);

    // 2. Tạo mã ghép thật 8 ký tự qua POST /api/v1/enrollment-codes (CSRF + extra=forbid)
    await page.getByRole('navigation').getByRole('button', { name: 'Trẻ & Thiết bị' }).click();
    await page.getByRole('button', { name: 'Tạo mã ghép' }).click();
    const enrollAlert = await page.getByRole('alert').textContent();
    expect(enrollAlert).toMatch(/[A-HJ-NP-Z2-9]{8}/);

    // 3. Tải & lưu Policy v1 -> v2 thật qua GET/PUT /api/v1/devices/{id}/policy (Ed25519 + If-Match)
    await page.getByRole('navigation').getByRole('button', { name: 'Ứng dụng & Khung giờ' }).click();
    await expect(page.getByText(/Ed25519:live-e2e-key-1:/i)).toBeVisible();
    await expect(page.getByRole('button', { name: /Lưu chính sách \(từ v1\)/i })).toBeVisible();

    await page.getByLabel('Giờ bắt đầu').fill('20:30');
    await page.getByLabel('Giờ kết thúc').fill('21:30');
    await page.getByRole('button', { name: 'Thêm khung giờ' }).click();
    await page.getByRole('button', { name: /Lưu chính sách \(từ v1\)/i }).click();
    await expect(page.getByRole('button', { name: /Lưu chính sách \(từ v2\)/i })).toBeVisible();

    // 4. Duyệt yêu cầu thật qua POST /api/v1/requests/{id}/decision (tạo Grant trong SQLite)
    await page.getByRole('navigation').getByRole('button', { name: /Yêu cầu/i }).click();
    const reqCard = page.locator('article.card').filter({ hasText: 'Xin thêm 15 phút' });
    await expect(reqCard.getByRole('button', { name: 'Duyệt' })).toBeVisible();
    await reqCard.getByRole('button', { name: 'Duyệt' }).click();
    await expect(page.getByRole('alert')).toContainText('Đã duyệt yêu cầu');
    await expect(reqCard.getByRole('button', { name: 'Duyệt' })).toHaveCount(0);

    // 5. Gửi lệnh LOCK_SESSION thật qua POST /api/v1/devices/{id}/commands (queued, không toast thành công giả)
    await page.getByRole('navigation').getByRole('button', { name: 'Điều khiển từ xa' }).click();
    await page.getByRole('button', { name: 'Khóa máy ngay' }).click();
    await expect(page.getByRole('status')).toContainText('trạng thái: queued');
    await expect(page.locator('tbody tr').first()).toContainText('LOCK_SESSION');

    // 6. Xem báo cáo thật (GET /api/v1/reports/weekly?week_start=<Monday> & /reports/daily) + Audit phân trang
    await page.getByRole('navigation').getByRole('button', { name: /Báo cáo & Audit/i }).click();
    await expect(page.getByText('Scratch Desktop')).toBeVisible();
    await expect(page.getByText('blocked.example.test', { exact: true })).toBeVisible();
    await expect(page.getByText('policy.updated').first()).toBeVisible();

    await page.getByRole('button', { name: 'Theo ngày' }).click();
    await expect(page.getByText('Scratch Desktop')).toBeVisible();

    // 7. Đăng xuất thật (POST /api/v1/auth/logout + CSRF) & đăng nhập vai trò child-view thật (NT5)
    await page.getByRole('button', { name: 'Đăng xuất' }).click();
    await expect(page.locator('input[name="password"]')).toBeVisible();

    await page.locator('input[name="email"]').fill('child@ogk.local');
    await page.locator('input[name="password"]').fill('child-password-123');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();

    await expect(page.getByRole('status')).toContainText('Chế độ xem của trẻ');
    await expect(page.getByRole('alert')).toHaveCount(0);
    await expect(page.getByText('Scratch Desktop')).toBeVisible();
    await expect(page.getByRole('button', { name: /Xóa toàn bộ dữ liệu/i })).toHaveCount(0);

    // 8. Đăng nhập lại phụ huynh và chạy Delete-all thật (POST /api/v1/children/{id}/delete-all)
    await page.getByRole('button', { name: 'Đăng xuất' }).click();
    await page.locator('input[name="email"]').fill('parent@ogk.local');
    await page.locator('input[name="password"]').fill('parent-password-123');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();

    await page.getByRole('navigation').getByRole('button', { name: /Báo cáo & Audit/i }).click();
    await page.getByRole('button', { name: 'Xóa toàn bộ dữ liệu của con tôi' }).click();
    await page.getByRole('button', { name: 'Xác nhận xóa toàn bộ' }).click();
    await expect(page.getByText(/DELETE_ALL_DATA/i)).toBeVisible();
  });
});
