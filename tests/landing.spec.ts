import { expect, test } from '@playwright/test';

test('production metadata uses the vivatheca.com canonical origin', async ({ page }) => {
  await page.goto('/');

  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://vivatheca.com');
  await expect(page.locator('meta[property="og:url"]')).toHaveAttribute('content', 'https://vivatheca.com');
  await expect(page.locator('meta[property="og:image"]')).toHaveAttribute('content', 'https://vivatheca.com/assets/og-image.jpg');
  await expect(page.locator('meta[name="twitter:image"]')).toHaveAttribute('content', 'https://vivatheca.com/assets/og-image.jpg');
});

test('visitor can reach and use the featured model explanation', async ({ page }) => {
  // Three Draco models render in software WebGL here, which is slow on CI machines.
  test.setTimeout(120_000);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /Clinical models\s*made clear/ })).toBeVisible();
  await expect(page.locator('.hero-title .hero-line')).toHaveText(['Clinical models', 'made clear']);
  await expect(page.getByText('Open access', { exact: true })).toBeVisible();
  await expect(page.getByText('View digitally or print', { exact: true })).toBeVisible();

  await page.getByRole('link', { name: /Try the 3D viewer/ }).click();
  await expect(page.getByRole('heading', { name: 'Try an interactive model' })).toBeVisible();
  await expect(page.locator('#collection .section-label')).toHaveText('Interactive model');
  const viewer = page.locator('#collection model-viewer');
  // The interactive section shows the alveolar bone graft series; React sets src as a property, not an attribute.
  const src = () => viewer.evaluate((element) => (element as HTMLElement & { src: string }).src);
  await expect.poll(src).toContain('/models/abg/abg-1-pre-op.glb');
  // Reduced motion (set below) keeps the model still: continuous rotation in software WebGL starves the page on CI.
  await expect(viewer).not.toHaveAttribute('auto-rotate');
  await expect(page.getByRole('button', { name: 'Resume rotation' })).toBeVisible();

  // The gum part comes off once the Draco model has loaded from this site.
  await page.getByRole('button', { name: 'Take off the gum' }).click();
  await expect(page.getByRole('button', { name: 'Put the gum back' })).toHaveAttribute('aria-pressed', 'true');

  await page.getByRole('button', { name: 'Clinician detail' }).click();
  await expect(page.getByText(/^Left unilateral alveolar cleft in the mixed dentition/)).toBeVisible();
  await page.getByText('Sources and how this model was made').click();
  await expect(page.locator('#model-ref-10')).toContainText('Kokich');
  await expect(page.locator('#collection strong').filter({ hasText: 'Not yet clinically reviewed.' })).toBeVisible();

  await page.getByRole('button', { name: 'After the graft' }).click();
  await expect.poll(src).toContain('/models/abg/abg-2-during-braces.glb');
  // Braces come off as a removable part (as on the CBCT-2026/ABG stage 2 page).
  await page.getByRole('button', { name: 'Take off the braces' }).click();
  await expect(page.getByRole('button', { name: 'Put the braces back' })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Years later' }).click();
  await expect.poll(src).toContain('/models/abg/abg-3-long-term.glb');
  await expect(page.getByText(/^Late adolescence after secondary alveolar bone grafting and orthodontics/)).toBeVisible();
  // Ways to fill the gap: implant, bridge and partial denture are parts of one model; moving the eye tooth is a second model.
  const options = page.getByRole('group', { name: 'Ways to fill the gap' });
  await options.getByRole('button', { name: 'Implant' }).click();
  await expect(options.getByRole('button', { name: 'Implant' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.option-note')).toContainText('A small post in the new bone');
  await options.getByRole('button', { name: 'Move the eye tooth' }).click();
  await expect.poll(src).toContain('/models/abg/abg-3b-substitution.glb');
  // Other parts can be hidden and shown again.
  const parts = page.locator('#collection').getByRole('group', { name: 'Parts of the model' });
  await parts.getByRole('button', { name: 'Bone', exact: true }).click();
  await expect(parts.getByRole('button', { name: 'Bone', exact: true })).toHaveAttribute('aria-pressed', 'false');
  await parts.getByRole('button', { name: 'Show all parts' }).click();
  await expect(parts.getByRole('button', { name: 'Bone', exact: true })).toHaveAttribute('aria-pressed', 'true');

  // The wisdom tooth stays the interactive hero; the picker shows at least eight models first, rounded up to
  // whole rows of the grid (no half-empty last row), with a button for the rest.
  await expect(page.locator('.hero-visual img')).toHaveAttribute('src', '/assets/renders/wisdom-tooth-hero.webp');
  const heroMv = page.locator('.hero-theatre model-viewer');
  const heroSrc = () => heroMv.evaluate((element) => (element as HTMLElement & { src: string }).src);
  await expect.poll(heroSrc).toContain('/models/impacted-molar-half-head.glb');
  await page.locator('.hero-mode-switch').getByRole('button', { name: 'Normal', exact: true }).click();
  await expect.poll(heroSrc).toContain('/models/wisdom-tooth-normal-half-head.glb');
  const heroOuter = page.locator('.hero-layer-pills').getByRole('button', { name: 'Outer head', exact: true });
  await heroOuter.click();
  await expect(heroOuter).toHaveAttribute('aria-pressed', 'false');

  const quick = page.locator('#quick-show');
  const tiles = quick.locator('.quick-grid > li');
  const columns = () => quick.locator('.quick-grid').evaluate((el) => getComputedStyle(el).gridTemplateColumns.split(' ').length);
  await expect.poll(async () => (await tiles.count()) % (await columns())).toBe(0);
  const firstCount = await tiles.count();
  expect(firstCount).toBeGreaterThanOrEqual(8);
  await quick.getByRole('button', { name: /Show all/ }).click();
  await expect(tiles.nth(firstCount)).toBeVisible();
  await expect(quick.getByRole('link', { name: 'See every model in the library' })).toHaveAttribute('href', '/models');
});

test('homepage navigation, evidence and contribution paths', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto('/');

  const primaryNavigation = page.getByRole('navigation', { name: 'Primary navigation' });
  await expect(primaryNavigation.getByRole('link')).toHaveText(['Model collection', 'Show a patient', '3D print', 'Create', 'Students', 'About']);
  await expect(primaryNavigation.getByRole('link', { name: 'Create', exact: true })).toHaveAttribute('href', '/create');
  await expect(primaryNavigation.getByRole('link', { name: 'Model collection', exact: true })).toHaveAttribute('href', '/models');
  await expect(primaryNavigation.getByRole('link', { name: 'Show a patient', exact: true })).toHaveAttribute('href', '/show');
  await expect(primaryNavigation.getByRole('link', { name: '3D print', exact: true })).toHaveAttribute('href', '/print');

  const origin = page.locator('.origin-band');
  await expect(origin).toContainText('Founded and operated in Australia');
  await expect(origin.getByRole('img', { name: 'Australian National Flag' })).toBeVisible();

  const publications = page.locator('#publications');
  await expect(publications.getByRole('heading', { name: 'Research on 3D models in patient communication' })).toBeVisible();
  await expect(publications.getByRole('link', { name: /Read the peer-reviewed article/ })).toHaveCount(3);
  await expect(publications.getByText('AI-generated illustration.', { exact: true })).toHaveCount(0);

  const contribute = page.locator('#contribute');
  await expect(contribute.getByRole('heading', { name: 'Help build the collection' })).toBeVisible();
  for (const pathway of ['Report an inaccuracy', 'Join clinical review', 'Request or submit a model']) {
    await expect(contribute.getByRole('heading', { name: pathway })).toBeVisible();
  }
});

test('trust section explains transparent and privacy-preserving clinical review', async ({ page }) => {
  await page.goto('/');
  const trust = page.locator('#trust');

  await expect(trust.getByRole('heading', { name: 'How models are checked' })).toBeVisible();
  await expect(trust).toContainText('peer-reviewed sources');
  await expect(trust).toContainText('title, initials, occupation and country of practice');
  await expect(trust).toContainText('change log');
  await expect(trust).toContainText('Review status today');
  await expect(trust.getByRole('link', { name: 'Report an inaccuracy' })).toHaveAttribute('href', '/report');
  await expect(trust).toContainText('peer-reviewed research, specialty society guidelines');
});

test('print section offers the STL download and sponsorship contact', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Print a model on a desktop 3D printer' })).toBeVisible();
  await expect(page.getByRole('link', { name: /Customise & export 3MF/ })).toHaveAttribute('href', '/print?model=impacted-wisdom-tooth');
  await expect(page.getByRole('link', { name: /Download both STL files/ })).toHaveAttribute('href', '/models/impacted-wisdom-tooth');
  const sponsor = page.locator('#sponsor');
  await expect(sponsor.getByRole('heading', { name: 'Sponsor a model' })).toBeVisible();
  await expect(sponsor.getByRole('link', { name: /Start a sponsorship conversation/ })).toHaveAttribute('href', /^mailto:vivatheca@gmail\.com/);
});

test('landing-page images are model screenshots, not AI illustrations', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('AI-generated illustration.', { exact: true })).toHaveCount(0);
  // Real clinical images carry their own source and licence credit; other figures are model screenshots.
  const sources = await page.locator('main figure:not(.clinical-figure) img').evaluateAll((images) => images.map((image) => image.getAttribute('src')));
  expect(sources.length).toBeGreaterThan(0);
  for (const src of sources) expect(src).toMatch(/^\/assets\/renders\//);
  const visibleCopy = await page.locator('body').innerText();
  expect(visibleCopy).not.toMatch(/Vivatheca (site|service)\b/i);
});

test('model rotation starts paused when reduced motion is requested', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await expect(page.locator('#collection model-viewer')).not.toHaveAttribute('auto-rotate');
  await expect(page.getByRole('button', { name: 'Resume rotation' })).toBeVisible();
});

test('landing page remains usable on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 412, height: 915 });
  await page.goto('/');
  await page.getByRole('button', { name: 'Open navigation' }).click();
  const mobileNavigation = page.getByRole('navigation', { name: 'Mobile navigation' });
  await expect(mobileNavigation).toBeVisible();
  await expect(mobileNavigation.getByRole('link', { name: 'Create', exact: true })).toHaveAttribute('href', '/create');
  await expect(mobileNavigation.getByRole('link', { name: '3D print', exact: true })).toHaveAttribute('href', '/print');
  await mobileNavigation.getByRole('link', { name: 'Try the 3D viewer', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Built for the consultation chair' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)).toBe(false);
});

test('footer gives visitors clear ways to explore, participate and connect', async ({ page }) => {
  await page.goto('/');
  const footer = page.getByRole('contentinfo');

  await expect(footer.getByRole('navigation', { name: 'Explore' })).toBeVisible();
  await expect(footer.getByRole('navigation', { name: 'Participate' })).toBeVisible();
  await expect(footer.getByRole('navigation', { name: 'About' })).toBeVisible();
  await expect(footer.getByRole('link', { name: 'Model library' })).toHaveAttribute('href', '/models');
  await expect(footer.getByRole('link', { name: 'Contact', exact: true })).toHaveAttribute('href', 'mailto:vivatheca@gmail.com');
  await expect(footer.getByRole('link', { name: 'Privacy', exact: true }).first()).toHaveAttribute('href', '/privacy');
  await expect(footer).toContainText('Vivatheca is for general education only. It is not medical advice');
  await expect(footer.getByRole('link', { name: 'Disclaimer', exact: true })).toHaveAttribute('href', '/disclaimer');
});

test('every page ends with a contact section for Instagram, X and email', async ({ page }) => {
  for (const path of ['/', '/create', '/disclaimer', '/models', '/about']) {
    await page.goto(path);
    const contact = page.getByRole('contentinfo').getByRole('region', { name: 'Contact us' });
    await expect(contact).toBeVisible();
    await expect(contact).toContainText('Instagram');
    await expect(contact).toContainText('X');
    await expect(contact.getByRole('link', { name: /Email vivatheca@gmail.com/ })).toHaveAttribute('href', 'mailto:vivatheca@gmail.com');
  }
});

test('footer Explore lists disciplines only, no longer than its neighbours', async ({ page }) => {
  await page.goto('/about');
  const footer = page.getByRole('contentinfo');
  const explore = footer.getByRole('navigation', { name: 'Explore' });
  await expect(explore.getByRole('link', { name: 'Endodontics' })).toHaveAttribute('href', '/models?discipline=endodontics');
  const count = async (name: string) => footer.getByRole('navigation', { name, exact: true }).getByRole('link').count();
  const exploreCount = await count('Explore');
  expect(exploreCount).toBeLessThanOrEqual((await count('Participate')) + 1);
  expect(exploreCount).toBeLessThanOrEqual((await count('Use the models')) + 1);
});

test('collection can be filtered by discipline', async ({ page }) => {
  await page.goto('/models?discipline=endodontics');
  const cards = page.locator('.library-grid > li');
  await expect(cards).toHaveCount(2);
  await expect(page.locator('.discipline-filter a[aria-current="page"]')).toHaveText('Endodontics');
  await page.goto('/models');
  expect(await cards.count()).toBeGreaterThan(10);
});

test('static model pages end with the contact footer', async ({ page }) => {
  for (const path of ['/head-neck/index.html', '/head-neck/scc/index.html', '/oroantral/index.html', '/orthognathic/index.html', '/periodontitis/index.html']) {
    await page.goto(path);
    const contact = page.getByRole('contentinfo').filter({ hasText: 'Contact us' });
    await expect(contact).toContainText('Instagram');
    await expect(contact.getByRole('link', { name: /vivatheca@gmail\.com/ })).toHaveAttribute('href', 'mailto:vivatheca@gmail.com');
  }
});

test('hero title never overlaps the 3D stage across wide desktop, laptop and tablet viewports in EN, JA and VI', async ({ page, context }) => {
  test.setTimeout(120_000);
  const viewports = [
    { width: 2146, height: 1008 },
    { width: 1920, height: 1080 },
    { width: 1440, height: 900 },
    { width: 1190, height: 912 },
    { width: 960, height: 900 },
    { width: 390, height: 844 },
  ];
  for (const lang of ['en', 'ja', 'vi']) {
    await context.addCookies([{ name: 'vivatheca-lang', value: lang, url: 'http://127.0.0.1:3000' }]);
    await page.setViewportSize(viewports[0]);
    await page.goto('/', { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);
    for (const vp of viewports) {
      await page.setViewportSize(vp);
      const metrics = await page.evaluate(() => {
        const title = document.querySelector('.hero-title');
        const stage = document.querySelector('.hero-theatre');
        if (!title || !stage) return null;
        const range = document.createRange();
        range.selectNodeContents(title);
        const titleRects = [...range.getClientRects()].filter((r) => r.width > 0 && r.height > 0);
        const titleRight = Math.max(...titleRects.map((r) => r.right));
        const stageRect = stage.getBoundingClientRect();
        return {
          titleRight,
          stageLeft: stageRect.left,
          stageRight: stageRect.right,
          scrollWidth: document.documentElement.scrollWidth,
          clientWidth: document.documentElement.clientWidth,
        };
      });
      expect(metrics, `${lang} ${vp.width}x${vp.height}: hero elements present`).not.toBeNull();
      expect(metrics!.scrollWidth, `${lang} ${vp.width}x${vp.height}: no horizontal overflow`).toBeLessThanOrEqual(metrics!.clientWidth);
      if (vp.width >= 1151) {
        expect(metrics!.titleRight, `${lang} ${vp.width}x${vp.height}: title clears 3D stage`).toBeLessThanOrEqual(metrics!.stageLeft - 16);
        expect(metrics!.stageRight, `${lang} ${vp.width}x${vp.height}: 3D stage inside viewport`).toBeLessThanOrEqual(vp.width);
      }
    }
  }

  // Regression guard against the 901px-1200px double-nav header on inner app pages.
  await context.addCookies([{ name: 'vivatheca-lang', value: 'en', url: 'http://127.0.0.1:3000' }]);
  await page.setViewportSize({ width: 1050, height: 800 });
  await page.goto('/models', { waitUntil: 'load' });
  await expect(page.locator('.page-header .page-nav')).toBeHidden();
  await expect(page.locator('.page-header').getByRole('button', { name: 'Open navigation' })).toBeVisible();
});

