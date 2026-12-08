# Automated 3D Anatomical QA Tools

Every new or rebuilt 3D anatomical model must pass both geometric and visual multi-angle verification before merging into `main`.

## 1. Deterministic 3D Geometric Gate (`check-anatomy.mjs`)

Runs in pure Node.js (`@gltf-transform/core` + `draco3dgltf`, no Blender needed) locally and in GitHub Actions (`.github/workflows/models-and-licences.yml`):

```bash
pnpm qa:anatomy
```

Checks:
- **Soft-tissue envelope:** Zero vertices of `skull`, `mandible`, `upper_teeth`, `enamel`, `wisdom tooth`, or `gum` protrude outside `ghost_head`.
- **Soft-tissue proportions:** Realistic clearance at cranial vertex (`3–20 mm`), occiput (`3–20 mm`), and anterior facial profile (`>= 10 mm`).
- **Lingual cortical containment:** Zero vertices of `wisdom tooth`, `wisdom root`, `root`, `nerve`, `artery`, or `vein` perforate the mandible's lingual cortex.
- **Sagittal midline hygiene:** Zero half-head vertices leaking across `X < -0.6 mm`.

## 2. 8-View Multi-Angle Diagnostic Contact Sheet (`render-qa-sheet.mjs`)

Renders lateral, medial (lingual/sagittal), frontal, posterior, superior (occlusal), inferior (submental), close-up buccal surgical window, and close-up lingual cortex views into one 4×2 sheet:

```bash
node tools/qa/render-qa-sheet.mjs public/models/impacted-molar-half-head.glb /tmp/qa_impacted.png
```
