import { catalogue } from '../models/catalogue';

// Show mode (/show?model=<slug>): one model full screen with simple controls, for showing a
// patient in clinic. Each catalogue model lists the views a clinician switches between (the
// same GLBs its full page uses). Labels are t.show.views[key], or "Age {n}" / "Step {n}".
// hide: materials made invisible on load (overlays the full page only shows on request).
// Models whose viewer needs its own code (the three.js head and neck cases) have no entry
// and open their full page at the viewer instead (quickHref).
export type ShowView = { id: string; glb: string; label: string; age?: string; step?: number; hide?: string[]; orbit?: string; target?: string; fov?: string };
export type ShowLayer = { key: string; materials: string[] };
export type ShowPreset = { id: string; labelKey: 'viewSide' | 'viewCloseup' | 'viewLingual' | 'viewOblique'; orbit: string; target: string; fov?: string };
export type ShowSpec = { orbit?: string; target?: string; fov?: string; stage?: 'dark'; views: ShowView[]; layers?: ShowLayer[]; presets?: ShowPreset[] };

const d = '/development/models/';
const ortho = '/orthognathic/models/';
const abgOptions = ['option-implant', 'option-bridge', 'option-denture'];

export const showSpecs: Record<string, ShowSpec> = {
  'impacted-wisdom-tooth': {
    stage: 'dark',
    orbit: '86deg 88deg 0.36m',
    target: '0.025m 0.020m -0.028m',
    fov: '28deg',
    views: [
      { id: 'impacted', glb: '/models/impacted-molar-half-head.glb', label: 'impacted', orbit: '86deg 88deg 0.36m', target: '0.025m 0.020m -0.028m', fov: '28deg' },
      { id: 'normal', glb: '/models/wisdom-tooth-normal-half-head.glb', label: 'normal', orbit: '86deg 88deg 0.36m', target: '0.025m 0.020m -0.028m', fov: '28deg' },
    ],
    layers: [
      { key: 'ghost_head', materials: ['ghost_head'] },
      { key: 'gum', materials: ['gum'] },
      { key: 'bone', materials: ['mandible', 'mandible_cut_faces', 'skull'] },
    ],
    presets: [
      { id: 'side', labelKey: 'viewSide', orbit: '86deg 88deg 0.36m', target: '0.025m 0.020m -0.028m', fov: '28deg' },
      { id: 'closeup', labelKey: 'viewCloseup', orbit: '86deg 88deg 0.15m', target: '0.030m -0.006m -0.014m', fov: '26deg' },
      { id: 'lingual', labelKey: 'viewLingual', orbit: '-92deg 84deg 0.18m', target: '0.026m -0.002m -0.010m', fov: '28deg' },
    ],
  },
  'dental-development': { stage: 'dark', orbit: '-82deg 82deg auto', views: ['6.5', '7.5', '8.5', '9.5', '10.5', '11.5', '12.5'].map((age) => ({ id: `age-${age}`, glb: `${d}age-${age.replace('.', '-')}.glb`, label: '', age, hide: ['bone_overlay'] })) },
  periodontitis: {
    stage: 'dark',
    orbit: '-28deg 82deg 0.145m',
    target: '0m -0.002m 0.004m',
    fov: '28deg',
    views: [
      { id: 'healthy', glb: '/periodontitis/models/healthy.glb', label: 'healthy', hide: ['overhang_lower', 'overhang_upper', 'overhang_trap_lower', 'overhang_trap_upper', 'smoking_stain_lower', 'smoking_stain_upper'] },
      { id: 'gingivitis', glb: '/periodontitis/models/gingivitis.glb', label: 'gingivitis', hide: ['overhang_lower', 'overhang_upper', 'overhang_trap_lower', 'overhang_trap_upper', 'smoking_stain_lower', 'smoking_stain_upper'] },
      ...[1, 2, 3, 4].map((n) => ({ id: `stage-${n}`, glb: `/periodontitis/models/stage-${n}.glb`, label: `stage${n}`, hide: ['lost-bone', 'lost_bone_upper', 'overhang_lower', 'overhang_upper', 'overhang_trap_lower', 'overhang_trap_upper', 'smoking_stain_lower', 'smoking_stain_upper'] })),
    ],
    layers: [
      { key: 'gum', materials: ['gum_lower', 'gum_upper', 'gum_inflamed_lower', 'gum_inflamed_upper'] },
      { key: 'calculus', materials: ['calculus_lower', 'calculus_upper'] },
    ],
    presets: [
      { id: 'front', labelKey: 'viewSide', orbit: '0deg 86deg 0.145m', target: '0m -0.002m 0.004m', fov: '28deg' },
      { id: 'right', labelKey: 'viewCloseup', orbit: '-68deg 82deg 0.105m', target: '-0.020m -0.002m 0.002m', fov: '28deg' },
      { id: 'lingual', labelKey: 'viewLingual', orbit: '180deg 58deg 0.125m', target: '0m -0.006m 0.008m', fov: '28deg' },
    ],
  },
  oroantral: { orbit: '0deg 85deg auto', views: [
    ['normal', 'normal'], ['risk', 'risk'], ['oac', 'oac'], ['oaf', 'oaf'], ['clot', 'clot'], ['flap', 'buccalFlap'], ['bfp', 'fatPad'], ['palatal', 'palatalFlap'],
  ].map(([id, label]) => ({ id, glb: `/oroantral/models/${id}.glb`, label })) },
  'cracked-tooth': { orbit: '25deg 65deg auto', views: [
    ['healthy', 'healthy'], ['cracked', 'cracked'], ['composite', 'filling'], ['crown', 'crown'],
  ].map(([id, label]) => ({ id, glb: `/cracked-tooth/models/${id}-whole.glb`, label, hide: ['force', 'hold'] })) },
  endodontic: { orbit: '20deg 70deg auto', views: [
    { id: 'sound', glb: '/endodontic/models/sound-whole.glb', label: 'sound' },
    { id: 'abscess', glb: '/endodontic/models/abscess-whole.glb', label: 'abscess' },
    { id: 'sound-cut', glb: '/endodontic/models/sound-cut.glb', label: 'soundCut' },
    { id: 'abscess-cut', glb: '/endodontic/models/abscess-cut.glb', label: 'abscessCut' },
  ] },
  'stainless-steel-crown': { orbit: '-18deg 68deg 68mm', target: '0mm -2mm 0mm', views: [
    ['healthy', 'healthy'], ['decay', 'decay'], ['filling', 'filling'], ['prepared', 'shaped'], ['hall', 'hallSpacers'], ['crown', 'steelCrown'],
  ].map(([id, label]) => ({ id, glb: `/stainless-steel-crown/models/${id}.glb`, label })) },
  prosthodontic: { orbit: '20deg 65deg auto', views: [
    ['dentate', 'withTeeth'], ['edentulous', 'noTeeth'], ['denture', 'denture'], ['overdenture', 'implantDenture'],
  ].map(([id, label]) => ({ id, glb: `/prosthodontic/models/${id}-whole.glb`, label })) },
  vpi: { orbit: '-90deg 85deg auto', views: [
    ['speech', 'Speaking'], ['rest', 'Breathing'], ['vpi', 'Speaking with VPI'],
    ['furlow', 'Palate re-repair'], ['flap', 'Pharyngeal flap'], ['sphincter', 'Sphincter pharyngoplasty'],
  ].map(([id, label]) => ({ id, glb: `/vpi/models/${id}-cut.glb`, label })) },
  'ectopic-canine': { orbit: '-40deg 100deg auto', views: [
    ['normal', 'normal'], ['palatal', 'Palate side'], ['extracted', 'Baby tooth out'],
  ].map(([id, label]) => ({ id, glb: `/ectopic-canine/models/${id}.glb`, label })) },
  'dentigerous-cyst': { orbit: '30deg 60deg auto', views: [
    { id: 'normal', glb: '/dentigerous-cyst/models/normal-whole.glb', label: 'normal' },
    { id: 'cyst', glb: '/dentigerous-cyst/models/cyst-whole.glb', label: 'Cyst' },
    { id: 'normal-cut', glb: '/dentigerous-cyst/models/normal-cut.glb', label: 'Normal, cut open' },
    { id: 'cyst-cut', glb: '/dentigerous-cyst/models/cyst-cut.glb', label: 'Cyst, cut open' },
  ] },
  'alveolar-bone-graft': { views: [
    { id: 'before', glb: '/models/abg/abg-1-pre-op.glb', label: 'abgBefore' },
    { id: 'graft', glb: '/models/abg/abg-2-during-braces.glb', label: 'abgGraft' },
    { id: 'later', glb: '/models/abg/abg-3-long-term.glb', label: 'abgLater', hide: abgOptions },
  ] },
  'averaged-jaw': { views: [{ id: 'average', glb: '/models/averaged-jaw/averaged-jaw.glb', label: 'average' }] },
  orthognathic: { orbit: '40deg 88deg 0.19m', target: '0m -0.012m 0.02m', views: [
    ['normal', 'normal'], ['class2-before', 'class2Before'], ['class2-after', 'class2After'], ['class2-after-genio', 'class2Genio'],
    ['class3-before', 'class3Before'], ['class3-after', 'class3After'], ['class3-after-genio', 'class3Genio'],
  ].map(([id, label]) => ({ id, glb: `${ortho}${id}.glb`, label, hide: ['before'] })) },
  fixation: { orbit: '70deg 80deg 0.12m', target: '0m 0m 0m', views: ['1-cut', '2-lined-up', '3-plate', '4-drill', '5-first-screw', '6-all-screws', '7-see-through'].map((id, i) => ({ id, glb: `/fixation/models/${id}.glb`, label: '', step: i + 1 })) },
  'head-neck-scc': {
    stage: 'dark',
    orbit: '52deg 88deg 0.72m',
    target: '0.020m 0.022m -0.010m',
    fov: '30deg',
    views: [
      { id: 'normal', glb: '/head-neck/models/scc-v2.glb', label: 'normal', hide: ['specimen_bone', 'specimen_teeth', 'lesion', 'margin', 'nodes_positive', 'neck_clips', 'fibula', 'plate', 'screw', 'option-recon-plate', 'pedicle_artery', 'pedicle_vein', 'skin_paddle', 'scm'] },
      { id: 'tumour', glb: '/head-neck/models/scc-v2.glb', label: 'sccTumour', hide: ['normal_mandible', 'normal_teeth', 'nodes_stage0_only', 'margin', 'neck_clips', 'fibula', 'plate', 'screw', 'option-recon-plate', 'pedicle_artery', 'pedicle_vein', 'skin_paddle', 'scm'] },
      { id: 'resection', glb: '/head-neck/models/scc-v2.glb', label: 'sccResection', hide: ['normal_mandible', 'normal_teeth', 'nodes_stage0_only', 'neck_clips', 'fibula', 'plate', 'screw', 'option-recon-plate', 'pedicle_artery', 'pedicle_vein', 'skin_paddle', 'scm'] },
      { id: 'neck', glb: '/head-neck/models/scc-v2.glb', label: 'sccNeck', hide: ['normal_mandible', 'normal_teeth', 'nodes_normal', 'nodes_stage0_only', 'submandibular_gland', 'ian_resected', 'specimen_bone', 'specimen_teeth', 'lesion', 'margin', 'nodes_positive', 'fibula', 'plate', 'screw', 'option-recon-plate', 'pedicle_artery', 'pedicle_vein', 'skin_paddle', 'scm'] },
      { id: 'fibula', glb: '/head-neck/models/scc-v2.glb', label: 'sccFibula', hide: ['normal_mandible', 'normal_teeth', 'nodes_normal', 'nodes_stage0_only', 'submandibular_gland', 'ian_resected', 'specimen_bone', 'specimen_teeth', 'lesion', 'margin', 'nodes_positive', 'option-recon-plate', 'pedicle_artery', 'pedicle_vein', 'skin_paddle', 'scm'] },
      { id: 'flap', glb: '/head-neck/models/scc-v2.glb', label: 'sccFlap', hide: ['normal_mandible', 'normal_teeth', 'nodes_normal', 'nodes_stage0_only', 'submandibular_gland', 'ian_resected', 'specimen_bone', 'specimen_teeth', 'lesion', 'margin', 'nodes_positive', 'option-recon-plate', 'scm'] },
    ],
    layers: [
      { key: 'ghost_head', materials: ['ghost_head'] },
      { key: 'gum', materials: ['gum'] },
      { key: 'bone', materials: ['skull', 'mandible', 'spine_clavicle'] },
    ],
    presets: [
      { id: 'oblique', labelKey: 'viewOblique', orbit: '52deg 88deg 0.72m', target: '0.020m 0.022m -0.010m', fov: '30deg' },
      { id: 'side', labelKey: 'viewSide', orbit: '90deg 88deg 0.72m', target: '0.020m 0.022m -0.010m', fov: '30deg' },
      { id: 'medial', labelKey: 'viewLingual', orbit: '-90deg 88deg 0.72m', target: '0.020m 0.022m -0.010m', fov: '30deg' },
    ],
  },
};

// Where a quick-pick tile goes: the show mode, or the full page's viewer.
export function quickHref(slug: string) {
  if (showSpecs[slug]) return `/show?model=${slug}`;
  const model = catalogue.find((m) => m.slug === slug);
  // The jaw exercises (tmd) are animations on one model, so they open on their own page's viewer (#mv).
  const anchor = slug === 'tmd' ? '#mv' : '#viewer';
  return model ? `${model.href}${anchor}` : '/models';
}
