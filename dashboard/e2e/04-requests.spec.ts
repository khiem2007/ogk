/**
 * dashboard/e2e/04-requests.spec.ts
 * =================================
 * T09: Request approve/reject atomic state transitions.
 */
import { test, expect } from './fixtures';

test.describe('T09 — Child Requests & Atomic Decisions', () => {
  test('T09a: approving pending request transitions to approved and removes decision buttons', async ({
    authedPage: page,
  }) => {
    await page.getByRole('navigation').getByRole('button', { name: /Yêu cầu/i }).click();
    await expect(page.getByRole('heading', { name: /Yêu cầu từ con/i })).toBeVisible();

    const firstCard = page.locator('article.card').filter({ hasText: 'Xin thêm 20 phút' });
    await expect(firstCard.getByRole('button', { name: 'Duyệt' })).toBeVisible();

    await firstCard.getByRole('button', { name: 'Duyệt' }).click();

    await expect(page.getByRole('alert')).toContainText('Đã duyệt yêu cầu');
    await expect(firstCard).toContainText(/Đã duyệt|approved/i);
    // Atomic invariant: decision buttons are removed after transition
    await expect(firstCard.getByRole('button', { name: 'Duyệt' })).toHaveCount(0);
    await expect(firstCard.getByRole('button', { name: 'Từ chối' })).toHaveCount(0);
  });

  test('T09b: rejecting false-positive report transitions to rejected', async ({
    authedPage: page,
  }) => {
    await page.getByRole('navigation').getByRole('button', { name: /Yêu cầu/i }).click();
    const fpCard = page.locator('article.card').filter({ hasText: 'library.example.test' });
    await expect(fpCard.getByRole('button', { name: 'Từ chối' })).toBeVisible();

    await fpCard.getByRole('button', { name: 'Từ chối' }).click();
    await expect(page.getByRole('alert')).toContainText('Đã từ chối yêu cầu');
    await expect(fpCard).toContainText(/Từ chối|rejected/i);
    await expect(fpCard.getByRole('button', { name: 'Từ chối' })).toHaveCount(0);
  });
});
