// Capture the 1200x800 Deep Studio Obsidian split showcase card render
// directly from the built Stainless Steel Crown v2.0 GLBs:
//   Left:  decay.glb (MOD decay on primary molar 75 between 74 and 36)
//   Right: crown.glb (metallic SSC on 75 with translucent gum/bone revealing 35 & 34)
//
// Usage: node tools/ssc/render-card.mjs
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
  #div{position:fixed;left:50%;top:6%;bottom:6%;width:1px;background:rgba(20,201,215,0.38);z-index:5}
</style>
<script>self.ModelViewerElement={dracoDecoderLocation:location.origin+'/development/vendor/draco/'}</script>
<script type="module" src="/development/vendor/model-viewer/model-viewer.min.js"></script>
<div id="div"></div>
<model-viewer id="mv-l" src="/stainless-steel-crown/models/decay.glb" environment-image="neutral" shadow-intensity="0.7" exposure="1.08" camera-orbit="-18deg 62deg 0.082m" camera-target="0.001m -0.002m 0m" field-of-view="28deg" interpolation-decay="1"></model-viewer>
<model-viewer id="mv-r" src="/stainless-steel-crown/models/crown.glb" environment-image="neutral" shadow-intensity="0.7" exposure="1.08" camera-orbit="-18deg 68deg 0.082m" camera-target="0.001m -0.002m 0m" field-of-view="28deg" interpolation-decay="1"></model-viewer>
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
  const mvR = document.getElementById('mv-r');
  for (const mat of mvR.model.materials) {
    if (mat.name === 'gum' || mat.name === 'bone') {
      mat.setAlphaMode('BLEND');
      const c = mat.pbrMetallicRoughness.baseColorFactor;
      mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], 0.28]);
    }
  }
  for (const mv of document.querySelectorAll('model-viewer')) mv.jumpCameraToGoal();
  await new Promise((r) => setTimeout(r, 1400));
});
const png = join(pub, 'assets', 'renders', 'stainless-steel-crown.png');
const webp = join(pub, 'assets', 'renders', 'stainless-steel-crown.webp');
await page.screenshot({ path: png });
await browser.close();
server.close();
execFileSync('python3', ['-c', `from PIL import Image; Image.open(${JSON.stringify(png)}).convert('RGB').save(${JSON.stringify(webp)}, quality=86)`]);
await rm(png);
console.log('wrote', webp);
