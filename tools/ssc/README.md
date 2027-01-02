# Stainless steel crown on a mandibular left posterior quadrant (v2.0)

Version 2.0 rebuilds the paediatric stainless steel crown flagship on a **child's left posterior mandibular quadrant** (`74 – 75 – 36`, plus developing premolar crowns `34` and `35` inside bony crypts) derived strictly from **BodyParts3D 4.0 (`CC BY 4.0`)** with **zero Z-Anatomy meshes**. It separates high-detail digital WebGL models (Phase A) from a separate simplified 2× 3D-printable STL kit (Phase B).

- Clinician & parent page: `public/stainless-steel-crown/` (`/stainless-steel-crown/`)
- Interactive kids adventure page: `public/stainless-steel-crown/kids/` (`/stainless-steel-crown/kids/`)
- Narrated videos (`<= 45 s`, EN & JA): `public/videos/stainless-steel-crown/` and `public/videos/stainless-steel-crown-kids/`

## Rebuild Pipeline

Needs Python 3 (`trimesh`, `manifold3d`, `scipy`, `scikit-image`, `fast-simplification`, `numpy`), Node.js (`@gltf-transform/*`, Playwright Chromium), and `ffmpeg` + Kokoro-82M for narrated videos.

1. Download BodyParts3D 4.0 OBJs (`FJ3289.obj`, `FJ1254.obj`, `FJ1255.obj`, `FJ1257.obj`) to `/tmp/bp3d/obj/`.
2. `python3 tools/ssc/build_models.py`: writes 6 static GLBs (`healthy`, `decay`, `filling`, `prepared`, `hall`, `crown`), multi-clip `animation.glb` (`conventional`, `hall`, `shedding`), `build_report.json`, and `print_cache.pkl` to `/tmp/ssc_raw/`.
3. `node tools/glb/finish.mjs /tmp/ssc_raw/*.glb --out public/stainless-steel-crown/models`: applies exact PBR colours and Draco compression.
4. `python3 tools/ssc/kids_glb.py public/stainless-steel-crown/models public/stainless-steel-crown/kids/models`: writes the 6 Schour–Massler colour-coded kids GLBs (`teeth`/`baby_molar_1` blue `[0.1, 0.22, 0.62, 1]`, `premolar`/`adult_molar` yellow `[0.768, 0.624, 0.102, 1]`).
5. `python3 tools/ssc/verify.py`: verifies rigid SO(3) pose (`det=+1.0`), Wheeler `75` dimensions, `35 <-> 75` and `decay <-> pulp` clearances, Draco materials, animation clips, and kids RGBA values.
6. `python3 tools/ssc/build_print.py && node tools/print/build-sets.mjs`: builds the separate 15-part watertight 2× STL kit (`public/stainless-steel-crown/downloads/vivatheca-stainless-steel-crown-2x.zip`) and updates `public/print/sets.json`.
7. `node tools/ssc/render-qa.mjs` and `node tools/ssc/render-card.mjs`: render the 9-view QA sheet and `public/assets/renders/stainless-steel-crown.webp`.
8. Page generation:
   - `python3 tools/ssc/gen.py tools/ssc/page-src.html public/stainless-steel-crown/index.html`
   - `python3 tools/ssc/gen.py tools/ssc/kids-src.html public/stainless-steel-crown/kids/index.html`

## Geometry & Method

- **Rigid BodyParts3D 4.0 permanent teeth (`det(R) = +1.0`, zero scaling/warping):** `FJ1254` (`36`), `FJ1257` (`35` developing crown cap), `FJ1255` (`34` developing crown cap), and mandibular alveolar contour derived from `FJ3289`.
- **Parametric primary molars sized to Wheeler/Nelson (2020):** mandibular second primary molar `75` (`10.2 mm` MD × `9.24 mm` BL × `5.54 mm` H, flared ribbon roots to `−9.8 mm`), primary first molar `74`, and high-mesial-horn primary pulp chamber (`>= 0.50 mm` clearance from MOD decay).
- **6 clinical stages:** `healthy`, `decay` (multi-surface MOD caries), `filling` (comparison large restoration), `prepared` (1.5 mm occlusal reduction, 1.0 mm mesial/distal slices, margin 0.5 mm subgingival), `hall` (blue elastomeric orthodontic separators at `74–75` & `75–36` contacts, no tooth trimming), and `crown` (smooth satin NiCr shell, `cement` intaglio layer).
- **3 named glTF 2.0 animation clips (`animation.glb`, zero scary needles or burs):**
  - `conventional` (`16.0 s`): sleepy berry gel → MOD decay cleared + purple base → prepared contour → cement + shiny steel crown seat `0.5 mm` subgingivally.
  - `hall` (`14.0 s`): blue rubber separators gently widen `74–75` & `75–36` contacts → lift away → steel crown + cement + soft white cotton bite roll press over untrimmed tooth.
  - `shedding` (`12.0 s`): premolar `35` elongates its tapered root downward from its cervical base while erupting upward (`+7.6 mm`), baby `75` roots resorb, and rootless crown + base + cement + steel crown wiggle (`±6°`) and lift out together (`+11.5 mm`).
- **Phase B decoupled print kit:** 15 watertight 2× STLs (`>= 1.7 mm` gum wall, `0.25 mm` slip-fit sockets, `1.2 mm` snap-on `crown-steel.stl`) plus `CC BY 4.0` `README.txt`.

## Kids Page (`/stainless-steel-crown/kids/`)

A child-friendly interactive experience built on AAPD basic behaviour guidance (tell-show-do, peer modelling with Ashley & Oscar the pangolin, stop-signal rehearsal, distraction, and descriptive praise; 2023 guideline very-low-certainty note included):
- 5-step 3D story explorer (`healthy`, `decay`, `prepared`, `hall`, `crown`) with `Back`/`Next` and `See inside`.
- **Watch It Move!** 3-clip live 3D animation mode right inside `#mv` (`animation-crossfade-duration="0"`).
- **Practice My Stop Signal** interactive button pausing playback, raising Ashley's hand, and showing a calm stop banner.
- Embedded narrated kids video (`stainless-steel-crown-kids`, EN & JA).
- **5 Friendly Tooth Helpers** interactive Tell-Show-Do cards linking directly to the matching 3D stage.
- **3-tick My Visit Game Plan** readiness checklist with Oscar's Shiny Armour shield badge (client-only, zero storage/PII).

## Licence

Derived from **BodyParts3D 4.0** (© The Database Center for Life Science, licensed under **CC BY 4.0**, https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html) and original Vivatheca geometry/artwork. All v2.0 models, print files, renders, and videos are licensed under **CC BY 4.0**.
