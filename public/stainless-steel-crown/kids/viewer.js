// Child-friendly stainless steel crown viewer v2.0 (/stainless-steel-crown/kids/):
// 5-step story (with Hall bouncy rings), Watch It Move! 3-clip live 3D animation mode,
// interactive Stop Signal rehearsal, 5 Friendly Tooth Helper cards, and 3-tick Game Plan.
const mv = document.getElementById('mv');
const html = document.documentElement;
const LANG = () => (html.lang === 'ja' || html.lang === 'vi' ? html.lang : 'en');
const ruby = s => s.replace(/\{([^{}|]+)\|([^{}|]+)\}/g,
  '<ruby>$1<rp aria-hidden="true">(</rp><rt aria-hidden="true">$2</rt><rp aria-hidden="true">)</rp></ruby>');
const plain = s => s.replace(/\{([^{}|]+)\|([^{}|]+)\}/g, '$1');
const cite = (...n) => n.map(i => '<sup class="cite"><a href="#ref-' + i + '">' + i + '</a></sup>').join('');

const LEGEND = {
  baby: { en: 'Baby tooth (blue)', ja: '{乳歯|にゅうし}（{青|あお}）', vi: 'Răng sữa (xanh dương)' },
  adult: { en: 'Adult tooth (yellow)', ja: '{大人|おとな}の{歯|は}（{黄色|きいろ}）', vi: 'Răng người lớn (vàng)' },
  decay: { en: 'Holes (decay)', ja: 'むし{歯|ば}', vi: 'Lỗ sâu' },
  filling: { en: 'Filling', ja: '{詰|つ}め{物|もの}', vi: 'Chất trám' },
  separator: { en: 'Bouncy rings', ja: 'ゴムのリング', vi: 'Vòng cao su' },
  steel: { en: 'Shiny crown', ja: 'ぴかぴかのかぶせ{物|もの}', vi: 'Mão sáng bóng' },
  cement: { en: 'Glue', ja: 'のり（セメント）', vi: 'Keo gắn' },
  gum: { en: 'Gum', ja: '{歯|は}ぐき', vi: 'Nướu' },
  bone: { en: 'Bone', ja: '{骨|ほね}', vi: 'Xương' },
  pulp: { en: 'Soft middle (nerve)', ja: 'やわらかい{中心|ちゅうしん}（{神経|しんけい}）', vi: 'Phần mềm ở giữa (tủy)' },
};

const ORDER = ['healthy', 'decay', 'prepared', 'hall', 'crown'];
const STAGES = {
  healthy: {
    legend: ['baby', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'A healthy baby tooth',
      alt: 'a healthy baby back tooth (blue) next to its neighbours',
      text: 'This is a baby back tooth (blue) with its neighbours. Under it, a yellow adult tooth is growing.' + cite(7) + ' One day it will push the baby tooth out.' + cite(7),
    },
    ja: {
      title: '{元気|げんき}な{乳歯|にゅうし}',
      alt: '{元気|げんき}な{乳歯|にゅうし}の{奥歯|おくば}（{青|あお}）',
      text: '{青|あお}いのが{乳歯|にゅうし}です。{下|した}で{黄色|きいろ}い{大人|おとな}の{歯|は}が{育|そだ}っています。' + cite(7) + 'いつか{乳歯|にゅうし}を{押|お}し{出|だ}します。' + cite(7),
    },
    vi: {
      title: 'Một chiếc răng sữa khỏe mạnh',
      alt: 'một răng hàm sữa khỏe mạnh (xanh dương)',
      text: 'Đây là răng sữa (màu xanh dương) cạnh các răng khác. Bên dưới, răng người lớn màu vàng đang lớn.' + cite(7) + ' Mai sau nó sẽ đẩy răng sữa ra.' + cite(7),
    },
  },
  decay: {
    legend: ['baby', 'decay', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'A tooth with holes',
      alt: 'a baby back tooth with big holes from decay',
      text: 'Germs eat sugar and make holes in teeth (decay).' + cite(6) + ' This tooth has big dark brown holes. Big holes let germs go deep inside.' + cite(1),
    },
    ja: {
      title: 'むし{歯|ば}の{穴|あな}',
      alt: '{大|おお}きなむし{歯|ば}の{穴|あな}がある{乳歯|にゅうし}',
      text: 'ばいきんは{砂糖|さとう}を{食|た}べて{穴|あな}をあけます（むし{歯|ば}）。' + cite(6) + 'こげ{茶色|ちゃいろ}の{大|おお}きな{穴|あな}から、ばいきんが{奥|おく}へ{入|はい}ります。' + cite(1),
    },
    vi: {
      title: 'Chiếc răng bị sâu',
      alt: 'một răng hàm sữa có lỗ sâu lớn',
      text: 'Vi khuẩn ăn đường và tạo lỗ sâu trên răng.' + cite(6) + ' Răng này có lỗ nâu sẫm lớn. Lỗ lớn để vi khuẩn đi sâu vào trong.' + cite(1),
    },
  },
  prepared: {
    legend: ['baby', 'filling', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'Getting the tooth ready',
      alt: 'a baby back tooth cleaned and filled, shaped a little smaller for the crown',
      text: 'The dentist puts sleepy gel on your gum. Then sleepy medicine helps the tooth rest.' + cite(5) + ' The holes get filled (purple), and the tooth gets shaped for its hat.' + cite(2),
    },
    ja: {
      title: '{歯|は}の{準備|じゅんび}',
      alt: 'むし{歯|ば}を{取|と}って{詰|つ}め、{少|すこ}し{小|ちい}さくした{乳歯|にゅうし}',
      text: '{歯|は}ぐきにぬり{薬|ぐすり}をぬり、{歯|は}をねむらせます。' + cite(5) + '{穴|あな}を{紫|むらさき}でうめて、{帽子|ぼうし}が{入|はい}るよう{小|ちい}さくします。' + cite(2),
    },
    vi: {
      title: 'Chuẩn bị răng',
      alt: 'một răng hàm sữa đã làm sạch, trám lại và thu nhỏ một chút',
      text: 'Nha sĩ bôi gel ngủ rồi cho thuốc để răng nghỉ ngơi.' + cite(5) + ' Lỗ sâu được trám (màu tím) và chỉnh nhỏ để đội mũ vừa.' + cite(2),
    },
  },
  hall: {
    legend: ['separator', 'baby', 'decay', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'Bouncy blue rings',
      alt: 'two tiny blue rubber rings making space beside the baby tooth',
      text: 'With the Hall way, there is no sleepy medicine. Tiny blue rubber rings gently make space between your teeth for a few days.' + cite(1) + ' They can feel a bit tight.' + cite(1),
    },
    ja: {
      title: 'ゴムのリングですき{間|ま}づくり',
      alt: '{乳歯|にゅうし}の{両側|りょうがわ}に{青|あお}いゴムのリングをつけた{模型|もけい}',
      text: 'ホール{法|ほう}ではねむるお{薬|くすり}を{使|つか}いません。{青|あお}いゴムのリングで{少|すこ}しずつすき{間|ま}をつくります。' + cite(1) + '{少|すこ}しきつい{感|かん}じがします。' + cite(1),
    },
    vi: {
      title: 'Vòng cao su xanh tạo chỗ',
      alt: 'hai vòng cao su xanh nhỏ tạo khoảng trống cạnh răng sữa',
      text: 'Với cách Hall, không cần thuốc ngủ răng. Vòng cao su xanh nhẹ nhàng tạo chỗ trống trong vài ngày.' + cite(1) + ' Có thể hơi chặt một chút.' + cite(1),
    },
  },
  crown: {
    legend: ['steel', 'cement', 'baby', 'filling', 'adult', 'gum', 'bone', 'pulp'],
    en: {
      title: 'A shiny new crown',
      alt: 'a baby back tooth covered by a shiny silver steel crown',
      text: 'A shiny silver crown hugs the whole tooth. Special glue holds it tight.' + cite(1) + ' It keeps the tooth strong until it wiggles out by itself.' + cite(1, 2, 7),
    },
    ja: {
      title: 'ぴかぴかのかぶせ{物|もの}',
      alt: 'ぴかぴかの{銀色|ぎんいろ}のかぶせ{物|もの}をつけた{乳歯|にゅうし}',
      text: '{銀色|ぎんいろ}のかぶせ{物|もの}が{歯|は}{全体|ぜんたい}をつつみます。とくべつなのりでぴったりつきます。' + cite(1) + '{自然|しぜん}に{抜|ぬ}けるまで{守|まも}ります。' + cite(1, 2, 7),
    },
    vi: {
      title: 'Mão răng mới sáng bóng',
      alt: 'một răng hàm sữa được bọc mão thép sáng bóng',
      text: 'Chiếc mão bạc sáng bóng ôm trọn răng. Keo đặc biệt giữ mão thật chắc.' + cite(1) + ' Mão bảo vệ răng đến khi răng tự rụng.' + cite(1, 2, 7),
    },
  },
};

const SAY = {
  healthy: {
    en: 'Hi, I\'m Ashley! This is Oscar, my pangolin friend. Oscar has tough scales, like armour.',
    ja: 'こんにちは、アシュリーです！こっちはオスカー。かたいうろこが、よろいみたいなんだ。',
    vi: 'Chào bạn, mình là Ashley! Đây là Oscar, bạn tê tê có lớp vảy cứng như áo giáp.',
  },
  decay: {
    en: 'My dentist used a tiny mirror to show me the holes. Oscar looked too!',
    ja: '{歯医者|はいしゃ}さんが{小|ちい}さなかがみで{穴|あな}を{見|み}せてくれたよ。オスカーも{見|み}たよ！',
    vi: 'Nha sĩ dùng gương nhỏ cho mình xem lỗ sâu. Oscar cũng xem nữa!',
  },
  prepared: {
    en: 'I lifted my hand once, and my dentist stopped right away for a rest. I hugged Oscar tight.',
    ja: '{手|て}をあげたら、すぐ{止|と}まってくれたよ。オスカーをぎゅっとだっこしたんだ。',
    vi: 'Mình giơ tay một lần là nha sĩ dừng ngay cho mình nghỉ. Mình ôm chặt Oscar.',
  },
  hall: {
    en: 'The bouncy blue rings felt like a tiny squeeze between my teeth. No sleepy medicine needed!',
    ja: '{青|あお}いゴムのリングは、ぎゅっとする{感|かん}じ。ねむるお{薬|くすり}なしだったよ！',
    vi: 'Vòng cao su xanh hơi ép nhẹ giữa răng. Không cần thuốc ngủ răng luôn!',
  },
  crown: {
    en: 'Now my tooth has shiny armour like Oscar! My dentist said, “Thank you for sitting so still.”',
    ja: 'オスカーみたいなぴかぴかのよろいだ！「じっとしてくれてありがとう」って{言|い}われたよ。',
    vi: 'Răng mình có áo giáp sáng bóng giống Oscar! Nha sĩ nói: “Cảm ơn con đã ngồi yên.”',
  },
};

const CLIPS = {
  conventional: {
    dur: 16.0,
    autoXray: false,
    steps: [
      [0, { en: 'Watch! This blue baby tooth has sugar holes.', ja: '{青|あお}い{乳歯|にゅうし}にむし{歯|ば}の{穴|あな}があるよ。', vi: 'Xem này! Chiếc răng sữa xanh có lỗ sâu.' }],
      [1.8, { en: 'Sleepy gel gives the gum a soft nap.', ja: 'ぬり{薬|ぐすり}で{歯|は}ぐきがねむくなるよ。', vi: 'Gel làm tê cho nướu nghỉ ngơi êm ái.' }],
      [5.0, { en: 'The holes get cleaned away and filled with purple.', ja: '{穴|あな}がきれいになって{紫|むらさき}でうまるよ。', vi: 'Lỗ sâu được làm sạch và trám màu tím.' }],
      [9.2, { en: 'Down glides the shiny silver hat! All snug.', ja: 'ぴかぴかの{銀色|ぎんいろ}の{帽子|ぼうし}がすぽっとつくよ！', vi: 'Mũ bạc sáng bóng trượt xuống vừa khít!' }],
    ],
  },
  hall: {
    dur: 14.0,
    autoXray: false,
    steps: [
      [0, { en: 'No sleepy medicine in this clip!', ja: 'この{動画|どうが}はねむるお{薬|くすり}なしだよ！', vi: 'Đoạn này không cần thuốc ngủ răng!' }],
      [1.2, { en: 'Two bouncy blue rings slide in to make room.', ja: '2つの{青|あお}いゴムがすき{間|ま}をつくるよ。', vi: 'Hai vòng cao su xanh trượt vào tạo chỗ.' }],
      [6.4, { en: 'Bite on a soft cotton pillow. On goes the shiny hat!', ja: 'ふわふわのわたをかんで、{銀色|ぎんいろ}の{帽子|ぼうし}をのせるよ！', vi: 'Cắn cuộn bông mềm, mũ bạc vào đúng chỗ!' }],
    ],
  },
  shedding: {
    dur: 12.0,
    autoXray: true,
    steps: [
      [0, { en: 'Years later, the yellow adult tooth wakes up below.', ja: '{何年|なんねん}か{後|ご}、{黄色|きいろ}い{大人|おとな}の{歯|は}が{起|お}きるよ。', vi: 'Nhiều năm sau, răng người lớn màu vàng thức dậy.' }],
      [2.2, { en: 'Up pushes the yellow tooth with its growing root.', ja: '{黄色|きいろ}い{歯|は}が{根|ね}を{伸|の}ばして{上|うえ}へ{押|お}すよ。', vi: 'Răng vàng mọc rễ và đẩy dần lên trên.' }],
      [5.4, { en: 'Wiggle, wiggle! Baby tooth and shiny hat pop out together.', ja: 'ぐらぐら！{乳歯|にゅうし}と{帽子|ぼうし}がいっしょに{抜|ぬ}けるよ！', vi: 'Lung lay nào! Răng sữa và mũ bạc rụng cùng nhau!' }],
    ],
  },
};

const HELPERS = {
  mirror: {
    stage: 'healthy',
    orbit: '-18deg 68deg 68mm',
    en: { title: 'Tiny mirror', does: 'Helps your dentist count your teeth and peek behind them.', feels: 'Smooth and cool, like a tiny spoon.', jump: 'Look at the healthy tooth' },
    ja: { title: '{小|ちい}さなかがみ', does: '{歯|は}を{数|かぞ}えたり、うしろを{見|み}たりするよ。', feels: 'つるつるして{少|すこ}しひんやりするよ。', jump: '{元気|げんき}な{歯|は}を{見|み}る' },
    vi: { title: 'Gương nhỏ', does: 'Giúp nha sĩ đếm răng và nhìn phía sau.', feels: 'Mát và trơn như chiếc thìa nhỏ.', jump: 'Xem răng khỏe mạnh' },
  },
  whistle: {
    stage: 'prepared',
    orbit: '0deg 14deg 58mm',
    en: { title: 'Air whistle', does: 'Blows a gentle puff of wind to dry your tooth.', feels: 'Tickly air, like blowing on hot soup.', jump: 'See the clean tooth' },
    ja: { title: '{風|かぜ}のふえ', does: 'やさしい{風|かぜ}で{歯|は}をかわかすよ。', feels: 'くすぐったい{風|かぜ}がふっと{当|あ}たるよ。', jump: 'きれいな{歯|は}を{見|み}る' },
    vi: { title: 'Ống thổi gió', does: 'Thổi làn gió nhẹ để làm khô răng.', feels: 'Nhột nhẹ như khi thổi súp nóng.', jump: 'Xem răng sạch' },
  },
  gel: {
    stage: 'prepared',
    orbit: '-18deg 68deg 68mm',
    en: { title: 'Sleepy gel', does: 'Sits softly on your gum to help it feel sleepy first.', feels: 'Cool, smooth and tastes fruity.', jump: 'Watch getting ready' },
    ja: { title: 'ぬり{薬|ぐすり}', does: '{歯|は}ぐきをやさしくねむらせるよ。', feels: 'ひんやりしてくだものみたいな{味|あじ}。', jump: '{準備|じゅんび}を{見|み}る' },
    vi: { title: 'Gel ngủ răng', does: 'Bôi nhẹ lên nướu để nướu nghỉ trước.', feels: 'Mát, mịn và có vị trái cây.', jump: 'Xem bước chuẩn bị' },
  },
  rings: {
    stage: 'hall',
    orbit: '75deg 70deg 64mm',
    en: { title: 'Bouncy rings', does: 'Tiny blue rubber rings gently make space beside the tooth.', feels: 'A snug squeeze, like hugging a friend.', jump: 'See the bouncy rings' },
    ja: { title: 'ゴムのリング', does: '{歯|は}の{間|あいだ}にやさしくすき{間|ま}をつくるよ。', feels: 'ぎゅっとはさまれる{感|かん}じだよ。', jump: 'ゴムのリングを{見|み}る' },
    vi: { title: 'Vòng cao su', does: 'Vòng xanh nhỏ nhẹ nhàng tạo khoảng trống cạnh răng.', feels: 'Hơi ôm chặt như cái ôm.', jump: 'Xem vòng cao su' },
  },
  hat: {
    stage: 'crown',
    orbit: '-18deg 68deg 68mm',
    en: { title: 'Silver hat (crown)', does: 'Strong shiny armour that hugs and protects the whole baby tooth.', feels: 'Smooth and bumpy like a real tooth when you bite.', jump: 'See the shiny crown' },
    ja: { title: '{銀色|ぎんいろ}の{帽子|ぼうし}', does: '{乳歯|にゅうし}{全体|ぜんたい}をつつんで{強|つよ}く{守|まも}るよろいだよ。', feels: 'つるつるしてふつうの{歯|は}みたいにかめるよ。', jump: 'ぴかぴかのかぶせ{物|もの}を{見|み}る' },
    vi: { title: 'Mũ bạc (mão răng)', does: 'Áo giáp sáng bóng ôm trọn và bảo vệ răng sữa.', feels: 'Mịn và vừa vặn khi cắn lại.', jump: 'Xem mão sáng bóng' },
  },
};

const ASHLEY = { en: 'Ashley says', ja: 'アシュリーより', vi: 'Ashley kể' };
const STEP = { en: 'Step {n} of 5', ja: '5つのうち{n}つめ', vi: 'Bước {n} / 5' };
const ALT = {
  en: s => '3D model of ' + s + ', with adult teeth (yellow) growing under the baby teeth (blue).',
  ja: s => s + 'の3Dモデル。{青|あお}い{乳歯|にゅうし}の{下|した}で{黄色|きいろ}い{大人|おとな}の{歯|は}が{育|そだ}っています。',
  vi: s => 'Mô hình 3D của ' + s + ', với răng người lớn (vàng) đang lớn dưới răng sữa (xanh dương).',
};

const stageButtons = document.querySelectorAll('[data-stage]');
const clipButtons = document.querySelectorAll('[data-kids-clip]');
const animControls = document.getElementById('kids-anim-controls');
const animPlay = document.getElementById('anim-play');
const stopBtn = document.getElementById('stop-signal-btn');
const stopBanner = document.getElementById('stop-banner');
const animSlow = document.getElementById('anim-slow');
const animScrub = document.getElementById('anim-scrub');
const animTime = document.getElementById('anim-time');
const animCaption = document.getElementById('anim-caption');
const caption = document.getElementById('stage');
const legend = document.getElementById('legend');
const xray = document.getElementById('xray');
const prev = document.getElementById('prev');
const next = document.getElementById('next');
const viewButtons = document.querySelectorAll('[data-orbit]');
const helperButtons = document.querySelectorAll('[data-helper]');
const helperDetail = document.getElementById('helper-detail');
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (still) mv.setAttribute('interaction-prompt', 'none');

let stage = 'healthy';
let animMode = false;
let activeClip = 'conventional';
let animTimer = null;
let activeHelper = 'mirror';

const FAINT = {
  gum: 0.18, bone: 0.18, steel: 0.30, cement: 0.45,
  teeth: 0.40, baby_molar_1: 0.50, adult_molar: 0.55,
  decay: 0.60, filling: 0.55,
};
function applyXray() {
  if (!mv.model) return;
  const on = xray.getAttribute('aria-pressed') === 'true';
  for (const m of mv.model.materials) {
    if (!(m.name in FAINT)) continue;
    const c = m.pbrMetallicRoughness.baseColorFactor;
    m.setAlphaMode(on ? 'BLEND' : 'OPAQUE');
    m.pbrMetallicRoughness.setBaseColorFactor([c[0], c[1], c[2], on ? FAINT[m.name] : 1]);
  }
}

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

function renderStory() {
  const l = LANG();
  const s = STAGES[stage][l];
  const n = ORDER.indexOf(stage) + 1;
  mv.setAttribute('alt', plain(ALT[l](s.alt)));
  caption.innerHTML = '<svg class="pic" viewBox="0 0 120 120" aria-hidden="true" focusable="false"><use href="#pic-' + stage + '"/></svg>'
    + '<div><p class="count">' + STEP[l].replace('{n}', n) + '</p><h2>' + ruby(s.title) + '</h2><p>' + ruby(s.text) + '</p>'
    + '<div class="speech"><svg viewBox="36 14 76 76" role="img" aria-label="' + ASHLEY[l] + '"><use href="#ashley-head"/></svg><p>' + ruby(SAY[stage][l]) + '</p></div></div>';
  legend.innerHTML = STAGES[stage].legend.map(k => '<li><span class="dot ' + k + '"></span>' + ruby(LEGEND[k][l]) + '</li>').join('');
  stageButtons.forEach(b => b.setAttribute('aria-pressed', String(!animMode && b.dataset.stage === stage)));
  clipButtons.forEach(b => b.setAttribute('aria-pressed', String(animMode && b.dataset.kidsClip === activeClip)));
  prev.disabled = n === 1;
  next.disabled = n === ORDER.length;
}

function renderHelper() {
  const l = LANG();
  const h = HELPERS[activeHelper];
  const t = h[l];
  helperButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.helper === activeHelper)));
  const lblDoes = l === 'ja' ? 'すること：' : l === 'vi' ? 'Công dụng: ' : 'What it does: ';
  const lblFeels = l === 'ja' ? 'かんじ：' : l === 'vi' ? 'Cảm giác: ' : 'What it feels like: ';
  helperDetail.innerHTML = '<h3>' + ruby(t.title) + '</h3>'
    + '<p><b>' + lblDoes + '</b>' + ruby(t.does) + '</p>'
    + '<p><b>' + lblFeels + '</b>' + ruby(t.feels) + '</p>'
    + '<button type="button" id="helper-jump">' + ruby(t.jump) + '</button>';
  document.getElementById('helper-jump').addEventListener('click', () => {
    stage = h.stage;
    exitAnimMode(true);
    mv.cameraOrbit = h.orbit;
    mv.cameraTarget = '0mm -2mm 0mm';
    if (still && mv.jumpCameraToGoal) mv.jumpCameraToGoal();
    mv.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'center' });
  });
}

function exitAnimMode(reloadStage) {
  animMode = false;
  if (mv.pause) mv.pause();
  mv.removeAttribute('animation-name');
  animControls.hidden = true;
  animCaption.hidden = true;
  stopBanner.hidden = true;
  if (reloadStage) mv.setAttribute('src', '/stainless-steel-crown/kids/models/' + stage + '.glb');
  renderStory();
}

function show() {
  animMode = false;
  animControls.hidden = true;
  animCaption.hidden = true;
  stopBanner.hidden = true;
  mv.removeAttribute('animation-name');
  mv.setAttribute('src', '/stainless-steel-crown/kids/models/' + stage + '.glb');
  renderStory();
  try { history.replaceState(null, '', '#' + stage); } catch { /* ignore */ }
}

function activateClip(name) {
  activeClip = name;
  animMode = true;
  stopBanner.hidden = true;
  animControls.hidden = false;
  animCaption.hidden = false;
  const c = CLIPS[name];
  animScrub.max = String(c.dur);
  animScrub.value = '0';
  xray.setAttribute('aria-pressed', String(!!c.autoXray));
  updateAnimCaption(0);
  renderStory();

  const applyClip = () => {
    mv.setAttribute('animation-name', name);
    mv.animationName = name;
    mv.currentTime = 0;
    applyXray();
    if (!still) {
      mv.play();
      setPlayLabel(false);
    } else {
      mv.pause();
      setPlayLabel(true);
    }
    if (!animTimer) {
      animTimer = setInterval(() => {
        if (!animMode || mv.paused) return;
        const t = mv.currentTime || 0;
        animScrub.value = String(Math.min(t, CLIPS[activeClip].dur));
        updateAnimCaption(t);
      }, 150);
    }
  };

  if (mv.getAttribute('src') !== '/stainless-steel-crown/kids/models/animation.glb') {
    const onLoad = () => {
      mv.removeEventListener('load', onLoad);
      applyClip();
    };
    mv.addEventListener('load', onLoad);
    mv.setAttribute('src', '/stainless-steel-crown/kids/models/animation.glb');
  } else {
    applyClip();
  }
}

stageButtons.forEach(b => b.addEventListener('click', () => { stage = b.dataset.stage; show(); }));
clipButtons.forEach(b => b.addEventListener('click', () => activateClip(b.dataset.kidsClip)));
helperButtons.forEach(b => b.addEventListener('click', () => { activeHelper = b.dataset.helper; renderHelper(); }));

const step = d => { const i = ORDER.indexOf(stage) + d; if (ORDER[i]) { stage = ORDER[i]; show(); } };
prev.addEventListener('click', () => step(-1));
next.addEventListener('click', () => step(1));

animPlay.addEventListener('click', () => {
  if (!animMode) return;
  stopBanner.hidden = true;
  if (mv.paused) { mv.play(); setPlayLabel(false); }
  else { mv.pause(); setPlayLabel(true); }
});

stopBtn.addEventListener('click', () => {
  if (mv.pause) mv.pause();
  setPlayLabel(true);
  stopBanner.hidden = false;
});

animSlow.addEventListener('click', () => {
  const on = animSlow.getAttribute('aria-pressed') !== 'true';
  animSlow.setAttribute('aria-pressed', String(on));
  mv.timeScale = on ? 0.5 : 1.0;
});

animScrub.addEventListener('input', () => {
  if (!animMode) return;
  const t = Number(animScrub.value);
  mv.pause();
  setPlayLabel(true);
  mv.currentTime = t;
  updateAnimCaption(t);
});

// My Visit Game Plan (client-only, zero storage/PII)
const gpBoxes = document.querySelectorAll('[data-gp]');
const readyBadge = document.getElementById('ready-badge');
const updateGamePlan = () => {
  readyBadge.hidden = ![...gpBoxes].every(cb => cb.checked);
};
gpBoxes.forEach(cb => cb.addEventListener('change', updateGamePlan));

xray.addEventListener('click', () => {
  xray.setAttribute('aria-pressed', String(xray.getAttribute('aria-pressed') !== 'true'));
  applyXray();
});
mv.addEventListener('load', applyXray);

viewButtons.forEach(b => b.addEventListener('click', () => {
  mv.cameraOrbit = b.dataset.orbit;
  mv.cameraTarget = '0mm -2mm 0mm';
  if (still && mv.jumpCameraToGoal) mv.jumpCameraToGoal();
  viewButtons.forEach(o => o.setAttribute('aria-pressed', String(o === b)));
}));
mv.addEventListener('camera-change', e => {
  if (e.detail && e.detail.source === 'user-interaction') viewButtons.forEach(o => o.setAttribute('aria-pressed', 'false'));
});

mv.addEventListener('progress', e => {
  const bar = mv.querySelector('.progress');
  if (!bar) return;
  bar.classList.remove('done');
  bar.querySelector('.progress-fill').style.width = (e.detail.totalProgress * 100) + '%';
  if (e.detail.totalProgress === 1) bar.classList.add('done');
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
      buildLangs(); showTheme(); renderStory(); renderHelper();
      setPlayLabel(!animMode || mv.paused);
      if (animMode) updateAnimCaption(Number(animScrub.value || 0));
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

const PROBLEM = {
  webgl: { en: 'This browser cannot show 3D (WebGL is off). Turn on hardware acceleration in the browser settings, or open the page in another browser.', ja: 'このブラウザーでは3Dを表示できません（WebGLがオフです）。ブラウザーの設定でハードウェアアクセラレーションをオンにするか、別のブラウザーで開いてください。', vi: 'Trình duyệt này không hiển thị được 3D (WebGL đang tắt). Hãy bật tăng tốc phần cứng trong cài đặt trình duyệt, hoặc mở trang bằng trình duyệt khác.' },
  load: { en: 'The 3D model could not load. Please reload the page.', ja: '3Dモデルを読み込めませんでした。ページを再読み込みしてください。', vi: 'Không tải được mô hình 3D. Vui lòng tải lại trang.' },
};
function showProblem(k) {
  let box = mv.querySelector('.problem');
  if (!box) { box = document.createElement('div'); box.className = 'problem'; mv.appendChild(box); }
  box.textContent = PROBLEM[k][LANG()];
}
const canvas = document.createElement('canvas');
if (!(canvas.getContext('webgl2') || canvas.getContext('webgl'))) showProblem('webgl');
mv.addEventListener('error', () => showProblem('load'));
setTimeout(() => { if (!customElements.get('model-viewer')) showProblem('load'); }, 10000);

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
renderHelper();
show();
