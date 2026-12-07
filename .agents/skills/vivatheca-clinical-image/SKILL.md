---
name: "vivatheca-clinical-image"
description: "Use when adding a clinical photo, radiograph, scan or third-party figure to Vivatheca, so its licence, consent, attribution and match to the model are correct."
---

# Add a clinical image to Vivatheca

Follow `docs/image-licensing.md` in the repo; it wins if it differs from this list.

1. **Licence.** Use only licences that doc accepts. Note any NC (non-commercial) limits. Not-for-profit status never overrides a licence, and Australian fair dealing does not cover publishing these images. If the licence is unclear, skip the image.
2. **Consent.** The source must state patient consent (or be a published case with consent). If unclear, skip it.
3. **Match.** The image must match the model shown: same site, side and extent. Do not use an image of a different jaw, side or lesion size.
4. **Attribution.** Show full visible attribution next to the image: authors, title, journal or source, year, licence with link, and any changes made (cropped, labelled).
5. **Register.** Add an entry to `assets/clinical-images/manifest.json` with source, licence, consent note and where it is used. Add the file's licence to `REUSE.toml` if it differs from the default.
6. **Wording.** A published case may describe the patient as the source does; add a permanent `tools/rules/allow.json` entry with the reason. Never use gendered terms for anyone who makes or runs Vivatheca.
7. **Check.** Run `pnpm check:rules`, `pnpm check:dois` (if the source has a DOI) and the REUSE check before the PR.