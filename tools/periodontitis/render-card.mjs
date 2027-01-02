// Capture the 1200x800 Deep Studio Obsidian split showcase card render
// directly from the real built Periodontitis v2.0 GLBs:
//   Left:  healthy.glb (solid coral-pink gingiva, 28 teeth)
//   Right: stage-4.glb (semi-translucent X-ray gums revealing root loss, calculus,
//          furcations, missing teeth, tipped molar & flared incisors)
//
// Usage: node tools/periodontitis/render-card.mjs
import { createServer } from 'node:http';
import { readFile, rm } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import { extname, join, normalize, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from '@playwright/test';

const root = resolve(fileURLToPath(new URL('../..', import.meta.url)));
const pub = join(root, 'public');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.glb': 'model/gltf-binary', '.wasm': 'application/wasm' };

const PAGE = `<!doctype html><html><body style="margin:0;background:#090b0f;display:flex;position:relative">
<style>
  model-viewer{width:50vw;height:100vh;background:#090b0f;--poster-color:#090b0f}
  model-viewer::part(default-progress-bar){display:none}
  #div{position:fixed;left:50%;top:6%;bottom:6%;width:1px;background:rgba(20,201,215,0.35);z-index:5}
</style>
<script>self.ModelViewerElement={dracoDecoderLocation:location.origin+'/development/vendor/draco/'}</script>
<script type="module" src="/development/vendor/model-viewer/model-viewer.min.js"></script>
<div id="div"></div>
<model-viewer id="mv-l" src="/periodontitis/models/healthy.glb" environment-image="neutral" shadow-intensity="0.7" exposure="1.08" camera-orbit="-28deg 82deg 0.168m" camera-target="-0.002m -0.002m 0.004m" field-of-view="28deg" interpolation-decay="1"></model-viewer>
<model-viewer id="mv-r" src="/periodontitis/models/stage-4.glb" environment-image="neutral" shadow-intensity="0.7" exposure="1.08" camera-orbit="-28deg 82deg 0.168m" camera-target="-0.002m -0.002m 0.004m" field-of-view="28deg" interpolation-decay="1"></model-viewer>
</body></html>`;

const server = createServer(async (req, res) => {
  const path = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (path === '/render.html') return res.writeHead(200, { 'content-type': 'text/html' }).end(PAGE);
  try {
    res.writeHead(200, { 'content-type': TYPES[extname(path)] || 'application/octet-stream' }).end(await readFile(join(pub, path)));
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
const browser = await chromium.launch({
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage({ viewport: { width: 600, height: 400 }, deviceScaleFactor: 2 });
await page.goto(`http://127.0.0.1:${server.address().port}/render.html`);
await page.waitForFunction(() => [...document.querySelectorAll('model-viewer')].every((m) => m.loaded), null, { timeout: 60000 });
await page.evaluate(async () => {
  const hideMats = ['lost-bone', 'lost_bone_upper', 'overhang_lower', 'overhang_upper', 'overhang_trap_lower', 'overhang_trap_upper', 'smoking_stain_lower', 'smoking_stain_upper'];
  for (const mv of document.querySelectorAll('model-viewer')) {
    const isRight = mv.id === 'mv-r';
    for (const mat of mv.model.materials) {
      if (hideMats.includes(mat.name)) {
        mat.setAlphaMode('BLEND');
        const c = mat.pbrMetallicRoughness.baseColorFactor;
        mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], 0]);
      } else if (isRight && /^gum/.test(mat.name)) {
        mat.setAlphaMode('BLEND');
        const c = mat.pbrMetallicRoughness.baseColorFactor;
        mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], 0.34]);
      }
    }
    mv.jumpCameraToGoal();
  }
  await new Promise((r) => setTimeout(r, 1500));
});
const png = join(pub, 'assets', 'renders', 'periodontitis.png');
const webp = join(pub, 'assets', 'renders', 'periodontitis.webp');
await page.screenshot({ path: png });
await browser.close();
server.close();
execFileSync('python3', ['-c', `from PIL import Image; Image.open(${JSON.stringify(png)}).convert('RGB').save(${JSON.stringify(webp)}, quality=84)`]);
await rm(png);
console.log('wrote', webp);
