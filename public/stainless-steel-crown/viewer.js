// Stainless steel crown v2.0 viewer: 6 stages (including Hall spacers), preset views,
// see-through mode, dynamic side-by-side Healthy compare, lazy-mounted 3-clip Theatre 2
// animations, language (EN / JA furigana / VI), and theme.
const mv = document.getElementById('mv');
const viewerGrid = document.getElementById('viewer-grid');
const html = document.documentElement;
const LANG = () => (html.lang === 'ja' || html.lang === 'vi' ? html.lang : 'en');
const VI_PAGE = window.VT_VI_PAGE || {};
const ruby = s => s.replace(/\{([^{}|]+)\|([^{}|]+)\}/g,
  '<ruby>$1<rp aria-hidden="true">(</rp><rt aria-hidden="true">$2</rt><rp aria-hidden="true">)</rp></ruby>');
const plain = s => s.replace(/\{([^{}|]+)\|([^{}|]+)\}/g, '$1');
const cite = (...n) => n.map(i => '<sup class="cite"><a href="#ref-' + i + '">' + i + '</a></sup>').join('');

const LEGEND = {
  tooth: { en: 'Baby tooth (74, 75)', ja: '{乳歯|にゅうし}（74・75）' },
  adult: { en: 'Adult teeth (36, 34, 35)', ja: '{永久歯|えいきゅうし}（36・34・35）' },
  decay: { en: 'Decay', ja: 'むし{歯|ば}' },
  filling: { en: 'Filling', ja: '{詰|つ}め{物|もの}' },
  separator: { en: 'Rubber spacers', ja: 'ゴムのリング' },
  steel: { en: 'Steel crown', ja: '{金属|きんぞく}のかぶせ{物|もの}' },
  cement: { en: 'Cement (glue)', ja: 'セメント（{接着材|せっちゃくざい}）' },
  gum: { en: 'Gum', ja: '{歯|は}ぐき' },
  bone: { en: 'Bone', ja: '{骨|ほね}' },
  pulp: { en: 'Nerve', ja: '{神経|しんけい}' },
};

const STAGES = {
  healthy: {
    legend: ['tooth', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'Healthy baby back tooth quadrant',
      alt: 'a healthy child lower left jaw quadrant with primary molars 74 and 75 and permanent molar 36',
      text: 'Two healthy baby back teeth (74, 75) sit beside the first adult back tooth (36). Under the baby teeth, two adult teeth (34, 35) grow in the bone. Tap <b>See-through</b> to see them and the nerve (red).',
    },
    ja: {
      title: '{健康|けんこう}な{乳歯|にゅうし}の{奥歯|おくば}',
      alt: '{健康|けんこう}な{乳歯|にゅうし}（74・75）と{第一大臼歯|だいいちだいきゅうし}（36）',
      text: '2{本|ほん}の{健康|けんこう}な{乳歯|にゅうし}（74・75）と、{最初|さいしょ}の{大人|おとな}の{奥歯|おくば}（36）です。{下|した}の{骨|ほね}の{中|なか}で2{本|ほん}の{大人|おとな}の{歯|は}（34・35）が{育|そだ}っています。「{透|す}かして{見|み}る」で{神経|しんけい}（{赤|あか}）と{一緒|いっしょ}に{見|み}えます。',
    },
  },
  decay: {
    legend: ['tooth', 'decay', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'Large holes from decay',
      alt: 'baby back tooth 75 with large MOD holes from decay on the top and both sides',
      text: 'Decay (dark brown) has made holes on the top and both sides of baby tooth 75. For children likely to get more decay, dentists advise a crown for holes this large.' + cite(1),
    },
    ja: {
      title: 'むし{歯|ば}の{大|おお}きな{穴|あな}',
      alt: '{上|うえ}と{両側|りょうがわ}に{大|おお}きなむし{歯|ば}がある{乳歯|にゅうし}75',
      text: 'むし{歯|ば}（こげ{茶色|ちゃいろ}）が{歯|は}75の{上|うえ}と{両側|りょうがわ}に{穴|あな}をあけています。{穴|あな}がここまで{大|おお}きいときは、かぶせ{物|もの}がすすめられます。' + cite(1),
    },
  },
  filling: {
    legend: ['tooth', 'filling', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'Large filling',
      alt: 'baby back tooth 75 with a large filling across the top and both sides',
      text: 'The same holes filled with a filling (purple). Only thin tooth walls remain around it. Large fillings in baby back teeth fail more often than crowns.' + cite(2, 6),
    },
    ja: {
      title: '{大|おお}きな{詰|つ}め{物|もの}',
      alt: '{大|おお}きな{詰|つ}め{物|もの}をした{乳歯|にゅうし}75',
      text: '{同|おな}じ{穴|あな}を{詰|つ}め{物|もの}（{紫|むらさき}）でふさいでいます。まわりの{歯|は}の{壁|かべ}がうすいままです。{大|おお}きな{詰|つ}め{物|もの}は、かぶせ{物|もの}より{失敗|しっぱい}が{多|おお}いとされます。' + cite(2, 6),
    },
  },
  prepared: {
    legend: ['tooth', 'filling', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'Shaped for a crown',
      alt: 'baby back tooth 75 cleaned, filled and trimmed for a conventional crown',
      text: 'The usual way: the dentist numbs the tooth and removes decay. Then they trim a little off the top and sides so the crown fits.' + cite(2) + ' Filling material (purple) fills the cleaned space.',
    },
    ja: {
      title: 'かぶせる{前|まえ}に{形|かたち}を{整|ととの}える',
      alt: 'むし{歯|ば}を{取|と}り{少|すこ}し{削|けず}った{乳歯|にゅうし}75',
      text: 'ふつうの{方法|ほうほう}です。{麻酔|ますい}をしてむし{歯|ば}を{取|と}り、{上|うえ}と{両側|りょうがわ}を{少|すこ}し{削|けず}ります。' + cite(2) + 'きれいにした{場所|ばしょ}は{詰|つ}め{物|もの}（{紫|むらさき}）で{埋|う}めています。',
    },
  },
  hall: {
    legend: ['separator', 'tooth', 'decay', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'Hall Technique spacers (no trimming)',
      alt: 'blue rubber orthodontic separators placed between teeth 74, 75 and 36 without trimming',
      text: 'With the Hall Technique, tiny blue rubber rings slip between teeth 74, 75 and 36. They gently widen the gaps over a few days so a crown can go on without numbing or trimming.' + cite(1, 3),
    },
    ja: {
      title: 'ホール{法|ほう}のゴムのリング（{削|けず}らない）',
      alt: '74・75・36の{間|あいだ}に{青|あお}いゴムのリングを{入|い}れた{模型|もけい}',
      text: 'ホール・テクニックでは、{青|あお}いゴムのリングを74・75・36の{間|あいだ}に{入|い}れます。{数日|すうじつ}かけてすき{間|ま}を{広|ひろ}げ、{麻酔|ますい}も{削|けず}ることもせずにかぶせ{物|もの}をつけます。' + cite(1, 3),
    },
  },
  crown: {
    legend: ['steel', 'cement', 'tooth', 'filling', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'Steel crown',
      alt: 'baby back tooth 75 covered by a satin stainless steel crown ending just under the gum',
      text: 'The dentist glues a ready-made steel cap over the whole tooth. Its smooth edge tucks just under the gum, leaving no margins for new decay.' + cite(1) + ' Tap <b>See-through</b> to look inside.',
    },
    ja: {
      title: '{金属|きんぞく}のかぶせ{物|もの}',
      alt: '{歯|は}ぐきのすぐ{下|した}までおおう{金属|きんぞく}のかぶせ{物|もの}',
      text: '{既製|きせい}の{金属|きんぞく}のキャップを{歯|は}{全体|ぜんたい}にかぶせます。ふちは{歯|は}ぐきのすぐ{下|した}まで{入|はい}り、むし{歯|ば}ができにくい{形|かたち}です。' + cite(1) + '「{透|す}かして{見|み}る」で{中|なか}が{見|み}えます。',
    },
  },
};

const VI_X = VI_PAGE.extra || {};
for (const k in STAGES) STAGES[k].vi = (VI_PAGE.states || {})[k] || STAGES[k].en;
for (const k in LEGEND) LEGEND[k].vi = (VI_X.legend || {})[k] || LEGEND[k].en;

const CLIPS = {
  conventional: {
    dur: 16.0,
    autoXray: false,
    steps: [
      [0, { en: '1/4 · Tooth 75 starts with large decay on the top and both sides.', ja: '1/4・{歯|は}75の{上|うえ}と{両側|りょうがわ}に{大|おお}きなむし{歯|ば}があります。', vi: '1/4 · Răng 75 có lỗ sâu lớn ở mặt nhai và hai bên.' }],
      [1.8, { en: '2/4 · Sleepy gum gel softens the feeling on the gum beside the tooth.', ja: '2/4・ぬり{薬|ぐすり}で{歯|は}ぐきをやさしくねむらせます。', vi: '2/4 · Gel làm tê thoa lên lợi cạnh răng.' }],
      [5.0, { en: '3/4 · Decay lifts away. Filling material seals the inside and the tooth is shaped.', ja: '3/4・むし{歯|ば}が{取|と}れ、{詰|つ}め{物|もの}をして{形|かたち}を{整|ととの}えます。', vi: '3/4 · Phần sâu được lấy đi, trám nền và sửa soạn răng.' }],
      [9.2, { en: '4/4 · Cement and the smooth steel crown glide down and seal the whole tooth.', ja: '4/4・セメントと{金属|きんぞく}のかぶせ{物|もの}がぴったりおさまります。', vi: '4/4 · Xi măng và mão thép trượt xuống bịt kín cả răng.' }],
    ],
  },
  hall: {
    dur: 14.0,
    autoXray: false,
    steps: [
      [0, { en: '1/3 · Hall Technique: no numbing, no decay removal and no trimming.', ja: '1/3・ホール{法|ほう}：{麻酔|ますい}なし、{削|けず}ることもなし。', vi: '1/3 · Kỹ thuật Hall: không gây tê, không mài răng.' }],
      [1.2, { en: '2/3 · Blue rubber rings slide between 74–75 and 75–36 to gently make space.', ja: '2/3・{青|あお}いゴムが74–75と75–36の{間|あいだ}をやさしく{広|ひろ}げます。', vi: '2/3 · Vòng cao su xanh tách nhẹ khe 74–75 và 75–36.' }],
      [6.4, { en: '3/3 · The rings come out. A soft cotton roll helps seat the crown over the untrimmed tooth.', ja: '3/3・ゴムを{外|はず}し、わたをかんで{削|けず}っていない{歯|は}にかぶせます。', vi: '3/3 · Tháo vòng, cắn cuộn bông để đưa mão lên răng chưa mài.' }],
    ],
  },
  shedding: {
    dur: 12.0,
    autoXray: true,
    steps: [
      [0, { en: '1/3 · Years later, adult premolar 35 sits ready beneath the crowned baby tooth.', ja: '1/3・{何年|なんねん}か{後|ご}、{大人|おとな}の{歯|は}35が{下|した}で{準備|じゅんび}しています。', vi: '1/3 · Nhiều năm sau, răng 35 đã sẵn sàng bên dưới.' }],
      [2.2, { en: '2/3 · As adult tooth 35 grows upward with its root, the baby roots dissolve away.', ja: '2/3・{大人|おとな}の{歯|は}が{根|ね}を{伸|の}ばして{上|あ}がり、{乳歯|にゅうし}の{根|ね}が{短|みじか}くなります。', vi: '2/3 · Răng vĩnh viễn 35 mọc lên khi chân răng sữa tiêu dần.' }],
      [5.4, { en: '3/3 · The baby tooth and steel crown wiggle and lift out together. Tooth 35 takes the space.', ja: '3/3・{乳歯|にゅうし}とかぶせ{物|もの}がいっしょに{抜|ぬ}け、35が{並|なら}びます。', vi: '3/3 · Răng sữa và mão thép cùng rụng, nhường chỗ cho răng 35.' }],
    ],
  },
};

const stageButtons = document.querySelectorAll('[data-stage]');
const caption = document.getElementById('stage');
const legend = document.getElementById('legend');
const xray = document.getElementById('xray');
const btnCompare = document.getElementById('btn-compare');
const viewButtons = document.querySelectorAll('[data-orbit]');
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (still) mv.setAttribute('interaction-prompt', 'none');
let stage = 'healthy';
let compareMv = null;

function STATES_TEXT() {
  const s = STAGES[stage][LANG()];
  const altText = LANG() === 'vi' && VI_X.altPrefix ? VI_X.altPrefix + s.alt + VI_X.altSuffix
    : LANG() === 'ja'
      ? s.alt + 'の3Dモデル。{乳歯|にゅうし}（74・75）と{第一大臼歯|だいいちだいきゅうし}（36）の{下|した}で{大人|おとな}の{歯|は}が{育|そだ}っています。'
      : '3D model of ' + s.alt + ', with developing adult teeth growing underneath.';
  return { ...s, altText };
}

function render() {
  const s = STATES_TEXT();
  mv.setAttribute('alt', plain(s.altText));
  caption.innerHTML = '<h2>' + ruby(s.title) + '</h2><p>' + ruby(s.text) + '</p>';
  legend.innerHTML = STAGES[stage].legend.map(k => '<li><span class="dot ' + k + '"></span>' + ruby(LEGEND[k][LANG()]) + '</li>').join('');
  stageButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.stage === stage)));
  const cmpLabel = viewerGrid.querySelector('.compare-label');
  if (cmpLabel) cmpLabel.innerHTML = ruby(LANG() === 'ja' ? '{比較|ひかく}：{健康|けんこう}な{歯|は}' : LANG() === 'vi' ? 'So sánh: răng khỏe mạnh' : 'Comparison: Healthy quadrant');
}

function show() {
  mv.setAttribute('src', 'models/' + stage + '.glb');
  render();
  try { history.replaceState(null, '', '#' + stage); } catch { /* ignore */ }
}
stageButtons.forEach(b => b.addEventListener('click', () => { stage = b.dataset.stage; show(); }));

// See-through: fade outer tissues & teeth so pulp, crypts, and developing 34/35 show clearly.
const FAINT = {
  gum: 0.18, bone: 0.18, steel: 0.30, cement: 0.45,
  teeth: 0.40, baby_molar_1: 0.50, adult_molar: 0.55,
  decay: 0.60, filling: 0.55,
};
function applyXrayTo(el, on) {
  if (!el || !el.model) return;
  for (const m of el.model.materials) {
    if (!(m.name in FAINT)) continue;
    const c = m.pbrMetallicRoughness.baseColorFactor;
    m.setAlphaMode(on ? 'BLEND' : 'OPAQUE');
    m.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], on ? FAINT[m.name] : 1]);
  }
}
function applyXray() {
  const on = xray.getAttribute('aria-pressed') === 'true';
  applyXrayTo(mv, on);
  if (compareMv) applyXrayTo(compareMv, on);
}
xray.addEventListener('click', () => {
  xray.setAttribute('aria-pressed', String(xray.getAttribute('aria-pressed') !== 'true'));
  applyXray();
});
mv.addEventListener('load', applyXray);

// Dynamic side-by-side Healthy comparison (unmounted by default so initial DOM keeps 1 model-viewer).
let syncing = false;
function syncCamera(src, dst) {
  if (!src || !dst || syncing) return;
  syncing = true;
  const o = src.getCameraOrbit && src.getCameraOrbit();
  if (o) dst.cameraOrbit = `${o.theta}rad ${o.phi}rad ${o.radius}m`;
  if (src.getCameraTarget) {
    const t = src.getCameraTarget();
    if (t) dst.cameraTarget = `${t.x}m ${t.y}m ${t.z}m`;
  }
  if (dst.jumpCameraToGoal) dst.jumpCameraToGoal();
  setTimeout(() => { syncing = false; }, 0);
}
mv.addEventListener('camera-change', e => {
  if (e.detail && e.detail.source === 'user-interaction') {
    viewButtons.forEach(o => o.setAttribute('aria-pressed', 'false'));
    if (compareMv) syncCamera(mv, compareMv);
  }
});

btnCompare.addEventListener('click', () => {
  const next = btnCompare.getAttribute('aria-pressed') !== 'true';
  btnCompare.setAttribute('aria-pressed', String(next));
  viewerGrid.classList.toggle('comparing', next);
  const existing = document.getElementById('compare-pane');
  if (next && !existing) {
    const pane = document.createElement('div');
    pane.className = 'ssc-compare-pane';
    pane.id = 'compare-pane';
    const lbl = document.createElement('p');
    lbl.className = 'compare-label';
    lbl.innerHTML = ruby(LANG() === 'ja' ? '{比較|ひかく}：{健康|けんこう}な{歯|は}' : LANG() === 'vi' ? 'So sánh: răng khỏe mạnh' : 'Comparison: Healthy quadrant');
    const cmv = document.createElement('model-viewer');
    cmv.id = 'mv-healthy';
    cmv.setAttribute('src', 'models/healthy.glb');
    cmv.setAttribute('alt', plain(LANG() === 'ja' ? '{健康|けんこう}な{比較用|ひかくよう}モデル' : 'Healthy comparison 3D model of the same lower left jaw quadrant.'));
    cmv.setAttribute('camera-controls', '');
    cmv.setAttribute('camera-orbit', mv.cameraOrbit || '-18deg 68deg 68mm');
    cmv.setAttribute('camera-target', mv.cameraTarget || '0mm -2mm 0mm');
    cmv.setAttribute('min-camera-orbit', 'auto auto 24mm');
    cmv.setAttribute('touch-action', 'pan-y');
    cmv.setAttribute('shadow-intensity', '1');
    cmv.setAttribute('exposure', '1.05');
    cmv.setAttribute('environment-image', 'neutral');
    cmv.addEventListener('load', () => {
      applyXrayTo(cmv, xray.getAttribute('aria-pressed') === 'true');
      syncCamera(mv, cmv);
    });
    cmv.addEventListener('camera-change', e => {
      if (e.detail && e.detail.source === 'user-interaction') syncCamera(cmv, mv);
    });
    pane.append(lbl, cmv);
    viewerGrid.append(pane);
    compareMv = cmv;
  } else if (!next && existing) {
    existing.remove();
    compareMv = null;
  }
});

// Preset camera views.
viewButtons.forEach(b => b.addEventListener('click', () => {
  mv.cameraOrbit = b.dataset.orbit;
  mv.cameraTarget = '0mm -2mm 0mm';
  if (still && mv.jumpCameraToGoal) mv.jumpCameraToGoal();
  if (compareMv) {
    compareMv.cameraOrbit = b.dataset.orbit;
    compareMv.cameraTarget = '0mm -2mm 0mm';
    if (still && compareMv.jumpCameraToGoal) compareMv.jumpCameraToGoal();
  }
  viewButtons.forEach(o => o.setAttribute('aria-pressed', String(o === b)));
}));

mv.addEventListener('progress', e => {
  const bar = mv.querySelector('.progress');
  if (!bar) return;
  bar.classList.remove('done');
  bar.querySelector('.progress-fill').style.width = (e.detail.totalProgress * 100) + '%';
  if (e.detail.totalProgress === 1) bar.classList.add('done');
});

// ---- Theatre 2: Lazy-mounted multi-clip animation (`animation.glb`) ----
const animSection = document.getElementById('theatre-anim');
const animMount = document.getElementById('anim-mount');
const animControls = document.getElementById('anim-controls');
const animPlay = document.getElementById('anim-play');
const animSlow = document.getElementById('anim-slow');
const animXray = document.getElementById('anim-xray');
const animScrub = document.getElementById('anim-scrub');
const animTime = document.getElementById('anim-time');
const animCaption = document.getElementById('anim-caption');
const clipButtons = document.querySelectorAll('[data-clip]');
let mvAnim = null;
let activeClip = 'conventional';
let animTimer = null;

function setPlayLabel(paused) {
  const l = LANG();
  const txt = paused
    ? (l === 'ja' ? '{再生|さいせい}' : l === 'vi' ? 'Phát' : 'Play')
    : (l === 'ja' ? '{一時停止|いちじていし}' : l === 'vi' ? 'Tạm dừng' : 'Pause');
  animPlay.innerHTML = ruby(txt);
}

function updateAnimCaption(t) {
  const c = CLIPS[activeClip];
  let chosen = c.steps[0][1];
  for (const [ts, copy] of c.steps) if (t >= ts) chosen = copy;
  animCaption.innerHTML = '<p>' + ruby(chosen[LANG()] || chosen.en) + '</p>';
  animTime.textContent = t.toFixed(1) + ' / ' + c.dur.toFixed(1) + ' s';
}

function applyAnimXray() {
  if (mvAnim) applyXrayTo(mvAnim, animXray.getAttribute('aria-pressed') === 'true');
}

function selectClip(name, autoplay) {
  activeClip = name;
  clipButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.clip === name)));
  const c = CLIPS[name];
  animScrub.max = String(c.dur);
  animScrub.value = '0';
  animXray.setAttribute('aria-pressed', String(!!c.autoXray));
  updateAnimCaption(0);
  if (!mvAnim) return;
  mvAnim.setAttribute('animation-name', name);
  mvAnim.animationName = name;
  mvAnim.currentTime = 0;
  applyAnimXray();
  if (autoplay && !still) {
    mvAnim.play();
    setPlayLabel(false);
  } else {
    mvAnim.pause();
    setPlayLabel(true);
  }
}

function mountAnim(autoplay) {
  if (mvAnim) return;
  const ph = document.getElementById('anim-placeholder');
  if (ph) ph.remove();
  mvAnim = document.createElement('model-viewer');
  mvAnim.id = 'mv-anim';
  mvAnim.setAttribute('src', 'models/animation.glb');
  mvAnim.setAttribute('animation-name', activeClip);
  mvAnim.setAttribute('animation-crossfade-duration', '0');
  mvAnim.setAttribute('alt', 'Animated 3D model showing stainless steel crown placement, Hall Technique spacers, and natural tooth shedding.');
  mvAnim.setAttribute('camera-controls', '');
  mvAnim.setAttribute('camera-orbit', '-18deg 68deg 68mm');
  mvAnim.setAttribute('camera-target', '0mm -2mm 0mm');
  mvAnim.setAttribute('min-camera-orbit', 'auto auto 24mm');
  mvAnim.setAttribute('touch-action', 'pan-y');
  mvAnim.setAttribute('shadow-intensity', '1');
  mvAnim.setAttribute('exposure', '1.05');
  mvAnim.setAttribute('environment-image', 'neutral');
  animMount.append(mvAnim);
  animControls.hidden = false;

  mvAnim.addEventListener('load', () => {
    selectClip(activeClip, autoplay);
    if (!animTimer) {
      animTimer = setInterval(() => {
        if (!mvAnim || mvAnim.paused) return;
        const t = mvAnim.currentTime || 0;
        animScrub.value = String(Math.min(t, CLIPS[activeClip].dur));
        updateAnimCaption(t);
      }, 150);
    }
  });
}

document.getElementById('btn-load-anim').addEventListener('click', () => mountAnim(!still));
if ('IntersectionObserver' in window && animSection) {
  const io = new IntersectionObserver(entries => {
    if (entries.some(e => e.isIntersecting) && window.scrollY > 40) {
      io.disconnect();
      mountAnim(false);
    }
  }, { rootMargin: '120px' });
  io.observe(animSection);
}

clipButtons.forEach(b => b.addEventListener('click', () => {
  if (!mvAnim) {
    activeClip = b.dataset.clip;
    mountAnim(!still);
  } else {
    selectClip(b.dataset.clip, !still);
  }
}));

animPlay.addEventListener('click', () => {
  if (!mvAnim) { mountAnim(true); return; }
  if (mvAnim.paused) {
    mvAnim.play();
    setPlayLabel(false);
  } else {
    mvAnim.pause();
    setPlayLabel(true);
  }
});

animSlow.addEventListener('click', () => {
  const on = animSlow.getAttribute('aria-pressed') !== 'true';
  animSlow.setAttribute('aria-pressed', String(on));
  if (mvAnim) mvAnim.timeScale = on ? 0.5 : 1.0;
});

animXray.addEventListener('click', () => {
  animXray.setAttribute('aria-pressed', String(animXray.getAttribute('aria-pressed') !== 'true'));
  applyAnimXray();
});

animScrub.addEventListener('input', () => {
  const t = Number(animScrub.value);
  if (!mvAnim) return;
  mvAnim.pause();
  setPlayLabel(true);
  mvAnim.currentTime = t;
  updateAnimCaption(t);
});

// Theme toggle
const THEME = { en: { dark: 'Dark mode', light: 'Light mode' }, ja: { dark: 'ダークモード', light: 'ライトモード' }, vi: { dark: 'Chế độ tối', light: 'Chế độ sáng' } };
const themeBtn = document.getElementById('theme');
const isDark = () => html.dataset.theme === 'dark';
const showTheme = () => { themeBtn.textContent = THEME[LANG()][isDark() ? 'light' : 'dark']; };
themeBtn.addEventListener('click', () => {
  const t = isDark() ? 'light' : 'dark';
  html.dataset.theme = t;
  try { localStorage.setItem('vivatheca-theme', t); } catch { /* ignore */ }
  showTheme();
});

// Language switcher
const YEAR = 60 * 60 * 24 * 365;
const setCookie = (n, v) => { document.cookie = n + '=' + v + '; path=/; max-age=' + YEAR + '; samesite=lax'; };
const langs = document.getElementById('langs');
function buildLangs() {
  const l = LANG();
  langs.replaceChildren();
  langs.setAttribute('aria-label', { ja: '言語', vi: 'Ngôn ngữ' }[l] || 'Language');
  [['en', 'English'], ['ja', '日本語'], ['vi', 'Tiếng Việt']].forEach(([code, name]) => {
    const b = document.createElement('button');
    b.type = 'button'; b.lang = code; b.textContent = name;
    b.setAttribute('aria-pressed', String(code === l));
    b.addEventListener('click', () => {
      if (code === LANG()) return;
      setCookie('vivatheca-lang', code);
      if (code === 'vi' || LANG() === 'vi') { location.reload(); return; }
      html.lang = code;
      buildLangs(); showTheme(); render();
      setPlayLabel(!mvAnim || mvAnim.paused);
      updateAnimCaption(Number(animScrub.value || 0));
    });
    langs.append(b);
  });
  if (l === 'ja') {
    const f = document.createElement('button');
    f.type = 'button'; f.textContent = 'ふりがな';
    f.setAttribute('aria-pressed', String(html.dataset.furigana !== 'off'));
    f.addEventListener('click', () => {
      const turnOn = html.dataset.furigana === 'off';
      html.dataset.furigana = turnOn ? 'on' : 'off'; setCookie('vivatheca-furigana', turnOn ? 'on' : 'off');
      f.setAttribute('aria-pressed', String(turnOn));
    });
    langs.append(f);
  }
}

// WebGL fallback messages
function showProblem(text) {
  let box = mv.querySelector('.problem');
  if (!box) { box = document.createElement('div'); box.className = 'problem'; mv.appendChild(box); }
  box.textContent = text;
}
const canvas = document.createElement('canvas');
if (!(canvas.getContext('webgl2') || canvas.getContext('webgl'))) showProblem(LANG() === 'vi' ? 'Trình duyệt này không hiển thị được 3D (WebGL đang tắt). Hãy bật tăng tốc phần cứng trong cài đặt trình duyệt, hoặc mở trang bằng trình duyệt khác.' : 'This browser cannot show 3D (WebGL is off). Turn on hardware acceleration in the browser settings, or open the page in another browser.');
mv.addEventListener('error', () => showProblem(LANG() === 'vi' ? 'Không tải được mô hình 3D. Vui lòng tải lại trang.' : 'The 3D model could not load. Please reload the page.'));
setTimeout(() => { if (!customElements.get('model-viewer')) showProblem(LANG() === 'vi' ? 'Không tải được mô hình 3D. Vui lòng tải lại trang.' : 'The 3D model could not load. Please reload the page.'); }, 10000);

document.addEventListener('click', e => {
  if (!e.target.closest('.cite a')) return;
  const d = document.querySelector('.refs details');
  if (d) d.open = true;
});

const start = location.hash.slice(1);
if (STAGES[start]) stage = start;
buildLangs();
showTheme();
setPlayLabel(true);
show();
