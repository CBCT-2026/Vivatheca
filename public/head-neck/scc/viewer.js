// Interactive <model-viewer> controller for /head-neck/scc/ (v2.0):
// 6 clinical stages (0 Matched Normal -> 5 Microvascular Anastomosis & Complete Flap),
// layer/hardware option toggles (ghost head, SCM, see-through bone, RECON_2_4 bar, skin paddle),
// camera presets, URL hash sync (#stage-0..#stage-5), and coordination with /model-parts.js.
(function () {
  const mv = document.getElementById('mv');
  const stageBox = document.getElementById('stage');
  if (!mv || !stageBox) return;

  const I18N = window.VIVA_I18N || { lang: 'en', text: () => null, ruby: (s) => s };
  const baseName = (n) => (n || '').replace(/[._]\d+$/, '');

  const ALWAYS = ['skull', 'mandible', 'spine_clavicle', 'upper_teeth', 'teeth', 'gum', 'deep_muscles', 'artery', 'vein', 'nerve'];
  const STAGE_SETS = {
    0: ALWAYS.concat(['normal_mandible', 'normal_teeth', 'nodes_normal', 'nodes_stage0_only', 'submandibular_gland', 'ian_resected']),
    1: ALWAYS.concat(['specimen_bone', 'specimen_teeth', 'lesion', 'nodes_positive', 'nodes_normal', 'submandibular_gland', 'ian_resected']),
    2: ALWAYS.concat(['specimen_bone', 'specimen_teeth', 'lesion', 'margin', 'nodes_positive', 'nodes_normal', 'submandibular_gland', 'ian_resected']),
    3: ALWAYS.concat(['neck_clips']),
    4: ALWAYS.concat(['neck_clips', 'fibula']),
    5: ALWAYS.concat(['neck_clips', 'fibula', 'pedicle_artery', 'pedicle_vein']),
  };
  const BONES = new Set(['skull', 'mandible', 'normal_mandible', 'specimen_bone', 'spine_clavicle', 'fibula']);

  const CAPTIONS_EN = {
    0: '<b>Healthy jaw and neck (matched normal).</b> The left lower jaw, teeth, gland under the jaw, and normal-sized lymph glands in the neck are intact, along with the main blood vessels and nerves.',
    1: '<b>Cancer and neck lymph glands.</b> A 2 cm cancer on the left lower gum has grown into the jaw bone. Eleven lymph glands in the left neck are enlarged with cancer.',
    2: '<b>Safety margin and cutting lines.</b> A clear zone (at least 10 mm) marks the bone around the cancer to remove. Straight cuts spare the jaw joint at the top of the left jaw.',
    3: '<b>Neck lymph glands cleared.</b> The lymph glands (levels I to V) and the gland under the jaw are taken out, leaving tiny metal clips. The main neck muscle, large neck vein, main artery, and shoulder nerve stay.',
    4: '<b>Leg bone and metal plates.</b> Two straight pieces of bone from the right lower leg (fibula) replace the missing jaw. Small titanium plates hold the pieces in place. Use the plate button to compare one long bar.',
    5: '<b>Blood vessels joined.</b> Surgeons join the leg bone’s blood vessels to neck vessels so the bone stays alive. You can show a thin flap of skin inside the mouth.',
  };

  const VIEWS = {
    oblique: { orbit: '52deg 88deg 0.72m', target: '0.020m 0.022m -0.010m', fov: '30deg' },
    left: { orbit: '90deg 88deg 0.72m', target: '0.020m 0.022m -0.010m', fov: '30deg' },
    front: { orbit: '0deg 88deg 0.74m', target: '0.035m 0.022m -0.010m', fov: '30deg' },
    medial: { orbit: '-90deg 88deg 0.72m', target: '0.020m 0.022m -0.010m', fov: '30deg' },
    under: { orbit: '18deg 148deg 0.52m', target: '0.010m -0.015m 0.015m', fov: '30deg' },
    anast: { orbit: '52deg 93deg 0.28m', target: '-0.005m -0.020m 0.018m', fov: '28deg' },
  };

  const state = {
    stage: 5,
    ghost: true,
    scm: false,
    xray: false,
    reconBar: false,
    paddle: true,
  };
  const initialAlpha = new WeakMap();

  const btnGhost = document.getElementById('btn-ghost');
  const btnScm = document.getElementById('btn-scm');
  const btnXray = document.getElementById('btn-xray');
  const btnReconBar = document.getElementById('btn-recon-bar');
  const btnPaddle = document.getElementById('btn-paddle');
  const stageBtns = [...document.querySelectorAll('button[data-stage]')];
  const viewBtns = [...document.querySelectorAll('button[data-view]')];

  function getPartsHiddenFn() {
    try {
      const st = mv.vtPartsState && mv.vtPartsState.get();
      if (!st) return () => false;
      const regs = (st.h || []).map((k) => { try { return new RegExp(k); } catch { return null; } }).filter(Boolean);
      const softOff = Boolean(st.s);
      return (name) => (softOff && name === 'gum') || regs.some((re) => re.test(name));
    } catch {
      return () => false;
    }
  }

  function applyMaterials() {
    if (!mv.model || !mv.model.materials) return;
    const allow = new Set(STAGE_SETS[state.stage] || STAGE_SETS[5]);
    const isPartHidden = getPartsHiddenFn();

    for (const m of mv.model.materials) {
      const name = baseName(m.name);
      if (!initialAlpha.has(m)) {
        const a0 = m.pbrMetallicRoughness.baseColorFactor[3];
        initialAlpha.set(m, typeof a0 === 'number' && a0 > 0 ? a0 : 1);
      }
      let vis = allow.has(name);
      if (name === 'ghost_head') vis = state.ghost;
      if (name === 'scm') vis = state.scm;
      if (name === 'plate' || name === 'screw') vis = state.stage >= 4 && !state.reconBar;
      if (name === 'option-recon-plate') vis = state.stage >= 4 && state.reconBar;
      if (name === 'skin_paddle') vis = state.stage === 5 && state.paddle;
      if (isPartHidden(name)) vis = false;

      const c = m.pbrMetallicRoughness.baseColorFactor;
      let alpha = vis ? initialAlpha.get(m) : 0;
      if (vis && name === 'scm') alpha = 0.55;
      if (vis && state.xray && BONES.has(name)) alpha = 0.25;
      if (vis && name === 'ghost_head') alpha = Math.min(alpha, 0.16);

      m.setAlphaMode(alpha >= 0.99 ? 'OPAQUE' : 'BLEND');
      m.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], alpha]);
    }
  }

  function syncUI(updateHash) {
    stageBtns.forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.stage) === state.stage)));
    if (btnGhost) btnGhost.setAttribute('aria-pressed', String(state.ghost));
    if (btnScm) btnScm.setAttribute('aria-pressed', String(state.scm));
    if (btnXray) btnXray.setAttribute('aria-pressed', String(state.xray));
    if (btnReconBar) btnReconBar.setAttribute('aria-pressed', String(state.reconBar));
    if (btnPaddle) btnPaddle.setAttribute('aria-pressed', String(state.paddle));

    const tr = I18N.text('st_' + state.stage);
    const html = tr ? I18N.ruby(tr) : CAPTIONS_EN[state.stage];
    stageBox.innerHTML = '<p data-for="' + state.stage + '">' + html + '</p>';

    if (updateHash) {
      try { history.replaceState(null, '', '#stage-' + state.stage); } catch { /* ignore */ }
    }
    applyMaterials();
  }

  function setView(key) {
    const v = VIEWS[key] || VIEWS.oblique;
    mv.cameraOrbit = v.orbit;
    mv.cameraTarget = v.target;
    mv.fieldOfView = v.fov;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches && mv.jumpCameraToGoal) mv.jumpCameraToGoal();
  }

  stageBtns.forEach((b) => b.addEventListener('click', () => {
    state.stage = Number(b.dataset.stage);
    syncUI(true);
  }));
  if (btnGhost) btnGhost.addEventListener('click', () => { state.ghost = !state.ghost; syncUI(false); });
  if (btnScm) btnScm.addEventListener('click', () => { state.scm = !state.scm; syncUI(false); });
  if (btnXray) btnXray.addEventListener('click', () => { state.xray = !state.xray; syncUI(false); });
  if (btnReconBar) btnReconBar.addEventListener('click', () => { state.reconBar = !state.reconBar; syncUI(false); });
  if (btnPaddle) btnPaddle.addEventListener('click', () => { state.paddle = !state.paddle; syncUI(false); });
  viewBtns.forEach((b) => b.addEventListener('click', () => setView(b.dataset.view)));

  // Keep stage visibility and user-hidden parts aligned after model-parts.js clicks.
  document.addEventListener('click', (e) => {
    if (!e.target.closest || !e.target.closest('.vt-parts button')) return;
    setTimeout(applyMaterials, 50);
    setTimeout(applyMaterials, 520);
  });

  mv.addEventListener('progress', (e) => {
    const bar = mv.querySelector('.progress');
    if (!bar) return;
    bar.classList.remove('done');
    bar.querySelector('.progress-fill').style.width = (e.detail.totalProgress * 100) + '%';
    if (e.detail.totalProgress === 1) bar.classList.add('done');
  });

  const mHash = location.hash.match(/^#stage-([0-5])$/);
  if (mHash) state.stage = Number(mHash[1]);

  mv.addEventListener('load', () => {
    applyMaterials();
    setTimeout(applyMaterials, 80);
  });

  syncUI(false);
})();
