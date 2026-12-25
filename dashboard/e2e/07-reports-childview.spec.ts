/**
 * dashboard/e2e/07-reports-childview.spec.ts
 * ==========================================
 * T12–T16: Child-view transparency (NT5), 2-step Delete-all (T23),
 * network error recovery, mobile viewport (390x844), keyboard accessibility.
 */
import { test, expect } from './fixtures';

test.describe('T12–T16 — Reports, Child-View, Delete-All, Network & Accessibility', () => {
  test('T12: child-view displays shared report & audit log and hides parent mutation controls', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: /Xem thử góc nhìn Trẻ/i }).click();

    await expect(page.getByRole('status')).toContainText('Chế độ xem của trẻ');
    await expect(page.getByRole('heading', { name: /Hôm nay em đã dùng gì/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Nhật ký kiểm toán/i })).toBeVisible();

    // Delete-all section must not be shown to child-view
    await expect(page.getByRole('button', { name: /Xóa toàn bộ dữ liệu/i })).toHaveCount(0);

    // Requests tab must hide Approve/Reject buttons in child-view
    await page.getByRole('navigation').getByRole('button', { name: /Yêu cầu/i }).click();
    await expect(page.getByRole('button', { name: 'Duyệt' })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Từ chối' })).toHaveCount(0);

    // Commands tab must hide command trigger buttons
    await page.getByRole('button', { name: 'Điều khiển từ xa' }).click();
    await expect(page.getByRole('button', { name: 'Khóa máy ngay' })).toHaveCount(0);
  });

  test('T13: delete-all requires 2-step confirmation and tracks server + agent purge status', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: /Báo cáo & Audit/i }).click();
    await expect(page.getByRole('heading', { name: /Quyền riêng tư, lưu trữ 90 ngày/i })).toBeVisible();

    await page.getByRole('button', { name: 'Xóa toàn bộ dữ liệu của con tôi' }).click();
    await expect(page.getByRole('button', { name: 'Xác nhận xóa toàn bộ' })).toBeVisible();

    await page.getByRole('button', { name: 'Xác nhận xóa toàn bộ' }).click();
    await expect(page.getByText(/Đã xóa lịch sử trên Server; đang chờ Agent/i)).toBeVisible();

    await page.getByRole('button', { name: /Mô phỏng Agent xác nhận đã xóa cache/i }).click();
    await expect(page.getByText(/Hoàn tất: đã xóa đồng thời dữ liệu trên Server và cache/i)).toBeVisible();
  });

  test('T14: network error displays global alert banner and recovers when restored', async ({
    authedPage: page,
  }) => {
    await page.getByRole('button', { name: /Mô phỏng lỗi mạng/i }).click();
    await expect(page.getByRole('alert')).toContainText('Mô phỏng lỗi mạng');

    // Refresh while offline keeps error visible without crashing app
    await page.getByRole('button', { name: 'Làm mới dữ liệu' }).click();
    await expect(page.getByRole('alert')).toContainText('Mô phỏng lỗi mạng');

    // Turning off network error recovers cleanly
    await page.getByRole('button', { name: /Tắt mô phỏng lỗi mạng/i }).click();
    await expect(page.getByRole('alert')).toHaveCount(0);
  });

  test('T15: mobile viewport 390×844 renders without horizontal overflow and menu toggles', async ({
    authedPage: page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const menuBtn = page.getByRole('button', { name: 'Menu', exact: true });
    await expect(menuBtn).toBeVisible();

    const hasOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1,
    );
    expect(hasOverflow).toBe(false);

    await menuBtn.click();
    await expect(menuBtn).toHaveAttribute('aria-expanded', 'true');
  });

  test('T16: keyboard Tab navigation reaches interactive controls with visible focus', async ({
    authedPage: page,
  }) => {
    await page.keyboard.press('Tab');
    await page.keyboard.press('Tab');
    await page.keyboard.press('Tab');

    const focusedTag = await page.evaluate(() => document.activeElement?.tagName ?? '');
    expect(['BUTTON', 'SELECT', 'INPUT', 'A']).toContain(focusedTag);
  });
});
