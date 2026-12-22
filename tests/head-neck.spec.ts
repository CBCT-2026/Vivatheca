import { expect, test } from '@playwright/test';
import { chooseLanguage } from './language';

// The four condition pages each follow one published case (tools/head-neck/pages.py builds them).
const pages = [
  { slug: 'scc', h1: 'Squamous cell carcinoma of the mandibular gingiva', ref: 'Yamamoto', ja: '下顎歯肉扁平上皮癌', mv: true },
  { slug: 'ameloblastoma', h1: 'Ameloblastoma of the mandible', ref: 'Sikri', ja: '下顎エナメル上皮腫', mv: false },
  { slug: 'okc', h1: 'Odontogenic keratocyst of the mandible', ref: 'Abdelfadil', ja: '下顎の歯原性角化嚢胞', mv: false },
  { slug: 'mec', h1: 'Low-grade mucoepidermoid carcinoma of the hard palate', ref: 'Ellam', ja: '硬口蓋の低悪性度粘表皮癌', mv: false },
];

for (const p of pages) {
  test.describe(`head and neck: ${p.slug} page`, () => {
    test('shows the case, the model viewer, diagrams, disclaimer and sources', async ({ page }) => {
      await page.goto(`/head-neck/${p.slug}/index.html`);
      await expect(page.getByRole('heading', { level: 1 })).toContainText(p.h1);
      if (p.mv) {
        await expect(page.locator('model-viewer#mv')).toHaveAttribute('src', '/head-neck/models/scc-v2.glb');
      } else {
        await expect(page.locator('#viewer')).toHaveAttribute('data-model', `/head-neck/models/${p.slug}-case.glb`);
      }
      await expect(page.locator('header a[href="/head-neck/"]')).toBeVisible();
      await expect(page.locator('section.disclaimer').getByText('Not yet clinically reviewed.').first()).toBeVisible();
      await expect(page.locator('#ref-1')).toContainText(p.ref);
      const diagrams = page.locator('figure.diagram img');
      expect(await diagrams.count()).toBeGreaterThan(0);
      for (const img of await diagrams.all()) {
        const ok = await img.evaluate(async (el: HTMLImageElement) => {
          el.loading = 'eager';
          if (!el.complete) await new Promise((r) => { el.onload = el.onerror = r; });
          return el.naturalWidth > 0;
        });
        expect(ok).toBe(true);
      }
      const glb = await page.request.get(p.mv ? '/head-neck/models/scc-v2.glb' : `/head-neck/models/${p.slug}-case.glb`);
      expect(glb.ok()).toBeTruthy();
    });

    test('stage buttons change the caption', async ({ page }) => {
      await page.goto(`/head-neck/${p.slug}/index.html`);
      if (p.mv) {
        await expect(page.locator('#stage [data-for="5"]')).toBeVisible();
        await page.locator('button[data-stage="1"]').click();
        await expect(page.locator('#stage [data-for="1"]')).toBeVisible();
        await expect(page.locator('button[data-stage="1"]')).toHaveAttribute('aria-pressed', 'true');
        await page.locator('button[data-stage="0"]').click();
        await expect(page.locator('#stage [data-for="0"]')).toBeVisible();
        await page.locator('#btn-recon-bar').click();
        await expect(page.locator('#btn-recon-bar')).toHaveAttribute('aria-pressed', 'true');
      } else {
        await expect(page.locator('#stage [data-for="pre"]')).toBeVisible();
        await page.locator('button[data-stage="recon"]').click();
        await expect(page.locator('#stage [data-for="recon"]')).toBeVisible();
        await expect(page.locator('#stage [data-for="pre"]')).toBeHidden();
        await expect(page.locator('button[data-stage="recon"]')).toHaveAttribute('aria-pressed', 'true');
      }
    });

    test('switches to Japanese with furigana', async ({ page }) => {
      await page.goto(`/head-neck/${p.slug}/index.html`);
      await chooseLanguage(page, '日本語');
      await expect(page.locator('html')).toHaveAttribute('lang', 'ja');
      await expect(page.getByRole('heading', { level: 1 })).toContainText(p.ja.slice(0, 2));
      await expect(page.locator('h1 ruby').first()).toBeVisible();
    });
  });
}

test('the head and neck hub links to all four case pages', async ({ page }) => {
  await page.goto('/head-neck/index.html');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Head and neck');
  for (const p of pages) await expect(page.locator(`#cases a[href="/head-neck/${p.slug}/"]`)).toHaveCount(1);
});

test('old hub links to a moved case go to its new page', async ({ page }) => {
  await page.goto('/head-neck/index.html?case=okc');
  await expect(page).toHaveURL(/\/head-neck\/okc\/?$/);
});
