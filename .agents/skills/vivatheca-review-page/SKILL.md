---
name: "vivatheca-review-page"
description: "Use to build a private Vivatheca review page for model sign-off (target approval or final review) that Luke can answer from a phone with one tap or by number."
---

# Vivatheca review page

Template: `/mnt/project-files/model-pipeline/review/review-page.html`. Publish as a private Artifact; works at phone width, light and dark.

## Two kinds, nothing else
**Sign-off 1, target page**: the reference image with numbered parts; five orthographic views of the real parts; the tracing overlay on a lettered grid; teaching points restated; each picture-versus-anatomy conflict as an A/B choice with the recommended one marked. One question at most outside the conflicts.

**Sign-off 2, final page**: the exported GLB in the same model-viewer setup visitors get, with 6-10 numbered hotspots (`slot="hotspot-N"`, positions generated from part centroids); fixed-camera stills beside the target; target/render 50% blend, outline and flicker toggles; the gate table (PASS/FAIL per check with reason); sources and licence credits.

## Feedback rules
- Luke replies by number ("3 too thick, rest fine"), taps A/B, or sends an annotated screenshot; the grid letters map scribbles to coordinates.
- Restate every change as "part, what is wrong, what done looks like" and get one tap before building.
- One revision round after sign-off 2, then publish or deliberately reopen the spec.

## Publishing the 3D model
- Artifacts do not serve .glb, and data: buffers are blocked by the page's security rules, so a GLB inlined as a data URI stays blank.
- Convert the GLB to glTF JSON (`model.json`) whose buffer points to a separate file named `model_buffer.wasm`, and publish both through `files`. Set the viewer's `src` to the .json.
- Convert to Y-up and metres before export, and set `camera-orbit` to the view that matches the target (for a lower left molar, cheek side: `90deg 80deg auto`).
- Make the bone see-through (alpha about 0.25) so teeth and nerves show.
- Test locally over http with headless Chromium (swiftshader) before publishing; the published page can't be opened from the container.

## Rules
- Never post the site password, emails or patient data on the page.
- Do not show a page whose model has not passed `vivatheca-fit-and-gate`.
- Justified paragraph text, Vivatheca brand colours, they/them for Luke.