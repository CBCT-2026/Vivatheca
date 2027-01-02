import { expect, test } from '@playwright/test';
import { chooseLanguage, languageButton } from './language';

test.describe('stainless steel crown model page v2.0', () => {
  test.setTimeout(90_000);

  test('switches between all 6 stages, supports side-by-side compare and lazy Theatre 2 animations', async ({ page }) => {
    await page.goto('/stainless-steel-crown/index.html');
    await expect(page.getByRole('heading', { level: 1, name: 'Preformed metal (stainless steel) crown on a mandibular second primary molar' })).toBeVisible();

    const viewer = page.locator('#mv');
    await expect(viewer).toHaveAttribute('src', 'models/healthy.glb');
    // Strictly 1 model-viewer mounted on initial load
    await expect(page.locator('model-viewer')).toHaveCount(1);

    const stages = page.getByRole('group', { name: 'Choose a stage' }).getByRole('button');
    await expect(stages).toHaveCount(6);

    await stages.filter({ hasText: /^Hall spacers/ }).click();
    await expect(viewer).toHaveAttribute('src', 'models/hall.glb');
    await expect(page.locator('#stage h2')).toContainText('Hall Technique spacers');
    await expect(page.locator('#legend')).toContainText('Rubber spacers');

    await stages.filter({ hasText: /^Crown/ }).click();
    await expect(viewer).toHaveAttribute('src', 'models/crown.glb');
    await expect(page.locator('#stage h2')).toHaveText('Steel crown');
    await expect(page.locator('#legend')).toContainText('Steel crown');

    await stages.filter({ hasText: /^Filling/ }).click();
    await expect(viewer).toHaveAttribute('src', 'models/filling.glb');
    await expect(page).toHaveURL(/#filling$/);

    // Dynamic Healthy side-by-side compare mounts/unmounts #mv-healthy
    const compareBtn = page.locator('#btn-compare');
    await compareBtn.click();
    await expect(compareBtn).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('#mv-healthy')).toHaveAttribute('src', 'models/healthy.glb');
    await compareBtn.click();
    await expect(compareBtn).toHaveAttribute('aria-pressed', 'false');
    await expect(page.locator('#mv-healthy')).toHaveCount(0);

    // Lazy Theatre 2 animations mount on scroll or button click
    const loadAnimBtn = page.locator('#btn-load-anim');
    if (await loadAnimBtn.isVisible().catch(() => false)) await loadAnimBtn.click();
    const animViewer = page.locator('#mv-anim');
    await expect(animViewer).toHaveAttribute('src', 'models/animation.glb');
    await expect(animViewer).toHaveAttribute('animation-crossfade-duration', '0');
    await expect(page.locator('#anim-play')).not.toHaveAttribute('aria-pressed', /.*/);
    await page.locator('#theatre-anim [data-clip="hall"]').click();
    await expect(page.locator('#theatre-anim [data-clip="hall"]')).toHaveAttribute('aria-pressed', 'true');
    await page.locator('#theatre-anim [data-clip="shedding"]').click();
    await expect(page.locator('#theatre-anim [data-clip="shedding"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('#anim-xray')).toHaveAttribute('aria-pressed', 'true');

    // Review status, disclaimer, BodyParts3D CC BY 4.0 credit (zero Z-Anatomy / BY-SA)
    const note = page.locator('#mv + p');
    await expect(note).toContainText('Not yet clinically reviewed.');
    await expect(note).toContainText('Educational model only.');
    await expect(note.locator('a[href="/disclaimer"]').first()).toBeVisible();
    const credit = page.locator('p.credit');
    await expect(credit).toContainText('BodyParts3D 4.0');
    await expect(credit).toContainText('CC BY 4.0');
    await expect(credit).not.toContainText('Z-Anatomy');

    // Every cited source is listed.
    await expect(page.locator('.refs li')).toHaveCount(7);
    await page.locator('.cite a').first().click();
    await expect(page.locator('.refs details')).toHaveAttribute('open', '');
  });

  test('shows the Japanese version with furigana', async ({ page, context, baseURL }) => {
    await context.addCookies([{ name: 'vivatheca-lang', value: 'ja', url: baseURL! }]);
    await page.goto('/stainless-steel-crown/index.html#crown');
    await expect(page.locator('html')).toHaveAttribute('lang', 'ja');
    await expect(page.locator('h1')).toContainText('ステンレススチールクラウン');
    await expect(page.locator('#stage h2')).toContainText('かぶせ');
    await expect(page.locator('#stage ruby').first()).toBeVisible();
    await expect(languageButton(page)).toHaveAccessibleName('言語: 日本語');
    await chooseLanguage(page, 'English');
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    await expect(languageButton(page)).toHaveAccessibleName('Language: English');
  });

  test('serves all 7 clinician GLBs and the 2x print download', async ({ request }) => {
    for (const name of ['healthy', 'decay', 'filling', 'prepared', 'hall', 'crown', 'animation']) {
      const res = await request.get(`/stainless-steel-crown/models/${name}.glb`);
      expect(res.status()).toBe(200);
    }
    const zip = await request.get('/stainless-steel-crown/downloads/vivatheca-stainless-steel-crown-2x.zip');
    expect(zip.status()).toBe(200);
  });

  test('kids view: 5-step story, Watch It Move 3D animation, Stop Signal, 5 helpers, Game Plan and video', async ({ page }) => {
    await page.goto('/stainless-steel-crown/index.html');
    await expect(page.getByRole('link', { name: 'For kids: a simple, friendly page' })).toHaveAttribute('href', '/stainless-steel-crown/kids/');
    await page.goto('/stainless-steel-crown/kids/index.html');
    await expect(page.getByRole('heading', { level: 1, name: 'A shiny crown for a baby tooth' })).toBeVisible();

    const viewer = page.locator('#mv');
    await expect(viewer).toHaveAttribute('src', '/stainless-steel-crown/kids/models/healthy.glb');
    await expect(viewer).toHaveAttribute('animation-crossfade-duration', '0');

    const steps = page.getByRole('group', { name: 'Choose a step' }).getByRole('button');
    await expect(steps).toHaveCount(5);
    await expect(page.locator('#stage .count')).toHaveText('Step 1 of 5');
    await expect(page.locator('#prev')).toBeDisabled();
    await page.locator('#next').click();
    await expect(viewer).toHaveAttribute('src', '/stainless-steel-crown/kids/models/decay.glb');
    await expect(page.locator('#stage h2')).toHaveText('A tooth with holes');

    await steps.filter({ hasText: 'Bouncy rings' }).click();
    await expect(viewer).toHaveAttribute('src', '/stainless-steel-crown/kids/models/hall.glb');
    await expect(page.locator('#stage .count')).toHaveText('Step 4 of 5');

    await steps.filter({ hasText: 'Crown on' }).click();
    await expect(page.locator('#stage .count')).toHaveText('Step 5 of 5');
    await expect(page.locator('#next')).toBeDisabled();
    await expect(page).toHaveURL(/#crown$/);

    // Watch It Move! 3-clip animation + Stop Signal rehearsal
    await page.locator('[data-kids-clip="hall"]').click();
    await expect(viewer).toHaveAttribute('src', '/stainless-steel-crown/kids/models/animation.glb');
    await expect(page.locator('#kids-anim-controls')).toBeVisible();
    await expect(page.locator('#anim-play')).not.toHaveAttribute('aria-pressed', /.*/);
    await page.locator('#stop-signal-btn').click();
    await expect(page.locator('#stop-banner')).toBeVisible();
    await expect(page.locator('#stop-banner')).toContainText('Hand up!');

    // Clicking a story step exits animation mode back to that GLB
    await steps.filter({ hasText: 'Healthy tooth' }).click();
    await expect(viewer).toHaveAttribute('src', '/stainless-steel-crown/kids/models/healthy.glb');
    await expect(page.locator('#kids-anim-controls')).toBeHidden();

    // Embedded kids narrated video container + MP4 served
    const videoBox = page.locator('#video');
    await expect(videoBox).toHaveAttribute('data-video', 'stainless-steel-crown-kids');
    const videoSrc = await videoBox.locator('video source').getAttribute('src');
    expect(videoSrc).toBe('/videos/stainless-steel-crown-kids/stainless-steel-crown-kids-en.mp4');
    expect((await page.request.head(videoSrc!)).status()).toBe(200);

    // 5 Friendly Tooth Helpers interactive Tell-Show-Do cards
    const helpers = page.locator('[data-helper]');
    await expect(helpers).toHaveCount(5);
    await helpers.filter({ hasText: 'Bouncy rings' }).click();
    await expect(page.locator('#helper-detail h3')).toHaveText('Bouncy rings');
    await expect(page.locator('#helper-jump')).toBeVisible();

    // 3-tick My Visit Game Plan readiness badge
    await expect(page.locator('#ready-badge')).toBeHidden();
    await page.locator('[data-gp="1"]').check();
    await page.locator('[data-gp="2"]').check();
    await page.locator('[data-gp="3"]').check();
    await expect(page.locator('#ready-badge')).toBeVisible();
    await expect(page.locator('#ready-badge')).toContainText('ready for your visit');

    const note = page.locator('#mv + p');
    await expect(note).toContainText('Not yet clinically reviewed.');
    await expect(note).toContainText('Educational model only.');
    await expect(note.locator('a[href="/disclaimer"]').first()).toBeVisible();
    await expect(page.locator('.refs li')).toHaveCount(7);
    await expect(page.locator('main a[href="/stainless-steel-crown/"]').first()).toBeVisible();
  });

  test('kids view in Japanese and Vietnamese', async ({ page, context, baseURL }) => {
    await context.addCookies([{ name: 'vivatheca-lang', value: 'ja', url: baseURL! }]);
    await page.goto('/stainless-steel-crown/kids/index.html#prepared');
    await expect(page.locator('h1')).toContainText('ぴかぴか');
    await expect(page.locator('#stage .count')).toHaveText('5つのうち3つめ');
    await expect(page.locator('#stage ruby').first()).toBeVisible();
    await expect(page.getByText('For kids and their grown-ups')).toBeHidden();
    await context.addCookies([{ name: 'vivatheca-lang', value: 'vi', url: baseURL! }]);
    await page.goto('/stainless-steel-crown/kids/index.html');
    await expect(page.locator('h1 [lang="vi"]')).toHaveText('Mão răng sáng bóng cho răng sữa');
    await expect(page.locator('h1 [lang="vi"]')).toBeVisible();
    await expect(page.locator('h1 [lang="en"]')).toBeHidden();
    await expect(page.locator('#stage .count')).toHaveText('Bước 1 / 5');
  });

  test('serves all 6 kids models (blue baby teeth, yellow adult teeth)', async ({ request }) => {
    for (const name of ['healthy', 'decay', 'prepared', 'hall', 'crown', 'animation']) {
      const res = await request.get(`/stainless-steel-crown/kids/models/${name}.glb`);
      expect(res.status()).toBe(200);
      const buf = Buffer.from(await res.body());
      const json = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString());
      const colour = (n: string) => json.materials.find((m: { name: string }) => m.name === n).pbrMetallicRoughness.baseColorFactor;
      expect(colour('teeth')).toEqual([0.1, 0.22, 0.62, 1]);
      expect(colour('baby_molar_1')).toEqual([0.1, 0.22, 0.62, 1]);
      expect(colour('premolar')).toEqual([0.768, 0.624, 0.102, 1]);
      expect(colour('adult_molar')).toEqual([0.768, 0.624, 0.102, 1]);
    }
  });
});
