// Periodontitis v2.0 dual-theatre controller:
//   - Theatre 1 (#mv + optional Compare beside Healthy #mv-healthy)
//   - Theatre 2 (#mv-pocket, lazy-mounted on scroll or click, synced to active stage)
//   - 3-state Gum peel-back (solid / X-ray 34% / off), Jaw isolation (both / lower / upper)
//   - Risk-factor overlays: Overhanging Class II filling trap & Smoking stain + gingival blanching
//   - Live Grade A/B/C calculator (Tonetti, Greenwell & Kornman 2018 Table 3)
(function () {
  const mv = document.getElementById('mv');
  const archGrid = document.getElementById('arch-grid');
  const stageButtons = document.querySelectorAll('[data-stage]');
  const caption = document.getElementById('stage');
  const download = document.getElementById('download');
  const slotActiveLabel = document.getElementById('slot-active-label');
  const archTeethBadge = document.getElementById('arch-teeth-badge');
  const pocketBadge = document.getElementById('pocket-badge');

  const T = (k, en) => (window.vtT ? window.vtT(k, en) : en);
  const TP = (k, en) => (window.vtTPlain ? window.vtTPlain(k, en) : en);

  const STAGES = {
    healthy: {
      title: 'Healthy gums and bone',
      text: 'The gums hug each tooth tightly. Bone sits close to the enamel edge (about 1.5 mm below).<sup class="cite"><a href="#ref-5">5</a></sup> You see no bleeding and no lost bone.',
      model: 'All 28 teeth present with two-tone enamel and roots. Coral-pink knife-edge gums and intact bone.',
      teeth: '28 teeth', ppd: '2.0 mm', rec: '0 mm', cal: '0 mm', bone: '0%', boneNum: 0, furc: 'None', lost: '0',
    },
    gingivitis: {
      title: 'Gingivitis: swollen gums (reversible)',
      text: 'Plaque sits along the gumline. The gum edge turns red and swells up.<sup class="cite"><a href="#ref-14">14</a></sup> The bone is still 100% safe. Better brushing can heal it.',
      model: 'Zero bone loss with rolled swollen red gum margins (3.5 mm pseudopocket) and a thin plaque rim.',
      teeth: '28 teeth', ppd: '3.5 mm', rec: '0 mm', cal: '0 mm', bone: '0%', boneNum: 0, furc: 'None', lost: '0',
    },
    'stage-1': {
      title: 'Stage I: early gum disease',
      text: 'Bone loss starts in the top part of the root (less than 15%). Pockets are 4 mm deep or less.<sup class="cite"><a href="#ref-1">1</a></sup> No teeth are lost yet.',
      model: '11% to 13% bone loss, slight gum puffiness, early dark tartar collar, and mild blunting between teeth.',
      teeth: '28 teeth', ppd: '4.0 mm', rec: '0 mm', cal: '1–2 mm', bone: '11–13%', boneNum: 13, furc: 'None', lost: '0',
    },
    'stage-2': {
      title: 'Stage II: moderate gum disease',
      text: 'More bone is lost (15% to 33% of the root). Small gaps appear between teeth as gums pull back.<sup class="cite"><a href="#ref-1">1</a></sup> Pockets reach 5 mm.',
      model: '24% to 29% bone loss exposing root cementum, early black triangles, and heavier dark subgingival tartar.',
      teeth: '28 teeth', ppd: '5.0 mm', rec: '1 mm', cal: '3–4 mm', bone: '24–29%', boneNum: 29, furc: 'Class I', lost: '0',
    },
    'stage-3': {
      title: 'Stage III: severe gum disease',
      text: 'Bone loss reaches the middle of the root. Deep dips form beside teeth and between back roots.<sup class="cite"><a href="#ref-1">1</a></sup> Up to 4 teeth may be lost.',
      model: '26 teeth left (26 and 36 lost). Steep vertical defects (including beside tooth 46) and Class II molar root gaps.',
      teeth: '26 teeth', ppd: '7.0 mm', rec: '2 mm', cal: '≥5 mm', bone: '39–48%', boneNum: 48, furc: 'Class II', lost: '2 (≤4)',
    },
    'stage-4': {
      title: 'Stage IV: advanced gum disease',
      text: 'Severe bone loss leaves chewing hard. Five or more teeth may be lost. Front teeth can fan out and drift.<sup class="cite"><a href="#ref-1">1</a></sup><sup class="cite"><a href="#ref-15">15</a></sup>',
      model: '22 teeth left (6 lost). Flared upper front teeth, tipped lower molar 47, supra-erupted 17, and Class III root gaps.',
      teeth: '22 teeth', ppd: '9.0 mm', rec: '3 mm', cal: '≥5 mm', bone: '56–66%', boneNum: 66, furc: 'Class III', lost: '6 (≥5)',
    },
  };

  let curStage = 'healthy';
  let gumMode = 'solid'; // 'solid' | 'xray' | 'off'
  let jawMode = 'both';  // 'both' | 'lower' | 'upper'
  let calculusOn = true;
  let lostOn = false;
  let overhangOn = false;
  let smokingOn = false;
  let probeOn = true;
  let compareViewer = null;
  let pocketViewer = null;

  const SMOKER_GUM = [0.585, 0.366, 0.352, 1.0]; // linear approx of #C9A3A0
  const origInflamed = new WeakMap();

  function setMatAlpha(mat, alpha, forceOpaque = false) {
    const pbr = mat.pbrMetallicRoughness;
    const c = pbr.baseColorFactor;
    if (forceOpaque || alpha >= 0.999) {
      mat.setAlphaMode('OPAQUE');
      pbr.setBaseColorFactor([c[0], c[1], c[2], 1.0]);
    } else {
      mat.setAlphaMode('BLEND');
      pbr.setBaseColorFactor([c[0], c[1], c[2], alpha]);
    }
  }

  function applyMaterials(viewerEl, isHealthyCompare = false) {
    if (!viewerEl || !viewerEl.model) return;
    const gumAlpha = isHealthyCompare ? 1.0 : (gumMode === 'solid' ? 1.0 : gumMode === 'xray' ? 0.34 : 0.0);
    const hideLower = !isHealthyCompare && jawMode === 'upper';
    const hideUpper = !isHealthyCompare && jawMode === 'lower';
    const isPocket = viewerEl === pocketViewer;

    for (const mat of viewerEl.model.materials) {
      const n = mat.name;
      // Record original inflamed colour once so toggling Smoking off restores exact redness
      if (n.startsWith('gum_inflamed') && !origInflamed.has(mat)) {
        origInflamed.set(mat, [...mat.pbrMetallicRoughness.baseColorFactor]);
      }

      if (n === 'lost-bone' || n === 'lost_bone_upper') {
        const show = !isHealthyCompare && lostOn && ((n === 'lost-bone' && !hideLower) || (n === 'lost_bone_upper' && !hideUpper));
        setMatAlpha(mat, show ? 0.34 : 0.0);
      } else if (n.startsWith('overhang')) {
        const isUp = n.endsWith('_upper');
        const show = !isHealthyCompare && overhangOn && (isPocket || (!isUp && !hideLower) || (isUp && !hideUpper));
        setMatAlpha(mat, show ? 1.0 : 0.0, show);
      } else if (n.startsWith('smoking_stain')) {
        const isUp = n.endsWith('_upper');
        const show = !isHealthyCompare && smokingOn && (isPocket || (!isUp && !hideLower) || (isUp && !hideUpper));
        setMatAlpha(mat, show ? 0.90 : 0.0);
      } else if (n.startsWith('calculus')) {
        const isUp = n.endsWith('_upper');
        const show = calculusOn && (isPocket || (!isUp && !hideLower) || (isUp && !hideUpper));
        setMatAlpha(mat, show ? 1.0 : 0.0, show);
      } else if (n.startsWith('probe')) {
        setMatAlpha(mat, probeOn ? 1.0 : 0.0, probeOn);
      } else if (n.startsWith('gum')) {
        const isUp = n.endsWith('_upper');
        const jawHidden = !isPocket && ((isUp && hideUpper) || (!isUp && hideLower));
        if (n.startsWith('gum_inflamed') && !isHealthyCompare && curStage !== 'healthy') {
          const base = origInflamed.get(mat) || mat.pbrMetallicRoughness.baseColorFactor;
          const rgb = smokingOn ? SMOKER_GUM : base;
          mat.pbrMetallicRoughness.setBaseColorFactor([rgb[0], rgb[1], rgb[2], jawHidden ? 0.0 : gumAlpha]);
          mat.setAlphaMode(!jawHidden && gumAlpha >= 0.999 ? 'OPAQUE' : 'BLEND');
        } else {
          setMatAlpha(mat, jawHidden ? 0.0 : gumAlpha);
        }
      } else if (n === 'teeth_upper' || n === 'cementum_upper' || n === 'bone_upper') {
        setMatAlpha(mat, hideUpper ? 0.0 : 1.0, !hideUpper);
      } else if (n === 'teeth' || n === 'cementum_lower' || n === 'bone') {
        setMatAlpha(mat, hideLower ? 0.0 : 1.0, !hideLower);
      }
    }
  }

  function applyAll() {
    applyMaterials(mv, false);
    if (compareViewer) applyMaterials(compareViewer, true);
    if (pocketViewer) applyMaterials(pocketViewer, false);
  }

  function updateMetrics(s) {
    document.getElementById('m-ppd').textContent = s.ppd;
    document.getElementById('m-rec').textContent = s.rec;
    document.getElementById('m-cal').textContent = s.cal;
    document.getElementById('m-bone').textContent = s.bone;
    document.getElementById('m-furc').textContent = T('f_' + s.furc.toLowerCase().replace(/\s+/g, '_'), s.furc);
    document.getElementById('m-lost').textContent = s.lost;
    archTeethBadge.textContent = T('teethBadge_' + curStage, s.teeth);
    pocketBadge.textContent = 'PPD ' + s.ppd;
    slotActiveLabel.textContent = TP('slot_' + curStage, s.title.split(':')[0]);
  }

  function updateGradeCalc() {
    const out = document.getElementById('gc-result');
    if (!out) return;
    const s = STAGES[curStage];
    const age = Math.max(18, Math.min(90, Number(document.getElementById('gc-age').value) || 45));
    const smoke = document.getElementById('gc-smoke').value;
    const diab = document.getElementById('gc-diab').value;
    const ratio = s.boneNum / age;
    let grade = ratio < 0.25 ? 'A' : (ratio <= 1.0 ? 'B' : 'C');
    let why = TP('gcByRatio', 'Indirect ratio: {pct}% ÷ {age} = {r}').replace('{pct}', s.boneNum).replace('{age}', age).replace('{r}', ratio.toFixed(2));
    if (smoke === 'heavy' || diab === 'high') {
      grade = 'C';
      why += ' · ' + TP('gcModC', 'Raised to Grade C by risk modifier.');
    } else if ((smoke === 'light' || diab === 'mod') && grade === 'A') {
      grade = 'B';
      why += ' · ' + TP('gcModB', 'Raised to Grade B by risk modifier.');
    }
    const label = TP('gcResult', 'Estimated Grade {g} ({rate})').replace('{g}', grade).replace('{rate}', grade === 'A' ? TP('gcSlow', 'slow') : grade === 'B' ? TP('gcMod', 'moderate') : TP('gcFast', 'rapid'));
    out.innerHTML = '<strong>' + label + '</strong> — ' + why;
  }

  function showStage(id) {
    if (!STAGES[id]) return;
    curStage = id;
    const s = STAGES[id];
    const j = 's_' + id.replace('-', '_') + '_';
    const title = T(j + 'title', s.title);
    const modelDesc = T(j + 'model', s.model);
    mv.src = 'models/' + id + '.glb';
    mv.alt = TP('altPrefix', '3D model of upper and lower jaws: ') + TP(j + 'title', s.title) + '. ' + TP(j + 'model', s.model);
    if (pocketViewer) pocketViewer.src = 'models/pocket-' + id + '.glb';
    caption.innerHTML = '<h2>' + title + '</h2><p>' + T(j + 'text', s.text) + '</p><p class="small"><b>' + T('modelShows', 'What this model shows:') + '</b> ' + modelDesc + '</p>';
    download.href = 'downloads/vivatheca-periodontitis-' + id + '-1.0x.zip';
    const short = TP(j + 'title', s.title).split(/[:：]/)[0];
    download.textContent = TP('downloadFor', 'Download 3D print files: {stage} (STL, life size)').replace('{stage}', short);
    stageButtons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.stage === id)));
    updateMetrics(s);
    updateGradeCalc();
    try { history.replaceState(null, '', '#' + id); } catch (e) {}
  }

  mv.addEventListener('progress', (e) => {
    const bar = mv.querySelector('.progress');
    if (!bar) return;
    bar.classList.remove('done');
    bar.querySelector('.progress-fill').style.width = (e.detail.totalProgress * 100) + '%';
    if (e.detail.totalProgress === 1) bar.classList.add('done');
  });
  mv.addEventListener('load', () => applyMaterials(mv, false));
  stageButtons.forEach((b) => b.addEventListener('click', () => showStage(b.dataset.stage)));

  // Gum 3-state peel-back
  const gumBtns = document.querySelectorAll('[data-gum-mode]');
  gumBtns.forEach((b) => b.addEventListener('click', () => {
    gumMode = b.dataset.gumMode;
    gumBtns.forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
    applyAll();
  }));

  // Jaw isolation
  const jawBtns = document.querySelectorAll('[data-jaw-mode]');
  jawBtns.forEach((b) => b.addEventListener('click', () => {
    jawMode = b.dataset.jawMode;
    jawBtns.forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
    applyAll();
  }));

  // Toggles
  const bindToggle = (id, get, set, cb) => {
    const btn = document.getElementById(id);
    if (!btn) return;
    btn.addEventListener('click', () => {
      const next = !get();
      set(next);
      btn.setAttribute('aria-pressed', String(next));
      if (cb) cb(next);
      applyAll();
    });
  };
  bindToggle('btn-calculus', () => calculusOn, (v) => (calculusOn = v));
  bindToggle('lost', () => lostOn, (v) => (lostOn = v));
  bindToggle('btn-overhang', () => overhangOn, (v) => (overhangOn = v), (on) => {
    document.getElementById('overhang-note').hidden = !on;
  });
  bindToggle('btn-smoking', () => smokingOn, (v) => (smokingOn = v), (on) => {
    document.getElementById('smoking-note').hidden = !on;
    document.getElementById('gc-smoke').value = on ? 'heavy' : 'none';
    updateGradeCalc();
  });
  bindToggle('btn-probe', () => probeOn, (v) => (probeOn = v));

  // Compare beside Healthy (dynamically mount/unmount #mv-healthy so initial DOM keeps 1 <model-viewer>)
  const btnCompare = document.getElementById('btn-compare');
  let syncing = false;
  function syncCam(from, to) {
    if (syncing || !from || !to) return;
    syncing = true;
    to.cameraOrbit = from.getCameraOrbit().toString();
    to.cameraTarget = from.getCameraTarget().toString();
    syncing = false;
  }
  mv.addEventListener('camera-change', (e) => {
    if (e.detail && e.detail.source === 'user-interaction') {
      document.querySelectorAll('[data-orbit]').forEach((o) => o.setAttribute('aria-pressed', 'false'));
      if (compareViewer) syncCam(mv, compareViewer);
    }
  });
  btnCompare.addEventListener('click', () => {
    const on = btnCompare.getAttribute('aria-pressed') !== 'true';
    btnCompare.setAttribute('aria-pressed', String(on));
    if (on) {
      archGrid.classList.add('is-compare');
      const slot = document.createElement('div');
      slot.className = 'perio-slot';
      slot.id = 'slot-healthy';
      const lbl = document.createElement('span');
      lbl.className = 'perio-slot-label';
      lbl.textContent = TP('slot_healthy', 'Healthy');
      const hv = document.createElement('model-viewer');
      hv.id = 'mv-healthy';
      hv.src = 'models/healthy.glb';
      hv.alt = TP('healthyAlt', 'Healthy comparison upper and lower jaws with 28 teeth.');
      hv.setAttribute('camera-controls', '');
      hv.setAttribute('touch-action', 'pan-y');
      hv.setAttribute('camera-orbit', mv.getCameraOrbit ? mv.getCameraOrbit().toString() : '-28deg 82deg 0.145m');
      hv.setAttribute('camera-target', mv.getCameraTarget ? mv.getCameraTarget().toString() : '0m -0.002m 0.004m');
      hv.setAttribute('field-of-view', '28deg');
      hv.setAttribute('environment-image', 'neutral');
      hv.setAttribute('shadow-intensity', '0.7');
      hv.setAttribute('exposure', '1.08');
      hv.addEventListener('load', () => applyMaterials(hv, true));
      hv.addEventListener('camera-change', (e) => {
        if (e.detail && e.detail.source === 'user-interaction') syncCam(hv, mv);
      });
      slot.append(lbl, hv);
      archGrid.prepend(slot);
      compareViewer = hv;
    } else {
      archGrid.classList.remove('is-compare');
      const old = document.getElementById('slot-healthy');
      if (old) old.remove();
      compareViewer = null;
    }
  });

  // Theatre 2 lazy-mount (#mv-pocket created only on scroll near Theatre 2 or button click)
  function mountPocket() {
    if (pocketViewer) return;
    const mount = document.getElementById('pocket-mount');
    const ph = document.getElementById('pocket-placeholder');
    if (ph) ph.remove();
    const pv = document.createElement('model-viewer');
    pv.id = 'mv-pocket';
    pv.src = 'models/pocket-' + curStage + '.glb';
    pv.alt = TP('pocketAlt', 'Close-up 3D cutaway of teeth 45 and 46 showing pocket depth, bone, tooth ligament and UNC-15 probe.');
    pv.setAttribute('camera-controls', '');
    pv.setAttribute('touch-action', 'pan-y');
    pv.setAttribute('camera-orbit', '0deg 88deg 0.078m');
    pv.setAttribute('camera-target', '0m 0.0015m 0m');
    pv.setAttribute('min-camera-orbit', 'auto auto 0.02m');
    pv.setAttribute('max-camera-orbit', 'auto auto 0.16m');
    pv.setAttribute('field-of-view', '28deg');
    pv.setAttribute('environment-image', 'neutral');
    pv.setAttribute('shadow-intensity', '0.65');
    pv.setAttribute('exposure', '1.08');
    pv.addEventListener('load', () => applyMaterials(pv, false));
    mount.appendChild(pv);
    pocketViewer = pv;
  }
  const btnLoadPocket = document.getElementById('btn-load-pocket');
  if (btnLoadPocket) btnLoadPocket.addEventListener('click', mountPocket);
  const t2 = document.getElementById('theatre-pocket');
  if (t2 && 'IntersectionObserver' in window) {
    const io = new IntersectionObserver((entries) => {
      if (entries.some((en) => en.isIntersecting && window.scrollY > 40)) {
        mountPocket();
        io.disconnect();
      }
    }, { threshold: 0.05 });
    io.observe(t2);
  }

  // Camera presets (Theatre 1 & Theatre 2)
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (still) mv.setAttribute('interaction-prompt', 'none');
  const viewButtons = document.querySelectorAll('[data-orbit]');
  viewButtons.forEach((b) => b.addEventListener('click', () => {
    mv.cameraOrbit = b.dataset.orbit;
    mv.cameraTarget = b.dataset.target || '0m -0.002m 0.004m';
    if (still && mv.jumpCameraToGoal) mv.jumpCameraToGoal();
    if (compareViewer) {
      compareViewer.cameraOrbit = b.dataset.orbit;
      compareViewer.cameraTarget = b.dataset.target || '0m -0.002m 0.004m';
      if (still && compareViewer.jumpCameraToGoal) compareViewer.jumpCameraToGoal();
    }
    viewButtons.forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
  }));
  document.querySelectorAll('[data-pocket-orbit]').forEach((b) => b.addEventListener('click', () => {
    mountPocket();
    pocketViewer.cameraOrbit = b.dataset.pocketOrbit;
    pocketViewer.cameraTarget = b.dataset.pocketTarget || '0m 0.001m 0m';
    if (still && pocketViewer.jumpCameraToGoal) pocketViewer.jumpCameraToGoal();
  }));

  // Grade calculator inputs
  ['gc-age', 'gc-smoke', 'gc-diab'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('input', updateGradeCalc);
    if (el) el.addEventListener('change', updateGradeCalc);
  });

  // WebGL / error fallback
  function showProblem(text) {
    let box = mv.querySelector('.problem');
    if (!box) { box = document.createElement('div'); box.className = 'problem'; mv.appendChild(box); }
    box.textContent = text;
  }
  const canvas = document.createElement('canvas');
  if (!(canvas.getContext('webgl2') || canvas.getContext('webgl'))) {
    showProblem(TP('noWebgl', 'This browser cannot show 3D (WebGL is off). Turn on hardware acceleration or open another browser.'));
  }
  mv.addEventListener('error', () => showProblem(TP('loadFailed', 'The 3D model could not load. Please reload the page.')));

  // Open source list when a citation number is clicked
  document.addEventListener('click', (e) => {
    const a = e.target.closest && e.target.closest('.cite a');
    if (a) { const d = document.querySelector('.refs details'); if (d) d.open = true; }
  });

  const start = location.hash.slice(1);
  showStage(STAGES[start] ? start : 'healthy');
})();
