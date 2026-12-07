---
name: "vivatheca-new-model-page"
description: "Use when adding a new 3D model or model page to Vivatheca, or rebuilding one, so every collection, licence, disclaimer, language, code and video rule is met."
---

# New Vivatheca model page

Read AGENTS.md in the repo first; it wins if it differs from this list. Copy the closest existing model's build and page generator (for example `tools/endo/`, `tools/vpi/`, `tools/prosth/`, `tools/tmd/`, `tools/canine/`). Tick every step in the PR body.

## 1. Base mesh and licence
- Start from BodyParts3D (CC BY 4.0) for bone and teeth. Hand-build missing parts (nerves, vessels, sinus, third molars, primary teeth, lesions) from cited values, listing each value and its source at the top of the build script.
- Use Z-Anatomy only if a part cannot reasonably be hand-built. Any Z-Anatomy part makes the whole model CC BY-SA 4.0. Models built on the development series stay CC BY-SA.
- ToothFairy CBCT data: measurements only (cite the dataset paper), never meshes.
- CC BY model: set `licence` on its `catalogue.ts` entry, add a CC-BY-4.0 entry in `REUSE.toml`, and put the verbatim BodyParts3D credit and licence on the page and in the print zip README.
- Finish GLBs with `tools/glb/finish.mjs` (never `gltf-transform optimize`, which breaks part names).

## 2. Evidence
- Every anatomy or dimension choice cites a high-quality source (peer-reviewed, guideline, government). Never a self-chosen figure, blog or AI.
- Numbered superscript citations and a Sources list on the page. Say where the model simplifies and which values are estimates.
- Check each reference on PubMed before citing it; `pnpm check:dois` must pass.

## 3. Colours and look
- Realistic white teeth, yellow inferior alveolar nerve. Development and orthodontic models only: baby teeth blue, adult teeth yellow. ABG keeps its colours.
- Fixation plates look like real miniplates (linked circular screw-hole rings).
- Orthognathic: include with and without genioplasty where appropriate.
- Every model has a comparable normal model.

## 4. Collection and site wiring (all required)
- Entry in `app/models/catalogue.ts` (slug, href, image, version, updated, licence if CC BY).
- `library.items.<slug>` in `app/i18n/dictionaries/en.ts`, `ja.ts` and `vi.ts`.
- Screenshot in `public/assets/renders/`.
- Header links "Vivatheca home" and "All models"; logo goes home.
- Add the page to the maps in `public/model-page.js` (student guide link, /create link) and its toggles to `TOGGLES` in `public/share-tools.js`; buttons keep `aria-pressed` and stages use `data-stage`.
- MeSH descriptors and UBERON IDs in `app/models/semantics.ts`, looked up on the NLM MeSH browser and EBI OLS (never from memory). Run `pnpm jsonld` for static pages and `pnpm check:codes`.
- Brief with exact label names in `modelBriefs` (`app/create/briefs.ts`).
- Narrated video of 45 s or less, EN and JA, in `public/videos/<slug>/` (`tools/video/README.md`).
- Add the model to `SHOTS` in `tests/pictures/model-pictures.spec.ts`.
- Rebuild `/templates` and `public/print/sets.json` if print zips change.

## 5. Disclaimer and review status
- Model disclaimer copied word for word from `app/disclaimer-text.ts`, a review status and a link to `/disclaimer`.
- Clinical review records go in `app/models/reviews.ts` only with the reviewer's written agreement to be named; bump the catalogue version when the model changes.
- Never describe the model as fit for diagnosis, treatment planning, surgical guides or use on the body.

## 6. Text and language
- All visible text in the dictionaries (static pages: `ja.js`/`vi.js` via the page generator). Japanese has furigana `{漢字|かんじ}` on every kanji word, with dental readings.
- Patient text passes `pitk`: `node tools/patient-text/snapshot.mjs` then `pnpm check:patient-text`.
- Paragraph text justified. Never gendered terms for anyone who makes or runs Vivatheca; published cases may follow the source with an `allow.json` entry.
- Clinical photos and radiographs match the model (site, side, extent) and follow `docs/image-licensing.md`.

## 7. Checks before the PR
`pnpm check:rules`, `pnpm i18n:furigana --strict`, `pnpm i18n:status`, `pnpm check:patient-text`, `pnpm jsonld --check`, the page's Playwright tests and the model picture test. Update the search index if CI asks. Use theme-aware CSS tokens so dark mode works.