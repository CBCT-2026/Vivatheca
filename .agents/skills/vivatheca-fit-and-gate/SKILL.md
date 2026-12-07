---
name: "vivatheca-fit-and-gate"
description: "Use after a Vivatheca model spec is locked, to fit parts to the target with the solver and pass the validated checks, one part per pass."
---

# Fit and gate a Vivatheca model

Code: `/mnt/project-files/model-pipeline/` (controller, solver, gate, modules). Needs Blender 5.2.4 (`blender -b`), trimesh, manifold3d, cma, opencv; the environment setup script installs them. Run Python as `python3 -I`.

## Preconditions (stop if any fails)
- Spec is locked: `spec/LOCK.sha256` matches. Never edit the spec or the checks; file a change request to Luke instead.
- The gate has been validated: it fails every build Luke rejected before and catches at least 95% of planted defects (see the gate README). New check types must be validated the same way before they count.

## Loop (the controller runs this; do not improvise)
1. Write a pass contract: one part, what changes, what done looks like. Approved parts are frozen (mesh hash and golden masks); touching them fails the pass.
2. The **solver picks the numbers**, not the agent: constrained CMA-ES over pose and path parameters, scored on outline distance, keypoints and visible-part masks at the target camera; anatomy rules (clearances, straddling, sizes) are hard constraints.
3. Build three candidates (Sonnet sub-agents), keep the best by gate score.
4. **Deterministic gate** first: glTF validator, watertight/manifold, intersections, rigid-only proof for CT parts, ratios, angles, clearances, teaching-point test. Any FAIL goes back to the solver.
5. **Pairwise jury** only after the gate passes: old vs new vs target, both orders, crops, strong models only (Opus or Fable class, two families where possible). The jury can veto or escalate, never override a failed check.
6. Log the pass to the ledger, including failed ideas, so they are not retried.

## Lessons from the wisdom tooth (approved 17 Nov 2026)
- Anchor the camera on the real teeth, never on a CT jaw: an AI target's anatomy will not match a real scan.
- Fit in this order: camera from teeth, then the nerve/vessel path as a smooth curve, then the tooth posed around the path, then the bone last to contain everything.
- A real canal runs front to back. For it to pass between two roots, the tooth must be turned about its long axis; lining the roots up with the arch forces a hairpin. Keep a canal-course check (bend radius, plane deviation, no reversal, direction) in every spec with nerves or vessels.
- One image cannot fix depth or roll. Decide them with priors (anatomy, an approved earlier pose, a CT course) and state the weights.
- Repeatability is a pass condition: three seeds of about 1500 evaluations agree to 1 mm and 3 degrees, or report which parameter wanders.
- Run the gate on a decimated bone (record the Hausdorff error) and the bone-cover check on the full bone in chunks.
- Always render bone-hidden stills (cheek, top, tongue side) and look at them before showing anyone: the numeric gate passed a hairpin canal until a still showed it.

## Stop rules
- Plateau over two passes: change representation (different part, module or parameterisation), do not tweak.
- Six-pass cap per part, then escalate.
- Escalate to Luke with exactly one decision card (2-4 options, one recommended) when: a constraint and the picture conflict, the cap is hit, the jury splits, a licence is unclear, or the teaching point cannot be shown with real parts.

## Output
PASS goes to `vivatheca-review-page` for sign-off 2. Never show Luke renders that have not passed the gate and the jury.