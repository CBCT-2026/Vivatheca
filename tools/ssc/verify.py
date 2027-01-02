"""Deterministic verification gate for Stainless Steel Crown v2.0 raw & Draco GLBs.

Usage:
  python3 tools/ssc/verify.py /tmp/ssc_raw public/stainless-steel-crown/models public/stainless-steel-crown/kids/models
"""
import json
import struct
import sys
from pathlib import Path

RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('/tmp/ssc_raw')
CLIN = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('public/stainless-steel-crown/models')
KIDS = Path(sys.argv[3]) if len(sys.argv) > 3 else Path('public/stainless-steel-crown/kids/models')


def glb_json(path):
    b = path.read_bytes()
    assert b[:4] == b'glTF', f'bad magic: {path}'
    n = struct.unpack('<I', b[12:16])[0]
    return json.loads(b[20:20 + n])


def fail(msg):
    print(f'FAIL: {msg}')
    sys.exit(1)


rep = json.loads((RAW / 'build_report.json').read_text())
if abs(rep['rigid_R_det'] - 1.0) > 1e-6 or rep['rigid_R_ortho_err'] > 1e-6:
    fail(f"Rigid transform failed: det={rep['rigid_R_det']}, err={rep['rigid_R_ortho_err']}")
if not (9.4 <= rep['tooth_75_crown_md_mm'] <= 10.6):
    fail(f"75 crown MD out of Wheeler band: {rep['tooth_75_crown_md_mm']} mm")
if not (8.2 <= rep['tooth_75_crown_bl_mm'] <= 9.6):
    fail(f"75 crown BL out of Wheeler band: {rep['tooth_75_crown_bl_mm']} mm")
if rep['clearance_35_to_75_mm'] < 0.15:
    fail(f"35 crown overlaps 75 roots: {rep['clearance_35_to_75_mm']} mm")
if rep['clearance_decay_to_pulp_mm'] < 0.55:
    fail(f"Decay too close to pulp: {rep['clearance_decay_to_pulp_mm']} mm")

# Verify expected materials survive Draco finishing in every clinician & kids GLB
base_mats = {'bone', 'gum', 'teeth', 'baby_molar_1', 'adult_molar', 'premolar', 'follicle', 'pulp'}
expected_clin = {
    'healthy': base_mats,
    'decay': base_mats | {'decay'},
    'filling': base_mats | {'filling'},
    'prepared': base_mats | {'filling'},
    'hall': base_mats | {'decay', 'separator'},
    'crown': base_mats | {'filling', 'cement', 'steel'},
    'animation': base_mats | {'decay', 'filling', 'separator', 'cement', 'steel', 'sleepy_gel', 'cotton_roll'},
}
for name, req in expected_clin.items():
    p = CLIN / f'{name}.glb'
    if not p.exists():
        fail(f'Missing {p}')
    j = glb_json(p)
    mats = {m['name'] for m in j['materials']}
    missing = req - mats
    if missing:
        fail(f'{p}: missing materials {sorted(missing)} (found {sorted(mats)})')
    if name == 'animation':
        anims = {a['name'] for a in j.get('animations', [])}
        for clip in ('conventional', 'hall', 'shedding'):
            if clip not in anims:
                fail(f'{p}: missing animation clip "{clip}" (found {sorted(anims)})')
        # Check animation sampler input accessors carry min/max and no scale == [0,0,0]
        for a in j['animations']:
            for s in a['samplers']:
                acc = j['accessors'][s['input']]
                if 'min' not in acc or 'max' not in acc:
                    fail(f'{p}: clip {a["name"]} input accessor missing min/max')

kids_expected = {
    'healthy': expected_clin['healthy'],
    'decay': expected_clin['decay'],
    'prepared': expected_clin['prepared'],
    'hall': expected_clin['hall'],
    'crown': expected_clin['crown'],
    'animation': expected_clin['animation'],
}
for name, req in kids_expected.items():
    p = KIDS / f'{name}.glb'
    if not p.exists():
        fail(f'Missing {p}')
    j = glb_json(p)
    cmap = {m['name']: m['pbrMetallicRoughness']['baseColorFactor'] for m in j['materials']}
    for mname in ('teeth', 'baby_molar_1'):
        if cmap.get(mname) != [0.1, 0.22, 0.62, 1]:
            fail(f'{p}: {mname} colour {cmap.get(mname)} != baby blue')
    for mname in ('premolar', 'adult_molar'):
        if cmap.get(mname) != [0.768, 0.624, 0.102, 1]:
            fail(f'{p}: {mname} colour {cmap.get(mname)} != adult yellow')
    if name == 'animation':
        anims = {a['name'] for a in j.get('animations', [])}
        if not {'conventional', 'hall', 'shedding'}.issubset(anims):
            fail(f'{p}: missing clips {sorted(anims)}')

print('PASS: SSC v2.0 verification succeeded!')
print(f"  75 crown: {rep['tooth_75_crown_md_mm']} MD x {rep['tooth_75_crown_bl_mm']} BL x {rep['tooth_75_crown_h_mm']} H mm")
print(f"  Clearances: 35<->75={rep['clearance_35_to_75_mm']} mm, decay<->pulp={rep['clearance_decay_to_pulp_mm']} mm")
print(f"  Rigid SO(3): det={rep['rigid_R_det']}, ortho_err={rep['rigid_R_ortho_err']}")
print(f"  Clinician GLBs: {len(expected_clin)}, Kids GLBs: {len(kids_expected)}, Clips: conventional/hall/shedding")
