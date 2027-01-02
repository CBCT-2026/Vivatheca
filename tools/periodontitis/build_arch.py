"""Build Theatre 1 (Phase A — Digital-First, Zero Print Compromises):
Six whole-dentition bimaxillary periodontitis GLBs from BodyParts3D 4.0 (CC BY 4.0):
  healthy.glb, gingivitis.glb, stage-1.glb, stage-2.glb, stage-3.glb, stage-4.glb

Usage:
  python3 -I tools/periodontitis/build_arch.py /tmp/bp3d/obj /tmp/perio_arch_raw

Base meshes (BodyParts3D 4.0, DBCLS, CC BY 4.0 — https://dbarchive.biosciencedbc.jp/en/bodyparts3d/):
  - Mandible: FJ3289
  - Maxillae & Palatines: FJ3269, FJ3375, FJ3273, FJ3379
  - All 28 permanent teeth: FJ1254..FJ1281 (no third molars in BodyParts3D)

Cited anatomical constants & design decisions (mm, degrees):
  - Healthy CEJ to alveolar crest: 1.5 mm (Hausmann et al. 1991, doi:10.1902/jop.1991.62.9.570: 0.4-1.9 mm).
  - Crown/root lengths & mesial/distal CEJ curvature: Nelson SJ, Wheeler's Dental Anatomy, 11th ed. (Elsevier, 2020).
  - Dentogingival junction (healthy margin above crest): 2.73 mm (sulcus 0.69 + epithelial 0.97 + CT 1.07 mm;
    Gargiulo, Wentz & Orban 1961, doi:10.1902/jop.1961.32.3.261).
  - Gingival thickness (mid-facial/lingual): 1.10 mm tapering to a crisp 0.25 mm knife-edge margin
    (digital-first uncompromised thickness; Müller et al. 1999 mean 0.99 mm, Eger et al. 1996 0.8-1.5 mm).
  - Gingivitis (reversible, 0% bone loss): oedematous rolled margin (+1.0 mm coronal, +0.55 mm facial swelling)
    + thin supragingival biofilm rim (Chapple et al. 2018, doi:10.1111/jcpe.12940).
  - Periodontitis Stages I-IV bone loss, vertical defects, furcations, tooth loss & migration:
    Tonetti, Greenwell & Kornman 2018 Table 2 (doi:10.1002/JPER.18-0006); Papapanou et al. 2018
    (doi:10.1002/JPER.17-0721); Herrera et al. 2022 Stage IV guideline (doi:10.1111/jcpe.13639).
      * Stage I: 10-13% horizontal coronal-third bone loss (<15%), 28 teeth.
      * Stage II: 22-30% horizontal coronal-third bone loss (15-33%), early recession & black triangles, 28 teeth.
      * Stage III: 38-48% middle-third loss, >=3 mm vertical infrabony defects (46M, 33D, 16M),
        Class II furcations (46, 47, 16, 17), 2 teeth lost (26, 36 -> 26 teeth remaining).
      * Stage IV: 54-68% middle-to-apical loss, Class III through-and-through furcations (47, 17),
        6 teeth lost (16, 26, 27, 36, 37, 46 -> 22 teeth remaining, <10 opposing pairs),
        rigid 6-DOF pathological tooth migration (11/21 flared 13 deg, 12/22 flared 9 deg, 47 tipped 15 deg mesially,
        17 supra-erupted 1.5 mm).
  - Local plaque-retentive risk factor (overhanging restoration): aged Class II DO amalgam on 45 & 15 with
    0.85 mm subgingival cervical overhang ledge & trapped plaque wedge (Lang, Kiel & Anderhalden 1983,
    doi:10.1111/j.1600-051x.1983.tb01295.x; Brunsvold & Lane 1990, doi:10.1111/j.1600-051x.1990.tb01064.x;
    Jepsen et al. 2018, doi:10.1002/JPER.17-0733). Drawn overhang size chosen to read clearly in 3D.
  - Smoking extrinsic tar/nicotine staining: conformal 0.05 mm dark stain shells concentrated on lingual
    mandibular incisors/canines, palatal maxillary cervical collars & exposed roots (Tonetti et al. 2018 Table 3;
    Leite et al. 2018, doi:10.1016/j.amepre.2018.02.014; Müller et al. 2002, doi:10.1034/j.1600-051x.2002.290403.x).

Output frame: glTF Y-up metres (+X patient's left, +Y superior, +Z anterior), centred near occlusal midpoint.
All BodyParts3D teeth use pure rigid 6-DOF transforms (det(R) = +1, uniform scale = 1.0).
"""
import json
import os
import struct
import sys
import time

import fast_simplification
import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial.transform import Rotation
from skimage import measure

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tokens'))
from colours import LINEAR  # noqa: E402

# Verified BodyParts3D 4.0 -> FDI 28-tooth map (verified against arch centroid + left/right symmetry)
FDI_MAP = {
    # Lower left (31..37) & Lower right (41..47) — verified with tools/prosth/build.py
    'FJ1258': 31, 'FJ1259': 32, 'FJ1260': 33, 'FJ1255': 34, 'FJ1257': 35, 'FJ1254': 36, 'FJ1256': 37,
    'FJ1272': 41, 'FJ1273': 42, 'FJ1274': 43, 'FJ1269': 44, 'FJ1271': 45, 'FJ1268': 46, 'FJ1270': 47,
    # Upper left (21..27) & Upper right (11..17) — verified by anterior->posterior centroid & volume symmetry
    'FJ1265': 21, 'FJ1266': 22, 'FJ1267': 23, 'FJ1262': 24, 'FJ1264': 25, 'FJ1261': 26, 'FJ1263': 27,
    'FJ1279': 11, 'FJ1280': 12, 'FJ1281': 13, 'FJ1277': 14, 'FJ1278': 15, 'FJ1276': 16, 'FJ1275': 17,
}
LOWER_FDI = [47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37]
UPPER_FDI = [17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27]

# Wheeler's Dental Anatomy (Nelson 2020): (crown_h, root_h, cej_curve_md) in mm
WHEELER_LOWER = {
    1: (9.0, 12.5, 2.5), 2: (9.5, 14.0, 2.5), 3: (11.0, 16.0, 1.8),
    4: (8.5, 14.0, 1.0), 5: (8.0, 14.5, 1.0), 6: (7.5, 14.0, 1.0), 7: (7.0, 13.0, 1.0),
}
WHEELER_UPPER = {
    1: (10.5, 13.0, 3.0), 2: (9.0, 13.0, 2.5), 3: (10.0, 17.0, 2.0),
    4: (8.5, 14.0, 1.0), 5: (8.5, 14.0, 1.0), 6: (7.5, 12.5, 1.0), 7: (7.0, 11.5, 1.0),
}

# Cited physiological & digital-first geometry parameters (mm)
HEALTHY_CREST_GAP = 1.5       # Hausmann et al. 1991 (0.4-1.9 mm)
GUM_THICK = 1.15              # Müller et al. 1999 (~1.0 mm) / Eger et al. 1996 (0.8-1.5 mm)
GUM_MARGIN_ABOVE_CEJ = 1.23   # Gargiulo et al. 1961 (2.73 mm junction - 1.5 mm crest gap)
GUM_COLLAR_HEIGHT = 2.4       # Drawn coronal free/papillary inflamed zone height
GUM_BAND_DEPTH = 10.5         # Mucogingival aesthetic band height showing healthy basal jaw bone below/above
OVERHANG_LEDGE_MM = 0.85      # Drawn defective restoration cervical overhang (reads clearly in 3D)
STAIN_OFFSET_MM = 0.055       # Thin conformal tobacco tar stain overlay
POSTERIOR_CROP_Y = -125.0     # BP3D Y behind 2nd molars (-135..-140)
UPPER_CROP_Z = 1490.5         # BP3D Z just above maxillary canine root tips (1484.5)
PITCH = 0.34                  # Crisp digital-first dentoalveolar SDF pitch (mm)

# Material definitions: (linear_rgb, roughness, metallic, alpha, alpha_mode)
# Distinct roughness values prevent glTF-Transform dedup() from collapsing separate parts.
MATS = {
    'teeth':               (LINEAR['model.tooth'],        0.33, 0.0, 1.00, 'OPAQUE'),
    'teeth_upper':         (LINEAR['model.tooth'],        0.32, 0.0, 1.00, 'OPAQUE'),
    'cementum_lower':      (LINEAR['model.cementum'],     0.79, 0.0, 1.00, 'OPAQUE'),
    'cementum_upper':      (LINEAR['model.cementum'],     0.78, 0.0, 1.00, 'OPAQUE'),
    'bone':                (LINEAR['model.bone'],         0.81, 0.0, 1.00, 'OPAQUE'),
    'bone_upper':          (LINEAR['model.bone'],         0.80, 0.0, 1.00, 'OPAQUE'),
    'lost-bone':           (LINEAR['model.lostBone'],     0.65, 0.0, 0.30, 'BLEND'),
    'lost_bone_upper':     (LINEAR['model.lostBone'],     0.64, 0.0, 0.30, 'BLEND'),
    'gum_lower':           (LINEAR['model.gum'],          0.56, 0.0, 1.00, 'OPAQUE'),
    'gum_upper':           (LINEAR['model.gum'],          0.55, 0.0, 1.00, 'OPAQUE'),
    'gum_inflamed_lower':  (LINEAR['model.gumInflamed'],  0.44, 0.0, 1.00, 'OPAQUE'),
    'gum_inflamed_upper':  (LINEAR['model.gumInflamed'],  0.43, 0.0, 1.00, 'OPAQUE'),
    'gum_margin_healthy_l':(LINEAR['model.gum'],          0.51, 0.0, 1.00, 'OPAQUE'),
    'gum_margin_healthy_u':(LINEAR['model.gum'],          0.50, 0.0, 1.00, 'OPAQUE'),
    'biofilm_lower':       (LINEAR['model.biofilm'],      0.84, 0.0, 1.00, 'OPAQUE'),
    'biofilm_upper':       (LINEAR['model.biofilm'],      0.83, 0.0, 1.00, 'OPAQUE'),
    'calculus_lower':      (LINEAR['model.calculus'],     0.87, 0.0, 1.00, 'OPAQUE'),
    'calculus_upper':      (LINEAR['model.calculus'],     0.86, 0.0, 1.00, 'OPAQUE'),
    'overhang_lower':      (LINEAR['model.amalgam'],      0.42, 0.72, 1.00, 'BLEND'),
    'overhang_upper':      (LINEAR['model.amalgam'],      0.41, 0.72, 1.00, 'BLEND'),
    'overhang_trap_lower': (LINEAR['model.calculus'],     0.89, 0.0, 1.00, 'BLEND'),
    'overhang_trap_upper': (LINEAR['model.calculus'],     0.88, 0.0, 1.00, 'BLEND'),
    'smoking_stain_lower': (LINEAR['model.tobaccoStain'], 0.85, 0.0, 0.90, 'BLEND'),
    'smoking_stain_upper': (LINEAR['model.tobaccoStain'], 0.84, 0.0, 0.90, 'BLEND'),
}

# Canonical glTF names (keep healthy margin under gum_inflamed_* so JS can peel & shift uniformly)
GLTF_NAME = {
    'gum_margin_healthy_l': 'gum_inflamed_lower',
    'gum_margin_healthy_u': 'gum_inflamed_upper',
    'biofilm_lower': 'calculus_lower',
    'biofilm_upper': 'calculus_upper',
}

STAGES = [
    {
        'id': 'healthy',
        'loss': {'default': 0.0},
        'missing': [],
        'gum_rec': 0.0,
        'gum_swell_z': 0.0,
        'gum_swell_r': 0.0,
        'pap_loss': 0.0,
        'inflamed': False,
        'plaque_only': False,
        'calc_thick': 0.0,
        'calc_drop': 0.0,
        'furc_dip': 0.0,
        'ridge_extra': 0.0,
        'defects': [],
        'moves': {},
    },
    {
        'id': 'gingivitis',
        'loss': {'default': 0.0},
        'missing': [],
        'gum_rec': 0.0,
        'gum_swell_z': 1.05,     # 3.5 mm pseudopocket via coronal oedema
        'gum_swell_r': 0.55,     # Rolled inflamed buccal/lingual margin
        'pap_loss': 0.0,
        'inflamed': True,
        'plaque_only': True,     # Thin pale biofilm rim instead of dark calculus
        'calc_thick': 0.28,
        'calc_drop': 0.9,
        'furc_dip': 0.0,
        'ridge_extra': 0.0,
        'defects': [],
        'moves': {},
    },
    {
        'id': 'stage-1',
        'loss': {'default': 0.11, '6': 0.13, '1': 0.12},
        'missing': [],
        'gum_rec': 0.25,
        'gum_swell_z': 0.45,
        'gum_swell_r': 0.32,
        'pap_loss': 0.55,
        'inflamed': True,
        'plaque_only': False,
        'calc_thick': 0.26,
        'calc_drop': 1.8,
        'furc_dip': 0.0,
        'ridge_extra': 0.0,
        'defects': [],
        'moves': {},
    },
    {
        'id': 'stage-2',
        'loss': {'default': 0.24, '6': 0.29, '7': 0.27, '1': 0.28},
        'missing': [],
        'gum_rec': 1.25,
        'gum_swell_z': 0.25,
        'gum_swell_r': 0.28,
        'pap_loss': 1.45,
        'inflamed': True,
        'plaque_only': False,
        'calc_thick': 0.34,
        'calc_drop': 3.2,
        'furc_dip': 0.6,
        'ridge_extra': 0.0,
        'defects': [],
        'moves': {},
    },
    {
        'id': 'stage-3',
        'loss': {'default': 0.39, '6': 0.46, '7': 0.44, '1': 0.45, '2': 0.42},
        'missing': [26, 36],     # 26 teeth remaining (<=4 periodontal loss)
        'gum_rec': 2.55,
        'gum_swell_z': 0.15,
        'gum_swell_r': 0.22,
        'pap_loss': 2.35,
        'inflamed': True,
        'plaque_only': False,
        'calc_thick': 0.42,
        'calc_drop': 4.8,
        'furc_dip': 2.0,         # Class II molar furcation concavities/openings
        'ridge_extra': 2.6,
        'defects': [
            {'tooth': 46, 'toward': 45, 'extra': 3.8, 'radius': 2.2},  # directly beneath 45 overhang
            {'tooth': 33, 'toward': 34, 'extra': 3.4, 'radius': 1.9},
            {'tooth': 16, 'toward': 15, 'extra': 3.6, 'radius': 2.2},  # beneath 15 overhang
        ],
        'moves': {
            11: {'flare_deg': 2.5, 'lat': -0.4, 'ant': 0.2, 'dz': 0.0},
            21: {'flare_deg': 2.5, 'lat':  0.4, 'ant': 0.2, 'dz': 0.0},
        },
    },
    {
        'id': 'stage-4',
        'loss': {'default': 0.56, '6': 0.64, '7': 0.66, '1': 0.63, '2': 0.60, '5': 0.58},
        'missing': [16, 26, 27, 36, 37, 46],  # 22 teeth remaining (6 lost, <10 opposing pairs)
        'gum_rec': 3.85,
        'gum_swell_z': 0.10,
        'gum_swell_r': 0.18,
        'pap_loss': 3.20,
        'inflamed': True,
        'plaque_only': False,
        'calc_thick': 0.48,
        'calc_drop': 6.3,
        'furc_dip': 3.9,         # Class III through-and-through furcation tunnels (47, 17)
        'ridge_extra': 4.0,
        'defects': [
            {'tooth': 45, 'toward': 44, 'extra': 3.8, 'radius': 2.0},
            {'tooth': 33, 'toward': 32, 'extra': 3.5, 'radius': 1.9},
            {'tooth': 11, 'toward': 21, 'extra': 3.4, 'radius': 2.1},
            {'tooth': 21, 'toward': 11, 'extra': 3.4, 'radius': 2.1},
        ],
        'moves': {
            11: {'flare_deg': 13.0, 'lat': -1.05, 'ant': 1.05, 'dz': -0.4},
            21: {'flare_deg': 13.0, 'lat':  1.05, 'ant': 1.05, 'dz': -0.4},
            12: {'flare_deg':  9.0, 'lat': -1.65, 'ant': 0.65, 'dz': -0.2},
            22: {'flare_deg':  9.0, 'lat':  1.65, 'ant': 0.65, 'dz': -0.2},
            47: {'mesial_tip_deg': 15.0, 'toward': 45},
            17: {'flare_deg': 0.0, 'lat': 0.0, 'ant': 0.0, 'dz': -1.5},  # mild supra-eruption
        },
    },
]


# ------------------------------------------------------------------ Geometry helpers
def split_along(m, f):
    """Cut triangles smoothly along vertex scalar field f = 0 (from tools/endo/build.py)."""
    V, F = m.vertices, m.faces
    s = f >= 0
    cross = np.nonzero(s[F].any(1) & ~s[F].all(1))[0]
    if len(cross) == 0:
        return m, np.arange(len(F))
    newv, cache = [], {}

    def pt(a, b):
        k = (a, b) if a < b else (b, a)
        if k not in cache:
            t = float(f[a] / (f[a] - f[b])) if abs(f[a] - f[b]) > 1e-12 else 0.5
            t = max(0.0, min(1.0, t))
            cache[k] = len(V) + len(newv)
            newv.append(V[a] + (V[b] - V[a]) * t)
        return cache[k]

    tris, parents = [], []
    for fi in cross:
        a, b, c = F[fi]
        if s[b] != s[a] and s[b] != s[c]:
            a, b, c = b, c, a
        elif s[c] != s[a] and s[c] != s[b]:
            a, b, c = c, a, b
        ab, ac = pt(a, b), pt(a, c)
        tris.extend([(a, ab, ac), (ab, b, c), (ab, c, ac)])
        parents.extend([fi, fi, fi])
    keep = np.ones(len(F), bool)
    keep[cross] = False
    kept_idx = np.nonzero(keep)[0]
    V2 = np.vstack([V, np.array(newv)])
    F2 = np.vstack([F[keep], np.array(tris, dtype=F.dtype)])
    P2 = np.concatenate([kept_idx, np.array(parents, dtype=int)])
    return trimesh.Trimesh(V2, F2, process=False), P2


def clean_smooth_mesh(m, smooth_it=6):
    m = m.copy()
    m.merge_vertices()
    trimesh.repair.fill_holes(m)
    trimesh.repair.fix_normals(m)
    if smooth_it > 0:
        v0 = m.vertices.copy()
        trimesh.smoothing.filter_taubin(m, lamb=0.5, nu=-0.53, iterations=smooth_it)
        far = np.linalg.norm(m.vertices - v0, axis=1) > 0.6
        if far.any():
            m.vertices[far] = v0[far]
    trimesh.repair.fix_normals(m)
    return m


def vertex_normals(m):
    V, F = m.vertices, m.faces
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    acc = np.zeros_like(V)
    for k in range(3):
        np.add.at(acc, F[:, k], fn)
    return acc / np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)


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

    def sdf_from_mask(self, mask, blur=0.9):
        out = ndimage.distance_transform_edt(~mask) - 0.5
        inn = ndimage.distance_transform_edt(mask) - 0.5
        d = np.where(mask, -inn, out).astype(np.float32) * self.pitch
        if blur > 0:
            d = ndimage.gaussian_filter(d, blur).astype(np.float32)
        return d

    def voxelize_solid(self, mesh, close_iters=1, fill_z_top=False):
        m = mesh.copy()
        trimesh.repair.fill_holes(m)
        tv = m.voxelized(self.pitch)
        iters = max(close_iters, 1)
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

    def mesh_sdf(self, sdf, target_faces=55000, smooth_it=6):
        if sdf.min() >= 0.0:
            return None
        pad = np.pad(sdf, 1, constant_values=float(max(1.0, sdf.max())))
        v, f, _, _ = measure.marching_cubes(pad, 0.0, spacing=(self.pitch,) * 3)
        v = v - self.pitch + self.origin
        if target_faces and len(f) > target_faces:
            v, f = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), 1.0 - target_faces / len(f))
        m = trimesh.Trimesh(v, f, process=True)
        if m.volume < 0:
            m.invert()
        if smooth_it > 0:
            v0 = m.vertices.copy()
            trimesh.smoothing.filter_taubin(m, lamb=0.5, nu=-0.53, iterations=smooth_it)
            far = np.linalg.norm(m.vertices - v0, axis=1) > 1.2
            if far.any():
                m.vertices[far] = v0[far]
        comps = [c for c in m.split(only_watertight=False) if len(c.faces) >= 40 and abs(c.volume) > 0.25]
        if not comps:
            return None
        m = trimesh.util.concatenate(comps) if len(comps) > 1 else comps[0]
        trimesh.repair.fix_normals(m)
        return m


# ------------------------------------------------------------------ Arch curve & CEJ helpers
def build_arch_info(teeth_dict, fdi_order, is_upper):
    """Arch polyline, outward buccal/labial normal & tangent per tooth."""
    pts = np.array([teeth_dict[k]['c_cej'][:2] for k in fdi_order])
    info = {}
    mid_xy = np.array([0.0, -148.0])
    for i, k in enumerate(fdi_order):
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(len(pts) - 1, i + 1)]
        t_vec = p_next - p_prev
        t_vec /= max(np.linalg.norm(t_vec), 1e-6)
        n_vec = np.array([-t_vec[1], t_vec[0]])
        out_dir = pts[i] - mid_xy
        if n_vec @ out_dir < 0:
            n_vec = -n_vec
        d_num = k % 10
        wheel = WHEELER_UPPER[d_num] if is_upper else WHEELER_LOWER[d_num]
        info[k] = {'md': t_vec, 'buccal': n_vec, 'wheel': wheel}
    return pts, info


def tooth_cej_field(verts, info_entry, c_cej, z_cej, is_upper, half_md):
    """Signed distance from curved CEJ (+ means crown direction, - means root direction)."""
    s = np.clip(np.abs((verts[:, :2] - c_cej[:2]) @ info_entry['md']) / max(half_md, 1.5), 0.0, 1.0)
    curve = info_entry['wheel'][2] * (s ** 2)
    # CEJ curves coronally (toward occlusal plane) on mesial/distal faces:
    # lower crown is +z, upper crown is -z.
    if is_upper:
        cej_local = z_cej - curve
        return cej_local - verts[:, 2]  # >0 on crown (below CEJ)
    else:
        cej_local = z_cej + curve
        return verts[:, 2] - cej_local  # >0 on crown (above CEJ)


def rigid_transform(fdi, tooth_data, info_entry, move, is_upper, teeth_all):
    """Return strict rigid 4x4 matrix (det(R) = +1, uniform scale = 1.0)."""
    R = np.eye(3)
    pivot = tooth_data['c_res'].copy()
    t_shift = np.zeros(3)
    if move:
        if 'flare_deg' in move and move['flare_deg'] != 0.0:
            # Rotate crown outward (buccal/labial) around centre of resistance
            axis_2d = info_entry['md']
            axis = np.array([axis_2d[0], axis_2d[1], 0.0])
            # Cross test so +flare moves crown tip toward buccal/labial (+n)
            crown_vec = np.array([0.0, 0.0, -1.0 if is_upper else 1.0])
            test = np.cross(axis, crown_vec)
            sgn = 1.0 if test[:2] @ info_entry['buccal'] > 0 else -1.0
            R = Rotation.from_rotvec(sgn * np.radians(move['flare_deg']) * axis).as_matrix()
        if 'mesial_tip_deg' in move:
            nb = teeth_all[move['toward']]['c_cej'][:2]
            dir_mes = nb - tooth_data['c_cej'][:2]
            dir_mes /= np.linalg.norm(dir_mes)
            crown_vec = np.array([0.0, 0.0, -1.0 if is_upper else 1.0])
            axis = np.cross(crown_vec, np.array([dir_mes[0], dir_mes[1], 0.0]))
            axis /= np.linalg.norm(axis)
            R = Rotation.from_rotvec(np.radians(move['mesial_tip_deg']) * axis).as_matrix()
        t_shift[0] += move.get('lat', 0.0)
        t_shift[1] -= move.get('ant', 0.0)  # BP3D -Y is anterior!
        t_shift[2] += move.get('dz', 0.0)
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = pivot - R @ pivot + t_shift
    # Guarantee pure SO(3)
    ortho_err = float(np.max(np.abs(R.T @ R - np.eye(3))))
    det = float(np.linalg.det(R))
    assert ortho_err < 1e-6 and abs(det - 1.0) < 1e-6, (fdi, ortho_err, det)
    return T, ortho_err, det


def apply_rigid(mesh, T):
    out = mesh.copy()
    out.apply_transform(T)
    return out


# ------------------------------------------------------------------ GLB Writer (BP3D -> glTF Y-up metres)
class GlbWriter:
    def __init__(self, center_bp):
        self.center = np.asarray(center_bp, dtype=np.float64)
        self.bin = bytearray()
        self.j = {
            'asset': {'version': '2.0', 'generator': 'Vivatheca tools/periodontitis/build_arch.py'},
            'scene': 0,
            'scenes': [{'nodes': []}],
            'nodes': [],
            'meshes': [],
            'materials': [],
            'accessors': [],
            'bufferViews': [],
            'buffers': [],
        }
        self.mat_idx = {}

    def to_gltf_pos(self, pts_bp):
        p = (np.asarray(pts_bp, dtype=np.float64) - self.center) * 0.001
        return np.ascontiguousarray(np.stack([p[:, 0], p[:, 2], -p[:, 1]], axis=-1), dtype=np.float32)

    def to_gltf_dir(self, nrm_bp):
        n = np.asarray(nrm_bp, dtype=np.float32)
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
            'count': len(arr),
            'type': kind,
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
        pos = self.to_gltf_pos(mesh.vertices)
        nrm = self.to_gltf_dir(custom_normals if custom_normals is not None else vertex_normals(mesh))
        idx = np.ascontiguousarray(mesh.faces.ravel(), dtype=np.uint32)
        prim = {
            'attributes': {
                'POSITION': self._acc(pos, 'VEC3', 34962, minmax=True),
                'NORMAL': self._acc(nrm, 'VEC3', 34962),
            },
            'indices': self._acc(idx, 'SCALAR', 34963),
            'material': self.get_mat(mat_key),
        }
        self.j['meshes'].append({'name': node_name, 'primitives': [prim]})
        self.j['nodes'].append({'name': node_name, 'mesh': len(self.j['meshes']) - 1})
        self.j['scenes'][0]['nodes'].append(len(self.j['nodes']) - 1)

    def save(self, path):
        self.j['buffers'] = [{'byteLength': len(self.bin)}]
        jb = json.dumps(self.j, separators=(',', ':')).encode('utf-8')
        while len(jb) % 4:
            jb += b' '
        while len(self.bin) % 4:
            self.bin.append(0)
        total = 12 + 8 + len(jb) + 8 + len(self.bin)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, total))
            f.write(struct.pack('<II', len(jb), 0x4E4F534A) + jb)
            f.write(struct.pack('<II', len(self.bin), 0x004E4942) + self.bin)


# ------------------------------------------------------------------ Risk-factor procedural builders
def build_overhang_restoration(tooth_mesh, tooth_info, c_cej, z_cej, is_upper, toward_xy):
    """Defective large Class II DO amalgam on 45/15 with a 0.85 mm cervical overhang & trapped plaque wedge."""
    dir_d = toward_xy - c_cej[:2]
    dir_d /= np.linalg.norm(dir_d)
    dir_b = tooth_info['buccal']
    sgn_occ = -1.0 if is_upper else 1.0  # direction toward occlusal plane

    V = tooth_mesh.vertices
    dist_d = (V[:, :2] - c_cej[:2]) @ dir_d
    dist_b = (V[:, :2] - c_cej[:2]) @ dir_b
    rel_z = (V[:, 2] - z_cej) * sgn_occ  # >0 on crown

    # Occlusal-distal region of crown for weathered amalgam shell
    crown_top = float(rel_z.max())
    d_max = float(dist_d.max())
    is_fill = (rel_z > 0.35) & (
        ((dist_d > d_max * 0.25) & (np.abs(dist_b) < 2.9)) |
        ((rel_z > crown_top - 2.3) & (dist_d > -1.4) & (np.abs(dist_b) < 2.2))
    )
    # Offset outward 0.06 mm for crisp non-z-fighting shell
    nrm = vertex_normals(tooth_mesh)
    am_faces = np.nonzero(is_fill[tooth_mesh.faces].all(1))[0]
    parts = []
    if len(am_faces):
        sub = tooth_mesh.submesh([am_faces], append=True)
        sub.vertices = sub.vertices + vertex_normals(sub) * 0.07
        parts.append(sub)

    # Distinct protruding cervical overhang ledge jutting distally toward neighbouring root
    ledge_center = np.array([
        c_cej[0] + dir_d[0] * (d_max + OVERHANG_LEDGE_MM * 0.42),
        c_cej[1] + dir_d[1] * (d_max + OVERHANG_LEDGE_MM * 0.42),
        z_cej + sgn_occ * 1.15,
    ])
    ledge = trimesh.creation.box(extents=[OVERHANG_LEDGE_MM + 1.05, 4.4, 1.55])
    # Orient box to distal/buccal/occlusal frame
    R_box = np.eye(4)
    R_box[:2, 0] = dir_d
    R_box[:2, 1] = dir_b
    R_box[2, 2] = sgn_occ
    R_box[:3, 3] = ledge_center
    ledge.apply_transform(R_box)
    trimesh.smoothing.filter_taubin(ledge, iterations=2)
    parts.append(ledge)
    overhang_mesh = trimesh.util.concatenate(parts)

    # Trapped plaque/calculus wedge sitting directly underneath the cervical overhang ledge
    trap_center = ledge_center + np.array([dir_d[0] * (-0.15), dir_d[1] * (-0.15), -sgn_occ * 1.35])
    trap = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
    trap.vertices *= np.array([0.85, 1.9, 0.95])
    trap.apply_transform(np.vstack([np.hstack([R_box[:3, :3], trap_center[:, None]]), [0, 0, 0, 1]]))
    # Slight deterministic surface roughness
    t_seed = trap.vertices[:, 0] * 3.1 + trap.vertices[:, 1] * 2.7
    trap.vertices += vertex_normals(trap) * (0.12 * np.sin(t_seed)[:, None])
    return overhang_mesh, trap


def _stain_field(V, info, td, is_ant, sgn_occ):
    c_cej, z_cej = td['c_cej'], td['z_cej']
    rel_occ = (V[:, 2] - z_cej) * sgn_occ
    lingual_dot = -((V[:, :2] - c_cej[:2]) @ info['buccal'])
    md_abs = np.abs((V[:, :2] - c_cej[:2]) @ info['md'])
    wave = 0.35 * np.sin(V[:, 0] * 1.4 + V[:, 1] * 1.3)
    h_top = (3.6 if is_ant else 1.5) + wave
    h_bot = -2.8
    z_band = np.minimum(rel_occ - h_bot, h_top - rel_occ)
    ling_bias = (lingual_dot + 0.10) if is_ant else np.maximum(lingual_dot - 0.35, md_abs - 2.3)
    return np.minimum(z_band, ling_bias)


def build_smoking_stain(teeth_meshes, teeth_info, teeth_data, is_upper):
    """Conformal dark extrinsic tobacco/tar staining concentrated on lingual/palatal cervical enamel & roots."""
    chunks = []
    sgn_occ = -1.0 if is_upper else 1.0
    for fdi, tm in teeth_meshes.items():
        d_num = fdi % 10
        info = teeth_info[fdi]
        td = teeth_data[fdi]
        is_ant = d_num <= 3
        sf = _stain_field(tm.vertices, info, td, is_ant, sgn_occ)
        if sf.max() <= 0.05 or sf.min() >= -0.05:
            continue
        sm, _ = split_along(tm, sf)
        sf_sm = _stain_field(sm.vertices, info, td, is_ant, sgn_occ)
        fi = np.nonzero(sf_sm[sm.faces].mean(1) >= 0.0)[0]
        if len(fi) < 6:
            continue
        sub = sm.submesh([fi], append=True)
        # Push slightly outward along tooth vertex normals so zero z-fighting
        sub.vertices = sub.vertices + vertex_normals(sub) * 0.045
        chunks.append(sub)
    return trimesh.util.concatenate(chunks) if chunks else None


# ------------------------------------------------------------------ Per-jaw stage geometry builder
def build_jaw_stage(jaw_name, is_upper, stage, B_raw, B_healthy_sdf, G, teeth_raw, teeth_data, arch_info, fdi_order, root_masks_map, tooth_masks_map):
    """Build posed teeth, sculpted bone, lost-bone ghost, multi-zone gingiva, calculus, overhang, and tar stains."""
    sgn_occ = -1.0 if is_upper else 1.0  # lower crown +z, upper crown -z
    missing = set(stage['missing'])
    present = [k for k in fdi_order if k not in missing]

    # 1. Pose teeth rigidly (6-DOF SO(3), uniform scale 1.0)
    posed_teeth = {}
    posed_cejs = {}
    posed_data = {}
    transforms_log = {}
    for k in present:
        mv = stage['moves'].get(k)
        T, ortho_err, det = rigid_transform(k, teeth_data[k], arch_info[k], mv, is_upper, teeth_data)
        tm = apply_rigid(teeth_raw[k], T)
        posed_teeth[k] = tm
        c_new = (T[:3, :3] @ teeth_data[k]['c_cej']) + T[:3, 3]
        posed_cejs[k] = c_new
        posed_data[k] = {
            'c_cej': c_new,
            'z_cej': float(c_new[2]),
            'c_res': (T[:3, :3] @ teeth_data[k]['c_res']) + T[:3, 3],
            'root_h': teeth_data[k]['root_h'],
            'half_md': teeth_data[k]['half_md'],
        }
        transforms_log[str(k)] = {'ortho_err': ortho_err, 'det': det, 'moved': bool(mv)}

    # 2. Split each posed tooth cleanly along curved Wheeler CEJ into enamel crown + cementum root
    crown_parts, root_parts = [], []
    for k in present:
        tm = posed_teeth[k]
        pd = posed_data[k]
        cej_f = tooth_cej_field(tm.vertices, arch_info[k], pd['c_cej'], pd['z_cej'], is_upper, pd['half_md'])
        sm, parents = split_along(tm, cej_f)
        cej_s = tooth_cej_field(sm.vertices, arch_info[k], pd['c_cej'], pd['z_cej'], is_upper, pd['half_md'])
        face_val = cej_s[sm.faces].mean(1)
        c_idx = np.nonzero(face_val >= 0)[0]
        r_idx = np.nonzero(face_val < 0)[0]
        if len(c_idx):
            crown_parts.append(sm.submesh([c_idx], append=True))
        if len(r_idx):
            root_parts.append(sm.submesh([r_idx], append=True))
    enamel_mesh = trimesh.util.concatenate(crown_parts)
    cementum_mesh = trimesh.util.concatenate(root_parts)

    # 3. Smooth Gaussian kernel interpolation for crest_xy, gum_xy, and stage-independent mgj_xy
    XX, YY = np.meshgrid(G.xs, G.ys, indexing='ij')
    w_sum = np.full(XX.shape, 1e-8, dtype=np.float32)
    crest_num = np.zeros(XX.shape, dtype=np.float32)
    gum_num = np.zeros(XX.shape, dtype=np.float32)
    gum_base_num = np.zeros(XX.shape, dtype=np.float32)

    for k in fdi_order:
        d_num = str(k % 10)
        is_miss = k in missing
        c_use = teeth_data[k]['c_cej'] if is_miss else posed_data[k]['c_cej']
        z_cej = teeth_data[k]['z_cej'] if is_miss else posed_data[k]['z_cej']
        root_h = teeth_data[k]['root_h']
        loss_f = stage['loss'].get(d_num, stage['loss']['default'])
        drop_mm = HEALTHY_CREST_GAP + loss_f * max(root_h - HEALTHY_CREST_GAP, 4.0)
        if is_miss:
            drop_mm += stage['ridge_extra']
        z_crest = z_cej - sgn_occ * drop_mm
        rec = stage['gum_rec'] + (stage['ridge_extra'] * 0.7 if is_miss else 0.0)
        z_gum = z_cej + sgn_occ * (GUM_MARGIN_ABOVE_CEJ + stage['gum_swell_z'] - rec)
        z_gum_healthy = z_cej + sgn_occ * GUM_MARGIN_ABOVE_CEJ

        d2 = (XX - c_use[0]) ** 2 + (YY - c_use[1]) ** 2
        wk = np.exp(-d2 / (4.5 ** 2)).astype(np.float32)
        w_sum += wk
        crest_num += wk * z_crest
        gum_num += wk * z_gum
        gum_base_num += wk * z_gum_healthy

    crest_xy = ndimage.gaussian_filter(crest_num / w_sum, 1.1 / G.pitch)
    gum_xy = ndimage.gaussian_filter(gum_num / w_sum, 0.9 / G.pitch)
    mgj_xy = ndimage.gaussian_filter(gum_base_num / w_sum, 4.5 / G.pitch) - sgn_occ * 8.8
    if is_upper:
        is_palate = (YY > -168.0) & (np.abs(XX) < 19.0)
        mgj_xy = np.where(is_palate, mgj_xy + 4.0, mgj_xy)
    # Preserve posterior mandibular ramus / maxillary tuberosity behind 2nd molars only (YY > -131.5)
    post_ramp = 0.45 * np.maximum(YY - (-131.5), 0.0) ** 2
    crest_xy = (crest_xy - post_ramp) if is_upper else (crest_xy + post_ramp)

    # Interdental CEJ scalloping on bone crest + pyramidal papillae on gingiva (shrinking -> black triangles!)
    for i in range(len(fdi_order) - 1):
        k1, k2 = fdi_order[i], fdi_order[i + 1]
        if k1 in missing or k2 in missing:
            continue
        p1 = posed_data[k1]['c_cej'][:2]
        p2 = posed_data[k2]['c_cej'][:2]
        mid = 0.5 * (p1 + p2)
        g2 = np.exp(-((XX - mid[0]) ** 2 + (YY - mid[1]) ** 2) / (1.85 ** 2))
        bone_bump = 0.5 * (arch_info[k1]['wheel'][2] + arch_info[k2]['wheel'][2]) * 0.65 * (1.0 - min(stage['loss']['default'] * 1.4, 0.9))
        pap_bump = max(0.0, 2.35 - stage['pap_loss'])
        crest_xy += sgn_occ * bone_bump * g2
        gum_xy += sgn_occ * pap_bump * g2

    # Localised vertical angular infrabony craters (Stage III & IV)
    for df in stage['defects']:
        tk = df['tooth']
        if tk not in posed_data:
            continue
        nb_k = df['toward']
        c1 = posed_data[tk]['c_cej'][:2]
        c2 = posed_data[nb_k]['c_cej'][:2] if nb_k in posed_data else teeth_data[nb_k]['c_cej'][:2]
        u = c2 - c1
        u /= max(np.linalg.norm(u), 1e-6)
        p = c1 + u * (posed_data[tk]['half_md'] * 0.85)
        g_cr = np.exp(-((XX - p[0]) ** 2 + (YY - p[1]) ** 2) / (df['radius'] ** 2))
        crest_xy -= sgn_occ * df['extra'] * g_cr

    # Molar furcation dip / Class II concavity / Class III tunnel
    if stage['furc_dip'] > 0:
        for k in present:
            if k % 10 in (6, 7):
                c = posed_data[k]['c_cej'][:2]
                g_f = np.exp(-((XX - c[0]) ** 2 + (YY - c[1]) ** 2) / (2.5 ** 2))
                crest_xy -= sgn_occ * stage['furc_dip'] * g_f

    # 4. Build union tooth SDF in this stage (use precomputed masks when unmoved, re-voxelize moved teeth)
    union_tooth_mask = np.zeros(G.shape, bool)
    for k in present:
        if stage['moves'].get(k):
            union_tooth_mask |= G.voxelize_solid(posed_teeth[k], close_iters=1)
        else:
            union_tooth_mask |= tooth_masks_map[k]
    T_sdf = G.sdf_from_mask(union_tooth_mask, blur=0.6)

    # 5. Alveolar Bone SDF for this stage (healthy base clipped cleanly by crest_xy, keeping jaw base intact)
    if is_upper:
        cut_plane = crest_xy[:, :, None] - G.Z
        bone_sdf = np.maximum(B_raw, cut_plane)
    else:
        cut_plane = G.Z - crest_xy[:, :, None]
        bone_sdf = np.maximum(B_raw, cut_plane)

    # Slight socket carving so exposed roots read crisply against bone plates
    bone_sdf = np.maximum(bone_sdf, -T_sdf - 0.08)
    bone_mesh = G.mesh_sdf(bone_sdf, target_faces=48000, smooth_it=4)

    # 6. Lost-bone ghost shell (healthy bone volume that disappeared in this stage)
    lost_bone_mesh = None
    if stage['id'] not in ('healthy', 'gingivitis'):
        lost_sdf = np.maximum.reduce([B_healthy_sdf, -bone_sdf + 0.04, -T_sdf - 0.02])
        lost_bone_mesh = G.mesh_sdf(lost_sdf, target_faces=28000, smooth_it=2)

    # 7. Tear-proof multi-zone gingiva anchored strictly to bone_sdf + sub-margin tooth necks
    coronal_dist = (gum_xy[:, :, None] - G.Z) if not is_upper else (G.Z - gum_xy[:, :, None])  # >0 apical to gum_xy
    sub_margin_teeth = np.maximum(T_sdf, -coronal_dist)
    gum_core = np.minimum(bone_sdf, sub_margin_teeth)
    swell = stage['gum_swell_r'] * np.clip(1.0 - np.abs(coronal_dist) / 2.6, 0.0, 1.0)
    taper_amt = 0.0 if stage['gum_swell_r'] > 0.4 else (0.42 * np.clip(1.0 - np.maximum(coronal_dist, 0.0) / 1.4, 0.0, 1.0))
    gum_outer = gum_core - (1.28 + swell - taper_amt)  # >= 0.86 mm at margin (~2.5 voxels), never tears!
    if is_upper:
        z_clip = np.maximum(gum_xy[:, :, None] - G.Z, G.Z - mgj_xy[:, :, None])
    else:
        z_clip = np.maximum(G.Z - gum_xy[:, :, None], mgj_xy[:, :, None] - G.Z)
    gum_sdf = np.maximum(
        np.maximum(np.maximum(gum_outer, z_clip), np.maximum(-bone_sdf + 0.35, -T_sdf - 0.02)),
        G.Y - (POSTERIOR_CROP_Y - 1.2),
    )
    gum_mesh_full = G.mesh_sdf(gum_sdf, target_faces=45000, smooth_it=5)

    gum_attached_mesh = None
    gum_margin_mesh = None
    if gum_mesh_full is not None:
        vi = np.clip(np.round((gum_mesh_full.vertices[:, 0] - G.xs[0]) / G.pitch).astype(int), 0, G.shape[0] - 1)
        vj = np.clip(np.round((gum_mesh_full.vertices[:, 1] - G.ys[0]) / G.pitch).astype(int), 0, G.shape[1] - 1)
        gm_v = gum_xy[vi, vj]
        collar_field = ((gum_mesh_full.vertices[:, 2] - (gm_v - sgn_occ * GUM_COLLAR_HEIGHT)) * sgn_occ)
        gm_split, _ = split_along(gum_mesh_full, collar_field)
        vi2 = np.clip(np.round((gm_split.vertices[:, 0] - G.xs[0]) / G.pitch).astype(int), 0, G.shape[0] - 1)
        vj2 = np.clip(np.round((gm_split.vertices[:, 1] - G.ys[0]) / G.pitch).astype(int), 0, G.shape[1] - 1)
        cf2 = ((gm_split.vertices[:, 2] - (gum_xy[vi2, vj2] - sgn_occ * GUM_COLLAR_HEIGHT)) * sgn_occ)
        fval = cf2[gm_split.faces].mean(1)
        fi_m = np.nonzero(fval >= 0)[0]
        fi_a = np.nonzero(fval < 0)[0]
        if len(fi_m):
            gum_margin_mesh = gm_split.submesh([fi_m], append=True)
        if len(fi_a):
            gum_attached_mesh = gm_split.submesh([fi_a], append=True)

    # 8. Organic nodular biofilm / subgingival calculus ledges (never blocky uniform boots)
    calc_mesh = None
    if stage['calc_thick'] > 0.0:
        eff_drop = 0.35 if stage['plaque_only'] else min(stage['calc_drop'], 2.5)
        c_top = gum_xy + sgn_occ * (0.65 if stage['plaque_only'] else 0.45)
        c_bot = gum_xy - sgn_occ * eff_drop
        if is_upper:
            c_z = np.maximum(c_top[:, :, None] - G.Z, G.Z - c_bot[:, :, None])
        else:
            c_z = np.maximum(G.Z - c_top[:, :, None], c_bot[:, :, None] - G.Z)
        n_calc = (
            0.11 * np.sin(G.X * 1.6 + G.Y * 1.8) * np.cos(G.Z * 2.2 - G.X * 1.1) +
            0.08 * np.sin(G.X * 3.3 - G.Y * 2.9 + G.Z * 2.5)
        )
        base_t = 0.24 if stage['plaque_only'] else min(stage['calc_thick'], 0.32)
        calc_sdf = np.maximum.reduce([T_sdf - (base_t + n_calc), -T_sdf - 0.02, c_z])
        calc_mesh = G.mesh_sdf(calc_sdf, target_faces=18000, smooth_it=2)

    # 9. Local Risk Factor: Defective Large Class II DO Amalgam Overhang + Trapped Plaque on 45 / 15
    overhang_mesh, overhang_trap_mesh = None, None
    rest_fdi = 15 if is_upper else 45
    nb_fdi = 16 if is_upper else 46
    if rest_fdi in posed_teeth:
        toward = teeth_data[nb_fdi]['c_cej'][:2]
        overhang_mesh, overhang_trap_mesh = build_overhang_restoration(
            posed_teeth[rest_fdi], arch_info[rest_fdi],
            posed_data[rest_fdi]['c_cej'], posed_data[rest_fdi]['z_cej'],
            is_upper, toward,
        )

    # 10. Specific Risk Factor: Extrinsic Smoking Tar/Nicotine Staining
    stain_mesh = build_smoking_stain(posed_teeth, arch_info, posed_data, is_upper)

    return {
        'teeth': enamel_mesh,
        'cementum': cementum_mesh,
        'bone': bone_mesh,
        'lost_bone': lost_bone_mesh,
        'gum_attached': gum_attached_mesh,
        'gum_margin': gum_margin_mesh,
        'calculus': calc_mesh,
        'overhang': overhang_mesh,
        'overhang_trap': overhang_trap_mesh,
        'smoking_stain': stain_mesh,
        'teeth_count': len(present),
        'transforms': transforms_log,
    }


def main():
    if len(sys.argv) < 3:
        print('Usage: python3 -I build_arch.py <bp3d_obj_dir> <out_dir>')
        sys.exit(2)
    t0 = time.time()
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)

    # Load all 28 teeth cleanly
    teeth_raw = {}
    teeth_data = {}
    for fj, fdi in FDI_MAP.items():
        m = clean_smooth_mesh(trimesh.load(os.path.join(src, f'{fj}.obj'), force='mesh', process=True), smooth_it=3)
        teeth_raw[fdi] = m
        is_up = fdi < 30
        d_num = fdi % 10
        wheel = WHEELER_UPPER[d_num] if is_up else WHEELER_LOWER[d_num]
        z_min, z_max = float(m.bounds[0, 2]), float(m.bounds[1, 2])
        L = z_max - z_min
        crown_h_scaled = wheel[0] * L / (wheel[0] + wheel[1])
        root_h_scaled = L - crown_h_scaled
        z_cej = (z_min + crown_h_scaled) if is_up else (z_max - crown_h_scaled)
        band = m.vertices[np.abs(m.vertices[:, 2] - z_cej) < 1.2]
        c_cej = band.mean(0) if len(band) else m.centroid.copy()
        c_cej[2] = z_cej
        # Centre of resistance (~40% down root from CEJ)
        c_res = c_cej.copy()
        c_res[2] = z_cej + (0.40 * root_h_scaled if is_up else -0.40 * root_h_scaled)
        teeth_data[fdi] = {
            'c_cej': c_cej, 'z_cej': float(z_cej), 'c_res': c_res,
            'root_h': float(root_h_scaled), 'half_md': float(max(m.extents[0], m.extents[1]) * 0.45),
        }

    # Build arch orientation frames
    _, info_lower = build_arch_info(teeth_data, LOWER_FDI, is_upper=False)
    _, info_upper = build_arch_info(teeth_data, UPPER_FDI, is_upper=True)
    for k in LOWER_FDI:
        teeth_data[k]['half_md'] = float(np.ptp((teeth_raw[k].vertices[:, :2] - teeth_data[k]['c_cej'][:2]) @ info_lower[k]['md']) * 0.5)
    for k in UPPER_FDI:
        teeth_data[k]['half_md'] = float(np.ptp((teeth_raw[k].vertices[:, :2] - teeth_data[k]['c_cej'][:2]) @ info_upper[k]['md']) * 0.5)

    # Load and crop jaw bones cleanly (study-cast dentoalveolar framing)
    mand_mesh = trimesh.load(os.path.join(src, 'FJ3289.obj'), force='mesh', process=True)
    max_parts = [trimesh.load(os.path.join(src, f'{fj}.obj'), force='mesh', process=True) for fj in ['FJ3269', 'FJ3375', 'FJ3273', 'FJ3379']]
    max_mesh = trimesh.util.concatenate(max_parts)

    # Grids covering lower & upper arches tightly
    G_low = Grid(lo=[-39.0, -182.0, 1419.5], hi=[39.0, POSTERIOR_CROP_Y + 3.0, 1463.0], pitch=PITCH)
    G_up = Grid(lo=[-39.0, -186.0, 1449.0], hi=[39.0, POSTERIOR_CROP_Y + 3.0, UPPER_CROP_Z + 3.0], pitch=PITCH)

    print(f'Voxelising mandible {G_low.shape} and maxilla {G_up.shape} at {PITCH} mm...')
    mand_mask = G_low.voxelize_solid(mand_mesh, close_iters=2)
    mand_mask[:, G_low.ys > POSTERIOR_CROP_Y, :] = False
    max_mask = G_up.voxelize_solid(max_mesh, close_iters=2, fill_z_top=True)
    max_mask[:, G_up.ys > POSTERIOR_CROP_Y, :] = False
    max_mask[:, :, G_up.zs > UPPER_CROP_Z] = False

    # Pre-voxelize unmoved teeth for fast stage assembly
    print('Pre-voxelising 28 teeth...')
    low_t_masks = {k: G_low.voxelize_solid(teeth_raw[k], close_iters=1) for k in LOWER_FDI}
    up_t_masks = {k: G_up.voxelize_solid(teeth_raw[k], close_iters=1) for k in UPPER_FDI}

    # Ensure solid healthy jaw bone around roots up to alveolar crest baseline (no thin fenestrations from BP3D holes)
    mand_full_mask = mand_mask.copy()
    max_full_mask = max_mask.copy()
    for k in LOWER_FDI:
        mand_full_mask |= low_t_masks[k]
    for k in UPPER_FDI:
        max_full_mask |= up_t_masks[k]
    # Add 1.0 mm alveolar cortical plate around roots so healthy bone wraps cleanly up to crest
    B_low_raw = ndimage.gaussian_filter(G_low.sdf_from_mask(mand_full_mask, blur=0.8), 0.7)
    B_up_raw = ndimage.gaussian_filter(G_up.sdf_from_mask(max_full_mask, blur=0.8), 0.7)
    # Trim the top of raw bone below tooth crowns (~0.8 mm below CEJ handled inside crest cut!)

    # Occlusal center in BP3D frame
    occl_center = np.array([
        np.mean([teeth_data[k]['c_cej'][0] for k in LOWER_FDI + UPPER_FDI]),
        -158.0,
        1456.5,
    ])

    B_low_healthy_sdf = None
    B_up_healthy_sdf = None
    # Build healthy first to capture exact healthy alveolar bone reference for lost-bone ghost
    report = {
        'base': 'BodyParts3D 4.0 (DBCLS), FJ3289, FJ3269, FJ3375, FJ3273, FJ3379, FJ1254-FJ1281, CC BY 4.0',
        'pitch_mm': PITCH,
        'occlusal_center_bp_mm': np.round(occl_center, 2).tolist(),
        'fdi_map': FDI_MAP,
        'stages': {},
    }

    for st in STAGES:
        ts = time.time()
        print(f'Building stage: {st["id"]} ...')
        if B_low_healthy_sdf is None:
            # First stage is always healthy: compute healthy bone SDF directly via stage builder
            pass
        low_res = build_jaw_stage(
            'lower', False, st, B_low_raw,
            B_low_healthy_sdf if B_low_healthy_sdf is not None else B_low_raw,
            G_low, teeth_raw, teeth_data, info_lower, LOWER_FDI, low_t_masks, low_t_masks,
        )
        up_res = build_jaw_stage(
            'upper', True, st, B_up_raw,
            B_up_healthy_sdf if B_up_healthy_sdf is not None else B_up_raw,
            G_up, teeth_raw, teeth_data, info_upper, UPPER_FDI, up_t_masks, up_t_masks,
        )
        if st['id'] == 'healthy':
            # Store exact healthy sculpted alveolar bone SDFs for lost-bone comparison
            B_low_healthy_sdf = G_low.sdf_from_mask(G_low.voxelize_solid(low_res['bone'], close_iters=1), blur=0.5)
            B_up_healthy_sdf = G_up.sdf_from_mask(G_up.voxelize_solid(up_res['bone'], close_iters=1), blur=0.5)

        g = GlbWriter(occl_center)
        g.add_mesh('teeth', low_res['teeth'], 'teeth')
        g.add_mesh('teeth_upper', up_res['teeth'], 'teeth_upper')
        g.add_mesh('cementum_lower', low_res['cementum'], 'cementum_lower')
        g.add_mesh('cementum_upper', up_res['cementum'], 'cementum_upper')
        g.add_mesh('bone', low_res['bone'], 'bone')
        g.add_mesh('bone_upper', up_res['bone'], 'bone_upper')
        g.add_mesh('lost-bone', low_res['lost_bone'], 'lost-bone')
        g.add_mesh('lost_bone_upper', up_res['lost_bone'], 'lost_bone_upper')
        g.add_mesh('gum_lower', low_res['gum_attached'], 'gum_lower')
        g.add_mesh('gum_upper', up_res['gum_attached'], 'gum_upper')
        gm_l_mat = 'gum_inflamed_lower' if st['inflamed'] else 'gum_margin_healthy_l'
        gm_u_mat = 'gum_inflamed_upper' if st['inflamed'] else 'gum_margin_healthy_u'
        g.add_mesh('gum_inflamed_lower', low_res['gum_margin'], gm_l_mat)
        g.add_mesh('gum_inflamed_upper', up_res['gum_margin'], gm_u_mat)
        c_l_mat = 'biofilm_lower' if st['plaque_only'] else 'calculus_lower'
        c_u_mat = 'biofilm_upper' if st['plaque_only'] else 'calculus_upper'
        g.add_mesh('calculus_lower', low_res['calculus'], c_l_mat)
        g.add_mesh('calculus_upper', up_res['calculus'], c_u_mat)
        g.add_mesh('overhang_lower', low_res['overhang'], 'overhang_lower')
        g.add_mesh('overhang_upper', up_res['overhang'], 'overhang_upper')
        g.add_mesh('overhang_trap_lower', low_res['overhang_trap'], 'overhang_trap_lower')
        g.add_mesh('overhang_trap_upper', up_res['overhang_trap'], 'overhang_trap_upper')
        g.add_mesh('smoking_stain_lower', low_res['smoking_stain'], 'smoking_stain_lower')
        g.add_mesh('smoking_stain_upper', up_res['smoking_stain'], 'smoking_stain_upper')

        out_path = os.path.join(out, f'{st["id"]}.glb')
        g.save(out_path)
        size_mb = os.path.getsize(out_path) / 1048576
        total_teeth = low_res['teeth_count'] + up_res['teeth_count']
        print(f'  -> {out_path} ({size_mb:.2f} MB, {total_teeth} teeth, {time.time() - ts:.1f}s)')
        report['stages'][st['id']] = {
            'teeth_count': total_teeth,
            'missing': st['missing'],
            'loss_default_pct': round(st['loss']['default'] * 100, 1),
            'loss_max_pct': round(max(st['loss'].values()) * 100, 1),
            'size_mb': round(size_mb, 3),
            'transforms': {**low_res['transforms'], **up_res['transforms']},
        }

    with open(os.path.join(out, 'arch_report.json'), 'w') as f:
        json.dump(report, f, indent=2)
    print(f'Done all 6 arch GLBs in {time.time() - t0:.1f}s')


if __name__ == '__main__':
    main()
