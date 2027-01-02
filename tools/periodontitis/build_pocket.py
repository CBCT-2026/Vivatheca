"""Build Theatre 2 (Phase A — Digital-First, Zero Print Compromises):
Six macro sagittal cross-section GLBs of mandibular right second premolar (45) & first molar (46)
showing enamel, dentine, pulp, root cementum, PDL collagen fibre zone, trabecular bone cut face,
furcation involvement, subgingival calculus, detached periodontal pocket, precision mm-banded UNC-15
periodontal probe, overhanging Class II DO amalgam plaque trap, and smoking staining:
  pocket-healthy.glb, pocket-gingivitis.glb, pocket-stage-1.glb,
  pocket-stage-2.glb, pocket-stage-3.glb, pocket-stage-4.glb

Usage:
  python3 -I tools/periodontitis/build_pocket.py /tmp/bp3d/obj /tmp/perio_pocket_raw

Base meshes (BodyParts3D 4.0, DBCLS, CC BY 4.0):
  - FJ1271 (mandibular right second premolar, 45)
  - FJ1268 (mandibular right first molar, 46)
  - FJ3289 (mandible)

Cited dimensions (mm):
  - Cusp-to-pulp roof & chamber height: Deutsch & Musikant 2004; Ba-Hattab et al. 2025 (same as tools/endo/build.py).
  - Enamel thickness: 1.3 mm tapering over 2.5 mm to CEJ (Mahoney 2010).
  - Cementum (drawn ~2x for legibility): 0.30 mm cervical to 0.50 mm apical (Birimisa et al. 2021 medians 0.10-0.22 mm).
  - Healthy CEJ to bone crest: 1.5 mm (Hausmann et al. 1991, doi:10.1902/jop.1991.62.9.570).
  - Dentogingival junction: 2.73 mm (Gargiulo, Wentz & Orban 1961, doi:10.1902/jop.1961.32.3.261).
  - Gingivitis pseudopocket: 3.5 mm with intact bone (Chapple et al. 2018, doi:10.1111/jcpe.12940).
  - Stages I-IV PPD, recession, vertical infrabony defect & furcations: Tonetti, Greenwell & Kornman 2018 Table 2
    (doi:10.1002/JPER.18-0006).
  - PDL width (digital-first crisp zone): 0.24 mm (physiological 0.15-0.38 mm; Nanci, Ten Cate's Oral Histology).
  - UNC-15 probe: 0.56 mm tip diameter, 1 mm laser bands with wide black bands at 4-5, 9-10, 14-15 mm.
  - Defective Class II DO amalgam overhang on 45 (0.85 mm ledge + trapped plaque wedge): Lang et al. 1983
    (doi:10.1111/j.1600-051x.1983.tb01295.x); Brunsvold & Lane 1990 (doi:10.1111/j.1600-051x.1990.tb01064.x).
"""
import functools
import json
import os
import struct
import sys
import time

import fast_simplification
import numpy as np
import trimesh
from scipy import ndimage
from skimage import measure

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tokens'))
from colours import LINEAR  # noqa: E402


def max_all(*arrs):
    return functools.reduce(np.maximum, arrs)


def min_all(*arrs):
    return functools.reduce(np.minimum, arrs)

PITCH = 0.16            # Sharp digital-first macro cutaway SDF grid (mm)
ENAMEL_T = 1.25         # Crown enamel thickness (mm)
ENAMEL_TAPER = 2.6
CEM_CERV, CEM_AP = 0.28, 0.45
PDL_W = 0.28            # Crisp visual PDL collagen zone (physiological 0.15-0.38 mm)
HEALTHY_GAP = 1.5       # Healthy CEJ-to-crest (mm)
GUM_MARGIN_HEALTHY = 1.4
GUM_THICK = 1.15
PROBE_R = 0.28          # UNC-15 rounded 0.56 mm tip diameter

MATS = {
    'teeth':         (LINEAR['model.tooth'],        0.34, 0.0, 1.00, 'OPAQUE'),
    'enamel_cut':    (LINEAR['model.enamelCut'],    0.45, 0.0, 1.00, 'OPAQUE'),
    'dentine_cut':   (LINEAR['model.dentineCut'],   0.68, 0.0, 1.00, 'OPAQUE'),
    'cementum':      (LINEAR['model.cementum'],     0.78, 0.0, 1.00, 'OPAQUE'),
    'cementum_cut':  (LINEAR['model.cementum'],     0.80, 0.0, 1.00, 'OPAQUE'),
    'pulp':          (LINEAR['model.pulp'],         0.52, 0.0, 1.00, 'OPAQUE'),
    'pdl':           (LINEAR['model.pdl'],          0.74, 0.0, 1.00, 'OPAQUE'),
    'bone':          (LINEAR['model.bone'],         0.81, 0.0, 1.00, 'OPAQUE'),
    'bone_cut':      (LINEAR['model.boneCut'],      0.86, 0.0, 1.00, 'OPAQUE'),
    'trabeculae':    ((0.26, 0.15, 0.10),           0.92, 0.0, 1.00, 'OPAQUE'),
    'gum':           (LINEAR['model.gum'],          0.56, 0.0, 1.00, 'OPAQUE'),
    'gum_inflamed':  (LINEAR['model.gumInflamed'],  0.44, 0.0, 1.00, 'OPAQUE'),
    'gum_h_margin':  (LINEAR['model.gum'],          0.50, 0.0, 1.00, 'OPAQUE'),
    'biofilm':       (LINEAR['model.biofilm'],      0.84, 0.0, 1.00, 'OPAQUE'),
    'calculus':      (LINEAR['model.calculus'],     0.88, 0.0, 1.00, 'OPAQUE'),
    'pocket_wall':   ((0.18, 0.05, 0.06),           0.90, 0.0, 1.00, 'OPAQUE'),
    'probe':         ((0.76, 0.79, 0.83),           0.24, 0.88, 1.00, 'OPAQUE'),
    'probe_bands':   ((0.04, 0.04, 0.05),           0.40, 0.15, 1.00, 'OPAQUE'),
    'overhang':      (LINEAR['model.amalgam'],      0.40, 0.72, 1.00, 'BLEND'),
    'overhang_trap': (LINEAR['model.calculus'],     0.89, 0.0, 1.00, 'BLEND'),
    'smoking_stain': (LINEAR['model.tobaccoStain'], 0.85, 0.0, 0.90, 'BLEND'),
}

GLTF_NAME = {
    'gum_h_margin': 'gum_inflamed',
    'biofilm': 'calculus',
    'trabeculae': 'bone_cut_1',
    'pocket_wall': 'gum_inflamed_1',
}

STAGES = [
    {
        'id': 'healthy',
        'ppd': 2.0, 'rec': 0.0, 'bone_drop': 0.0, 'v_extra': 0.0, 'furc_drop': 0.0,
        'gum_swell_z': 0.0, 'inflamed': False, 'plaque_only': False, 'calc_h': 0.0,
        'pocket_open': 0.0, 'bone_loss_pct': 0,
    },
    {
        'id': 'gingivitis',
        'ppd': 3.5, 'rec': 0.0, 'bone_drop': 0.0, 'v_extra': 0.0, 'furc_drop': 0.0,
        'gum_swell_z': 1.25, 'inflamed': True, 'plaque_only': True, 'calc_h': 1.1,
        'pocket_open': 0.35, 'bone_loss_pct': 0,
    },
    {
        'id': 'stage-1',
        'ppd': 4.0, 'rec': 0.0, 'bone_drop': 1.6, 'v_extra': 0.0, 'furc_drop': 0.0,
        'gum_swell_z': 0.55, 'inflamed': True, 'plaque_only': False, 'calc_h': 2.0,
        'pocket_open': 0.45, 'bone_loss_pct': 12,
    },
    {
        'id': 'stage-2',
        'ppd': 5.0, 'rec': 1.0, 'bone_drop': 3.2, 'v_extra': 0.0, 'furc_drop': 0.7,
        'gum_swell_z': 0.25, 'inflamed': True, 'plaque_only': False, 'calc_h': 3.3,
        'pocket_open': 0.55, 'bone_loss_pct': 26,
    },
    {
        'id': 'stage-3',
        'ppd': 7.0, 'rec': 2.0, 'bone_drop': 5.2, 'v_extra': 2.8, 'furc_drop': 2.5,
        'gum_swell_z': 0.15, 'inflamed': True, 'plaque_only': False, 'calc_h': 4.9,
        'pocket_open': 0.65, 'bone_loss_pct': 45,
    },
    {
        'id': 'stage-4',
        'ppd': 9.0, 'rec': 3.0, 'bone_drop': 7.2, 'v_extra': 3.8, 'furc_drop': 4.6,
        'gum_swell_z': 0.10, 'inflamed': True, 'plaque_only': False, 'calc_h': 6.6,
        'pocket_open': 0.72, 'bone_loss_pct': 65,
    },
]


class Grid:
    def __init__(self, lo, hi, pitch):
        self.pitch = pitch
        self.xs = np.arange(lo[0], hi[0] + pitch, pitch, dtype=np.float32)
        self.ys = np.arange(lo[1], hi[1] + pitch, pitch, dtype=np.float32)
        self.zs = np.arange(lo[2], hi[2] + pitch, pitch, dtype=np.float32)
        self.origin = np.array([self.xs[0], self.ys[0], self.zs[0]], dtype=np.float32)
        self.shape = (len(self.xs), len(self.ys), len(self.zs))
        self.X = self.xs[:, None, None]
        self.Y = self.ys[None, :, None]
        self.Z = self.zs[None, None, :]

    def vox_solid(self, mesh, iters=2):
        m = mesh.copy()
        trimesh.repair.fill_holes(m)
        tv = m.voxelized(self.pitch)
        p = iters + 1
        pad = np.pad(tv.matrix, p, constant_values=False)
        d = ndimage.binary_dilation(pad, iterations=iters)
        f = ndimage.binary_fill_holes(d)
        mat = ndimage.binary_erosion(f, iterations=iters)[p:-p, p:-p, p:-p]
        pts = np.argwhere(mat) * self.pitch + tv.transform[:3, 3]
        idx = np.round((pts - self.origin) / self.pitch).astype(int)
        ok = np.all((idx >= 0) & (idx < self.shape), axis=1)
        g = np.zeros(self.shape, bool)
        g[tuple(idx[ok].T)] = True
        return g

    def sdf(self, mask, blur=0.8):
        out = ndimage.distance_transform_edt(~mask) - 0.5
        inn = ndimage.distance_transform_edt(mask) - 0.5
        d = np.where(mask, -inn, out).astype(np.float32) * self.pitch
        return ndimage.gaussian_filter(d, blur).astype(np.float32) if blur > 0 else d

    def capsule_sdf(self, a, b, ra, rb):
        a = np.asarray(a, dtype=np.float32)
        b = np.asarray(b, dtype=np.float32)
        ba = b - a
        l2 = float(ba @ ba)
        px = self.X - a[0]
        py = self.Y - a[1]
        pz = self.Z - a[2]
        t = np.clip((px * ba[0] + py * ba[1] + pz * ba[2]) / max(l2, 1e-8), 0.0, 1.0)
        dx = px - ba[0] * t
        dy = py - ba[1] * t
        dz = pz - ba[2] * t
        r = ra + (rb - ra) * t
        return (np.sqrt(dx * dx + dy * dy + dz * dz) - r).astype(np.float32)

    def mesh(self, sdf, target=36000, cut_plane_y=None):
        if sdf.min() >= 0.0:
            return None
        pad = np.pad(sdf, 1, constant_values=float(max(1.0, sdf.max())))
        v, f, _, _ = measure.marching_cubes(pad, 0.0, spacing=(self.pitch,) * 3)
        v = v - self.pitch + self.origin
        if target and len(f) > target:
            v, f = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), 1.0 - target / len(f))
        m = trimesh.Trimesh(v, f, process=True)
        if m.volume < 0:
            m.invert()
        if cut_plane_y is not None:
            near = np.abs(m.vertices[:, 1] - cut_plane_y) < self.pitch * 0.9
            m.vertices[near, 1] = cut_plane_y
        comps = [c for c in m.split(only_watertight=False) if len(c.faces) >= 30 and abs(c.volume) > 0.02]
        if not comps:
            return None
        m = trimesh.util.concatenate(comps) if len(comps) > 1 else comps[0]
        trimesh.repair.fix_normals(m)
        return m


def vertex_normals_split_cut(m, cut_y, eps=0.05):
    """Crisp flat normal on the cut face, smooth area-weighted normals on outer anatomical surfaces."""
    V, F = m.vertices, m.faces
    fc = m.triangles_center
    is_cut = np.abs(fc[:, 1] - cut_y) < eps
    # Compute smooth normals per group
    N = np.zeros_like(V)
    for grp, force_flat in ((is_cut, True), (~is_cut, False)):
        ff = F[grp]
        if len(ff) == 0:
            continue
        if force_flat:
            # All cut face vertices face straight toward buccal (-y in local frame)
            continue
        fn = np.cross(V[ff[:, 1]] - V[ff[:, 0]], V[ff[:, 2]] - V[ff[:, 0]])
        acc = np.zeros_like(V)
        for k in range(3):
            np.add.at(acc, ff[:, k], fn)
        u = np.unique(ff)
        N[u] = acc[u] / np.maximum(np.linalg.norm(acc[u], axis=1, keepdims=True), 1e-12)
    return N, is_cut


class GlbWriter:
    def __init__(self, center_local_mm):
        self.center = np.asarray(center_local_mm, dtype=np.float64)
        self.bin = bytearray()
        self.j = {
            'asset': {'version': '2.0', 'generator': 'Vivatheca tools/periodontitis/build_pocket.py'},
            'scene': 0, 'scenes': [{'nodes': []}], 'nodes': [], 'meshes': [],
            'materials': [], 'accessors': [], 'bufferViews': [], 'buffers': [],
        }
        self.mat_idx = {}

    def to_gltf_pos(self, pts):
        # Local frame: +x distal (right), +y lingual (into screen), +z up
        # glTF: +X right (distal), +Y up, +Z toward viewer (buccal = -y)
        p = (np.asarray(pts, dtype=np.float64) - self.center) * 0.001
        return np.ascontiguousarray(np.stack([p[:, 0], p[:, 2], -p[:, 1]], axis=-1), dtype=np.float32)

    def to_gltf_dir(self, n):
        n = np.asarray(n, dtype=np.float32)
        return np.ascontiguousarray(np.stack([n[:, 0], n[:, 2], -n[:, 1]], axis=-1), dtype=np.float32)

    def _acc(self, arr, kind, target, minmax=False):
        arr = np.ascontiguousarray(arr)
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin += arr.tobytes()
        self.j['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': arr.nbytes, 'target': target})
        a = {
            'bufferView': len(self.j['bufferViews']) - 1,
            'componentType': 5126 if arr.dtype == np.float32 else 5125,
            'count': len(arr), 'type': kind,
        }
        if minmax:
            a['min'] = [float(x) for x in arr.min(0)]
            a['max'] = [float(x) for x in arr.max(0)]
        self.j['accessors'].append(a)
        return len(self.j['accessors']) - 1

    def get_mat(self, key):
        if key not in self.mat_idx:
            rgb, rough, met, alpha, mode = MATS[key]
            m = {
                'name': GLTF_NAME.get(key, key),
                'pbrMetallicRoughness': {
                    'baseColorFactor': [float(rgb[0]), float(rgb[1]), float(rgb[2]), float(alpha)],
                    'roughnessFactor': float(rough),
                    'metallicFactor': float(met),
                },
                'doubleSided': True,
            }
            if mode == 'BLEND':
                m['alphaMode'] = 'BLEND'
            self.j['materials'].append(m)
            self.mat_idx[key] = len(self.j['materials']) - 1
        return self.mat_idx[key]

    def add_mesh(self, node_name, mesh, mat_key, custom_normals=None):
        if mesh is None or len(mesh.faces) == 0:
            return
        if custom_normals is None:
            V, F = mesh.vertices, mesh.faces
            fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
            acc = np.zeros_like(V)
            for k in range(3):
                np.add.at(acc, F[:, k], fn)
            nrm = acc / np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)
        else:
            nrm = custom_normals
        prim = {
            'attributes': {
                'POSITION': self._acc(self.to_gltf_pos(mesh.vertices), 'VEC3', 34962, minmax=True),
                'NORMAL': self._acc(self.to_gltf_dir(nrm), 'VEC3', 34962),
            },
            'indices': self._acc(np.ascontiguousarray(mesh.faces.ravel(), dtype=np.uint32), 'SCALAR', 34963),
            'material': self.get_mat(mat_key),
        }
        self.j['meshes'].append({'name': node_name, 'primitives': [prim]})
        self.j['nodes'].append({'name': node_name, 'mesh': len(self.j['meshes']) - 1})
        self.j['scenes'][0]['nodes'].append(len(self.j['nodes']) - 1)

    def add_sub_labeled(self, node_name, mesh, face_labels, cut_y=None):
        """Emit separate primitives/nodes per material so outer & cut faces stay sharp."""
        if mesh is None or len(mesh.faces) == 0:
            return
        face_labels = np.asarray(face_labels)
        for lab in sorted(set(face_labels.tolist())):
            fi = np.nonzero(face_labels == lab)[0]
            if len(fi) == 0:
                continue
            sub = mesh.submesh([fi], append=True)
            is_flat_cut = lab.endswith('_cut') or lab in ('trabeculae', 'pocket_wall')
            if is_flat_cut and cut_y is not None:
                # Crisp flat normals facing buccal (-y) where near cut plane
                nrm = np.zeros_like(sub.vertices)
                near = np.abs(sub.vertices[:, 1] - cut_y) < 0.25
                V, F = sub.vertices, sub.faces
                fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
                for k in range(3):
                    np.add.at(nrm, F[:, k], fn)
                nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
                nrm[near] = np.array([0.0, -1.0, 0.0])
            else:
                nrm = None
            self.add_mesh(f'{node_name}_{lab}', sub, lab, custom_normals=nrm)

    def save(self, path):
        self.j['buffers'] = [{'byteLength': len(self.bin)}]
        jb = json.dumps(self.j, separators=(',', ':')).encode('utf-8')
        while len(jb) % 4:
            jb += b' '
        while len(self.bin) % 4:
            self.bin += b'\x00'
        total = 12 + 8 + len(jb) + 8 + len(self.bin)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, total))
            f.write(struct.pack('<II', len(jb), 0x4E4F534A) + jb)
            f.write(struct.pack('<II', len(self.bin), 0x004E4942) + self.bin)


def nudge_cut(m, cut_y, dy):
    """Shift flat cut-face vertices slightly toward camera (-Y) to eliminate coplanar z-fighting."""
    if m is None:
        return None
    near = np.abs(m.vertices[:, 1] - cut_y) < 0.08
    m.vertices[near, 1] = cut_y + dy
    return m


def build_unc15_probe(x_entry, y_probe, z_gm, ppd, tilt_deg=15.0):
    """Build brushed steel UNC-15 probe tilted along 46's mesial root axis (+X as -Z goes down).
    The calibration mark at s = ppd sits at (x_entry, y_probe, z_gm); tip s = 0 steps distally
    (+ppd * sin(tilt)) and apically (-ppd * cos(tilt))."""
    steel_parts = []
    band_parts = []
    # Local vertical shaft from rounded tip (s=0) upward 15.5 mm
    tip_ball = trimesh.creation.icosphere(subdivisions=2, radius=PROBE_R)
    tip_ball.apply_translation([0.0, 0.0, PROBE_R])
    steel_parts.append(tip_ball)

    shaft_len = 15.5
    shaft = trimesh.creation.cylinder(radius=PROBE_R, height=shaft_len, sections=24)
    shaft.apply_translation([0.0, 0.0, PROBE_R + shaft_len / 2])
    steel_parts.append(shaft)

    for mm in range(1, 15):
        if mm in (4, 9, 14):
            h_band = 1.0
            zc = mm + 0.5
        else:
            h_band = 0.16
            zc = mm
        ring = trimesh.creation.cylinder(radius=PROBE_R + 0.018, height=h_band, sections=24)
        ring.apply_translation([0.0, 0.0, zc])
        band_parts.append(ring)

    # Angled upper shank clearing the occlusal table cleanly toward the upper right
    shank_start = np.array([0.0, 0.0, PROBE_R + shaft_len])
    shank_end = shank_start + np.array([3.6, -0.4, 4.8])
    vec = shank_end - shank_start
    ln = float(np.linalg.norm(vec))
    shank = trimesh.creation.cylinder(radius=PROBE_R * 1.18, height=ln, sections=20)
    z_ax = np.array([0.0, 0.0, 1.0])
    u = vec / ln
    v = np.cross(z_ax, u)
    c = float(z_ax @ u)
    s = float(np.linalg.norm(v))
    if s > 1e-6:
        vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        R = np.eye(3) + vx + vx @ vx * ((1 - c) / (s * s))
    else:
        R = np.eye(3)
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = 0.5 * (shank_start + shank_end)
    shank.apply_transform(T)
    steel_parts.append(shank)

    elbow = trimesh.creation.icosphere(subdivisions=2, radius=PROBE_R * 1.18)
    elbow.apply_translation(shank_start)
    steel_parts.append(elbow)

    steel = trimesh.util.concatenate(steel_parts)
    bands = trimesh.util.concatenate(band_parts)

    # Rotate around Y so +Z tilts mesially (-X) and -Z steps distally (+X) along root slope
    a = np.radians(tilt_deg)
    R_tilt = np.array([
        [np.cos(a), 0.0, -np.sin(a)],
        [0.0, 1.0, 0.0],
        [np.sin(a), 0.0, np.cos(a)],
    ])
    T_pose = np.eye(4)
    T_pose[:3, :3] = R_tilt
    # Anchor s = ppd at (x_entry, y_probe, z_gm)
    T_pose[:3, 3] = np.array([x_entry, y_probe, z_gm]) - R_tilt @ np.array([0.0, 0.0, ppd])
    steel.apply_transform(T_pose)
    bands.apply_transform(T_pose)
    return steel, bands


def build_stage_pulp(G, c45, apex45_z, c46, apex46_z, cut_y):
    """Anatomical pulp chambers & root canals aligned to BodyParts3D FJ1271 (45) and FJ1268 (46) at y=CUT_Y."""
    p45_ch = G.capsule_sdf([-10.8, cut_y + 0.12, 1.6], [-10.3, cut_y + 0.12, -0.6], 0.80, 0.62)
    p45_r1 = G.capsule_sdf([-10.3, cut_y + 0.12, -0.6], [-8.6, cut_y + 0.12, -6.0], 0.52, 0.36)
    p45_r2 = G.capsule_sdf([-8.6, cut_y + 0.12, -6.0], [-5.5, cut_y + 0.12, -13.2], 0.36, 0.20)
    ch_m = G.capsule_sdf([-3.4, cut_y + 0.12, 1.4], [1.2, cut_y + 0.12, 1.4], 1.05, 1.00)
    c_mes1 = G.capsule_sdf([-3.0, cut_y + 0.12, 0.7], [-1.5, cut_y + 0.12, -6.0], 0.55, 0.36)
    c_mes2 = G.capsule_sdf([-1.5, cut_y + 0.12, -6.0], [0.2, cut_y + 0.12, -10.6], 0.36, 0.22)
    c_dist1 = G.capsule_sdf([1.0, cut_y + 0.12, 0.7], [4.1, cut_y + 0.12, -6.0], 0.55, 0.36)
    c_dist2 = G.capsule_sdf([4.1, cut_y + 0.12, -6.0], [5.5, cut_y + 0.12, -9.8], 0.36, 0.22)
    return min_all(p45_ch, p45_r1, p45_r2, ch_m, c_mes1, c_mes2, c_dist1, c_dist2)


def label_section_faces(m, cut_y, outer_mat, cut_mat, fn_cut_override=None):
    fc = m.triangles_center
    is_cut = np.abs(fc[:, 1] - cut_y) < 0.24
    labels = []
    for i, c in enumerate(is_cut):
        if c:
            labels.append(fn_cut_override(fc[i]) if fn_cut_override else cut_mat)
        else:
            labels.append(outer_mat)
    return np.array(labels)


def main():
    if len(sys.argv) < 3:
        print('Usage: python3 -I build_pocket.py <bp3d_obj_dir> <out_dir>')
        sys.exit(2)
    t0 = time.time()
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)

    # Load BodyParts3D right premolar (45), right molar (46), mandible
    t45_bp = trimesh.load(os.path.join(src, 'FJ1271.obj'), force='mesh', process=True)
    t46_bp = trimesh.load(os.path.join(src, 'FJ1268.obj'), force='mesh', process=True)
    mand_bp = trimesh.load(os.path.join(src, 'FJ3289.obj'), force='mesh', process=True)
    for m in (t45_bp, t46_bp):
        trimesh.repair.fill_holes(m)
        trimesh.repair.fix_normals(m)

    # Build proper right-handed local frame centered at 46 CEJ:
    # +x distal (45 -> 46), +y lingual (into screen), +z superior (crown up)
    dir_dist = t46_bp.centroid[:2] - t45_bp.centroid[:2]
    dir_dist /= np.linalg.norm(dir_dist)
    dir_ling = np.array([-dir_dist[1], dir_dist[0]])
    if dir_ling @ (np.array([0.0, t46_bp.centroid[1]]) - t46_bp.centroid[:2]) < 0:
        dir_ling = -dir_ling
    # Ensure exact right-handed basis (x × y = z -> y = z × x)
    R3 = np.array([
        [dir_dist[0], dir_dist[1], 0.0],
        [dir_ling[0], dir_ling[1], 0.0],
        [0.0, 0.0, 1.0],
    ])
    # Flip lingual? Check det(R3):
    if np.linalg.det(R3) < 0:
        R3[1, :] = -R3[1, :]
    # Crown height/CEJ reference on 46 (Wheeler lower M1: 7.5 crown / 21.5 total)
    z46_top, z46_bot = float(t46_bp.bounds[1, 2]), float(t46_bp.bounds[0, 2])
    z46_cej = z46_top - 7.5 * (z46_top - z46_bot) / 21.5
    origin_bp = np.array([t46_bp.centroid[0], t46_bp.centroid[1], z46_cej])

    def to_local(mesh):
        m = mesh.copy()
        m.vertices = (m.vertices - origin_bp) @ R3.T
        if np.linalg.det(R3) < 0:
            m.invert()
        return m

    t45 = to_local(t45_bp)
    t46 = to_local(t46_bp)
    mand = to_local(mand_bp)

    # Check direction: +x is distal so t45.centroid[0] < 0 and t46.centroid[0] == 0
    if t45.centroid[0] > 0:
        R3 = np.diag([-1.0, -1.0, 1.0]) @ R3
        t45, t46, mand = to_local(t45_bp), to_local(t46_bp), to_local(mand_bp)
    c45 = t45.centroid.copy()
    c46 = t46.centroid.copy()
    apex45_z = float(t45.bounds[0, 2])
    apex46_z = float(t46.bounds[0, 2])
    print(f'Local frame: 45 x={c45[0]:.2f}, 46 x={c46[0]:.2f}, apices={apex45_z:.1f}/{apex46_z:.1f}, det={np.linalg.det(R3):.1f}')

    # Midline sagittal cut plane (keep lingual half y >= CUT_Y so cut face looks straight toward buccal camera!)
    CUT_Y = 0.0
    G = Grid(lo=[-16.0, -7.2, -16.2], hi=[9.8, 8.2, 9.5], pitch=PITCH)
    print(f'Pocket SDF grid: {G.shape} ({PITCH} mm pitch)...')

    M45 = G.vox_solid(t45)
    M46 = G.vox_solid(t46)
    M_bone_raw = G.vox_solid(mand)
    # Build solid clean block housing both teeth and inter-radicular bone cleanly
    T45 = G.sdf(M45, blur=0.6)
    T46 = G.sdf(M46, blur=0.6)
    T_all = np.minimum(T45, T46)
    B_raw = G.sdf(M_bone_raw | M45 | M46, blur=0.8)

    # Bounding crop box for clean study-block presentation
    box_x = np.maximum(-15.2 - G.X, G.X - 8.4)
    box_z = np.maximum(-14.6 - G.Z, G.Z - 9.0)
    box_y_back = G.Y - 6.8
    keep_half = CUT_Y - G.Y  # <= 0 on lingual half we KEEP; cut face at Y == CUT_Y!
    crop_box = max_all(box_x, box_z, box_y_back, keep_half)

    # Precompute tooth pulp SDF (clipped at CUT_Y and strictly inside dentine)
    pulp_sdf_full = build_stage_pulp(G, c45, apex45_z, c46, apex46_z, CUT_Y)
    pulp_cut = max_all(pulp_sdf_full, T_all + 0.55, keep_half - 0.04)  # sit proud 0.04 mm so pulp pops cleanly on section!

    # Key mesial active pocket X coordinates measured at the cervical band near CUT_Y
    v45_cerv = t45.vertices[(t45.vertices[:, 2] >= -1.5) & (t45.vertices[:, 2] <= 1.5) & (np.abs(t45.vertices[:, 1] - CUT_Y) < 1.6)]
    v46_cerv = t46.vertices[(t46.vertices[:, 2] >= -2.0) & (t46.vertices[:, 2] <= 0.5) & (np.abs(t46.vertices[:, 1] - CUT_Y) < 1.6)]
    x_d45_surface = float(v45_cerv[:, 0].max()) if len(v45_cerv) else -6.41
    x_m46_surface = float(v46_cerv[:, 0].min()) if len(v46_cerv) else -6.40
    x_probe = -5.95
    y_probe = CUT_Y - 0.36  # 0.36 mm buccal (in front of CUT_Y=0 section face) so full probe & bands are visible!

    # Deterministic bone marrow pores pattern on the sagittal cut face (visual realism, zero print compromise!)
    marrow_noise = (
        np.sin(G.X * 2.8 + G.Z * 1.9) * np.cos(G.Z * 3.1 - G.X * 1.4) +
        0.5 * np.sin(G.X * 5.7 - G.Z * 4.9)
    )

    # Local risk factor: defective Class II DO amalgam restoration on 45 (jutting distally toward 46 pocket)
    # Build once (same crown position in every stage!)
    ov_box = max_all(
        (-10.8) - G.X, G.X - (x_d45_surface + 0.82),  # 0.82 mm cervical overhang ledge!
        0.05 - G.Z, G.Z - 3.6,
        (CUT_Y - 0.05) - G.Y, G.Y - 3.6,
    )
    # Include overhanging cervical lip projecting clearly into the embrasure without overlapping 46
    ledge = max_all(
        (x_d45_surface - 0.9) - G.X, G.X - (x_d45_surface + 0.85),
        -0.25 - G.Z, G.Z - 1.35,
        (CUT_Y - 0.04) - G.Y, G.Y - 3.4,
    )
    ov_sdf = np.maximum(np.minimum(np.maximum(ov_box, T45 - 0.08), ledge), -T46 - 0.08)
    overhang_mesh = G.mesh(ov_sdf, target=12000, cut_plane_y=CUT_Y)

    # Trapped plaque/calculus wedge directly tucked under the 45 overhanging ledge!
    trap_sdf = G.capsule_sdf([x_d45_surface + 0.25, CUT_Y + 0.45, -0.55], [x_d45_surface + 0.35, CUT_Y + 1.55, -0.95], 0.68, 0.52)
    trap_sdf = max_all(trap_sdf, keep_half - 0.02, -T45 - 0.01, -T46 - 0.02)
    trap_mesh = G.mesh(trap_sdf, target=5000, cut_plane_y=CUT_Y)

    # Extrinsic smoking stain overlay along cervical junction & upper root of both teeth
    stain_sdf = max_all(
        T_all - 0.14, -T_all - 0.01,
        np.abs(G.Z - (-0.8)) - 2.2,
        keep_half - 0.03,
        G.Y - 4.2,
    )
    stain_mesh = nudge_cut(G.mesh(stain_sdf, target=8000, cut_plane_y=CUT_Y), CUT_Y, -0.065)

    # Tooth meshes (shared across all 6 stages; split cleanly into enamel/dentine/cementum on cut face!)
    def tooth_layer_fn(pt):
        x, y, z = pt
        if z >= 0.0:
            return 'enamel_cut' if (abs(z - 5.8) < 1.8 or abs(x - c45[0]) > 2.5 or (abs(x - c46[0]) > 4.2)) else 'dentine_cut'
        return 'dentine_cut'

    t_sdf_cut = np.maximum(T_all, keep_half)
    teeth_raw_mesh = G.mesh(t_sdf_cut, target=42000, cut_plane_y=CUT_Y)
    t_depth_idx = np.clip(np.round((teeth_raw_mesh.vertices - G.origin) / G.pitch).astype(int), 0, np.array(G.shape) - 1)
    t_dist = -T_all[tuple(t_depth_idx.T)]  # >0 inside tooth
    f_dist = t_dist[teeth_raw_mesh.faces].mean(1)
    fc = teeth_raw_mesh.triangles_center
    f_cut = np.abs(fc[:, 1] - CUT_Y) < 0.24
    t_labels = []
    for i in range(len(fc)):
        z = fc[i, 2]
        d = f_dist[i]
        if f_cut[i]:
            te = ENAMEL_T * np.clip(z / ENAMEL_TAPER, 0.0, 1.0)
            tc = CEM_CERV + (CEM_AP - CEM_CERV) * np.clip(-z / 12.0, 0.0, 1.0)
            if z >= 0.0 and d <= te:
                t_labels.append('enamel_cut')
            elif z < 0.0 and d <= tc:
                t_labels.append('cementum_cut')
            else:
                t_labels.append('dentine_cut')
        else:
            t_labels.append('teeth' if z >= 0.0 else 'cementum')

    pulp_mesh = nudge_cut(G.mesh(pulp_cut, target=12000, cut_plane_y=CUT_Y), CUT_Y, -0.045)
    overhang_mesh = nudge_cut(overhang_mesh, CUT_Y, -0.075)
    trap_mesh = nudge_cut(trap_mesh, CUT_Y, -0.080)

    # Center for glTF framing (centered cleanly around 45-46 interproximal focus)
    gl_center = np.array([-3.0, 0.5, -2.5])
    report = {'base': 'BodyParts3D 4.0 (FJ1271, FJ1268, FJ3289), CC BY 4.0', 'pitch_mm': PITCH, 'stages': {}}

    for st in STAGES:
        ts = time.time()
        print(f'Building pocket stage: {st["id"]} ...')
        w_active = np.clip((G.X - (c45[0] + 0.5)) / 2.2, 0.0, 1.0)
        base_crest = -HEALTHY_GAP - w_active * st['bone_drop']
        v_crater = st['v_extra'] * np.exp(-((G.X - (x_m46_surface + 1.1)) ** 2) / (1.75 ** 2))
        x_furc = 1.4
        f_dip = st['furc_drop'] * np.exp(-((G.X - x_furc) ** 2) / (2.0 ** 2))
        crest_z_field = base_crest - v_crater - f_dip

        bone_sdf = max_all(
            B_raw, G.Z - crest_z_field, -T_all - PDL_W, crop_box,
        )
        bone_mesh = G.mesh(bone_sdf, target=38000, cut_plane_y=CUT_Y)
        b_labels = None
        if bone_mesh is not None:
            bfc = bone_mesh.triangles_center
            b_cut = np.abs(bfc[:, 1] - CUT_Y) < 0.24
            b_labels = []
            bi = np.clip(np.round((bfc - G.origin) / G.pitch).astype(int), 0, np.array(G.shape) - 1)
            mn = marrow_noise[bi[:, 0], 0, bi[:, 2]]
            b_depth = crest_z_field[bi[:, 0], 0, 0] - bfc[:, 2]
            for i in range(len(bfc)):
                if b_cut[i]:
                    if b_depth[i] > 1.2 and bfc[i, 2] > -13.0 and abs(bfc[i, 0] - c46[0]) < 11.0 and mn[i] > 0.65:
                        b_labels.append('trabeculae')
                    else:
                        b_labels.append('bone_cut')
                else:
                    b_labels.append('bone')

        pdl_sdf = max_all(
            T_all - PDL_W, -T_all - 0.02,
            B_raw + 0.05,
            G.Z - (crest_z_field - 0.15),
            G.Z - (-HEALTHY_GAP - 0.05),
            crop_box,
        )
        pdl_sdf += 0.025 * np.sin((G.Z + G.X * 0.4) * 9.0)
        pdl_mesh = nudge_cut(G.mesh(pdl_sdf, target=12000, cut_plane_y=CUT_Y), CUT_Y, -0.025)

        gm_z = GUM_MARGIN_HEALTHY + w_active * (st['gum_swell_z'] - st['rec'])
        pocket_gap = st['pocket_open'] * np.exp(-((G.X - x_m46_surface) ** 2) / (1.05 ** 2))
        pocket_top_z = gm_z + 0.5
        pocket_bot_z = gm_z - st['ppd']
        pocket_lumen = max_all(
            np.abs(G.X - (x_m46_surface - 0.35)) - (0.35 + pocket_gap * 0.42),
            G.Z - pocket_top_z, pocket_bot_z - G.Z,
        )
        gum_sdf = max_all(
            B_raw - GUM_THICK - w_active * (0.45 if st['plaque_only'] else 0.15),
            -B_raw + 0.02,
            -T_all - 0.01,
            G.Z - gm_z,
            -pocket_lumen if st['pocket_open'] > 0.0 else -1e9 * np.ones_like(G.X),
            crop_box,
            -G.Z - 9.0,
        )
        gum_mesh = G.mesh(gum_sdf, target=26000, cut_plane_y=CUT_Y)
        g_labels = None
        if gum_mesh is not None:
            gfc = gum_mesh.triangles_center
            g_labels = []
            for p in gfc:
                is_act = p[0] > c45[0] + 0.8
                in_pock_wall = is_act and st['pocket_open'] > 0 and p[2] > (gm_z[np.argmin(np.abs(G.xs - p[0])), 0, 0] - st['ppd'] - 0.2) and abs(p[0] - x_m46_surface) < 1.2
                if in_pock_wall and st['inflamed']:
                    g_labels.append('pocket_wall')
                elif is_act and p[2] > -2.5:
                    g_labels.append('gum_inflamed' if st['inflamed'] else 'gum_h_margin')
                else:
                    g_labels.append('gum')

        calc_mesh = None
        if st['calc_h'] > 0:
            z_gm_at_p = float(GUM_MARGIN_HEALTHY + st['gum_swell_z'] - st['rec'])
            z_c_top = z_gm_at_p + (0.45 if st['plaque_only'] else -0.15)
            z_c_bot = z_gm_at_p - st['calc_h']
            c_sdf = max_all(
                T46 - (0.34 + 0.08 * np.sin(G.Z * 5.0 + G.Y * 4.0)),
                -T46 - 0.02,
                G.Z - z_c_top, z_c_bot - G.Z,
                G.X - (x_m46_surface + 4.6),
                keep_half - 0.02,
            )
            calc_mesh = nudge_cut(G.mesh(c_sdf, target=7000, cut_plane_y=CUT_Y), CUT_Y, -0.055)

        # Precision UNC-15 probe tilted 15 deg along 46 mesial root wall (never clips 45 apex!)
        z_gm_probe = float(GUM_MARGIN_HEALTHY + st['gum_swell_z'] - st['rec'])
        probe_steel, probe_bands = build_unc15_probe(-6.30, y_probe, z_gm_probe, st['ppd'], tilt_deg=15.0)

        # Write GLB
        g = GlbWriter(gl_center)
        g.add_sub_labeled('tooth_section', teeth_raw_mesh, t_labels, cut_y=CUT_Y)
        g.add_mesh('pulp', pulp_mesh, 'pulp')
        g.add_sub_labeled('bone_section', bone_mesh, b_labels, cut_y=CUT_Y)
        g.add_mesh('pdl', pdl_mesh, 'pdl')
        g.add_sub_labeled('gum_section', gum_mesh, g_labels, cut_y=CUT_Y)
        g.add_mesh('calculus', calc_mesh, 'biofilm' if st['plaque_only'] else 'calculus')
        g.add_mesh('probe', probe_steel, 'probe')
        g.add_mesh('probe_bands', probe_bands, 'probe_bands')
        g.add_mesh('overhang', overhang_mesh, 'overhang')
        g.add_mesh('overhang_trap', trap_mesh, 'overhang_trap')
        g.add_mesh('smoking_stain', stain_mesh, 'smoking_stain')

        out_path = os.path.join(out, f'pocket-{st["id"]}.glb')
        g.save(out_path)
        size_mb = os.path.getsize(out_path) / 1048576
        print(f'  -> {out_path} ({size_mb:.2f} MB, PPD={st["ppd"]} mm, {time.time() - ts:.1f}s)')
        report['stages'][st['id']] = {
            'ppd_mm': st['ppd'],
            'rec_mm': st['rec'],
            'cal_mm': round(st['ppd'] + st['rec'] - (GUM_MARGIN_HEALTHY if st['id'] in ('healthy', 'gingivitis') else 0.0), 1),
            'bone_loss_pct': st['bone_loss_pct'],
            'size_mb': round(size_mb, 3),
        }

    with open(os.path.join(out, 'pocket_report.json'), 'w') as f:
        json.dump(report, f, indent=2)
    print(f'Done all 6 pocket GLBs in {time.time() - t0:.1f}s')


if __name__ == '__main__':
    main()
