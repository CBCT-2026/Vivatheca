// Renders multi-angle QA contact sheets for Periodontitis v2.0 arch & pocket GLBs into /tmp/.
// Usage: node tools/periodontitis/render-qa.mjs
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import { chromium } from '@playwright/test';

const pub = resolve('public');
const MIME = { '.html': 'text/html', '.js': 'application/javascript', '.glb': 'model/gltf-binary', '.wasm': 'application/wasm' };

const SHOTS = [
  // Arch shots
  { file: 'healthy.glb', label: 'Healthy · Front Smile (Solid)', orbit: '0deg 86deg 0.145m', target: '0m 0m 0.004m', gums: 1.0 },
  { file: 'gingivitis.glb', label: 'Gingivitis · Right 3/4 (Solid)', orbit: '-40deg 84deg 0.140m', target: '-0.004m 0m 0.004m', gums: 1.0 },
  { file: 'stage-3.glb', label: 'Stage III · Overhang + X-Ray Gums', orbit: '-72deg 82deg 0.095m', target: '-0.022m -0.002m 0.004m', gums: 0.34, overhang: true },
  { file: 'stage-4.glb', label: 'Stage IV · Flaring + Bite Collapse (X-Ray)', orbit: '-32deg 84deg 0.142m', target: '0m 0m 0.004m', gums: 0.34 },
  { file: 'stage-4.glb', label: 'Stage IV · Lingual Smoking Stain', orbit: '180deg 68deg 0.142m', target: '0m -0.004m 0.006m', gums: 0.0, smoking: true },
  { file: 'stage-4.glb', label: 'Stage IV · Bare Bone + Furcations', orbit: '-78deg 82deg 0.115m', target: '-0.022m -0.003m -0.002m', gums: 0.0 },
  // Pocket cutaway shots
  { file: 'pocket-healthy.glb', label: 'Pocket Healthy · PPD 2.0 mm', orbit: '0deg 88deg 0.078m', target: '0m 0.0015m 0m', probe: true },
  { file: 'pocket-stage-3.glb', label: 'Pocket Stage III · Overhang + Probe 7 mm', orbit: '0deg 88deg 0.078m', target: '0m 0.0015m 0m', overhang: true, probe: true },
  { file: 'pocket-stage-4.glb', label: 'Pocket Stage IV · Smoking + Probe 9 mm', orbit: '0deg 88deg 0.078m', target: '0m 0.0015m 0m', smoking: true, probe: true },
];

const HTML = `<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;width:100%;height:100%;background:#090b0f;overflow:hidden;font-family:system-ui,sans-serif}
model-viewer{width:100%;height:100%;background:#090b0f;--poster-color:#090b0f}
#lbl{position:fixed;left:10px;top:10px;z-index:10;background:rgba(9,11,15,.88);color:#fff;border:1px solid rgba(20,201,215,.7);border-radius:6px;padding:4px 10px;font-size:13px;font-weight:700}
</style><script>self.ModelViewerElement={dracoDecoderLocation:'/development/vendor/draco/'}</script>
<script type="module" src="/development/vendor/model-viewer/model-viewer.min.js"></script></head>
<body><div id="lbl"></div><model-viewer id="mv" max-camera-orbit="auto auto 1m" min-camera-orbit="auto auto 0.02m" environment-image="neutral" shadow-intensity="0.65" exposure="1.08" field-of-view="28deg" interaction-prompt="none"><div slot="progress-bar" style="display:none"></div></model-viewer></body></html>`;

const srv = http.createServer(async (req, res) => {
  const p = (req.url || '/').split('?')[0];
  if (p === '/qa.html') { res.writeHead(200, { 'content-type': 'text/html' }); res.end(HTML); return; }
  try { res.writeHead(200, { 'content-type': MIME[extname(p)] || 'application/octet-stream' }); res.end(await readFile(join(pub, p))); }
  catch { res.writeHead(404); res.end(); }
});
await new Promise((r) => srv.listen(0, '127.0.0.1', r));
const browser = await chromium.launch({
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage({ viewport: { width: 640, height: 480 } });
await page.goto(`http://127.0.0.1:${srv.address().port}/qa.html`);

const paths = [];
for (let i = 0; i < SHOTS.length; i++) {
  const s = SHOTS[i];
  await page.evaluate(async (shot) => {
    const mv = document.getElementById('mv');
    document.getElementById('lbl').textContent = shot.label;
    if (!(mv.src || '').endsWith(`/periodontitis/models/${shot.file}`)) {
      await new Promise((ok) => {
        mv.addEventListener('load', ok, { once: true });
        mv.src = `/periodontitis/models/${shot.file}`;
      });
    }
    for (const mat of mv.model.materials) {
      const n = mat.name;
      const c = mat.pbrMetallicRoughness.baseColorFactor;
      if (/^lost/.test(n)) {
        mat.setAlphaMode('BLEND'); mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], 0]);
      } else if (/^overhang/.test(n)) {
        mat.setAlphaMode('BLEND'); mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], shot.overhang ? 1 : 0]);
      } else if (/^smoking_stain/.test(n)) {
        mat.setAlphaMode('BLEND'); mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], shot.smoking ? 0.92 : 0]);
      } else if (/^probe/.test(n)) {
        mat.setAlphaMode(shot.probe === false ? 'BLEND' : 'OPAQUE');
        mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], shot.probe === false ? 0 : 1]);
      } else if (/^gum/.test(n) && shot.gums !== undefined) {
        if (shot.gums < 0.99) {
          mat.setAlphaMode('BLEND');
          mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], shot.gums]);
        } else {
          mat.setAlphaMode('OPAQUE');
          mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], 1]);
        }
      }
    }
    mv.cameraOrbit = shot.orbit;
    mv.cameraTarget = shot.target;
    mv.jumpCameraToGoal?.();
    await new Promise((r) => setTimeout(r, 700));
  }, s);
  const p = `/tmp/perio_qa_${i}.png`;
  await page.screenshot({ path: p });
  paths.push(p);
  console.log(`captured ${i + 1}/${SHOTS.length}: ${s.label}`);
}
await browser.close();
srv.close();

execFileSync('python3', ['-c', `
from PIL import Image
paths = ${JSON.stringify(paths)}
imgs = [Image.open(p) for p in paths]
w, h = imgs[0].size
sheet = Image.new('RGB', (w*3, h*3), (9,11,15))
for idx, im in enumerate(imgs):
    sheet.paste(im, ((idx%3)*w, (idx//3)*h))
sheet.save('/tmp/perio_qa_sheet.png')
print('saved /tmp/perio_qa_sheet.png')
`]);
