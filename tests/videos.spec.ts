import { expect, test } from '@playwright/test';
import { catalogue } from '../app/models/catalogue';
import { deferredVideos, videos } from '../app/videos';

const activeModels = catalogue.filter((m) => !deferredVideos.includes(m.slug));

// Every model in the collection has a narrated video of at most 45 seconds (tools/video),
// shown on its page with the review status, the model disclaimer and the video's sources.
// Rebuilt models marked deferred in tools/video/scripts/<slug>.json hide stale videos until batch re-render.
test('every active model in the collection has a video of 45 seconds or less', () => {
  for (const model of activeModels) {
    const v = videos[model.slug];
    expect(v, model.slug).toBeTruthy();
    for (const lang of ['en', 'ja'] as const) {
      expect(v[lang].seconds, `${model.slug} ${lang}`).toBeLessThanOrEqual(45);
      expect(v[lang].lines.length).toBeGreaterThan(0);
      for (const line of v[lang].lines) for (const n of line.cite) expect(n).toBeLessThanOrEqual(v.sources.length);
    }
  }
});

test('the collection marks each active model with a video and links to it', async ({ page }) => {
  await page.goto('/models');
  await expect(page.locator('.library-video-badge')).toHaveCount(activeModels.length);
  const links = page.locator('.library-video-link');
  await expect(links).toHaveCount(activeModels.length);
  await expect(links.first()).toHaveAttribute('href', /#video$/);
});

for (const model of activeModels) {
  test(`${model.slug} page shows its video with disclaimer and sources`, async ({ page }) => {
    // Local `vinext start` does not serve a folder's index.html; Cloudflare does.
    await page.goto(`${model.href.endsWith('/') ? model.href + 'index.html' : model.href}#video`);
    const box = page.locator('#video');
    await expect(box).toBeVisible();
    const video = box.locator('video');
    await expect(video).toHaveCount(1);
    const src = await video.locator('source').getAttribute('src');
    expect(src).toBe(`/videos/${model.slug}/${model.slug}-en.mp4`);
    expect((await page.request.head(src!)).status()).toBe(200);
    expect((await page.request.get(await video.locator('track').getAttribute('src') as string)).status()).toBe(200);
    await expect(box).toContainText('Not yet clinically reviewed.');
    await expect(box).toContainText('Not for diagnosis, treatment planning, surgical guides or use in or on the body.');
    await expect(box.getByRole('link', { name: 'Full disclaimer' })).toHaveAttribute('href', '/disclaimer');
    await expect(box.locator('li[id^="vsrc-"]')).toHaveCount(videos[model.slug].sources.length);
  });
}
