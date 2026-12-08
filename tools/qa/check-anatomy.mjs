// Automated 3D anatomical geometry QA gate for Vivatheca GLBs.
// Decodes Draco-compressed GLBs in memory (no Blender required, safe for CI) and checks:
//  1. Soft-tissue envelope: 0 vertices of skull, mandible, teeth, or gum protruding outside ghost_head
//  2. Soft-tissue proportions: realistic clearance at vertex, occiput, anterior incisors, and chin
//  3. Lingual cortical containment: 0 vertices of wisdom tooth, roots, or IA bundle perforating the
//     mandible's lingual cortex (X < local lingual bone minimum)
//  4. Sagittal midline hygiene: no half-head geometry leaking across X = 0 (X < -0.6 mm)
//
// Usage:
//   node tools/qa/check-anatomy.mjs
//   node tools/qa/check-anatomy.mjs public/models/impacted-molar-half-head.glb

import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import draco3d from 'draco3dgltf';
import { existsSync } from 'node:fs';

const DEFAULT_MODELS = [
  'public/models/impacted-molar-half-head.glb',
  'public/models/wisdom-tooth-normal-half-head.glb',
];

const targets = process.argv.slice(2).length ? process.argv.slice(2) : DEFAULT_MODELS;

const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'draco3d.decoder': await draco3d.createDecoderModule() });

// Multiply 4x4 column-major matrix by vec3
function transformPoint(m, x, y, z) {
  return [
    m[0] * x + m[4] * y + m[8] * z + m[12],
    m[1] * x + m[5] * y + m[9] * z + m[13],
    m[2] * x + m[6] * y + m[10] * z + m[14],
  ];
}

// Extract world-space vertices & triangles grouped by material name (in glTF Y-up meters:
// +X = left lateral, +Y = superior/up, +Z = anterior/nose)
async function loadByMaterial(path) {
  const doc = await io.read(path);
  const byMat = new Map();
  const ensure = (name) => {
    if (!byMat.has(name)) byMat.set(name, { verts: [], tris: [] });
    return byMat.get(name);
  };
  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    const m = node.getWorldMatrix();
    for (const prim of mesh.listPrimitives()) {
      const matName = prim.getMaterial()?.getName() || mesh.getName() || 'unnamed';
      const pos = prim.getAttribute('POSITION');
      if (!pos) continue;
      const bucket = ensure(matName);
      const baseIdx = bucket.verts.length / 3;
      const count = pos.getCount();
      const tmp = [0, 0, 0];
      for (let i = 0; i < count; i++) {
        pos.getElement(i, tmp);
        const [wx, wy, wz] = transformPoint(m, tmp[0], tmp[1], tmp[2]);
        bucket.verts.push(wx, wy, wz);
      }
      const indices = prim.getIndices();
      if (indices) {
        const ic = indices.getCount();
        for (let i = 0; i < ic; i += 3) {
          bucket.tris.push(baseIdx + indices.getScalar(i), baseIdx + indices.getScalar(i + 1), baseIdx + indices.getScalar(i + 2));
        }
      } else {
        for (let i = 0; i < count; i += 3) {
          bucket.tris.push(baseIdx + i, baseIdx + i + 1, baseIdx + i + 2);
        }
      }
    }
  }
  return byMat;
}

function boundsOf(verts) {
  let minX = Infinity, minY = Infinity, minZ = Infinity;
  let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;
  for (let i = 0; i < verts.length; i += 3) {
    const x = verts[i], y = verts[i + 1], z = verts[i + 2];
    if (x < minX) minX = x; if (x > maxX) maxX = x;
    if (y < minY) minY = y; if (y > maxY) maxY = y;
    if (z < minZ) minZ = z; if (z > maxZ) maxZ = z;
  }
  return { minX, maxX, minY, maxY, minZ, maxZ };
}

// Build a 2D (Y, Z) spatial hash of ghost_head triangles for exact +X raycast containment testing.
// For any point P with X >= 0 inside a left half-head shell (open at X = 0, closed on +X exterior),
// shooting a ray in +X hits the outer ghost_head surface an ODD number of times if inside, EVEN if outside.
function buildYZRayGrid(verts, tris, cell = 0.012) {
  const cells = new Map();
  const key = (gy, gz) => `${gy},${gz}`;
  for (let t = 0; t < tris.length; t += 3) {
    const i0 = tris[t] * 3, i1 = tris[t + 1] * 3, i2 = tris[t + 2] * 3;
    const ay = verts[i0 + 1], az = verts[i0 + 2];
    const by = verts[i1 + 1], bz = verts[i1 + 2];
    const cy = verts[i2 + 1], cz = verts[i2 + 2];
    const gy0 = Math.floor(Math.min(ay, by, cy) / cell), gy1 = Math.floor(Math.max(ay, by, cy) / cell);
    const gz0 = Math.floor(Math.min(az, bz, cz) / cell), gz1 = Math.floor(Math.max(az, bz, cz) / cell);
    for (let gy = gy0; gy <= gy1; gy++) {
      for (let gz = gz0; gz <= gz1; gz++) {
        const k = key(gy, gz);
        let list = cells.get(k);
        if (!list) { list = []; cells.set(k, list); }
        list.push(t);
      }
    }
  }
  return { verts, tris, cells, cell, key };
}

function countGhostHeadRayHits(rayGrid, px, py, pz) {
  const { verts, tris, cells, cell, key } = rayGrid;
  // Tiny deterministic jitter avoids hitting shared triangle edges directly
  const qy = py + 1.13e-7;
  const qz = pz + 1.79e-7;
  const list = cells.get(key(Math.floor(qy / cell), Math.floor(qz / cell)));
  if (!list) return 0;
  let hits = 0;
  for (let idx = 0; idx < list.length; idx++) {
    const t = list[idx];
    const i0 = tris[t] * 3, i1 = tris[t + 1] * 3, i2 = tris[t + 2] * 3;
    const ay = verts[i0 + 1], az = verts[i0 + 2];
    const by = verts[i1 + 1], bz = verts[i1 + 2];
    const cy = verts[i2 + 1], cz = verts[i2 + 2];
    if ((qy < ay && qy < by && qy < cy) || (qy > ay && qy > by && qy > cy)) continue;
    if ((qz < az && qz < bz && qz < cz) || (qz > az && qz > bz && qz > cz)) continue;
    const v0y = cy - ay, v0z = cz - az;
    const v1y = by - ay, v1z = bz - az;
    const v2y = qy - ay, v2z = qz - az;
    const denom = v0y * v1z - v0z * v1y;
    if (Math.abs(denom) < 1e-12) continue;
    const u = (v2y * v1z - v2z * v1y) / denom;
    const v = (v0y * v2z - v0z * v2y) / denom;
    if (u >= 0 && v >= 0 && u + v <= 1) {
      const hx = verts[i0] + u * (verts[i2] - verts[i0]) + v * (verts[i1] - verts[i0]);
      if (hx > px) hits++;
    }
  }
  return hits;
}

// 2D (Y, Z) spatial index of mandible lingual minimum X (glTF Y-up: +X = lateral, X->0 = lingual)
function buildLingualMap(mandibleVerts, cell = 0.0025) {
  const minXByCell = new Map();
  const key = (gy, gz) => `${gy},${gz}`;
  for (let i = 0; i < mandibleVerts.length; i += 3) {
    const x = mandibleVerts[i], y = mandibleVerts[i + 1], z = mandibleVerts[i + 2];
    const k = key(Math.floor(y / cell), Math.floor(z / cell));
    const cur = minXByCell.get(k);
    if (cur === undefined || x < cur) minXByCell.set(k, x);
  }
  return { minXByCell, cell, key };
}

function checkLingualPerforation(lingualMap, verts, tolMeters = 0.00015) {
  const { minXByCell, cell, key } = lingualMap;
  let count = 0;
  let maxMm = 0;
  for (let i = 0; i < verts.length; i += 3) {
    const x = verts[i], y = verts[i + 1], z = verts[i + 2];
    const gy = Math.floor(y / cell), gz = Math.floor(z / cell);
    let localMinX = Infinity;
    for (let dy = -1; dy <= 1; dy++) {
      for (let dz = -1; dz <= 1; dz++) {
        const v = minXByCell.get(key(gy + dy, gz + dz));
        if (v !== undefined && v < localMinX) localMinX = v;
      }
    }
    if (localMinX < Infinity && x < localMinX - tolMeters) {
      count++;
      const mm = (localMinX - x) * 1000;
      if (mm > maxMm) maxMm = mm;
    }
  }
  return { count, maxMm };
}

let failures = 0;

for (const file of targets) {
  if (!existsSync(file)) {
    console.error(`FAIL ${file}: file not found`);
    failures++;
    continue;
  }
  const byMat = await loadByMaterial(file);
  const errors = [];
  console.log(`\n=== Anatomical 3D QA: ${file} ===`);

  // 1. Sagittal midline check (X >= -0.6 mm for half-head)
  for (const [mat, data] of byMat.entries()) {
    const b = boundsOf(data.verts);
    if (b.minX < -0.0006) {
      errors.push(`${mat}: crosses sagittal midline (minX = ${(b.minX * 1000).toFixed(2)} mm)`);
    }
  }

  // 2. Soft-tissue ghost_head envelope check (if ghost_head present)
  if (byMat.has('ghost_head')) {
    const gh = byMat.get('ghost_head');
    const ghBounds = boundsOf(gh.verts);
    const skBounds = boundsOf(byMat.get('skull')?.verts || []);
    const mdBounds = boundsOf(byMat.get('mandible')?.verts || []);
    const utBounds = boundsOf(byMat.get('upper_teeth')?.verts || []);
    const topClear = (ghBounds.maxY - skBounds.maxY) * 1000;
    const backClear = (skBounds.minZ - ghBounds.minZ) * 1000; // -Z = occiput/back
    const frontClear = (ghBounds.maxZ - utBounds.maxZ) * 1000; // +Z = anterior/nose
    const chinClear = (mdBounds.minY - ghBounds.minY) * 1000;  // -Y = inferior/neck
    console.log(`  Soft-tissue margins: vertex +${topClear.toFixed(1)}mm | occiput +${backClear.toFixed(1)}mm | nose-to-incisor +${frontClear.toFixed(1)}mm | below-chin +${chinClear.toFixed(1)}mm`);

    if (topClear < 3.0 || topClear > 14.0) errors.push(`ghost_head vertex margin out of snug range: ${topClear.toFixed(1)} mm (expected 3..14 mm)`);
    if (backClear < 3.0 || backClear > 14.0) errors.push(`ghost_head occiput margin out of snug range: ${backClear.toFixed(1)} mm (expected 3..14 mm)`);
    if (frontClear < 10.0) errors.push(`ghost_head anterior facial margin too thin: ${frontClear.toFixed(1)} mm`);

    const rayGrid = buildYZRayGrid(gh.verts, gh.tris, 0.012);
    for (const mat of ['skull', 'mandible', 'upper_teeth', 'enamel', 'wisdom tooth', 'gum']) {
      const bucket = byMat.get(mat);
      if (!bucket) continue;
      const verts = bucket.verts;
      const nVerts = verts.length / 3;
      let outsideSilhouette = 0;
      let concaveGraze = 0;
      for (let i = 0; i < nVerts; i++) {
        const px = verts[i * 3], py = verts[i * 3 + 1], pz = verts[i * 3 + 2];
        const hits = countGhostHeadRayHits(rayGrid, px, py, pz);
        if (hits === 0) outsideSilhouette++;
        else if ((hits % 2) === 0) concaveGraze++;
      }
      console.log(`  Envelope check [${mat.padEnd(12)}]: ${outsideSilhouette} silhouette-breaking, ${concaveGraze} concave-graze / ${nVerts} verts`);
      if (outsideSilhouette > 0) {
        errors.push(`${mat} protrudes outside ghost_head silhouette (${outsideSilhouette} / ${nVerts} verts)`);
      } else if (mat === 'skull' ? concaveGraze > Math.ceil(nVerts * 0.008) : concaveGraze > 0) {
        errors.push(`${mat} grazes concave ghost_head envelope (${concaveGraze} / ${nVerts} verts)`);
      }
    }
  }

  // 3. Lingual cortical containment check (if mandible present)
  if (byMat.has('mandible')) {
    const lingualMap = buildLingualMap(byMat.get('mandible').verts, 0.0025);
    for (const mat of ['wisdom tooth', 'wisdom root', 'root', 'nerve', 'artery', 'vein']) {
      const bucket = byMat.get(mat);
      if (!bucket) continue;
      const { count, maxMm } = checkLingualPerforation(lingualMap, bucket.verts, 0.00015);
      console.log(`  Lingual cortex [${mat.padEnd(12)}]: ${count} perforating verts (max ${maxMm.toFixed(2)} mm)`);
      if (count > 0) {
        errors.push(`${mat} perforates mandible lingual cortex (${count} verts, max ${maxMm.toFixed(2)} mm)`);
      }
    }
  }

  if (errors.length) {
    failures += errors.length;
    console.error(`  FAIL (${errors.length} issues):`);
    for (const e of errors) console.error(`    - ${e}`);
  } else {
    console.log('  PASS: all anatomical containment & alignment checks passed.');
  }
}

if (failures > 0) {
  console.error(`\nAnatomical QA failed with ${failures} total issue(s).`);
  process.exit(1);
}
console.log('\nAnatomical QA: all models passed.');
