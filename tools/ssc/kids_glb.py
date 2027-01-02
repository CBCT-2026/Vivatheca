"""Child-friendly copies of the stainless steel crown v2.0 models for /stainless-steel-crown/kids/.

Applies Vivatheca's Schour-Massler paediatric colour standard without modifying geometry,
animations, or Draco compression:
  - Primary teeth (75 `teeth`, 74 `baby_molar_1`): blue [0.1, 0.22, 0.62, 1]
  - Permanent teeth (34/35 `premolar`, 36 `adult_molar`): yellow [0.768, 0.624, 0.102, 1]

Run:
  python3 tools/ssc/kids_glb.py public/stainless-steel-crown/models public/stainless-steel-crown/kids/models
"""
import json
import struct
import sys
from pathlib import Path

COL = {
    'teeth': [0.1, 0.22, 0.62, 1],
    'baby_molar_1': [0.1, 0.22, 0.62, 1],
    'premolar': [0.768, 0.624, 0.102, 1],
    'adult_molar': [0.768, 0.624, 0.102, 1],
}
STAGES = ('healthy', 'decay', 'prepared', 'hall', 'crown', 'animation')

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
for name in STAGES:
    b = (src / f'{name}.glb').read_bytes()
    n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n])
    rest = b[20 + n:]
    for m in j['materials']:
        if m['name'] in COL:
            m['pbrMetallicRoughness']['baseColorFactor'] = COL[m['name']]
    js = json.dumps(j, separators=(',', ':')).encode('utf-8')
    js += b' ' * (-len(js) % 4)
    out = (
        b'glTF'
        + struct.pack('<II', 2, 12 + 8 + len(js) + len(rest))
        + struct.pack('<I', len(js))
        + b'JSON'
        + js
        + rest
    )
    (dst / f'{name}.glb').write_bytes(out)
    print(name, [m['name'] for m in j['materials']], len(out))
