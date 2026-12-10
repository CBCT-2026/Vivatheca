import { expect, test } from '@playwright/test';

type MvHandle = HTMLElement & {
  loaded?: boolean;
  currentTime?: number;
  duration?: number;
  model?: {
    materials: Array<{
      name: string;
      pbrMetallicRoughness: { baseColorFactor: number[] };
    }>;
  };
};

test.describe('Mixed dentition v2 viewer (/development/)', () => {
  test('scrubs continuous age slider, plays growth, and toggles cut window vs translucent bone overlay', async ({ page }) => {
    test.setTimeout(60_000);
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/development/index.html#age-6.5');

    const mv = page.locator('#mv');
    await expect(mv).toBeVisible();
    await expect.poll(async () => mv.evaluate((el) => Boolean((el as MvHandle).model)), { timeout: 30_000 }).toBe(true);

    // 1. Default mode: Cut window (bone_overlay alpha == 0, bone opaque == 1)
    const winBtn = page.locator('#bone-window');
    const ovBtn = page.locator('#bone-overlay');
    await expect(winBtn).toHaveAttribute('aria-pressed', 'true');
    await expect(ovBtn).toHaveAttribute('aria-pressed', 'false');

    const initialAlphas = await mv.evaluate((el) => {
      const mats = (el as MvHandle).model?.materials ?? [];
      return {
        bone: mats.find((m) => m.name === 'bone')?.pbrMetallicRoughness.baseColorFactor[3] ?? -1,
        overlay: mats.find((m) => m.name === 'bone_overlay')?.pbrMetallicRoughness.baseColorFactor[3] ?? -1,
        hasBaby: mats.some((m) => m.name === 'baby-teeth'),
        hasAdult: mats.some((m) => m.name === 'teeth'),
      };
    });
    expect(initialAlphas.bone).toBeCloseTo(1.0, 2);
    expect(initialAlphas.overlay).toBeCloseTo(0.0, 2);
    expect(initialAlphas.hasBaby).toBe(true);
    expect(initialAlphas.hasAdult).toBe(true);

    // 2. Toggle Translucent bone overlay on -> bone_overlay alpha rises to ~0.52
    await ovBtn.click();
    await expect(ovBtn).toHaveAttribute('aria-pressed', 'true');
    await expect(winBtn).toHaveAttribute('aria-pressed', 'false');
    const overlayAlpha = await mv.evaluate((el) => {
      const mats = (el as MvHandle).model?.materials ?? [];
      return mats.find((m) => m.name === 'bone_overlay')?.pbrMetallicRoughness.baseColorFactor[3] ?? -1;
    });
    expect(overlayAlpha).toBeGreaterThan(0.4);
    expect(overlayAlpha).toBeLessThan(0.65);

    // Toggle back to Cut window -> bone_overlay alpha returns to 0
    await winBtn.click();
    await expect(winBtn).toHaveAttribute('aria-pressed', 'true');
    const windowAlpha = await mv.evaluate((el) => {
      const mats = (el as MvHandle).model?.materials ?? [];
      return mats.find((m) => m.name === 'bone_overlay')?.pbrMetallicRoughness.baseColorFactor[3] ?? -1;
    });
    expect(windowAlpha).toBeCloseTo(0.0, 2);

    // 3. Scrub continuous age slider to 9.8 years -> updates readout, stage, and animation currentTime
    const slider = page.locator('#age-slider');
    await slider.fill('9.8');
    await slider.dispatchEvent('input');
    await expect(page.locator('#age-readout')).toHaveText('9.8 years');
    await expect(page.locator('#stage')).toContainText('About 9 years old');
    const midTime = await mv.evaluate((el) => (el as MvHandle).currentTime ?? -1);
    expect(midTime).toBeGreaterThan(5.5);
    expect(midTime).toBeLessThan(7.5);

    // Scrub to 12.5 years -> stays near end of clip without wrapping back to 0
    await slider.fill('12.5');
    await slider.dispatchEvent('change');
    await expect(page.locator('#age-readout')).toHaveText('12.5 years');
    await expect(page.locator('#stage')).toContainText('About 12 years old');
    const endTime = await mv.evaluate((el) => (el as MvHandle).currentTime ?? -1);
    expect(endTime).toBeGreaterThan(11.0);

    // 4. Play growth resets from 12.5 to 6.5 and smoothly advances age
    const playBtn = page.locator('#play-growth');
    await playBtn.click();
    await expect(playBtn).toHaveAttribute('aria-pressed', 'true');
    await page.waitForTimeout(450);
    await playBtn.click();
    await expect(playBtn).toHaveAttribute('aria-pressed', 'false');
    const afterPlayAge = Number(await slider.inputValue());
    expect(afterPlayAge).toBeGreaterThan(6.5);
    expect(afterPlayAge).toBeLessThan(12.5);

    // 5. See-through all bone (#xray) makes cortical bone translucent
    const xray = page.locator('#xray');
    await xray.click();
    await expect(xray).toHaveAttribute('aria-pressed', 'true');
    const xrayBoneAlpha = await mv.evaluate((el) => {
      const mats = (el as MvHandle).model?.materials ?? [];
      return mats.find((m) => m.name === 'bone')?.pbrMetallicRoughness.baseColorFactor[3] ?? -1;
    });
    expect(xrayBoneAlpha).toBeGreaterThan(0.15);
    expect(xrayBoneAlpha).toBeLessThan(0.4);
  });

  test('renders cleanly with zero horizontal overflow on mobile', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto('/development/index.html#age-6.5');
    await expect(page.locator('#age-slider')).toBeVisible();
    await expect(page.locator('#bone-window')).toBeVisible();
    await expect(page.locator('#bone-overlay')).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    expect(overflow).toBe(false);
  });
});
