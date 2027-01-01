import { execFileSync } from 'node:child_process';
import { readFile, writeFile, stat } from 'node:fs/promises';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const require = createRequire(path.join(REPO_ROOT, 'package.json'));
const { NodeIO } = require('@gltf-transform/core');
const { ALL_EXTENSIONS } = require('@gltf-transform/extensions');
const { dedup, prune, weld, quantize } = require('@gltf-transform/functions');
const draco3d = require('draco3dgltf');
const { validateBytes } = require('gltf-validator');

const SDIR = process.argv[2] || process.env.SCC_WORK_DIR || path.dirname(fileURLToPath(import.meta.url));
const WORK = path.join(SDIR, 'work');
const RENDERS = path.join(SDIR, 'renders');
const rawGlb = path.join(WORK, 'scc-v2-raw.glb');
const unifiedGlb = path.join(RENDERS, 'scc-v2-unified.glb');
const quantGz = path.join(RENDERS, 'scc-v2-review-quant.glb.gz');
const finishStatsPath = path.join(WORK, 'finish_stats.json');
const hotspotsPath = path.join(RENDERS, 'hotspots.json');

// 1. Run Vivatheca's shared tools/glb/finish.mjs (Draco + Khronos validator)
console.log('Running tools/glb/finish.mjs ...');
execFileSync('node', [path.join(REPO_ROOT, 'tools/glb/finish.mjs'), rawGlb, '--out', unifiedGlb], {
  stdio: 'inherit',
  cwd: REPO_ROOT,
});

// 2. Validate & inspect materials inside finished Draco GLB
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.decoder': await draco3d.createDecoderModule(),
  'draco3d.encoder': await draco3d.createEncoderModule(),
});

const uniBytes = await readFile(unifiedGlb);
const report = await validateBytes(new Uint8Array(uniBytes), { uri: 'scc-v2-unified.glb', maxIssues: 30 });
const valErrors = report.issues.messages.filter((m) => m.severity === 0);
const uniDoc = await io.read(unifiedGlb);
const uniMats = uniDoc.getRoot().listMaterials().map((m) => m.getName()).sort();

// 3. Build quantized + gzipped GLB for strict-CSP self-contained Sign-off 2 HTML viewer
const rawDoc = await io.read(rawGlb);
await rawDoc.transform(
  dedup(),
  prune(),
  weld(),
  quantize({ quantizePosition: 12, quantizeNormal: 8, quantizeTexcoord: 12 }),
);
const quantBytes = await io.writeBinary(rawDoc);
const gzBytes = zlib.gzipSync(Buffer.from(quantBytes), { level: 9 });
await writeFile(quantGz, gzBytes);

// 4. Write hotspots.json (10 numbered anatomical/surgical hotspots from build_meta.json)
const meta = JSON.parse(await readFile(path.join(WORK, 'build_meta.json'), 'utf8'));
const HOTSPOT_LABELS = {
  '1': { name: 'Primary gingival/marrow SCC', note: '20 × 15 × 13.5 mm buccal gingival carcinoma invading cancellous bone to the IAN canal (pT4a).' },
  '2': { name: 'Anterior mandibular stump', note: 'Retained symphysis and left parasymphysis (teeth 31–33) mesial to the 90° anterior osteotomy.' },
  '3': { name: 'Spared condylar & coronoid stump', note: 'Native left condyle and coronoid preserved above the mid-ramus osteotomy (TMJ intact).' },
  '4': { name: 'Fibula body segment (46.8 mm)', note: 'Rigidly cropped right Fibula.r shaft restoring the left mandibular body (target 46.21 mm).' },
  '5': { name: 'Fibula angle-ramus segment (30.6 mm)', note: 'Rigidly cropped Fibula.r segment mitered at the neogonial closing-wedge osteotomy (target 29.97 mm).' },
  '6': { name: 'AO 2.0 mm titanium miniplates', note: 'Paired 4-hole MINI_2_0 plates & 20 monocortical screws via tools/fixation/fixation.py (toggleable RECON_2_4 bar).' },
  '7': { name: 'Preserved IJV & Type III MRND bed', note: 'Left internal jugular vein, carotid sheath, CN XI, CN XII and SCM preserved; 22 hemoclips across levels I–V.' },
  '8': { name: 'Metastatic Level IIA node (11/37+)', note: 'Representative rim-enhancing node abutting IJV deep to SCM (Stages 1–2; cleared in Stage 3).' },
  '9': { name: 'Microvascular anastomosis', note: 'Peroneal artery -> left facial artery; peroneal vein -> common facial vein (disclosed illustrative recipients).' },
  '10': { name: 'Intraoral skin paddle (C3=A)', note: 'Contoured osteocutaneous skin paddle over the fibula crest with perforator stem (toggleable in Stage 5).' },
};
const hotspots = Object.entries(HOTSPOT_LABELS).map(([n, info]) => ({
  n: Number(n),
  name: info.name,
  note: info.note,
  pos: meta.hotspot_anchors_gltf[n],
}));
await writeFile(hotspotsPath, JSON.stringify(hotspots, null, 2));

const rawSize = (await stat(rawGlb)).size;
const stats = {
  raw_bytes: rawSize,
  unified_draco_bytes: uniBytes.byteLength,
  quant_bytes: quantBytes.byteLength,
  quant_gz_bytes: gzBytes.byteLength,
  validator_errors: valErrors.length,
  validator_warnings: report.issues.messages.filter((m) => m.severity === 1).length,
  materials: uniMats,
};
await writeFile(finishStatsPath, JSON.stringify(stats, null, 2));
console.log(`Raw GLB: ${(rawSize / 1048576).toFixed(2)} MB | Draco GLB: ${(uniBytes.byteLength / 1048576).toFixed(2)} MB | Quant+GZ: ${(gzBytes.byteLength / 1048576).toFixed(2)} MB`);
console.log(`Materials (${uniMats.length}):`, uniMats.join(', '));
console.log(`Validator errors: ${valErrors.length}`);
if (valErrors.length) process.exit(1);
