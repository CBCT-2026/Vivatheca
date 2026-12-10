import { expect, test } from '@playwright/test';

type AnimatedViewer = HTMLElement & {
  src: string;
  availableAnimations?: string[];
  currentTime?: number;
  paused?: boolean;
  timeScale?: number;
};

test('wisdom tooth surgical removal demonstration loads and scrubs cleanly across all 5 steps', async ({ page }) => {
  test.setTimeout(60_000);
  await page.goto('/models/impacted-wisdom-tooth');

  const section = page.locator('#removal-demo');
  await expect(section.getByRole('heading', { name: 'How a stuck lower wisdom tooth is removed' })).toBeVisible();
  await section.locator('.removal-demo').scrollIntoViewIfNeeded();

  const viewer = section.locator('model-viewer.removal-model');
  await expect(viewer).toBeVisible({ timeout: 15_000 });

  // Wait for Draco GLB + RemovalDemo clip to finish loading.
  await expect
    .poll(
      () =>
        viewer.evaluate((el) => {
          const mv = el as AnimatedViewer;
          return {
            src: mv.src,
            anims: mv.availableAnimations ?? [],
          };
        }),
      { timeout: 20_000 },
    )
    .toMatchObject({
      src: expect.stringContaining('/models/impacted-wisdom-tooth-removal.glb'),
      anims: expect.arrayContaining(['RemovalDemo']),
    });

  // Play button becomes enabled after load.
  const playBtn = section.locator('.removal-play');
  await expect(playBtn).toBeEnabled({ timeout: 10_000 });

  // Step 2: Ostectomy
  const step2 = section.locator('button[data-step-id="ostectomy"]');
  await step2.click();
  await expect(step2).toHaveAttribute('aria-pressed', 'true');
  await expect(section.locator('.removal-caption-text')).toContainText('round bur');
  await expect
    .poll(() => viewer.evaluate((el) => (el as AnimatedViewer).currentTime ?? 0))
    .toBeGreaterThan(2.5);

  // Step 3: Split tooth into mesial and distal halves
  const step3 = section.locator('button[data-step-id="sectioning"]');
  await step3.click();
  await expect(step3).toHaveAttribute('aria-pressed', 'true');
  await expect(section.locator('.removal-caption-text')).toContainText('mesial');
  await expect(section.locator('.removal-caption-text')).toContainText('distal');

  // Step 4: Luxator
  const step4 = section.locator('button[data-step-id="luxator"]');
  await step4.click();
  await expect(step4).toHaveAttribute('aria-pressed', 'true');
  await expect(section.locator('.removal-caption-text')).toContainText('luxator');

  // Step 5: Curved artery forceps
  const step5 = section.locator('button[data-step-id="forceps"]');
  await step5.click();
  await expect(step5).toHaveAttribute('aria-pressed', 'true');
  await expect(section.locator('.removal-caption-text')).toContainText('artery forceps');

  // Speed toggle 0.5× and Play/Pause
  const halfSpeed = section.locator('.removal-speed button', { hasText: '0.5×' });
  await halfSpeed.click();
  await expect(halfSpeed).toHaveAttribute('aria-pressed', 'true');
  await expect
    .poll(() => viewer.evaluate((el) => (el as AnimatedViewer).timeScale ?? 1))
    .toBeCloseTo(0.5, 2);

  await section.locator('button[data-step-id="baseline"]').click();
  await playBtn.click();
  await expect(playBtn).toHaveAttribute('aria-pressed', 'true');
  await expect
    .poll(() => viewer.evaluate((el) => (el as AnimatedViewer).paused))
    .toBe(false);

  await playBtn.click();
  await expect(playBtn).toHaveAttribute('aria-pressed', 'false');
  await expect
    .poll(() => viewer.evaluate((el) => (el as AnimatedViewer).paused))
    .toBe(true);

  // Camera view presets & Reset view
  const closeup = section.locator('.removal-views button', { hasText: 'Close-up' });
  await closeup.click();
  await expect(closeup).toHaveAttribute('aria-pressed', 'true');
  await section.locator('.compare-reset').click();
  await expect(section.locator('.removal-views button', { hasText: 'Side view' })).toHaveAttribute('aria-pressed', 'true');

  // Clinical review status and model disclaimer stay visible right after the demo.
  const disclaimer = page.locator('#removal-demo + .model-disclaimer');
  await expect(disclaimer).toContainText('Not yet clinically reviewed.');
  await expect(disclaimer).toContainText('Educational model only.');
});
