import { expect, test } from '@playwright/test';

test.describe('Periodontitis stages page', () => {
  test('shows review status, disclaimer and sources, and switches stage', async ({ page }) => {
    await page.goto('/periodontitis/index.html');
    await expect(page.getByRole('heading', { level: 1 })).toContainText('Stages I to IV');
    await expect(page.locator('.review')).toContainText('Not yet clinically reviewed.');
    await expect(page.locator('.review')).toContainText('Not for diagnosis, treatment planning, surgical guides or use in or on the body.');
    await expect(page.locator('.review a[href="/disclaimer"]')).toBeVisible();
    await expect(page.locator('#ref-1')).toContainText('10.1002/JPER.18-0006');
    await expect(page.locator('model-viewer')).toHaveCount(1);

    await page.getByRole('button', { name: /Gingivitis/ }).click();
    await expect.poll(() => page.locator('#mv').evaluate((el) => (el as HTMLElement & { src: string }).src), { timeout: 15_000 }).toContain('models/gingivitis.glb');
    await expect(page.locator('#download')).toHaveAttribute('href', 'downloads/vivatheca-periodontitis-gingivitis-1.0x.zip');

    await page.getByRole('button', { name: /Stage III/ }).click();
    await expect.poll(() => page.locator('#mv').evaluate((el) => (el as HTMLElement & { src: string }).src), { timeout: 15_000 }).toContain('models/stage-3.glb');
    await expect(page.locator('#stage')).toContainText('Stage III');
    await expect(page.locator('#download')).toHaveAttribute('href', 'downloads/vivatheca-periodontitis-stage-3-1.0x.zip');
  });

  test('supports gum peel-back, jaw isolation, risk factors, compare mode, and pocket lazy-mount', async ({ page }) => {
    test.setTimeout(60_000);
    await page.goto('/periodontitis/index.html');
    await expect(page.locator('model-viewer')).toHaveCount(1);

    // Stage III active so Grade calc sync and Pocket sync are meaningful
    await page.locator('[data-stage="stage-3"]').click();

    // Gum 3-state controls and jaw isolation
    await page.locator('[data-gum-mode="xray"]').click();
    await expect(page.locator('[data-gum-mode="xray"]')).toHaveAttribute('aria-pressed', 'true');
    await page.locator('[data-gum-mode="off"]').click();
    await expect(page.locator('[data-gum-mode="off"]')).toHaveAttribute('aria-pressed', 'true');
    await page.locator('[data-jaw-mode="lower"]').click();
    await expect(page.locator('[data-jaw-mode="lower"]')).toHaveAttribute('aria-pressed', 'true');

    // Overhang plaque-trap toggle
    await expect(page.locator('#overhang-note')).toBeHidden();
    await page.locator('#btn-overhang').click();
    await expect(page.locator('#btn-overhang')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('#overhang-note')).toBeVisible();

    // Smoking toggle updates callout and pushes Grade calculator to Grade C
    await expect(page.locator('#smoking-note')).toBeHidden();
    await page.locator('#btn-smoking').click();
    await expect(page.locator('#btn-smoking')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('#smoking-note')).toBeVisible();
    await page.locator('details.clin summary').click();
    await expect(page.locator('#gc-smoke')).toHaveValue('heavy');
    await expect(page.locator('#gc-result')).toContainText('Grade C');

    // Compare beside Healthy dynamically mounts and unmounts #mv-healthy
    await page.locator('#btn-compare').click();
    await expect(page.locator('#mv-healthy')).toBeVisible();
    await expect.poll(() => page.locator('#mv-healthy').evaluate((el) => (el as HTMLElement & { src: string }).src), { timeout: 15_000 }).toContain('models/healthy.glb');
    await page.locator('#btn-compare').click();
    await expect(page.locator('#mv-healthy')).toHaveCount(0);

    // Theatre 2 lazy-mounts #mv-pocket (via scroll IntersectionObserver or button click) synced to active stage
    await expect(page.locator('#mv-pocket')).toHaveCount(0);
    await page.locator('#theatre-pocket').scrollIntoViewIfNeeded();
    await page.locator('#btn-load-pocket').click({ timeout: 1500 }).catch(() => {});
    await expect(page.locator('#mv-pocket')).toBeVisible({ timeout: 15_000 });
    await expect.poll(() => page.locator('#mv-pocket').evaluate((el) => (el as HTMLElement & { src: string }).src), { timeout: 15_000 }).toContain('models/pocket-stage-3.glb');
    await expect(page.locator('#btn-probe')).toHaveAttribute('aria-pressed', 'true');
    await page.locator('#btn-probe').click();
    await expect(page.locator('#btn-probe')).toHaveAttribute('aria-pressed', 'false');
  });
});
