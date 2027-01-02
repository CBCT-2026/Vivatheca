// Renders a 9-panel visual QA contact sheet for Stainless Steel Crown v2.0 into /tmp/ssc_qa_sheet.png.
// Usage: node tools/ssc/render-qa.mjs
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import { chromium } from '@playwright/test';

const pub = resolve('public');
const MIME = { '.html': 'text/html', '.js': 'application/javascript', '.glb': 'model/gltf-binary', '.wasm': 'application/wasm' };

const SHOTS = [
  { url: '/stainless-steel-crown/models/healthy.glb', label: '1. Clinician Healthy (74-75-36)', orbit: '-18deg 70deg 0.068m', target: '-0.001m -0.002m 0m' },
  { url: '/stainless-steel-crown/models/decay.glb', label: '2. Clinician MOD Decay', orbit: '-22deg 46deg 0.058m', target: '0m 0.002m 0m' },
  { url: '/stainless-steel-crown/models/prepared.glb', label: '3. Clinician Prepared + Base', orbit: '-24deg 48deg 0.058m', target: '0m 0.0015m 0m' },
  { url: '/stainless-steel-crown/models/hall.glb', label: '4. Clinician Hall Blue Spacers', orbit: '-18deg 58deg 0.062m', target: '0m 0.0015m 0m' },
  { url: '/stainless-steel-crown/models/crown.glb', label: '5. Clinician Fitted SSC', orbit: '-20deg 66deg 0.064m', target: '-0.001m -0.001m 0m' },
  { url: '/stainless-steel-crown/models/crown.glb', label: '6. Clinician SSC X-Ray (Pulp & 34/35)', orbit: '-10deg 78deg 0.066m', target: '-0.001m -0.002m 0m', xray: true },
  { url: '/stainless-steel-crown/kids/models/crown.glb', label: '7. Kids Crown (Blue/Yellow X-Ray)', orbit: '-16deg 72deg 0.068m', target: '-0.001m -0.002m 0m', xray: true },
  { url: '/stainless-steel-crown/kids/models/animation.glb', label: '8. Kids Anim: Conventional t=11.2s', orbit: '-20deg 68deg 0.078m', target: '0m 0.003m 0m', clip: 'conventional', time: 11.2 },
  { url: '/stainless-steel-crown/kids/models/animation.glb', label: '9. Kids Anim: Shedding t=9.8s', orbit: '-16deg 76deg 0.082m', target: '0m 0.002m 0m', clip: 'shedding', time: 9.8, xray: true },
];

const HTML = `<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;width:100%;height:100%;background:#090b0f;overflow:hidden;font-family:system-ui,sans-serif}
model-viewer{width:100%;height:100%;background:#090b0f;--poster-color:#090b0f}
#lbl{position:fixed;left:10px;top:10px;z-index:10;background:rgba(9,11,15,.88);color:#fff;border:1px solid rgba(20,201,215,.7);border-radius:6px;padding:4px 10px;font-size:13px;font-weight:700}
</style><script>self.ModelViewerElement={dracoDecoderLocation:'/development/vendor/draco/'}</script>
<script type="module" src="/development/vendor/model-viewer/model-viewer.min.js"></script></head>
<body><div id="lbl"></div><model-viewer id="mv" animation-crossfade-duration="0" max-camera-orbit="auto auto 1m" min-camera-orbit="auto auto 0.015m" environment-image="neutral" shadow-intensity="0.7" exposure="1.08" field-of-view="28deg" interaction-prompt="none"><div slot="progress-bar" style="display:none"></div></model-viewer></body></html>`;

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

const FAINT = { gum: 0.16, bone: 0.18, steel: 0.34, cement: 0.45, teeth: 0.38, baby_molar_1: 0.55, adult_molar: 0.65, decay: 0.6, filling: 0.55 };
const paths = [];
for (let i = 0; i < SHOTS.length; i++) {
  const s = SHOTS[i];
  await page.evaluate(async ({ shot, faint }) => {
    const mv = document.getElementById('mv');
    document.getElementById('lbl').textContent = shot.label;
    if (!(mv.src || '').endsWith(shot.url)) {
      await new Promise((ok) => {
        mv.addEventListener('load', ok, { once: true });
        mv.src = shot.url;
      });
    }
    if (shot.clip) {
      mv.animationName = shot.clip;
      mv.play?.({ repetitions: 1 });
      await new Promise((r) => setTimeout(r, 80));
      mv.currentTime = shot.time;
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      mv.pause?.();
      mv.currentTime = shot.time;
    }
    for (const mat of mv.model.materials) {
      if (mat.name === 'follicle') continue;
      if (mat.name === 'sleepy_gel') continue;
      if (!(mat.name in faint)) continue;
      const c = mat.pbrMetallicRoughness.baseColorFactor;
      if (shot.xray) {
        mat.setAlphaMode('BLEND');
        mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], faint[mat.name]]);
      } else {
        mat.setAlphaMode('OPAQUE');
        mat.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], 1]);
      }
    }
    mv.cameraOrbit = shot.orbit;
    mv.cameraTarget = shot.target;
    mv.jumpCameraToGoal?.();
    await new Promise((r) => setTimeout(r, 700));
  }, { shot: s, faint: FAINT });
  const p = `/tmp/ssc_qa_${i}.png`;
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
sheet.save('/tmp/ssc_qa_sheet.png')
print('saved /tmp/ssc_qa_sheet.png', sheet.size)
`], { stdio: 'inherit' });
