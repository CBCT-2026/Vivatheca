// Renders an 8-panel multi-angle diagnostic QA contact sheet for any Vivatheca 3D GLB.
// Includes lateral, medial/lingual (exposes lingual cortex perforations!), frontal (exposes
// ghost-head/lip/chin alignment!), posterior, occlusal, submental, and close-up buccal + lingual views.
//
// Usage:
//   PLAYWRIGHT_BROWSERS_PATH=/tmp/pw-browsers node tools/qa/render-qa-sheet.mjs public/models/impacted-molar-half-head.glb /tmp/qa_sheet.png

import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, resolve } from 'node:path';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';

const [glbArg, outArg] = process.argv.slice(2);
if (!glbArg || !outArg) {
  console.error('Usage: node tools/qa/render-qa-sheet.mjs <glb-path> <out-png>');
  process.exit(1);
}

const require = createRequire(resolve('package.json'));
const { chromium } = require('@playwright/test');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.wasm': 'application/wasm',
};
const pub = resolve('public');
const glbPath = resolve(glbArg);

const PANELS = [
  { label: '1. Lateral (Buccal) — Full Head', orbit: '86deg 88deg 0.42m', target: '0.025m 0.048m -0.045m', fov: '28deg' },
  { label: '2. Medial (Lingual / Sagittal)', orbit: '-90deg 88deg 0.42m', target: '0.025m 0.048m -0.045m', fov: '28deg' },
  { label: '3. Anterior (Frontal Profile)', orbit: '0deg 88deg 0.42m', target: '0.025m 0.048m -0.020m', fov: '28deg' },
  { label: '4. Posterior (Occipital)', orbit: '180deg 88deg 0.42m', target: '0.025m 0.048m -0.060m', fov: '28deg' },
  { label: '5. Superior (Occlusal / Top)', orbit: '86deg 12deg 0.42m', target: '0.025m 0.040m -0.045m', fov: '28deg' },
  { label: '6. Inferior (Submental / Chin)', orbit: '86deg 168deg 0.42m', target: '0.025m 0.020m -0.035m', fov: '28deg' },
  { label: '7. Close-Up Buccal Window (38 + IAN)', orbit: '86deg 88deg 0.13m', target: '0.030m -0.005m -0.015m', fov: '26deg', hideGhost: true },
  { label: '8. Close-Up Lingual Plate (38 Check)', orbit: '-92deg 86deg 0.13m', target: '0.026m -0.003m -0.016m', fov: '26deg', hideGhost: true },
];

const html = `<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
html, body { margin: 0; width: 100%; height: 100%; background: #090b0f; overflow: hidden; font-family: system-ui, sans-serif; }
model-viewer { width: 100%; height: 100%; background: #090b0f; --poster-color: #090b0f; }
#lbl { position: fixed; left: 12px; top: 10px; z-index: 10; background: rgba(9,11,15,0.88); color: #fff; border: 1px solid rgba(20,201,215,0.65); border-radius: 6px; padding: 4px 10px; font-size: 14px; font-weight: 700; }
</style>
<script>self.ModelViewerElement = { dracoDecoderLocation: '/development/vendor/draco/' };</script>
<script type="module" src="/development/vendor/model-viewer/model-viewer.min.js"></script>
</head>
<body>
<div id="lbl"></div>
<model-viewer id="mv" src="/target.glb" max-camera-orbit="auto auto 2m" min-camera-orbit="auto auto 0.05m" shadow-intensity="0.6" environment-image="neutral" interaction-prompt="none"><div slot="progress-bar" style="display:none"></div></model-viewer>
</body>
</html>`;

const srv = http.createServer(async (req, res) => {
  const p = (req.url || '/').split('?')[0];
  if (p === '/qa.html') {
    res.writeHead(200, { 'content-type': MIME['.html'] });
    res.end(html);
    return;
  }
  if (p === '/target.glb') {
    const data = await readFile(glbPath);
    res.writeHead(200, { 'content-type': MIME['.glb'] });
    res.end(data);
    return;
  }
  try {
    const data = await readFile(join(pub, p));
    res.writeHead(200, { 'content-type': MIME[extname(p)] || 'application/octet-stream' });
    res.end(data);
  } catch {
    res.writeHead(404);
    res.end();
  }
});

await new Promise((r) => srv.listen(0, '127.0.0.1', r));
const port = srv.address().port;

const browser = await chromium.launch({
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage({ viewport: { width: 640, height: 480 } });
await page.goto(`http://127.0.0.1:${port}/qa.html`, { waitUntil: 'networkidle' });
await page.waitForFunction(() => Boolean(document.querySelector('#mv')?.loaded), { timeout: 45_000 });

const shotPaths = [];
for (let i = 0; i < PANELS.length; i++) {
  const p = PANELS[i];
  await page.evaluate((panel) => {
    const mv = document.querySelector('#mv');
    const lbl = document.querySelector('#lbl');
    lbl.textContent = panel.label;
    for (const m of mv.model?.materials ?? []) {
      if (m.name === 'ghost_head') {
        const c = m.pbrMetallicRoughness.baseColorFactor.slice(0, 3);
        m.setAlphaMode('BLEND');
        m.pbrMetallicRoughness.setBaseColorFactor([...c, panel.hideGhost ? 0.0 : 0.24]);
      }
    }
    mv.cameraOrbit = panel.orbit;
    mv.cameraTarget = panel.target;
    mv.fieldOfView = panel.fov;
    mv.jumpCameraToGoal?.();
  }, p);
  await page.waitForTimeout(350);
  const sp = `/tmp/qa_panel_${i}.png`;
  await page.screenshot({ path: sp });
  shotPaths.push(sp);
}

await browser.close();
srv.close();

// Stitch 4x2 contact sheet via Pillow
execFileSync('python3', [
  '-c',
  `
from PIL import Image
paths = ${JSON.stringify(shotPaths)}
imgs = [Image.open(p) for p in paths]
w, h = imgs[0].size
sheet = Image.new('RGB', (w * 4, h * 2), (0, 26, 55))
for idx, im in enumerate(imgs):
    sheet.paste(im, ((idx % 4) * w, (idx // 4) * h))
sheet.save(${JSON.stringify(resolve(outArg))})
print('Saved 8-view QA contact sheet:', ${JSON.stringify(resolve(outArg))})
`,
]);
