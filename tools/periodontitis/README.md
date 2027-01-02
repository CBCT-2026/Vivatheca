# Periodontitis Flagship v2.0 (BodyParts3D 4.0, CC BY 4.0)

Decoupled two-phase architecture:

1. **Phase A — Digital-First GLBs (built first, zero 3D-printing compromises):**
   - `tools/periodontitis/build_arch.py` -> Theatre 1 (`healthy`, `gingivitis`, `stage-1`..`stage-4`): 28 rigid BodyParts3D teeth split along Wheeler's curved CEJ, dentoalveolar maxilla/mandible (`0.34 mm` SDF), knife-edge multi-zone gingiva, biofilm/subgingival calculus, Class II/III furcations, missing teeth & Stage IV rigid 6-DOF migration, overhanging Class II DO amalgam plaque trap (`45`/`15`), and extrinsic smoking tar staining.
   - `tools/periodontitis/build_pocket.py` -> Theatre 2 (`pocket-healthy`, `pocket-gingivitis`, `pocket-stage-1`..`pocket-stage-4`): `0.16 mm` sagittal cutaway of teeth `45` and `46` with enamel/dentine/cementum/pulp layers, PDL collagen zone, trabecular bone cut pores, subgingival calculus, detached pocket wall, precision mm-banded UNC-15 probe, overhanging filling ledge, and tobacco stain overlay.
   - Finished with `node tools/glb/finish.mjs` (never `gltf-transform optimize`).

2. **Phase B — Separate Simplified Watertight 3D-Printable Edition:**
   - `tools/periodontitis/build_print.py` -> `public/periodontitis/downloads/vivatheca-periodontitis-*-1.0x.zip` and `vivatheca-periodontitis-pocket-cutaway-2.5x.zip` (`0.50 mm` grid, `>=1.4 mm` thickened removable gum sleeve, omitting micro-scale PDL/biofilm/stain films).
   - Rebuild `/print` manifest with `node tools/print/build-sets.mjs`.

## Rebuild
```bash
python3 -I tools/periodontitis/build_arch.py /tmp/bp3d/obj /tmp/perio_arch_raw
python3 -I tools/periodontitis/build_pocket.py /tmp/bp3d/obj /tmp/perio_pocket_raw
node tools/glb/finish.mjs /tmp/perio_arch_raw/*.glb /tmp/perio_pocket_raw/*.glb --out public/periodontitis/models
python3 tools/periodontitis/verify.py /tmp/perio_arch_raw /tmp/perio_pocket_raw public/periodontitis/models
node tools/periodontitis/render-qa.mjs
node tools/periodontitis/render-card.mjs
python3 -I tools/periodontitis/build_print.py /tmp/bp3d/obj public/periodontitis/downloads
node tools/print/build-sets.mjs
node tools/labels/anchors.mjs
pnpm jsonld
```

## Licence
Made by Vivatheca from BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International. Licensed under **CC BY 4.0**.
