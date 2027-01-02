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

test.describe('Mixed dentition flagship viewer (/development/)', () => {
  test('scrubs continuous age slider, plays growth, toggles cut window, bone overlay, and gums, and keeps theatre controls above parts panel', async ({ page }) => {
    test.setTimeout(90_000);
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/development/index.html#age-6.5');

    const mv = page.locator('#mv');
    await expect(mv).toBeVisible();
    await expect.poll(async () => mv.evaluate((el) => Boolean((el as MvHandle).model)), { timeout: 30_000 }).toBe(true);

    // 0. Controls placement: .dev-timeline sits directly beneath <model-viewer>, before .vt-parts
    const orderOk = await page.evaluate(() => {
      const m = document.querySelector('#mv');
      const tl = document.querySelector('.dev-timeline');
      const parts = document.querySelector('.vt-parts');
      if (!m || !tl) return false;
      const afterMv = Boolean(m.compareDocumentPosition(tl) & Node.DOCUMENT_POSITION_FOLLOWING);
      const beforeParts = !parts || Boolean(tl.compareDocumentPosition(parts) & Node.DOCUMENT_POSITION_FOLLOWING);
      return afterMv && beforeParts;
    });
    expect(orderOk).toBe(true);

    // 1. Default mode: Cut window (bone_overlay alpha == 0, gum alpha == 0, bone opaque == 1)
    const winBtn = page.locator('#bone-window');
    const ovBtn = page.locator('#bone-overlay');
    const gumBtn = page.locator('#gum-toggle');
    await expect(winBtn).toHaveAttribute('aria-pressed', 'true');
    await expect(ovBtn).toHaveAttribute('aria-pressed', 'false');
    await expect(gumBtn).toHaveAttribute('aria-pressed', 'false');

    const initialAlphas = await mv.evaluate((el) => {
      const mats = (el as MvHandle).model?.materials ?? [];
      return {
        bone: mats.find((m) => m.name === 'bone')?.pbrMetallicRoughness.baseColorFactor[3] ?? -1,
        overlay: mats.find((m) => m.name === 'bone_overlay')?.pbrMetallicRoughness.baseColorFactor[3] ?? -1,
        gum: mats.find((m) => m.name === 'gum')?.pbrMetallicRoughness.baseColorFactor[3] ?? -1,
        hasBaby: mats.some((m) => m.name === 'baby-teeth'),
        hasAdult: mats.some((m) => m.name === 'teeth'),
      };
    });
    expect(initialAlphas.bone).toBeCloseTo(1.0, 2);
    expect(initialAlphas.overlay).toBeCloseTo(0.0, 2);
    expect(initialAlphas.gum).toBeCloseTo(0.0, 2);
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

    // 2b. Toggle Show gums on -> gum alpha rises to ~0.46, then off -> 0
    await gumBtn.click();
    await expect(gumBtn).toHaveAttribute('aria-pressed', 'true');
    const gumAlpha = await mv.evaluate((el) => {
      const mats = (el as MvHandle).model?.materials ?? [];
      return mats.find((m) => m.name === 'gum')?.pbrMetallicRoughness.baseColorFactor[3] ?? -1;
    });
    expect(gumAlpha).toBeGreaterThan(0.35);
    expect(gumAlpha).toBeLessThan(0.6);
    await gumBtn.click();
    await expect(gumBtn).toHaveAttribute('aria-pressed', 'false');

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

  test('orthodontic milestones, live tooth chart notation switcher, and labelled OPGs work together', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/development/index.html#age-6.5');

    // Milestone click jumps age and updates clinical note
    await page.locator('[data-milestone="leeway"]').click();
    await expect(page.locator('#age-readout')).toHaveText('11.0 years');
    await expect(page.locator('#milestone-note')).toContainText('Leeway space of Nance');

    // Tooth map notation switches cleanly between FDI, Universal, and Palmer
    const upperCanine = page.locator('[data-tooth-id="u-C"] .tc-code');
    await expect(upperCanine).toHaveText('13');
    await page.locator('[data-notation="universal"]').click();
    await expect(upperCanine).toHaveText('6');
    await page.locator('[data-notation="palmer"]').click();
    await expect(upperCanine).toHaveText('3\u2518');

    // Selecting a tooth and clicking Jump moves the age slider
    await page.locator('[data-tooth-id="u-M2"]').click();
    await expect(page.locator('#tooth-detail')).toContainText('Upper second permanent molar');
    await page.locator('#tooth-jump-btn').click();
    await expect(page.locator('#age-readout')).toHaveText('12.5 years');

    // Both real OPG X-rays have interactive "Explore with labels" buttons
    const exploreBtns = page.locator('#clinical-images .cz-open');
    await expect(exploreBtns).toHaveCount(2);
  });

  test('renders cleanly with zero horizontal overflow on mobile', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto('/development/index.html#age-6.5');
    await expect(page.locator('#age-slider')).toBeVisible();
    await expect(page.locator('#bone-window')).toBeVisible();
    await expect(page.locator('#bone-overlay')).toBeVisible();
    await expect(page.locator('#gum-toggle')).toBeVisible();
    await expect(page.locator('#tooth-map')).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    expect(overflow).toBe(false);
  });
});
