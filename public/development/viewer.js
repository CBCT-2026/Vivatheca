// Continuous age timeline (6.5 to 12.5 years), Play/Pause growth, Cut window vs
// Translucent bone overlay modes, preset views, see-through all bone, and download link.
const mv = document.getElementById('mv');
const STAGES = {
  '6.5': {
    title: 'About 6 years old',
    text: 'All the baby teeth are still in, except the lower middle front teeth, which are often loose or gone. The first adult back teeth (<b>first molars</b>, the "6-year molars") are coming through behind the baby teeth. They do not replace any baby tooth. Many adult teeth are growing inside the jaw.',
  },
  '7.5': {
    title: 'About 7 years old',
    text: 'The lower front adult teeth are in. The upper middle front adult teeth are coming through, and the lower side front teeth are close behind. The first molars are now in use.',
  },
  '8.5': {
    title: 'About 8 years old',
    text: 'The upper side front adult teeth are coming in. Your child now has 8 adult front teeth and 4 first molars, with baby teeth in between.',
  },
  '9.5': {
    title: 'About 9 years old',
    text: 'A quiet time in the mouth. The baby eye teeth (<b>canines</b>) and baby back teeth (<b>baby molars</b>) are still in. Under them, the adult canines and <b>premolars</b> are growing their roots and moving up. The roots of the baby teeth above them are slowly melting away.',
  },
  '10.5': {
    title: 'About 10 years old',
    text: 'Baby teeth start to fall out again. The lower adult canines and the upper first premolars are coming through. Some baby molars are loose or gone.',
  },
  '11.5': {
    title: 'About 11 years old',
    text: 'The upper adult canines and the premolars are coming through. Most baby teeth are gone. The last baby back teeth (<b>second baby molars</b>) are often loose now. The second adult molars are close to the gum behind the first molars.',
  },
  '12.5': {
    title: 'About 12 years old',
    text: 'All the baby teeth are gone. The second molars (the "12-year molars") are coming through behind the first molars. The crowns of the <b>wisdom teeth</b> are starting to form deep in the jaw. Their roots will keep growing in the teen years.',
  },
};

const AGE_MIN = 6.5;
const AGE_MAX = 12.5;
const STAGE_KEYS = ['6.5', '7.5', '8.5', '9.5', '10.5', '11.5', '12.5'];
const OVERLAY_ALPHA = 0.52;

// Japanese or Vietnamese text from i18n.js / vi.js, if chosen.
const I18N = window.VIVA_I18N || { lang: 'en', text: () => null, stages: null, ruby: (s) => s, plain: (s) => s };
const stageText = (ageKey) => (I18N.stages && I18N.stages[ageKey]) || STAGES[ageKey];

mv.addEventListener('progress', e => {
  const bar = mv.querySelector('.progress');
  if (!bar) return;
  bar.classList.remove('done');
  bar.querySelector('.progress-fill').style.width = (e.detail.totalProgress * 100) + '%';
  if (e.detail.totalProgress === 1) bar.classList.add('done');
});

const ageButtons = document.querySelectorAll('[data-age]');
const boneModeButtons = document.querySelectorAll('[data-bone-mode]');
const slider = document.getElementById('age-slider');
const readout = document.getElementById('age-readout');
const playBtn = document.getElementById('play-growth');
const caption = document.getElementById('stage');
const download = document.getElementById('download');
const xray = document.getElementById('xray');

let currentAge = AGE_MIN;
let boneMode = 'window'; // 'window' | 'overlay'
let playing = false;
let rafId = 0;
let lastTs = 0;
let lastStageKey = '';

function clampAge(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return AGE_MIN;
  return Math.max(AGE_MIN, Math.min(AGE_MAX, Math.round(n * 10) / 10));
}

function nearestStageKey(age) {
  let best = STAGE_KEYS[0];
  let bestDist = Infinity;
  for (const k of STAGE_KEYS) {
    const d = Math.abs(Number(k) - age);
    if (d < bestDist) { bestDist = d; best = k; }
  }
  return best;
}

function formatAgeReadout(age) {
  const num = age.toFixed(1);
  const tmpl = I18N.text('ageReadout', { age: num });
  if (tmpl) return I18N.ruby(tmpl);
  return num + ' years';
}

function syncTimelineFrame() {
  if (!mv.model) return;
  const dur = mv.duration || 12.0;
  const frac = (currentAge - AGE_MIN) / (AGE_MAX - AGE_MIN);
  // Clamp just shy of full duration so looping glTF playback never wraps age 12.5 back to 6.5.
  const t = Math.max(0, Math.min(dur - 0.04, frac * dur));
  if (mv.paused === false) mv.pause();
  mv.currentTime = t;
}

function applyBoneMaterials() {
  if (!mv.model) return;
  const xrayOn = xray && xray.getAttribute('aria-pressed') === 'true';
  const overlayOn = boneMode === 'overlay';
  for (const m of mv.model.materials) {
    if (m.name === 'bone') {
      const c = m.pbrMetallicRoughness.baseColorFactor;
      m.setAlphaMode(xrayOn ? 'BLEND' : 'OPAQUE');
      m.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], xrayOn ? 0.26 : 1.0]);
    } else if (m.name === 'bone_overlay') {
      const c = m.pbrMetallicRoughness.baseColorFactor;
      m.setAlphaMode('BLEND');
      const alpha = overlayOn ? (xrayOn ? 0.22 : OVERLAY_ALPHA) : 0.0;
      m.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], alpha]);
    }
  }
}

function updateStageUI(age, updateHash) {
  currentAge = clampAge(age);
  if (slider) slider.value = currentAge.toFixed(1);
  if (readout) readout.innerHTML = formatAgeReadout(currentAge);

  const stageKey = nearestStageKey(currentAge);
  const tag = 'age-' + stageKey.replace('.', '-');
  ageButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.age === stageKey)));

  if (stageKey !== lastStageKey) {
    lastStageKey = stageKey;
    const stage = stageText(stageKey);
    const altT = I18N.text('altAt', { age: I18N.plain(stage.title) });
    mv.alt = altT ? I18N.plain(altT) : '3D model of the right side of a child\'s upper and lower jaw at ' + stage.title.toLowerCase() +
      ', showing baby teeth and growing adult teeth inside the jaw.';
    caption.innerHTML = '<h2>' + I18N.ruby(stage.title) + '</h2><p>' + I18N.ruby(stage.text) + '</p>';
    download.href = 'downloads/vivatheca-dental-development-' + tag + '-1.5x.zip';
    const downloadT = I18N.text('download', { age: stage.title });
    if (downloadT) download.innerHTML = I18N.ruby(downloadT);
    else download.textContent = 'Download 3D print files: ' + stage.title.toLowerCase() + ' (STL, 1.5x life size)';
  }

  if (updateHash) {
    try { history.replaceState(null, '', '#age-' + stageKey); } catch (e) {}
  }
  syncTimelineFrame();
}

function setBoneMode(mode) {
  boneMode = mode === 'overlay' ? 'overlay' : 'window';
  boneModeButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.boneMode === boneMode)));
  applyBoneMaterials();
}

function setPlaying(next) {
  playing = Boolean(next);
  if (playBtn) {
    playBtn.setAttribute('aria-pressed', String(playing));
    const key = playing ? 'pauseGrowth' : 'playGrowth';
    const tr = I18N.text(key);
    playBtn.innerHTML = tr ? I18N.ruby(tr) : (playing ? '&#10074;&#10074; Pause' : '&#9654; Play growth');
  }
  if (!playing) {
    if (rafId) cancelAnimationFrame(rafId);
    rafId = 0;
    lastTs = 0;
    return;
  }
  if (currentAge >= AGE_MAX - 0.05) {
    updateStageUI(AGE_MIN, false);
  }
  lastTs = performance.now();
  const step = (ts) => {
    if (!playing) return;
    const dt = Math.min(0.1, (ts - lastTs) / 1000);
    lastTs = ts;
    // 0.65 years per second -> ~9.2 seconds across the full 6.5 -> 12.5 mixed dentition journey
    const nextAge = currentAge + dt * 0.65;
    if (nextAge >= AGE_MAX) {
      updateStageUI(AGE_MAX, true);
      setPlaying(false);
      return;
    }
    currentAge = nextAge;
    if (slider) slider.value = currentAge.toFixed(1);
    if (readout) readout.innerHTML = formatAgeReadout(currentAge);
    const stageKey = nearestStageKey(currentAge);
    if (stageKey !== lastStageKey) updateStageUI(currentAge, false);
    else syncTimelineFrame();
    rafId = requestAnimationFrame(step);
  };
  rafId = requestAnimationFrame(step);
}

// Wire controls
ageButtons.forEach(b => b.addEventListener('click', () => {
  setPlaying(false);
  updateStageUI(Number(b.dataset.age), true);
}));

if (slider) {
  slider.addEventListener('input', () => {
    setPlaying(false);
    updateStageUI(Number(slider.value), false);
  });
  slider.addEventListener('change', () => {
    updateStageUI(Number(slider.value), true);
  });
}

if (playBtn) {
  playBtn.addEventListener('click', () => setPlaying(!playing));
}

boneModeButtons.forEach(b => b.addEventListener('click', () => setBoneMode(b.dataset.boneMode)));

if (xray) {
  xray.addEventListener('click', () => {
    xray.setAttribute('aria-pressed', String(xray.getAttribute('aria-pressed') !== 'true'));
    applyBoneMaterials();
  });
}

mv.addEventListener('load', () => {
  mv.pause();
  syncTimelineFrame();
  applyBoneMaterials();
});

// Initialize from URL hash (#age-6.5 .. #age-12.5)
const startMatch = location.hash.match(/^#age-(\d+(?:\.\d+)?)$/);
const startAge = startMatch ? clampAge(startMatch[1]) : AGE_MIN;
updateStageUI(startAge, false);
setBoneMode('window');

// Preset camera views. With reduced motion set, the camera jumps instead of moving.
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (still) mv.setAttribute('interaction-prompt', 'none');
const viewButtons = document.querySelectorAll('[data-orbit]');
viewButtons.forEach(b => b.addEventListener('click', () => {
  mv.cameraOrbit = b.dataset.orbit;
  mv.cameraTarget = 'auto auto auto';
  if (still && mv.jumpCameraToGoal) mv.jumpCameraToGoal();
  viewButtons.forEach(o => o.setAttribute('aria-pressed', String(o === b)));
}));
mv.addEventListener('camera-change', e => {
  if (e.detail && e.detail.source === 'user-interaction') viewButtons.forEach(o => o.setAttribute('aria-pressed', 'false'));
});

// Show a plain message in the viewer box if 3D cannot be shown, instead of an empty box.
function showProblem(text) {
  let box = mv.querySelector('.problem');
  if (!box) { box = document.createElement('div'); box.className = 'problem'; mv.appendChild(box); }
  box.innerHTML = I18N.ruby(text);
}
const NO_WEBGL = I18N.text('noWebgl') || 'This browser cannot show 3D (WebGL is off). Turn on hardware acceleration in the browser settings, or open the page in another browser.';
const LOAD_FAILED = I18N.text('loadFailed') || 'The 3D model could not load. Please reload the page.';
const canvas = document.createElement('canvas');
if (!(canvas.getContext('webgl2') || canvas.getContext('webgl'))) showProblem(NO_WEBGL);
mv.addEventListener('error', () => showProblem(LOAD_FAILED));
setTimeout(() => { if (!customElements.get('model-viewer')) showProblem(LOAD_FAILED); }, 10000);

// A tap on a source number opens the closed list of sources first.
document.querySelectorAll('.cite a').forEach(a => a.addEventListener('click', () => {
  const d = document.querySelector('.refs details');
  if (d) d.open = true;
}));
