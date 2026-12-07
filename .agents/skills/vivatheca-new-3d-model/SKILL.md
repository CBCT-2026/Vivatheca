---
name: "vivatheca-new-3d-model"
description: "Use when Luke asks for a new Vivatheca 3D model (or a rebuild) from a target image: intake, parts, tracing and the locked spec, before any fitting."
---

# New Vivatheca 3D model (front door)

Pipeline code and templates: `/mnt/project-files/model-pipeline/` (repo copy under `tools/model-pipeline/` once merged; the repo copy wins if they differ). Exemplar: the impacted 38 wisdom tooth (`/mnt/project-files/wisdom-tooth-3d/`). Plan of record: `wisdom-tooth-3d/research-2026-11-16/MERGED-PLAN.md`.

## Hard rules
- Precedence ladder: teaching point > anatomy > silhouette > style.
- AI paints, never shapes. Generated images are targets or restyles of real geometry; never fit or ship AI-invented anatomy as fact.
- Shipped geometry must be CC BY or CC BY-SA (Dundee Sketchfab teeth CC BY 4.0, BodyParts3D CC BY 4.0, Z-Anatomy CC BY-SA). Non-commercial data (ToothFairy, Open-Full-Jaw, DITTO, TotalSegmentator teeth output) = measurements only, kept in a quarantine folder, never built from.
- Real CT-derived parts are posed rigidly with uniform scale only. No bending or stretching.
- Every anatomy number is cited (peer-reviewed or textbook) or marked "no published value". English only.
- Obey any project hold on appearance (e.g. Gemini hold): geometry only until lifted.
- Use cheaper sub-agents (Sonnet) for mechanical work; never Haiku for judging.

## Steps
1. **Intake: ask only these four** (skip any already given):
   1. Condition and site (e.g. "impacted lower left wisdom tooth, 38").
   2. One reference image, or "none, propose one".
   3. Up to three teaching points, one sentence each.
   4. Audience: patient, student or clinician.
   Never ask Luke for dimensions, angles or sources; find and cite them.
2. **Model folder**: `/mnt/project-files/<model-slug>/` with `model.yaml` (from the template): parts, sources, licences, credits, cameras.
3. **Parts**: take each part from the parts library (`model-pipeline/parts/`, each with `meta.yaml`: source URL, licence verified via API, sha256, credit, canonical frame). Missing part: find an open CC BY/BY-SA source, verify the licence, add it to the library first. Check the real part against the teaching point; if it cannot show it (e.g. fused roots), raise one decision card with a recommended option.
4. **Trace the target**: colour segmentation into per-part masks, centrelines, widths, length ratios, landmarks; lettered-grid overlay PNG. Solve the target camera from landmarks (PnP).
5. **Spec**: write `spec/<model>.yaml` from the template, validate against the schema, list picture-versus-anatomy conflicts as two-option choices with a recommendation.
6. **Sign-off 1**: build the target review page with `vivatheca-review-page` (reference with numbered parts, five orthographic views of the real parts, the tracing, the conflicts). One tap to approve.
7. **Lock**: run `spec/lock.py`. After this, builders may not edit the spec or checks; changes go to Luke as a change request.
8. Hand over to `vivatheca-fit-and-gate`. When it passes and Luke approves the final page, hand over to `vivatheca-new-model-page` for site wiring.

## Only times Luke is asked anything
Intake, sign-off 1, a controller escalation (one 2-4 option card), sign-off 2. Everything else runs silently on the checklist.