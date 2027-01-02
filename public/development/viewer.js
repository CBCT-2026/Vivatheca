// Continuous age timeline (6.5 to 12.5 years), Play/Pause growth, Cut window vs
// Translucent bone overlay + Translucent gum collar, orthodontic milestones,
// live-synced mixed-dentition tooth chart (FDI / Universal / Palmer), preset views,
// see-through all bone, and per-age 3D print download link.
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

const MILESTONES = {
  m1: {
    age: 6.5,
    en: '<strong>First permanent molars (6.5 years):</strong> First molars erupt behind the primary molars without replacing a baby tooth, anchoring the back bite while the lower central incisors shed.<sup class="cite"><a href="#ref-1">1</a></sup><sup class="cite"><a href="#ref-18">18</a></sup>',
  },
  check: {
    age: 8.0,
    en: '<strong>Incisor transition &amp; early orthodontic check (7.5–8.5 years):</strong> Eight permanent incisors and four first molars are entering occlusion. Mild flaring or a central gap ("ugly duckling" phase) often closes as the upper canines descend.<sup class="cite"><a href="#ref-1">1</a></sup><sup class="cite"><a href="#ref-16">16</a></sup>',
  },
  canine: {
    age: 9.5,
    en: '<strong>Maxillary canine supervision (9–10 years):</strong> The upper permanent canine sits high beside the lateral incisor root. Checking its bulge and path early helps spot a displaced canine before it affects nearby roots.<sup class="cite"><a href="#ref-16">16</a></sup><sup class="cite"><a href="#ref-21">21</a></sup> <a href="/ectopic-canine/">See ectopic canine model</a>.',
  },
  leeway: {
    age: 11.0,
    en: '<strong>Leeway space of Nance (10.5–11.5 years):</strong> Primary canines and molars are wider than the adult canines and premolars replacing them — leaving about 0.9 mm per side in the upper arch and 1.7 mm per side in the lower arch to help resolve mild crowding.<sup class="cite"><a href="#ref-19">19</a></sup><sup class="cite"><a href="#ref-20">20</a></sup>',
  },
  m2: {
    age: 12.5,
    en: '<strong>Second molars &amp; wisdom tooth crypts (12.5 years):</strong> All primary teeth are shed and the 12-year molars erupt as retromolar jaw space grows. Third molar crowns are forming deep in bone.<sup class="cite"><a href="#ref-1">1</a></sup><sup class="cite"><a href="#ref-12">12</a></sup> <a href="/models/impacted-wisdom-tooth">See impacted wisdom tooth model</a>.',
  },
};

// Exact chronology from tools/development/timings.csv (London Atlas, ADA, AAPD, Moorrees).
const TEETH = [
  // Right upper primary (quadrant 5)
  { id: 'u-i1', jaw: 'upper', kind: 'prim', slot: 0, fdi: '51', uni: 'E', palmer: 'A\u2518', name: 'Upper baby central incisor', shed: 7.0 },
  { id: 'u-i2', jaw: 'upper', kind: 'prim', slot: 1, fdi: '52', uni: 'D', palmer: 'B\u2518', name: 'Upper baby lateral incisor', shed: 8.0 },
  { id: 'u-c',  jaw: 'upper', kind: 'prim', slot: 2, fdi: '53', uni: 'C', palmer: 'C\u2518', name: 'Upper baby canine', shed: 11.0 },
  { id: 'u-m1', jaw: 'upper', kind: 'prim', slot: 3, fdi: '54', uni: 'B', palmer: 'D\u2518', name: 'Upper first baby molar', shed: 11.0 },
  { id: 'u-m2', jaw: 'upper', kind: 'prim', slot: 4, fdi: '55', uni: 'A', palmer: 'E\u2518', name: 'Upper second baby molar', shed: 12.0 },
  // Right upper permanent (quadrant 1)
  { id: 'u-I1', jaw: 'upper', kind: 'perm', slot: 0, fdi: '11', uni: '8', palmer: '1\u2518', name: 'Upper adult central incisor', ci: 0.3, cc: 4.5, e: 7.5, rc: 10.0 },
  { id: 'u-I2', jaw: 'upper', kind: 'perm', slot: 1, fdi: '12', uni: '7', palmer: '2\u2518', name: 'Upper adult lateral incisor', ci: 0.9, cc: 5.0, e: 8.5, rc: 11.0 },
  { id: 'u-C',  jaw: 'upper', kind: 'perm', slot: 2, fdi: '13', uni: '6', palmer: '3\u2518', name: 'Upper adult canine (eye tooth)', ci: 0.4, cc: 6.0, e: 11.5, rc: 13.5 },
  { id: 'u-PM1',jaw: 'upper', kind: 'perm', slot: 3, fdi: '14', uni: '5', palmer: '4\u2518', name: 'Upper first premolar', ci: 1.75, cc: 5.5, e: 10.5, rc: 13.0 },
  { id: 'u-PM2',jaw: 'upper', kind: 'perm', slot: 4, fdi: '15', uni: '4', palmer: '5\u2518', name: 'Upper second premolar', ci: 2.25, cc: 6.5, e: 11.0, rc: 14.0 },
  { id: 'u-M1', jaw: 'upper', kind: 'perm', slot: 5, fdi: '16', uni: '3', palmer: '6\u2518', name: 'Upper first permanent molar (6-year molar)', ci: 0.0, cc: 3.0, e: 6.25, rc: 9.5 },
  { id: 'u-M2', jaw: 'upper', kind: 'perm', slot: 6, fdi: '17', uni: '2', palmer: '7\u2518', name: 'Upper second permanent molar (12-year molar)', ci: 2.75, cc: 7.5, e: 12.5, rc: 15.0 },
  { id: 'u-M3', jaw: 'upper', kind: 'perm', slot: 7, fdi: '18', uni: '1', palmer: '8\u2518', name: 'Upper wisdom tooth (third molar)', ci: 8.0, cc: 14.0, e: 18.5, rc: 21.0 },
  // Right lower primary (quadrant 8)
  { id: 'l-i1', jaw: 'lower', kind: 'prim', slot: 0, fdi: '81', uni: 'P', palmer: 'A\u2510', name: 'Lower baby central incisor', shed: 6.5 },
  { id: 'l-i2', jaw: 'lower', kind: 'prim', slot: 1, fdi: '82', uni: 'Q', palmer: 'B\u2510', name: 'Lower baby lateral incisor', shed: 7.5 },
  { id: 'l-c',  jaw: 'lower', kind: 'prim', slot: 2, fdi: '83', uni: 'R', palmer: 'C\u2510', name: 'Lower baby canine', shed: 10.0 },
  { id: 'l-m1', jaw: 'lower', kind: 'prim', slot: 3, fdi: '84', uni: 'S', palmer: 'D\u2510', name: 'Lower first baby molar', shed: 11.0 },
  { id: 'l-m2', jaw: 'lower', kind: 'prim', slot: 4, fdi: '85', uni: 'T', palmer: 'E\u2510', name: 'Lower second baby molar', shed: 12.0 },
  // Right lower permanent (quadrant 4)
  { id: 'l-I1', jaw: 'lower', kind: 'perm', slot: 0, fdi: '41', uni: '25', palmer: '1\u2510', name: 'Lower adult central incisor', ci: 0.3, cc: 4.0, e: 6.5, rc: 9.0 },
  { id: 'l-I2', jaw: 'lower', kind: 'perm', slot: 1, fdi: '42', uni: '26', palmer: '2\u2510', name: 'Lower adult lateral incisor', ci: 0.3, cc: 4.0, e: 7.5, rc: 10.0 },
  { id: 'l-C',  jaw: 'lower', kind: 'perm', slot: 2, fdi: '43', uni: '27', palmer: '3\u2510', name: 'Lower adult canine (eye tooth)', ci: 0.4, cc: 6.0, e: 10.0, rc: 13.0 },
  { id: 'l-PM1',jaw: 'lower', kind: 'perm', slot: 3, fdi: '44', uni: '28', palmer: '4\u2510', name: 'Lower first premolar', ci: 1.9, cc: 6.0, e: 11.0, rc: 13.0 },
  { id: 'l-PM2',jaw: 'lower', kind: 'perm', slot: 4, fdi: '45', uni: '29', palmer: '5\u2510', name: 'Lower second premolar', ci: 2.4, cc: 7.0, e: 11.5, rc: 14.0 },
  { id: 'l-M1', jaw: 'lower', kind: 'perm', slot: 5, fdi: '46', uni: '30', palmer: '6\u2510', name: 'Lower first permanent molar (6-year molar)', ci: 0.0, cc: 3.0, e: 6.25, rc: 9.5 },
  { id: 'l-M2', jaw: 'lower', kind: 'perm', slot: 6, fdi: '47', uni: '31', palmer: '7\u2510', name: 'Lower second permanent molar (12-year molar)', ci: 2.75, cc: 7.5, e: 12.0, rc: 14.5 },
  { id: 'l-M3', jaw: 'lower', kind: 'perm', slot: 7, fdi: '48', uni: '32', palmer: '8\u2510', name: 'Lower wisdom tooth (third molar)', ci: 9.0, cc: 14.0, e: 18.5, rc: 21.0 },
];

const AGE_MIN = 6.5;
const AGE_MAX = 12.5;
const STAGE_KEYS = ['6.5', '7.5', '8.5', '9.5', '10.5', '11.5', '12.5'];
const OVERLAY_ALPHA = 0.52;
const GUM_ALPHA = 0.46;

// Japanese or Vietnamese text from i18n.js / vi.js, if chosen.
const I18N = window.VIVA_I18N || { lang: 'en', text: () => null, stages: null, milestones: null, toothNames: null, ruby: (s) => s, plain: (s) => s };
const stageText = (ageKey) => (I18N.stages && I18N.stages[ageKey]) || STAGES[ageKey];
const tr = (key, fallback, values) => {
  const s = I18N.text(key, values);
  if (s) return I18N.ruby(s);
  let out = fallback;
  for (const k in values || {}) out = out.replace('{' + k + '}', values[k]);
  return out;
};

mv.addEventListener('progress', e => {
  const bar = mv.querySelector('.progress');
  if (!bar) return;
  bar.classList.remove('done');
  bar.querySelector('.progress-fill').style.width = (e.detail.totalProgress * 100) + '%';
  if (e.detail.totalProgress === 1) bar.classList.add('done');
});

const ageButtons = document.querySelectorAll('[data-age]');
const boneModeButtons = document.querySelectorAll('[data-bone-mode]');
const milestoneButtons = document.querySelectorAll('[data-milestone]');
const milestoneNote = document.getElementById('milestone-note');
const notationButtons = document.querySelectorAll('[data-notation]');
const toothMapGrid = document.getElementById('tooth-map-grid');
const toothDetail = document.getElementById('tooth-detail');
const slider = document.getElementById('age-slider');
const readout = document.getElementById('age-readout');
const playBtn = document.getElementById('play-growth');
const caption = document.getElementById('stage');
const download = document.getElementById('download');
const xray = document.getElementById('xray');
const gumToggle = document.getElementById('gum-toggle');

let currentAge = AGE_MIN;
let boneMode = 'window'; // 'window' | 'overlay'
let notation = 'fdi';    // 'fdi' | 'universal' | 'palmer'
let selectedToothId = 'u-C';
let playing = false;
let rafId = 0;
let lastTs = 0;
let lastStageKey = '';
let lastChartAge = -1;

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

function nearestMilestoneKey(age) {
  let best = 'm1';
  let bestDist = Infinity;
  for (const [k, ms] of Object.entries(MILESTONES)) {
    const d = Math.abs(ms.age - age);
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
  const gumOn = gumToggle && gumToggle.getAttribute('aria-pressed') === 'true';
  const overlayOn = boneMode === 'overlay';
  for (const m of mv.model.materials) {
    const c = m.pbrMetallicRoughness.baseColorFactor;
    if (m.name === 'bone') {
      m.setAlphaMode(xrayOn ? 'BLEND' : 'OPAQUE');
      m.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], xrayOn ? 0.26 : 1.0]);
    } else if (m.name === 'bone_overlay') {
      m.setAlphaMode('BLEND');
      const alpha = overlayOn ? (xrayOn ? 0.22 : OVERLAY_ALPHA) : 0.0;
      m.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], alpha]);
    } else if (m.name === 'gum') {
      m.setAlphaMode('BLEND');
      const alpha = gumOn ? (xrayOn ? 0.22 : GUM_ALPHA) : 0.0;
      m.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], alpha]);
    }
  }
}

function updateMilestoneUI(key) {
  milestoneButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.milestone === key)));
  if (milestoneNote) {
    const custom = I18N.milestones && I18N.milestones[key];
    milestoneNote.innerHTML = custom ? I18N.ruby(custom) : MILESTONES[key].en;
  }
}

function toothCode(t) {
  if (notation === 'universal') return t.uni;
  if (notation === 'palmer') return t.palmer;
  return t.fdi;
}

function toothStatus(t, age) {
  if (t.kind === 'prim') {
    if (age >= t.shed) return { cls: 'st-baby-shed', short: tr('tmShed', 'Shed'), rootPct: 0, detail: tr('tmDetShed', 'Typically shed around age {age}.', { age: t.shed.toFixed(1) }) };
    if (age > t.shed - 3.0) {
      const pct = Math.max(5, Math.round(((t.shed - age) / 3.0) * 100));
      return { cls: 'st-baby-resorb', short: tr('tmResorb', 'Root {p}%', { p: pct }), rootPct: pct, detail: tr('tmDetResorb', 'In mouth; root melting away (~{p}% left). Typical shedding age: {age} years.', { p: pct, age: t.shed.toFixed(1) }) };
    }
    return { cls: 'st-baby-in', short: tr('tmIn', 'In mouth'), rootPct: 100, detail: tr('tmDetBabyIn', 'In mouth with intact root. Typical shedding age: {age} years.', { age: t.shed.toFixed(1) }) };
  }
  const rootFrac = age <= t.cc ? 0 : Math.min(1, (age - t.cc) / Math.max(t.rc - t.cc, 0.5));
  const rootPct = Math.round(rootFrac * 100);
  if (age >= t.e + 1.25) {
    return { cls: 'st-perm-in', short: tr('tmIn', 'In mouth'), rootPct, detail: tr('tmDetPermIn', 'In full bite (emerges ~{e} yr; root ~{p}% complete, apex closes ~{rc} yr).', { e: t.e.toFixed(1), p: rootPct, rc: t.rc.toFixed(1) }) };
  }
  if (age >= t.e - 0.8) {
    return { cls: 'st-perm-erupt', short: tr('tmErupt', 'Erupting'), rootPct, detail: tr('tmDetPermErupt', 'Moving through bone and gum (typical emergence ~{e} yr; root ~{p}% formed).', { e: t.e.toFixed(1), p: rootPct }) };
  }
  if (age < t.ci) {
    return { cls: 'st-perm-crypt', short: tr('tmNotYet', 'Not yet'), rootPct: 0, detail: tr('tmDetNotYet', 'Crown starts forming around age {ci} yr; erupts around age {e} yr.', { ci: t.ci.toFixed(1), e: t.e.toFixed(1) }) };
  }
  const stageShort = age < t.cc ? tr('tmCrown', 'Crown') : tr('tmRoot', 'Root {p}%', { p: rootPct });
  return { cls: 'st-perm-crypt', short: stageShort, rootPct, detail: tr('tmDetCrypt', 'Developing inside the jaw bone (crown complete ~{cc} yr; root ~{p}%; erupts ~{e} yr).', { cc: t.cc.toFixed(1), p: rootPct, e: t.e.toFixed(1) }) };
}

function renderToothMap() {
  if (!toothMapGrid) return;
  const age = currentAge;
  const makeRow = (jaw, kind) => {
    const items = TEETH.filter(t => t.jaw === jaw && t.kind === kind);
    let html = '<div class="tooth-row">';
    for (let s = 0; s < 8; s++) {
      const t = items.find(x => x.slot === s);
      if (!t) {
        html += '<div class="tooth-cell is-empty" aria-hidden="true"></div>';
        continue;
      }
      const st = toothStatus(t, age);
      const selected = t.id === selectedToothId;
      const bar = t.kind === 'perm' ? '<span class="tc-bar"><i style="width:' + st.rootPct + '%"></i></span>' : '';
      html += '<button type="button" class="tooth-cell ' + st.cls + '" data-tooth-id="' + t.id + '" aria-pressed="' + selected + '">' +
        '<span class="tc-code">' + toothCode(t) + '</span>' +
        '<span class="tc-state">' + st.short + '</span>' +
        bar + '</button>';
    }
    html += '</div>';
    return html;
  };
  toothMapGrid.innerHTML =
    '<div class="tooth-arch-group"><div class="tooth-arch-title" data-justify-skip>' + tr('tmUpperPerm', 'Upper jaw — adult teeth (front to back)') + '</div>' + makeRow('upper', 'perm') +
    '<div class="tooth-arch-title" data-justify-skip>' + tr('tmUpperBaby', 'Upper jaw — baby teeth') + '</div>' + makeRow('upper', 'prim') + '</div>' +
    '<div class="tooth-occlusal-line" aria-hidden="true"></div>' +
    '<div class="tooth-arch-group"><div class="tooth-arch-title" data-justify-skip>' + tr('tmLowerBaby', 'Lower jaw — baby teeth') + '</div>' + makeRow('lower', 'prim') +
    '<div class="tooth-arch-title" data-justify-skip>' + tr('tmLowerPerm', 'Lower jaw — adult teeth (front to back)') + '</div>' + makeRow('lower', 'perm') + '</div>';

  toothMapGrid.querySelectorAll('[data-tooth-id]').forEach(btn => {
    btn.addEventListener('click', () => {
      selectedToothId = btn.dataset.toothId;
      renderToothMap();
    });
  });

  const sel = TEETH.find(t => t.id === selectedToothId) || TEETH[7];
  const st = toothStatus(sel, age);
  const tName = (I18N.toothNames && I18N.toothNames[sel.id]) ? I18N.ruby(I18N.toothNames[sel.id]) : sel.name;
  const targetAge = sel.kind === 'prim' ? clampAge(sel.shed) : clampAge(sel.e);
  const jumpLabel = sel.kind === 'prim'
    ? tr('tmJumpShed', 'Jump to age {age}', { age: targetAge.toFixed(1) })
    : tr('tmJumpErupt', 'Jump to age {age}', { age: targetAge.toFixed(1) });
  const codes = 'FDI ' + sel.fdi + ' · Universal #' + sel.uni + ' · Palmer ' + sel.palmer;
  if (toothDetail) {
    toothDetail.innerHTML =
      '<div class="tooth-detail-copy"><strong>' + tName + '</strong> (' + codes + ')<br>' + st.detail + '</div>' +
      '<button type="button" class="tooth-detail-jump" id="tooth-jump-btn">' + jumpLabel + '</button>';
    const jbtn = document.getElementById('tooth-jump-btn');
    if (jbtn) {
      jbtn.addEventListener('click', () => {
        setPlaying(false);
        updateStageUI(targetAge, true);
        mv.scrollIntoView({ behavior: 'smooth', block: 'center' });
      });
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
  updateMilestoneUI(nearestMilestoneKey(currentAge));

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

  if (Math.abs(currentAge - lastChartAge) >= 0.09) {
    lastChartAge = currentAge;
    renderToothMap();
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

const ICON_PLAY = '<svg class="dev-btn-icon" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><polygon points="4,2.5 13.5,8 4,13.5" fill="currentColor"/></svg>';
const ICON_PAUSE = '<svg class="dev-btn-icon" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><rect x="3.5" y="2.5" width="3" height="11" rx="0.75" fill="currentColor"/><rect x="9.5" y="2.5" width="3" height="11" rx="0.75" fill="currentColor"/></svg>';

function setPlaying(next) {
  playing = Boolean(next);
  if (playBtn) {
    playBtn.setAttribute('aria-pressed', String(playing));
    const key = playing ? 'pauseGrowth' : 'playGrowth';
    const trText = I18N.text(key);
    const label = trText ? I18N.ruby(trText) : (playing ? 'Pause' : 'Play growth');
    playBtn.innerHTML = (playing ? ICON_PAUSE : ICON_PLAY) + '<span>' + label + '</span>';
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
    else {
      if (Math.abs(currentAge - lastChartAge) >= 0.25) {
        lastChartAge = currentAge;
        renderToothMap();
        updateMilestoneUI(nearestMilestoneKey(currentAge));
      }
      syncTimelineFrame();
    }
    rafId = requestAnimationFrame(step);
  };
  rafId = requestAnimationFrame(step);
}

// Wire controls
ageButtons.forEach(b => b.addEventListener('click', () => {
  setPlaying(false);
  updateStageUI(Number(b.dataset.age), true);
}));

milestoneButtons.forEach(b => b.addEventListener('click', () => {
  setPlaying(false);
  const age = Number(b.dataset.milestoneAge);
  updateStageUI(age, true);
  updateMilestoneUI(b.dataset.milestone);
}));

notationButtons.forEach(b => b.addEventListener('click', () => {
  notation = b.dataset.notation || 'fdi';
  notationButtons.forEach(o => o.setAttribute('aria-pressed', String(o === b)));
  renderToothMap();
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

if (gumToggle) {
  gumToggle.addEventListener('click', () => {
    gumToggle.setAttribute('aria-pressed', String(gumToggle.getAttribute('aria-pressed') !== 'true'));
    applyBoneMaterials();
  });
}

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
document.addEventListener('click', e => {
  const a = e.target.closest && e.target.closest('.cite a');
  if (!a) return;
  const d = document.querySelector('.refs details');
  if (d) d.open = true;
});
