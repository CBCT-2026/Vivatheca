"""Deterministic QA verifier for Periodontitis v2.0 flagship GLBs & reports.
Checks:
  - Every expected material name exists separately in all 6 arch GLBs and 6 pocket GLBs
  - Pure rigid SO(3) tooth transforms (||R^T R - I|| < 1e-5, det(R) = +1)
  - Monotonic bone loss & tooth counts matching Tonetti et al. 2018 Table 2
  - Exact UNC-15 probing depths across Healthy, Gingivitis, Stages I-IV

Usage:
  python3 tools/periodontitis/verify.py /tmp/perio_arch_raw /tmp/perio_pocket_raw public/periodontitis/models
"""
import json
import os
import struct
import sys

ARCH_IDS = ['healthy', 'gingivitis', 'stage-1', 'stage-2', 'stage-3', 'stage-4']
ARCH_REQUIRED_COMMON = [
    'teeth', 'teeth_upper', 'cementum_lower', 'cementum_upper',
    'bone', 'bone_upper',
    'gum_lower', 'gum_upper', 'gum_inflamed_lower', 'gum_inflamed_upper',
    'overhang_lower', 'overhang_upper', 'overhang_trap_lower', 'overhang_trap_upper',
    'smoking_stain_lower', 'smoking_stain_upper',
]
POCKET_REQUIRED_COMMON = [
    'teeth', 'enamel_cut', 'dentine_cut', 'cementum', 'cementum_cut',
    'pulp', 'pdl', 'bone', 'bone_cut', 'gum', 'gum_inflamed',
    'probe', 'probe_bands', 'overhang', 'overhang_trap', 'smoking_stain',
]


def read_glb_materials(path):
    with open(path, 'rb') as f:
        magic, ver, length = struct.unpack('<III', f.read(12))
        assert magic == 0x46546C67 and ver == 2, f'Invalid GLB header: {path}'
        clen, ctype = struct.unpack('<II', f.read(8))
        assert ctype == 0x4E4F534A, f'First chunk not JSON: {path}'
        j = json.loads(f.read(clen).decode('utf-8'))
    return [m.get('name', '') for m in j.get('materials', [])]


def main():
    arch_raw, pocket_raw, pub_models = sys.argv[1], sys.argv[2], sys.argv[3]
    errors = []

    arch_rep = json.load(open(os.path.join(arch_raw, 'arch_report.json')))
    pocket_rep = json.load(open(os.path.join(pocket_raw, 'pocket_report.json')))

    # 1. Verify rigid transforms and Tonetti Table 2 bands
    expected_teeth = {'healthy': 28, 'gingivitis': 28, 'stage-1': 28, 'stage-2': 28, 'stage-3': 26, 'stage-4': 22}
    for sid in ARCH_IDS:
        st = arch_rep['stages'][sid]
        if st['teeth_count'] != expected_teeth[sid]:
            errors.append(f'arch {sid}: expected {expected_teeth[sid]} teeth, got {st["teeth_count"]}')
        for fdi, tr in st['transforms'].items():
            if tr['ortho_err'] > 1e-5 or abs(tr['det'] - 1.0) > 1e-5:
                errors.append(f'arch {sid} tooth {fdi}: non-rigid transform {tr}')
        if sid in ('healthy', 'gingivitis') and st['loss_max_pct'] != 0.0:
            errors.append(f'arch {sid}: expected 0% bone loss, got {st["loss_max_pct"]}%')
        if sid == 'stage-1' and not (0 < st['loss_max_pct'] < 15):
            errors.append(f'arch stage-1: bone loss {st["loss_max_pct"]}% outside <15% band')
        if sid == 'stage-2' and not (15 <= st['loss_max_pct'] <= 33):
            errors.append(f'arch stage-2: bone loss {st["loss_max_pct"]}% outside 15-33% band')
        if sid == 'stage-3' and not (35 <= st['loss_max_pct'] <= 52):
            errors.append(f'arch stage-3: bone loss {st["loss_max_pct"]}% outside Stage III band')
        if sid == 'stage-4' and st['loss_max_pct'] < 55:
            errors.append(f'arch stage-4: bone loss {st["loss_max_pct"]}% too low for Stage IV')

    # 2. Verify probing depths monotonic
    expected_ppd = {'healthy': 2.0, 'gingivitis': 3.5, 'stage-1': 4.0, 'stage-2': 5.0, 'stage-3': 7.0, 'stage-4': 9.0}
    for sid in ARCH_IDS:
        st = pocket_rep['stages'][sid]
        if st['ppd_mm'] != expected_ppd[sid]:
            errors.append(f'pocket {sid}: expected PPD {expected_ppd[sid]}, got {st["ppd_mm"]}')

    # 3. Verify final Draco-finished GLB material preservation (no accidental dedup collapse)
    for sid in ARCH_IDS:
        ap = os.path.join(pub_models, f'{sid}.glb')
        amats = read_glb_materials(ap)
        req = list(ARCH_REQUIRED_COMMON)
        if sid != 'healthy':
            req.extend(['calculus_lower', 'calculus_upper'])
        if sid not in ('healthy', 'gingivitis'):
            req.extend(['lost-bone', 'lost_bone_upper'])
        missing = [m for m in req if m not in amats]
        if missing:
            errors.append(f'{ap}: missing materials {missing} (found: {amats})')
        else:
            print(f'ok  arch {sid:10s} ({len(amats):2d} materials, {arch_rep["stages"][sid]["teeth_count"]} teeth)')

        pp = os.path.join(pub_models, f'pocket-{sid}.glb')
        pmats = read_glb_materials(pp)
        preq = list(POCKET_REQUIRED_COMMON)
        if sid != 'healthy':
            preq.append('calculus')
        pmissing = [m for m in preq if m not in pmats]
        if pmissing:
            errors.append(f'{pp}: missing materials {pmissing} (found: {pmats})')
        else:
            print(f'ok  pocket {sid:10s} ({len(pmats):2d} materials, PPD={pocket_rep["stages"][sid]["ppd_mm"]} mm)')

    if errors:
        print('\nVERIFICATION FAILED:')
        for e in errors:
            print('  FAIL:', e)
        sys.exit(1)
    print('\nAll Periodontitis v2.0 deterministic geometry & material checks PASSED.')


if __name__ == '__main__':
    main()
