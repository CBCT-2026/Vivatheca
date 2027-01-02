#!/usr/bin/env python3
"""Build high-resolution Mixed Dentition 3D models (ages 6.5 to 12.5 years) for Vivatheca.

Produces:
  1. One unified, silky-smooth animated GLB (`mixed-dentition-timeline.glb`, 12.0 s clip
     `DevelopmentTimeline` at 24 fps = 288 frames, mapping linearly to age 6.5 -> 12.5 years)
     with GPU 2-bone child-to-adolescent jaw growth, smooth permanent crown/root formation &
     eruption, and smooth primary root resorption & shedding.
  2. Seven static per-age GLBs (`age-6-5.glb` .. `age-12-5.glb`) for Show Mode, video
     rendering, label anchors, and direct downloads.

Two bone view layers are built directly into EVERY GLB:
  - `bone` (`upper-bone`, `lower-bone`): High-resolution smooth Z-Anatomy right hemi-mandible
    and right maxilla + palatine bone with a clean, organically contoured buccal cortical
    window exposing the developing permanent teeth and resorbing primary roots deep inside
    the jaw (with warm golden-ochre cancellous bevel shading on the cut edge).
  - `bone_overlay` (`upper-bone-overlay`, `lower-bone-overlay`): The exact complementary outer
    buccal cortical bone plate removed to create the window — matching the 100% natural uncut
    outer contour of the mandible and maxilla so visitors can switch seamlessly between
    (1) Cut window and (2) Translucent bone overlay (and full X-ray).

Sources (all CC BY-SA 4.0 from Z-Anatomy / BodyParts3D):
  - Full uncut mandible: /tmp/zanat_mandible_raw.glb (Z-Anatomy, CC BY-SA 4.0)
  - Full uncut right maxilla, right palatine bone: /tmp/zanat_skull_raw.glb (Z-Anatomy, CC BY-SA 4.0)
  - Registered Class I right upper & lower permanent teeth: /tmp/ortho_normal_uncompressed.glb
  - Eruption & root formation timings: tools/development/timings.csv (London Atlas, ADA, AAPD, Moorrees 1963)
  - Mandibular child/adult growth ratios: tools/development/jaw_growth.csv (Riolo 1974, West & McNamara 1999)

Usage (inside Blender 4.0+):
  blender --background --python tools/development/build_v2.py -- --out-dir /tmp/dev_v2_raw
"""

import argparse
import csv
import math
import os
import sys
from pathlib import Path

import bpy
import bmesh
import mathutils
import numpy as np

# Allow Blender's Python 3.12 to import trimesh/manifold3d from pyenv if not bundled
for _sp in ('/opt/pyenv/versions/3.12.16/lib/python3.12/site-packages',):
    if os.path.isdir(_sp) and _sp not in sys.path:
        sys.path.append(_sp)

import trimesh
import manifold3d as mf
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components


def to_bl(pts):
    """Convert canonical glTF Y-up coords (X, Y_up, Z_ant) -> Blender Z-up (X, -Z_ant, Y_up),
    so Blender glTF export with export_yup=True lands back at exact (X, Y_up, Z_ant)!"""
    p = np.asarray(pts, dtype=np.float64)
    if p.ndim == 1:
        return np.array([p[0], -p[2], p[1]], dtype=np.float64)
    return np.column_stack([p[:, 0], -p[:, 2], p[:, 1]])


argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--mandible', default='/tmp/zanat_mandible_raw.glb')
ap.add_argument('--skull', default='/tmp/zanat_skull_raw.glb')
ap.add_argument('--ortho', default='/tmp/ortho_normal_uncompressed.glb')
ap.add_argument('--out-dir', default='/tmp/dev_v2_raw')
ap.add_argument('--out-blend', default='')
ap.add_argument('--stl-dir', default='')
args = ap.parse_args(argv)

HERE = Path(__file__).resolve().parent
OUT = Path(args.out_dir)
OUT.mkdir(parents=True, exist_ok=True)

MM = 0.001
AGES = [6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5]
AGE_MIN = 6.5
AGE_MAX = 12.5
FPS = 24
DURATION_S = 12.0   # 2.0 seconds per year of child growth (6.5 -> 12.5)
END_FRAME = int(FPS * DURATION_S)  # 288

CROWN_FRAC = {'I1': 0.42, 'I2': 0.42, 'C': 0.36, 'PM1': 0.38, 'PM2': 0.38, 'M1': 0.38, 'M2': 0.38, 'M3': 0.40}
TO_OCCLUSION_M = {'M1': 15.2 / 12.0, 'M2': 27.5 / 12.0}
GUM_ABOVE_CREST = 2.73

BABY = [('i1', 'I1'), ('i2', 'I2'), ('c', 'C'), ('m1', 'M1'), ('m2', 'M1')]
SLOT = {'i1': 'I1', 'i2': 'I2', 'c': 'C', 'm1': 'PM1', 'm2': 'PM2'}
BABY_MD = {'upper': {'i1': 6.5, 'i2': 5.1, 'c': 7.0, 'm1': 7.3, 'm2': 8.2},
           'lower': {'i1': 4.2, 'i2': 4.7, 'c': 5.8, 'm1': 7.7, 'm2': 9.9}}
BABY_LEN = {'upper': {'i1': 15.6, 'i2': 15.2, 'c': 18.2, 'm1': 14.8, 'm2': 16.8},
            'lower': {'i1': 13.8, 'i2': 14.6, 'c': 17.0, 'm1': 15.4, 'm2': 18.0}}

# Schour & Massler colour palette (linear RGB — yields rich, vivid contrast on both light & obsidian stages)
COL_BONE_CORTEX = np.array([0.62, 0.52, 0.39, 1.0])
COL_BONE_CUT    = np.array([0.40, 0.25, 0.12, 1.0])
COL_BONE_OV     = [0.68, 0.60, 0.47, 0.52]
COL_GUM         = [0.76, 0.24, 0.31, 0.46]  # Soft translucent healthy pink gingiva (linear RGB)

COL_ADULT_CROWN = np.array([0.82, 0.52, 0.04, 1.0])  # Rich Schour-Massler amber-gold enamel
COL_ADULT_ROOT  = np.array([0.50, 0.32, 0.07, 1.0])  # Warm ochre-dentine root

COL_BABY_CROWN  = np.array([0.08, 0.26, 0.72, 1.0])  # Crisp Schour-Massler cobalt-cerulean enamel
COL_BABY_ROOT   = np.array([0.16, 0.30, 0.54, 1.0])  # Softer dusty slate-blue resorbing root


def load_timings():
    rows = [r for r in csv.reader(l for l in open(HERE / 'timings.csv') if not l.startswith('#'))]
    head, rows = rows[0], rows[1:]
    t = {}
    for r in rows:
        d = dict(zip(head, r))
        t[(d['jaw'], d['tooth'])] = {k: float(v) for k, v in d.items() if k in ('ci', 'cc', 'e', 'rc', 'shed') and v}
    return t


def load_growth():
    rows = list(csv.DictReader(l for l in open(HERE / 'jaw_growth.csv') if not l.startswith('#')))
    adult = next(r for r in rows if r['age'] == 'adult')
    kids = {float(r['age']): r for r in rows if r['age'] != 'adult'}
    enl = 1.08 / 1.1292

    def ratio(age, key):
        a_lo = max(6.0, min(13.0, math.floor(age)))
        a_hi = max(6.0, min(13.0, math.ceil(age)))
        frac = age - a_lo
        lo, hi = kids[a_lo], kids[a_hi]
        vals = []
        for s in 'mf':
            v = float(lo[f'{key}_{s}']) * (1.0 - frac) + float(hi[f'{key}_{s}']) * frac
            vals.append(v * enl / float(adult[f'{key}_{s}']))
        return float(np.mean(vals))

    return ratio


def lerp(a, b, t):
    return a + (b - a) * min(max(t, 0.0), 1.0)


def smoothstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def to_manifold(m):
    v = np.ascontiguousarray(m.vertices, dtype=np.float32)
    f = np.ascontiguousarray(m.faces, dtype=np.uint32)
    return mf.Manifold(mf.Mesh(v, f))


def from_manifold(M):
    mm = M.to_mesh()
    if mm.tri_verts.size == 0:
        return None
    m = trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts, process=True)
    return m


def clip_mesh(m, origin, normal):
    M = to_manifold(m)
    n = np.asarray(normal, dtype=float)
    n = n / np.linalg.norm(n)
    K = M.trim_by_plane(n.tolist(), float(n @ np.asarray(origin, dtype=float)))
    return from_manifold(K)


def split_components(g):
    n = len(g.vertices)
    e = g.edges_unique
    adj = csr_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    nc, labels = connected_components(adj + adj.T, directed=False)
    out = []
    for cid in range(nc):
        vmask = (labels == cid)
        if vmask.sum() < 40:
            continue
        fmask = vmask[g.faces].all(axis=1)
        if not fmask.any():
            continue
        idx_map = np.full(n, -1, dtype=np.int64)
        v_ids = np.nonzero(vmask)[0]
        idx_map[v_ids] = np.arange(len(v_ids))
        sub = trimesh.Trimesh(g.vertices[v_ids].copy(), idx_map[g.faces[fmask]], process=True)
        out.append((cid, sub))
    return out


# ---------------------------------------------------------------------------
# 1. Load & Repair High-Resolution Z-Anatomy Right Jaw & Class I Teeth
#    Canonical working space (mm): X = left (+), right (-); Y = up (+); Z = front (+)
#    (Matches glTF directly after dividing by 1000 and centering!)
# ---------------------------------------------------------------------------

def load_sources():
    print('Loading Z-Anatomy sources...')
    # Mandible (mm: X right(-)/left(+), Y_up ~ 1496..1578, Z_ant ~ 2..84)
    md_scene = trimesh.load(args.mandible)
    md_raw = next(iter(md_scene.geometry.values()))

    # Skull -> extract Right Maxilla (comp 22) + Right Palatine bone (comp 20)
    sk_scene = trimesh.load(args.skull)
    sk_raw = next(iter(sk_scene.geometry.values()))
    sk_comps = split_components(sk_raw)
    maxilla_parts = []
    for cid, sub in sk_comps:
        v = sub.vertices
        cx = v[:, 0].mean()
        y_lo, y_hi = v[:, 1].min(), v[:, 1].max()
        z_lo, z_hi = v[:, 2].min(), v[:, 2].max()
        # Maxilla.r (~14394 verts): X[-46..0.2], Y[1537..1606], Z[40..94]
        if len(v) > 10000 and -35 < cx < -10 and 1534 < y_lo < 1544 and z_hi > 88:
            maxilla_parts.append(sub)
            print(f'  Found Maxilla.r: comp {cid}, {len(v)} verts')
        # Palatine.r (~4382 verts): X[-27..-0.5], Y[1543..1585], Z[24..61]
        elif 3500 < len(v) < 6000 and -20 < cx < -5 and 1540 < y_lo < 1550 and 20 < z_lo < 30 and 55 < z_hi < 65:
            maxilla_parts.append(sub)
            print(f'  Found Palatine.r: comp {cid}, {len(v)} verts')
    assert len(maxilla_parts) >= 1, 'Failed to locate Maxilla.r in skull GLB'
    mx_raw = trimesh.util.concatenate(maxilla_parts)

    # Class I upper & lower right permanent teeth from orthognathic normal.glb
    # Exact registration to Z-Anatomy mm space: Y += 1550.0, Z += 45.0
    ortho_scene = trimesh.load(args.ortho)
    ortho_teeth = ortho_scene.geometry['teeth'].copy()
    ortho_teeth.vertices = ortho_teeth.vertices * 1000.0 + np.array([0.0, 1550.0, 45.0])
    t_comps = split_components(ortho_teeth)

    upper_raw, lower_raw = [], []
    for cid, sub in t_comps:
        v = sub.vertices
        if v[:, 0].mean() >= 0.0 or len(v) < 800:
            continue
        # Separate upper vs lower by crown/centroid Y_up (occlusal plane ~ 1528..1532)
        ymid = v[:, 1].mean()
        if ymid > 1532.0:
            upper_raw.append(sub)
        else:
            lower_raw.append(sub)

    # Filter out nested internal pulp/dentine components inside lower M1 (keep largest mesh at same Z)
    def dedup_nested(meshes):
        kept = []
        for m in sorted(meshes, key=lambda x: -len(x.vertices)):
            c = m.centroid
            if any(np.linalg.norm(c - k.centroid) < 3.0 for k in kept):
                continue
            kept.append(m)
        return kept

    upper_raw = dedup_nested(upper_raw)
    lower_raw = dedup_nested(lower_raw)
    assert len(upper_raw) == 7, f'Expected 7 upper teeth, got {len(upper_raw)}'
    assert len(lower_raw) == 7, f'Expected 7 lower teeth, got {len(lower_raw)}'

    # Sort front-to-back along the arch by (-Z_ant, -X) -> I1, I2, C, PM1, PM2, M1, M2
    PERM = ['I1', 'I2', 'C', 'PM1', 'PM2', 'M1', 'M2']
    def arch_order_key(m):
        c = m.centroid
        # Angle from posterior centre (0, 45) around arch from front (+Z) toward back (-Z)
        return math.atan2(-c[0], c[2] - 42.0)

    teeth = {}
    for jaw, lst in (('upper', upper_raw), ('lower', lower_raw)):
        ordered = sorted(lst, key=arch_order_key)
        for name, m in zip(PERM, ordered):
            teeth[(jaw, name)] = m
            b = m.bounds
            print(f'  {jaw:5s} {name:3s}: {len(m.vertices):4d}v X[{b[0,0]:5.1f}..{b[1,0]:5.1f}] Y[{b[0,1]:6.1f}..{b[1,1]:6.1f}] Z[{b[0,2]:4.1f}..{b[1,2]:4.1f}]')

    # Synthesize M3 cleanly from M2 scaled 0.86, positioned posteriorly in the retromolar crypt
    for jaw in ('upper', 'lower'):
        m2 = teeth[(jaw, 'M2')]
        m1 = teeth[(jaw, 'M1')]
        d = m2.centroid - m1.centroid
        d[1] = 0.0
        step = np.linalg.norm(d) * 0.90
        m3 = m2.copy()
        ctr = m2.centroid
        m3.apply_translation(-ctr)
        m3.apply_scale(0.86)
        m3.apply_translation(ctr + d / np.linalg.norm(d) * step)
        # Tuck M3 cleanly inside the retromolar crypt (clear of both lingual plate and posterior ramus border)
        if jaw == 'lower':
            m3.apply_translation([-3.2, 2.5, 2.6])
        else:
            m3.apply_translation([-1.6, 2.0, 1.6])
        teeth[(jaw, 'M3')] = m3

    return md_raw, mx_raw, teeth


def repair_watertight_voxel(m, voxel_size=0.45, target_tris=18000):
    """Use Blender Voxel Remesh + Smooth + Decimate to produce a crisp, watertight, smooth
    anatomical bone mesh suitable for exact manifold3d booleans with zero jagged artifacts."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new('tmp_bone')
    me.from_pydata(m.vertices.tolist(), [], m.faces.tolist())
    me.update()
    obj = bpy.data.objects.new('tmp_bone', me)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    rem = obj.modifiers.new('remesh', 'REMESH')
    rem.mode = 'VOXEL'
    rem.voxel_size = voxel_size
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier='remesh')

    sm = obj.modifiers.new('smooth', 'SMOOTH')
    sm.factor = 0.5
    sm.iterations = 3
    bpy.ops.object.modifier_apply(modifier='smooth')

    if len(obj.data.polygons) > target_tris:
        dec = obj.modifiers.new('dec', 'DECIMATE')
        dec.ratio = target_tris / float(len(obj.data.polygons))
        bpy.ops.object.modifier_apply(modifier='dec')

    dg = bpy.context.evaluated_depsgraph_get()
    eo = obj.evaluated_get(dg)
    em = eo.to_mesh()
    em.calc_loop_triangles()
    v = np.array([x.co[:] for x in em.vertices], dtype=np.float64)
    f = np.array([t.vertices[:] for t in em.loop_triangles], dtype=np.int64)
    eo.to_mesh_clear()
    out = trimesh.Trimesh(v, f, process=True)
    return out


# ---------------------------------------------------------------------------
# 2. Tooth Geometry Helpers (Long Axis, CEJ Crown/Root Split, Baby Teeth)
# ---------------------------------------------------------------------------

def tooth_axis(m, jaw):
    """Unit long axis (root apex -> crown tip), crown tip point, apex point, total length."""
    v = m.vertices
    y = v[:, 1] if jaw == 'lower' else -v[:, 1]  # larger y = toward occlusal plane
    lo, hi = np.quantile(y, [0.12, 0.88])
    a = v[y >= hi].mean(0) - v[y <= lo].mean(0)
    a /= np.linalg.norm(a)
    s = v @ a
    c = v.mean(0)
    tip = c + a * (s.max() - c @ a)
    apex = c + a * (s.min() - c @ a)
    return a, tip, apex, float(s.max() - s.min())


def split_crown_root(m, jaw, crown_frac):
    """Split a watertight tooth cleanly at its CEJ into (crown_mesh, root_mesh, cej_point, axis, L)."""
    a, tip, apex, L = tooth_axis(m, jaw)
    crown_len = crown_frac * L
    cej = tip - a * crown_len
    # Slight overlap (0.25 mm) inside CEJ so crown and root never show a hairline gap while growing
    crown = clip_mesh(m, cej - a * 0.25, a)
    root = clip_mesh(m, cej + a * 0.25, -a)
    return crown, root, cej, a, tip, apex, L


def arch_polyline(base_teeth, jaw):
    PERM = ['I1', 'I2', 'C', 'PM1', 'PM2', 'M1', 'M2']
    pts = [base_teeth[(jaw, t)]['mesh'].centroid[[0, 2]] for t in PERM]
    pts = [np.array([0.0, pts[0][1] + 0.8])] + pts
    pts = np.array(pts)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    return pts, np.concatenate([[0.0], np.cumsum(seg)])


def at_arc(pts, cum, s):
    i = min(max(int(np.searchsorted(cum, s)) - 1, 0), len(pts) - 2)
    f = (s - cum[i]) / max(cum[i + 1] - cum[i], 1e-6)
    p = pts[i] + (pts[i + 1] - pts[i]) * f
    d = pts[i + 1] - pts[i]
    return p, math.atan2(d[1], d[0])


def arc_of(pts, cum, p2):
    best = (1e9, 0.0, 0.0)
    for i in range(len(pts) - 1):
        d = pts[i + 1] - pts[i]
        f = float(np.clip((p2 - pts[i]) @ d / max(d @ d, 1e-6), 0.0, 1.0))
        q = pts[i] + d * f
        dist = float(np.linalg.norm(p2 - q))
        if dist < best[0]:
            best = (dist, float(cum[i]) + f * float(np.linalg.norm(d)), math.atan2(d[1], d[0]))
    return best[1], best[2]


def build_baby_teeth(base_teeth):
    """Build anatomically proportioned right primary teeth (i1..m2) with flared molar roots
    so developing premolars nestle cleanly between the baby molar roots (Schour & Massler)."""
    baby = {}
    for jaw in ('upper', 'lower'):
        pts, cum = arch_polyline(base_teeth, jaw)
        m1 = base_teeth[(jaw, 'M1')]
        s1, th = arc_of(pts, cum, m1['mesh'].centroid[[0, 2]])
        dir_m1 = np.array([math.cos(th), 0.0, math.sin(th)])
        m1_front = s1 - float(np.ptp(m1['mesh'].vertices @ dir_m1)) * 0.5
        total_w = sum(BABY_MD[jaw].values())
        gap = max(m1_front - total_w, 0.0) / len(BABY)
        s = 0.0
        for name, src in BABY:
            b = base_teeth[(jaw, src)]
            m = b['mesh'].copy()
            s0, th0 = arc_of(pts, cum, m.centroid[[0, 2]])
            dirv = np.array([math.cos(th0), 0.0, math.sin(th0)])
            k = BABY_MD[jaw][name] / float(np.ptp(m.vertices @ dirv))
            kh = BABY_LEN[jaw][name] / b['L']
            a = b['axis']
            S = np.eye(4)
            S[:3, :3] = k * np.eye(3) + (kh - k) * np.outer(a, a)
            S[:3, 3] = b['tip'] - S[:3, :3] @ b['tip']
            m.apply_transform(S)

            w = BABY_MD[jaw][name]
            target, th1 = at_arc(pts, cum, s + gap * 0.5 + w * 0.5)
            s += w + gap
            y_old = m.centroid[1]
            m.apply_translation(-m.centroid)
            # Rotate around Y (vertical) to align tangent to arch
            rot = trimesh.transformations.rotation_matrix(-(th1 - th0), [0, 1, 0])
            m.apply_transform(rot)
            m.apply_translation([target[0], y_old, target[1]])

            # Align biting edge/cusp to the permanent successor's exact occlusal level
            a2, tip2, apex2, L2 = tooth_axis(m, jaw)
            dy = base_teeth[(jaw, SLOT[name])]['tip'][1] - tip2[1]
            m.apply_translation([0.0, dy, 0.0])

            # Flare primary molar roots gently outward so developing premolar crowns sit cleanly
            # cradled beneath/between them (realistic primary molar root divergence)
            if name in ('m1', 'm2'):
                a2, tip2, apex2, L2 = tooth_axis(m, jaw)
                cej_s = (tip2 @ a2) - CROWN_FRAC[src] * L2
                v = m.vertices.copy()
                s_val = v @ a2
                root_t = np.clip((cej_s - s_val) / max(L2 * (1.0 - CROWN_FRAC[src]), 1.0), 0.0, 1.0)
                c_rad = m.centroid.copy()
                for idx in range(len(v)):
                    if root_t[idx] > 0.05:
                        off = v[idx] - c_rad
                        off_perp = off - (off @ a2) * a2
                        v[idx] += off_perp * (0.16 * root_t[idx])
                m.vertices = v

            crown, root, cej, a2, tip2, apex2, L2 = split_crown_root(m, jaw, CROWN_FRAC[src])
            baby[(jaw, name)] = dict(
                mesh=m, crown=crown, root=root, cej=cej,
                axis=a2, tip=tip2, apex=apex2, L=L2,
            )
    return baby


# ---------------------------------------------------------------------------
# 3. Smooth Anatomical Buccal Window & Exact Complementary Outer Bone Overlay
# ---------------------------------------------------------------------------

def build_smooth_buccal_cutter(base_teeth, jaw, mand_y_min=None):
    """Build a smooth, organically contoured 3D buccal cortical window cutter following the
    dental arch from just off the midline (preserving the anterior symphysis/nasal spine)
    back to behind M3 (preserving the ascending ramus, coronoid, condyle & zygomatic buttress).

    Returns a watertight trimesh used BOTH for:
      - `bone_window  = jaw_solid - cutter`   (Cut window view)
      - `bone_overlay = jaw_solid & cutter`   (Exact natural outer cortical bone overlay!)
    """
    PERM = ['I1', 'I2', 'C', 'PM1', 'PM2', 'M1', 'M2', 'M3']
    # Dense smooth sample points along the right dental arch from midline to behind M3
    raw_xz = [base_teeth[(jaw, t)]['mesh'].centroid[[0, 2]] for t in PERM]
    # Trim start slightly off midline (-1.8 mm) to keep the anterior symphysis / nasal spine intact
    p_start = np.array([-1.8, raw_xz[0][1] + 0.5])
    d_end = raw_xz[-1] - raw_xz[-2]
    # Stop cleanly at the posterior edge of the M3 crypt so the ascending ramus & gonial angle stay 100% solid
    p_end = raw_xz[-1] + d_end / max(np.linalg.norm(d_end), 1e-6) * (1.2 if jaw == 'lower' else 1.0)
    ctrl = np.vstack([p_start, raw_xz, p_end])

    # Smooth Catmull-Rom / quadratic-like oversampling along the arch
    cum = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(ctrl, axis=0), axis=1))])
    ns = 36
    s_grid = np.linspace(0.0, cum[-1], ns)
    arch_x = np.interp(s_grid, cum, ctrl[:, 0])
    arch_z = np.interp(s_grid, cum, ctrl[:, 1])
    # Gentle 3-tap smoothing on interior points
    for _ in range(3):
        arch_x[1:-1] = 0.25 * arch_x[:-2] + 0.5 * arch_x[1:-1] + 0.25 * arch_x[2:]
        arch_z[1:-1] = 0.25 * arch_z[:-2] + 0.5 * arch_z[1:-1] + 0.25 * arch_z[2:]
    pts = np.column_stack([arch_x, arch_z])

    # Outward (buccal / labial) normals along the arch
    centre_xz = np.array([0.0, base_teeth[(jaw, 'M1')]['mesh'].centroid[2]])
    nrms = []
    for i in range(ns):
        d = pts[min(i + 1, ns - 1)] - pts[max(i - 1, 0)]
        n = np.array([d[1], -d[0]])
        n /= max(np.linalg.norm(n), 1e-6)
        if n @ (pts[i] - centre_xz) < 0:
            n = -n
        nrms.append(n)
    nrms = np.array(nrms)

    # Smooth anatomical vertical window profile along the arch:
    # - Mandible: preserves a sturdy 7.4 mm rounded inferior mandibular border below ALL roots,
    #   opens smoothly across the developing crypts & resorbing baby roots right up through
    #   the buccal alveolar wall, and curves gracefully up behind M3 (leaving ascending ramus,
    #   gonial angle, coronoid & condyle 100% solid and untouched!).
    # - Maxilla: opens cleanly across the labial/buccal root zone, arching HIGHER in the canine
    #   fossa region (u ~ 30%) so the iconic high developing upper canine (C) is clearly visible,
    #   while preserving the piriform rim, infraorbital floor, zygomatic buttress & palate!
    occ_y = float(np.mean([base_teeth[(jaw, t)]['tip'][1] for t in PERM[:6]]))

    n_ring = 16
    bm = bmesh.new()
    rings = []

    for i in range(ns):
        u = i / float(ns - 1)  # 0 = midline/incisor, 1 = posterior M3
        end_fade = smoothstep(min(u / 0.08, (1.0 - u) / 0.14))

        if jaw == 'lower':
            inner_off = -0.2 + 0.8 * u   # crisp buccal recess exposing crowns & roots cleanly
            outer_off = 22.0             # extends well past buccal cheek cortex
            y_floor_base = (mand_y_min + 7.4) if mand_y_min is not None else (occ_y - 25.0)
            # Clear upward sweep posteriorly so the gonial angle & ramus stay 100% solid bone
            y_lo = y_floor_base + 8.5 * (u ** 1.9)
            y_hi = occ_y + 3.5 + 3.5 * (u ** 1.4)
            span = y_hi - y_lo
            y_lo = y_lo + (1.0 - end_fade) * span * 0.24
            y_hi = y_hi - (1.0 - end_fade) * span * 0.14
        else:
            inner_off = -0.1 + 0.6 * u
            outer_off = 22.0
            canine_arch = 6.0 * math.exp(-((u - 0.30) / 0.18) ** 2)
            y_lo = occ_y - 3.5
            y_hi = occ_y + 20.5 + canine_arch - 3.5 * (u ** 1.5)
            span = y_hi - y_lo
            y_lo = y_lo + (1.0 - end_fade) * span * 0.14
            y_hi = y_hi - (1.0 - end_fade) * span * 0.24

        d_mid = 0.5 * (inner_off + outer_off)
        d_rad = 0.5 * (outer_off - inner_off)
        y_mid = 0.5 * (y_lo + y_hi)
        y_rad = max(1.5, 0.5 * (y_hi - y_lo))

        ring = []
        for k in range(n_ring):
            ang = 2.0 * math.pi * k / n_ring
            ca, sa = math.cos(ang), math.sin(ang)
            sd = math.copysign(abs(ca) ** 0.42, ca)
            sy = math.copysign(abs(sa) ** 0.42, sa)
            depth = d_mid + d_rad * sd
            y_val = y_mid + y_rad * sy
            px = pts[i, 0] + nrms[i, 0] * depth
            pz = pts[i, 1] + nrms[i, 1] * depth
            ring.append(bm.verts.new((px, y_val, pz)))
        rings.append(ring)

    for i in range(ns - 1):
        for k in range(n_ring):
            kn = (k + 1) % n_ring
            bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][kn], rings[i][kn]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    v = np.array([vt.co[:] for vt in bm.verts], dtype=np.float64)
    f = []
    for face in bm.faces:
        vs = [vt.index for vt in face.verts]
        for j in range(1, len(vs) - 1):
            f.append([vs[0], vs[j], vs[j + 1]])
    bm.free()
    cutter = trimesh.Trimesh(v, np.array(f, dtype=np.int64), process=True)
    if not cutter.is_volume:
        cutter.fix_normals()
    return cutter


def build_jaw_pair(solid_m, cutter_m, keep_right_only=True, max_y=None):
    """Split a solid uncut right jaw into exact complementary watertight meshes:
      1. `window_mesh`  = solid - cutter  (clean sculpted buccal window)
      2. `overlay_mesh` = solid & cutter  (exact natural outer cortical bone plate removed!)
    Returns (window_mesh, overlay_mesh).
    """
    M = to_manifold(solid_m)
    if keep_right_only:
        M = M.trim_by_plane([-1.0, 0.0, 0.0], 0.0)  # X <= 0 (right half)
    if max_y is not None:
        # Clean superior cut just below orbital floor to remove the tall spindly nasal/frontal process
        M = M.trim_by_plane([0.0, -1.0, 0.0], -float(max_y))  # Y <= max_y
    C = to_manifold(cutter_m)
    M_win = M - C
    M_ov = M ^ C
    win = from_manifold(M_win)
    ov = from_manifold(M_ov)

    # Keep only the main connected anatomical body on each (drops any microscopic boolean slivers)
    def drop_tiny(mesh, min_ratio=0.015):
        if mesh is None:
            return None
        comps = split_components(mesh)
        if not comps:
            return mesh
        max_v = max(len(c.vertices) for _, c in comps)
        big = [c for _, c in comps if len(c.vertices) >= max(80, int(max_v * min_ratio))]
        return trimesh.util.concatenate(big) if big else mesh

    return drop_tiny(win, 0.02), drop_tiny(ov, 0.02)


def build_gum_collar(solid_m, base_teeth, jaw):
    """Build a smooth, organically contoured gingival collar wrapping ~0.9 mm outside
    the alveolar cortical bone and tapering gently to the cervical margin (CEJ).
    Single closed manifold shell so semi-transparent BLEND rendering has zero double-wall artifacts."""
    PERM = ['I1', 'I2', 'C', 'PM1', 'PM2', 'M1', 'M2']
    raw_xz = [base_teeth[(jaw, t)]['cej'][[0, 2]] for t in PERM]
    p_start = np.array([0.0, raw_xz[0][1] - 0.2])
    d_end = raw_xz[-1] - raw_xz[-2]
    p_end = raw_xz[-1] + d_end / max(np.linalg.norm(d_end), 1e-6) * 3.8
    ctrl = np.vstack([p_start, raw_xz, p_end])

    cum = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(ctrl, axis=0), axis=1))])
    ns = 44
    s_grid = np.linspace(0.0, cum[-1], ns)
    arch_x = np.interp(s_grid, cum, ctrl[:, 0])
    arch_z = np.interp(s_grid, cum, ctrl[:, 1])
    for _ in range(3):
        arch_x[1:-1] = 0.25 * arch_x[:-2] + 0.5 * arch_x[1:-1] + 0.25 * arch_x[2:]
        arch_z[1:-1] = 0.25 * arch_z[:-2] + 0.5 * arch_z[1:-1] + 0.25 * arch_z[2:]
    pts = np.column_stack([arch_x, arch_z])

    centre_xz = np.array([0.0, base_teeth[(jaw, 'M1')]['cej'][2]])
    nrms = []
    tangs = []
    for i in range(ns):
        d = pts[min(i + 1, ns - 1)] - pts[max(i - 1, 0)]
        t_vec = d / max(np.linalg.norm(d), 1e-6)
        n = np.array([t_vec[1], -t_vec[0]])
        if n @ (pts[i] - centre_xz) < 0:
            n = -n
        nrms.append(n)
        tangs.append(t_vec)
    nrms = np.array(nrms)
    tangs = np.array(tangs)

    # Cervical margin (CEJ) height curve along the arch so erupted crowns sit cleanly above the gumline
    cej_ys = np.array([base_teeth[(jaw, t)]['cej'][1] for t in PERM])
    cej_ctrl = np.concatenate([[cej_ys[0]], cej_ys, [cej_ys[-1]]])
    cej_y = np.interp(s_grid, cum, cej_ctrl)
    for _ in range(3):
        cej_y[1:-1] = 0.25 * cej_y[:-2] + 0.5 * cej_y[1:-1] + 0.25 * cej_y[2:]

    # Measure actual buccal & lingual alveolar bone profile from solid_m within a tight tangential slice
    sv = solid_m.vertices
    d_buc = np.zeros(ns)
    d_lin = np.zeros(ns)
    for i in range(ns):
        if jaw == 'lower':
            ymask = (sv[:, 1] >= cej_y[i] - 9.5) & (sv[:, 1] <= cej_y[i] + 0.8)
        else:
            ymask = (sv[:, 1] >= cej_y[i] - 0.8) & (sv[:, 1] <= cej_y[i] + 9.5)
        dxz = sv[:, [0, 2]] - pts[i]
        t_dist = np.abs(dxz @ tangs[i])
        n_proj = dxz @ nrms[i]
        near = ymask & (t_dist < 3.2) & (np.abs(n_proj) < 9.5)
        if near.sum() >= 10:
            proj = n_proj[near]
            d_buc[i] = float(np.quantile(proj, 0.94)) + 0.95
            d_lin[i] = float(np.quantile(proj, 0.06)) - 0.85
        else:
            d_buc[i] = 3.8
            d_lin[i] = -3.8
        d_buc[i] = np.clip(d_buc[i], 2.4, 7.6)
        d_lin[i] = np.clip(d_lin[i], -7.4, -2.4)
    for _ in range(4):
        d_buc[1:-1] = 0.25 * d_buc[:-2] + 0.5 * d_buc[1:-1] + 0.25 * d_buc[2:]
        d_lin[1:-1] = 0.25 * d_lin[:-2] + 0.5 * d_lin[1:-1] + 0.25 * d_lin[2:]

    n_ring = 20
    bm = bmesh.new()
    rings = []
    for i in range(ns):
        u = i / float(ns - 1)
        back_taper = smoothstep(min(1.0, (1.0 - u) / 0.14))
        height = lerp(6.0, 9.2, back_taper)
        if jaw == 'lower':
            y_hi = cej_y[i] - 0.15
            y_lo = y_hi - height
        else:
            y_lo = cej_y[i] + 0.15
            y_hi = y_lo + height

        d_mid = 0.5 * (d_lin[i] + d_buc[i])
        d_rad = max(1.8, 0.5 * (d_buc[i] - d_lin[i]) * lerp(0.76, 1.0, back_taper))
        y_mid = 0.5 * (y_lo + y_hi)
        y_rad = max(1.6, 0.5 * (y_hi - y_lo))

        ring = []
        for k in range(n_ring):
            ang = 2.0 * math.pi * k / n_ring
            ca, sa = math.cos(ang), math.sin(ang)
            sd = math.copysign(abs(ca) ** 0.78, ca)
            sy = math.copysign(abs(sa) ** 0.78, sa)
            # Gently taper width near the gingival crest so mucosa hugs the tooth necks cleanly
            crest_side = sy if jaw == 'lower' else -sy
            crest_pinch = 1.0 - 0.16 * max(0.0, crest_side)
            depth = d_mid + d_rad * sd * crest_pinch
            y_val = y_mid + y_rad * sy
            px = pts[i, 0] + nrms[i, 0] * depth
            pz = pts[i, 1] + nrms[i, 1] * depth
            ring.append(bm.verts.new((px, y_val, pz)))
        rings.append(ring)

    for i in range(ns - 1):
        for k in range(n_ring):
            kn = (k + 1) % n_ring
            bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][kn], rings[i][kn]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    v = np.array([vt.co[:] for vt in bm.verts], dtype=np.float64)
    f = []
    for face in bm.faces:
        vs = [vt.index for vt in face.verts]
        for j in range(1, len(vs) - 1):
            f.append([vs[0], vs[j], vs[j + 1]])
    bm.free()
    gum = trimesh.Trimesh(v, np.array(f, dtype=np.int64), process=True)
    if not gum.is_volume:
        gum.fix_normals()
    M = to_manifold(gum).trim_by_plane([-1.0, 0.0, 0.0], 0.0)  # Clean right-half sagittal cut (X <= 0)
    return from_manifold(M)


# ---------------------------------------------------------------------------
# 4. Clinical Eruption & Root Formation Kinematics (London Atlas / Moorrees / ADA)
# ---------------------------------------------------------------------------

def perm_state(jaw, t, age, timings, base_teeth, pivot_z, growth_fn, adult_go_pg, gonion_z):
    """Return continuous kinematic state for permanent tooth `t` at `age`:
      visible (bool), crown_scale_y (0..1), root_scale_y (0..1),
      translate_world (3,), extra_lingual (float), phase (str).

    Follows London Atlas (AlQahtani 2010), Moorrees 1963, Marks & Schroeder 1996,
    Ekstrand 2003, and Schour & Massler 1941.
    """
    tm = timings[(jaw, t)]
    b = base_teeth[(jaw, t)]
    a = b['axis']
    L = b['L']
    ci, cc, e, rc = tm['ci'], tm['cc'], tm['e'], tm['rc']
    to_occ = TO_OCCLUSION_M.get(t, TO_OCCLUSION_M['M1'])

    if age < ci:
        return dict(visible=False, crown_s=0.0, root_s=0.0, shift=np.zeros(3), phase='absent')

    # Crown formation (ci -> cc) and root formation (cc -> rc)
    if age < cc:
        crown_s = lerp(0.22, 1.0, (age - ci) / max(cc - ci, 0.25))
        root_s = 0.0
    elif age < rc:
        crown_s = 1.0
        root_s = lerp(0.04, 1.0, (age - cc) / max(rc - cc, 0.25))
    else:
        crown_s = 1.0
        root_s = 1.0

    # Anatomical crypt depth (mm down long axis from final occlusal position) while crown forms.
    # Calibrated to Schour & Massler / London Atlas so:
    #   - Upper canine (C) develops HIGH near the canine fossa (~15.5 mm above occlusal plane!)
    #   - Premolars (PM1, PM2) sit cradled right beneath/between the primary molar roots (~10-11 mm)
    #   - Incisors (I1, I2) sit slightly lingual/apical to resorbing primary incisors (~9-10 mm)
    #   - Molars (M1, M2, M3) sit inside their posterior alveolar crypts
    CRYPT_DEPTH = {
        ('upper', 'I1'): 10.8,  ('lower', 'I1'):  8.8,
        ('upper', 'I2'): 11.6,  ('lower', 'I2'):  9.5,
        ('upper', 'C'):  15.5,  ('lower', 'C'):  12.0,
        ('upper', 'PM1'): 10.5, ('lower', 'PM1'): 10.2,
        ('upper', 'PM2'): 11.2, ('lower', 'PM2'): 10.8,
        ('upper', 'M1'):  7.5,  ('lower', 'M1'):  7.2,
        ('upper', 'M2'):  9.2,  ('lower', 'M2'):  9.0,
        ('upper', 'M3'): 10.2,  ('lower', 'M3'):  9.6,
    }
    d_crypt = CRYPT_DEPTH[(jaw, t)]
    d_crest = 5.2   # cusp tip at alveolar bone crest (~1 year before gum emergence)
    d_gum   = max(d_crest - GUM_ABOVE_CREST, 2.2)

    # Lingual offset while deep in crypt (only successors replacing baby teeth sit lingual;
    # lower M2 tucks slightly buccally [-1.8 mm] inside the sub-mylohyoid crypt to stay 100% clear of lingual plate)
    if t in ('I1', 'I2'):
        ling_max = 1.8
    elif t == 'C':
        ling_max = 0.9
    elif t in ('PM1', 'PM2'):
        ling_max = 0.3
    elif jaw == 'lower' and t == 'M2':
        ling_max = -1.8
    else:
        ling_max = 0.0

    if age >= e + to_occ:
        d = 0.0
        ling = 0.0
        phase = 'in occlusion'
    elif age >= e:
        u = smoothstep((age - e) / to_occ)
        d = lerp(d_gum, 0.0, u)
        ling = 0.0
        phase = 'erupting'
    elif age >= e - 1.0:
        u = smoothstep(age - (e - 1.0))
        d = lerp(d_crest, d_gum, u)
        ling = lerp(ling_max * 0.25, 0.0, u)
        phase = 'alveolar emergence'
    elif age > cc:
        u = smoothstep((age - cc) / max((e - 1.0) - cc, 0.4))
        d = lerp(d_crypt, d_crest, u)
        ling = lerp(ling_max, ling_max * 0.25, u)
        phase = 'rising in crypt'
    else:
        d = d_crypt
        ling = ling_max
        phase = 'crown forming'

    # Inward (lingual) direction toward midline/palate
    centre = np.array([0.0, b['mesh'].centroid[1], base_teeth[(jaw, 'M1')]['mesh'].centroid[2]])
    inw = centre - b['mesh'].centroid
    inw[1] = 0.0
    inw /= max(np.linalg.norm(inw), 1e-6)

    shift = -a * d + inw * ling

    # Posterior molars (M2, M3) ride smoothly with retromolar jaw growth behind M1!
    if t in ('M2', 'M3'):
        rb = growth_fn(age, 'go_pg')
        kp = 1.0 - (1.0 - rb) * adult_go_pg / max(pivot_z - gonion_z, 10.0)
        cz = b['mesh'].centroid[2]
        behind = pivot_z - cz  # positive behind M1 (since +Z is anterior!)
        if behind > 0:
            dz_grow = (pivot_z - behind * kp) - cz
            shift = shift + np.array([0.0, 0.0, dz_grow])

    return dict(visible=True, crown_s=crown_s, root_s=root_s, shift=shift, phase=phase)


def baby_state(jaw, name, age, timings):
    """Return continuous resorption & shedding state for baby tooth `name` at `age`."""
    shed = timings[(jaw, name)]['shed']
    if age >= shed:
        return dict(visible=False, root_s=0.0, lift=0.0)
    if age <= shed - 3.0:
        return dict(visible=True, root_s=1.0, lift=0.0)
    frac_left = (shed - age) / 3.0  # 1.0 -> 0.0 over 3 years
    root_s = lerp(0.05, 1.0, frac_left)
    # Subtle clinical exfoliation lift in final 0.35 year before shedding
    lift = smoothstep((0.35 - (shed - age)) / 0.35) * 1.4 if (shed - age) < 0.35 else 0.0
    return dict(visible=True, root_s=root_s, lift=lift)


# ---------------------------------------------------------------------------
# 5. Blender Scene Construction (Materials, Vertex Shading, Smooth Normals)
# ---------------------------------------------------------------------------

def make_vcol_material(name, roughness=0.45, metallic=0.0, alpha=1.0, base_rgba=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.0
    if base_rgba is not None:
        bsdf.inputs['Base Color'].default_value = base_rgba
    else:
        vcol = nt.nodes.new('ShaderNodeVertexColor')
        vcol.layer_name = 'Col'
        nt.links.new(vcol.outputs['Color'], bsdf.inputs['Base Color'])
    if alpha < 0.99:
        mat.blend_method = 'BLEND'
        bsdf.inputs['Alpha'].default_value = alpha
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat


def create_mesh_obj(name, tri_mesh, mat, vcol_fn=None, centre_mm=None, auto_smooth_deg=42.0, convert_to_bl=True):
    """Create a smooth-shaded Blender mesh object in metres, centred around `centre_mm`."""
    verts_mm = tri_mesh.vertices.copy()
    if centre_mm is not None:
        verts_m = (verts_mm - centre_mm) * MM
    else:
        verts_m = verts_mm * MM
    if convert_to_bl:
        verts_m = to_bl(verts_m)

    me = bpy.data.meshes.new(name)
    me.from_pydata(verts_m.tolist(), [], tri_mesh.faces.tolist())
    me.update()

    if vcol_fn is not None:
        ca = me.color_attributes.new(name='Col', type='BYTE_COLOR', domain='POINT')
        cols = vcol_fn(verts_mm)
        for i, c in enumerate(cols):
            ca.data[i].color = (float(c[0]), float(c[1]), float(c[2]), float(c[3]))

    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.use_auto_smooth = True
    obj.data.auto_smooth_angle = math.radians(auto_smooth_deg)
    return obj


def fast_bone_vcols(verts_mm, cutter_m):
    from scipy.spatial import cKDTree
    sample_pts, _ = trimesh.sample.sample_surface(cutter_m, 14000)
    tree = cKDTree(sample_pts)
    dists, _ = tree.query(verts_mm, k=1)
    # Vertices within 0.95 mm of the window cut boundary receive subtle golden cancellous bevel tint
    t = np.clip(1.0 - (dists / 0.95), 0.0, 1.0)
    t = t * t * (3.0 - 2.0 * t)
    cols = COL_BONE_CORTEX[None, :] * (1.0 - t[:, None]) + COL_BONE_CUT[None, :] * t[:, None]
    return cols


def tooth_vcols(verts_mm, crown_col, root_col, cej, axis, is_crown=True):
    """Smooth CEJ transition from glossy enamel crown to warmer matte root."""
    s = (verts_mm - cej) @ axis
    t = np.clip((s + 0.8) / 1.6, 0.0, 1.0)
    t = t * t * (3.0 - 2.0 * t)
    if is_crown:
        t = np.maximum(t, 0.88)
    else:
        t = np.minimum(t, 0.18)
    return root_col[None, :] * (1.0 - t[:, None]) + crown_col[None, :] * t[:, None]


def set_key(obj, frame, loc=None, scale=None, interp='LINEAR'):
    if loc is not None:
        obj.location = loc
        obj.keyframe_insert('location', frame=frame)
    if scale is not None:
        obj.scale = scale if isinstance(scale, (tuple, list, mathutils.Vector)) else (scale, scale, scale)
        obj.keyframe_insert('scale', frame=frame)
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                if abs(kp.co.x - frame) < 0.01:
                    kp.interpolation = interp


def align_quat_from_axis(axis_vec_bl):
    """Quaternion in Blender Z-up whose local +Y aligns with `axis_vec_bl`."""
    a = mathutils.Vector(axis_vec_bl).normalized()
    return a.to_track_quat('Y', 'X')


# ---------------------------------------------------------------------------
# 6. Jaw Growth Deformation Helper (Exact Riolo 1974 Michigan Growth Study)
# ---------------------------------------------------------------------------

def make_deform_fn(pivot_z, occ_lower_y, growth_fn, adult_go_pg, gonion_z):
    def deform_pts(pts, age, jaw):
        rb = growth_fn(age, 'go_pg')
        rr = growth_fn(age, 'co_go')
        kp = 1.0 - (1.0 - rb) * adult_go_pg / max(pivot_z - gonion_z, 10.0)
        p = np.array(pts, dtype=np.float64, copy=True)
        behind = pivot_z - p[..., 2]  # positive behind M1 (since +Z = front)
        w = np.clip(behind / 12.0, 0.0, 1.0)
        w = w * w * (3.0 - 2.0 * w)
        p[..., 2] = np.where(behind > 0.0, pivot_z - behind * kp, p[..., 2])
        if jaw == 'lower':
            p[..., 1] = occ_lower_y + (p[..., 1] - occ_lower_y) * (1.0 - (1.0 - rr) * w)
        return p
    return deform_pts


# ---------------------------------------------------------------------------
# 7. Export Static Per-Age GLBs + Unified Smoothly Animated Timeline GLB
# ---------------------------------------------------------------------------

def main():
    timings = load_timings()
    growth_fn = load_growth()
    md_raw, mx_raw, perm_meshes = load_sources()

    # Build base permanent tooth dictionary (with CEJ crown/root splits!)
    PERM_ALL = ['I1', 'I2', 'C', 'PM1', 'PM2', 'M1', 'M2', 'M3']
    base_teeth = {}
    for jaw in ('upper', 'lower'):
        for t in PERM_ALL:
            m = perm_meshes[(jaw, t)]
            crown, root, cej, a, tip, apex, L = split_crown_root(m, jaw, CROWN_FRAC[t])
            base_teeth[(jaw, t)] = dict(
                mesh=m, crown=crown, root=root, cej=cej,
                axis=a, tip=tip, apex=apex, L=L,
            )

    baby_teeth = build_baby_teeth(base_teeth)

    # Landmarks on right mandible (X <= 0) for exact Michigan Growth Study scaling
    mv = md_raw.vertices
    mr = mv[mv[:, 0] <= 0.0]
    mid = mv[np.abs(mv[:, 0]) < 2.0]
    pogonion = mid[np.argmax(mid[:, 2])]          # most anterior chin point (+Z)
    gonion = mr[np.argmin(mr[:, 2] + mr[:, 1])]   # most postero-inferior angle (-Z, -Y)
    post = mr[mr[:, 2] < mr[:, 2].min() + 15.0]
    condylion = post[np.argmax(post[:, 1])]       # top of condyle (+Y)
    adult_go_pg = float(np.linalg.norm(gonion[1:] - pogonion[1:]))
    pivot_z = min(base_teeth[('lower', 'M1')]['mesh'].bounds[0, 2],
                  base_teeth[('upper', 'M1')]['mesh'].bounds[0, 2])
    occ_lower_y = float(np.mean([base_teeth[('lower', t)]['tip'][1] for t in PERM_ALL[:6]]))
    mand_y_min = float(mr[:, 1].min())
    deform_pts = make_deform_fn(pivot_z, occ_lower_y, growth_fn, adult_go_pg, float(gonion[2]))
    print(f'Landmarks: Go-Pg={adult_go_pg:.1f} mm, pivot_Z={pivot_z:.1f}, mand_Y_min={mand_y_min:.1f}')

    # Prepare smooth, watertight adult right mandible & right maxilla (with sockets filled!)
    print('Voxel-remeshing high-res Z-Anatomy mandible & maxilla for crisp smooth surfaces...')
    md_clean = repair_watertight_voxel(md_raw, voxel_size=0.48, target_tris=12000)
    mx_clean = repair_watertight_voxel(mx_raw, voxel_size=0.48, target_tris=10000)

    # Fill empty adult root sockets inside bone so child alveolar bone is solid behind the window
    print('Filling empty adult sockets & carving smooth buccal windows + exact outer bone overlays...')
    solid_jaws = {}
    for jaw, bone_m in (('lower', md_clean), ('upper', mx_clean)):
        M = to_manifold(bone_m)
        for t in PERM_ALL[:7]:
            r = base_teeth[(jaw, t)]['root']
            if r is not None:
                M = M + to_manifold(r)
        solid_jaws[jaw] = from_manifold(M)

    lower_cutter = build_smooth_buccal_cutter(base_teeth, 'lower', mand_y_min=mand_y_min)
    upper_cutter = build_smooth_buccal_cutter(base_teeth, 'upper')

    lower_win_base, lower_ov_base = build_jaw_pair(solid_jaws['lower'], lower_cutter, keep_right_only=True)
    upper_win_base, upper_ov_base = build_jaw_pair(solid_jaws['upper'], upper_cutter, keep_right_only=True, max_y=1575.0)
    lower_gum_base = build_gum_collar(solid_jaws['lower'], base_teeth, 'lower')
    upper_gum_base = build_gum_collar(solid_jaws['upper'], base_teeth, 'upper')

    print(f'Lower window: {len(lower_win_base.vertices)}v | Lower overlay: {len(lower_ov_base.vertices)}v | Lower gum: {len(lower_gum_base.vertices)}v')
    print(f'Upper window: {len(upper_win_base.vertices)}v | Upper overlay: {len(upper_ov_base.vertices)}v | Upper gum: {len(upper_gum_base.vertices)}v')

    # Precompute warm cortical + golden cancellous bevel vertex colours on window bones
    lower_win_vcols = fast_bone_vcols(lower_win_base.vertices, lower_cutter)
    upper_win_vcols = fast_bone_vcols(upper_win_base.vertices, upper_cutter)

    # Fixed global centre (from age 9.5 mid-stage) so camera never jumps between ages!
    mid_all = np.vstack([
        deform_pts(lower_win_base.vertices, 9.5, 'lower'),
        deform_pts(upper_win_base.vertices, 9.5, 'upper'),
    ])
    centre_mm = 0.5 * (mid_all.min(0) + mid_all.max(0))
    print('Global model centre (mm):', np.round(centre_mm, 2))

    import zipfile
    stl_out_dir = Path(args.stl_dir) if args.stl_dir else None
    if stl_out_dir is not None:
        stl_out_dir.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------------------------
    # PART A: Export 7 High-Res Static Per-Age GLBs (age-6-5.glb .. age-12-5.glb)
    #         and optional v2 1.5x multi-part STL print zips
    # -------------------------------------------------------------------------
    for age in AGES:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        m_bone  = make_vcol_material('bone', roughness=0.58)
        m_ov    = make_vcol_material('bone_overlay', roughness=0.45, alpha=COL_BONE_OV[3], base_rgba=COL_BONE_OV)
        m_gum   = make_vcol_material('gum', roughness=0.40, alpha=COL_GUM[3], base_rgba=COL_GUM)
        m_adult = make_vcol_material('teeth', roughness=0.21)
        m_baby  = make_vcol_material('baby-teeth', roughness=0.25)
        stl_parts = {}

        for jaw, win_b, ov_b, gum_b, win_vc in (
            ('lower', lower_win_base, lower_ov_base, lower_gum_base, lower_win_vcols),
            ('upper', upper_win_base, upper_ov_base, upper_gum_base, upper_win_vcols),
        ):
            w_m = trimesh.Trimesh(deform_pts(win_b.vertices, age, jaw), win_b.faces, process=False)
            o_m = trimesh.Trimesh(deform_pts(ov_b.vertices, age, jaw), ov_b.faces, process=False)
            g_m = trimesh.Trimesh(deform_pts(gum_b.vertices, age, jaw), gum_b.faces, process=False)
            create_mesh_obj(f'{jaw}-bone', w_m, m_bone, vcol_fn=lambda _, c=win_vc: c, centre_mm=centre_mm)
            create_mesh_obj(f'{jaw}-bone-overlay', o_m, m_ov, vcol_fn=None, centre_mm=centre_mm)
            create_mesh_obj(f'{jaw}-gum', g_m, m_gum, vcol_fn=None, centre_mm=centre_mm)
            stl_parts[f'{jaw}-bone.stl'] = w_m

        for jaw in ('upper', 'lower'):
            adult_meshes, adult_cols = [], []
            for t in PERM_ALL:
                st = perm_state(jaw, t, age, timings, base_teeth, pivot_z, growth_fn, adult_go_pg, float(gonion[2]))
                if not st['visible']:
                    continue
                b = base_teeth[(jaw, t)]
                a, cej, tip = b['axis'], b['cej'], b['tip']
                if b['crown'] is not None and st['crown_s'] > 0.01:
                    cm = b['crown'].copy()
                    v = cm.vertices.copy()
                    s_rel = (v - tip) @ a
                    v = v + np.outer(s_rel * (st['crown_s'] - 1.0), a) + st['shift']
                    cm.vertices = v
                    adult_meshes.append(cm)
                    adult_cols.append(tooth_vcols(b['crown'].vertices, COL_ADULT_CROWN, COL_ADULT_ROOT, cej, a, is_crown=True))
                if b['root'] is not None and st['root_s'] > 0.01:
                    rm = b['root'].copy()
                    v = rm.vertices.copy()
                    s_rel = (v - cej) @ a
                    v = v + np.outer(s_rel * (st['root_s'] - 1.0), a) + st['shift']
                    rm.vertices = v
                    adult_meshes.append(rm)
                    adult_cols.append(tooth_vcols(b['root'].vertices, COL_ADULT_CROWN, COL_ADULT_ROOT, cej, a, is_crown=False))

            if adult_meshes:
                merged = trimesh.util.concatenate(adult_meshes)
                vc = np.vstack(adult_cols)
                create_mesh_obj(f'{jaw}-adult-teeth', merged, m_adult, vcol_fn=lambda _, c=vc: c, centre_mm=centre_mm, auto_smooth_deg=36.0)
                stl_parts[f'{jaw}-adult-teeth.stl'] = merged

            baby_meshes, baby_cols = [], []
            for name, _ in BABY:
                st = baby_state(jaw, name, age, timings)
                if not st['visible']:
                    continue
                b = baby_teeth[(jaw, name)]
                a, cej = b['axis'], b['cej']
                lift_v = a * st['lift']
                if b['crown'] is not None:
                    cm = b['crown'].copy()
                    cm.apply_translation(lift_v)
                    baby_meshes.append(cm)
                    baby_cols.append(tooth_vcols(b['crown'].vertices, COL_BABY_CROWN, COL_BABY_ROOT, cej, a, is_crown=True))
                if b['root'] is not None and st['root_s'] > 0.02:
                    rm = b['root'].copy()
                    v = rm.vertices.copy()
                    s_rel = (v - cej) @ a
                    v = v + np.outer(s_rel * (st['root_s'] - 1.0), a) + lift_v
                    rm.vertices = v
                    baby_meshes.append(rm)
                    baby_cols.append(tooth_vcols(b['root'].vertices, COL_BABY_CROWN, COL_BABY_ROOT, cej, a, is_crown=False))

            if baby_meshes:
                merged = trimesh.util.concatenate(baby_meshes)
                vc = np.vstack(baby_cols)
                create_mesh_obj(f'{jaw}-baby-teeth', merged, m_baby, vcol_fn=lambda _, c=vc: c, centre_mm=centre_mm, auto_smooth_deg=36.0)
                stl_parts[f'{jaw}-baby-teeth.stl'] = merged

        tag = f'age-{str(age).replace(".", "-")}'
        out_path = str(OUT / f'{tag}.glb')
        bpy.ops.export_scene.gltf(
            filepath=out_path,
            export_format='GLB',
            export_animations=False,
            export_normals=True,
            export_materials='EXPORT',
            export_yup=True,
        )
        print(f'Exported static {tag}.glb')

        if stl_out_dir is not None:
            zip_path = stl_out_dir / f'vivatheca-dental-development-{tag}-1.5x.zip'
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for fname, m_mm in sorted(stl_parts.items()):
                    # 1.5x life size in millimetres, Z-up print coordinates matching Vivatheca /print
                    v_print = to_bl((m_mm.vertices - centre_mm) * 1.5)
                    pm = trimesh.Trimesh(v_print, m_mm.faces, process=False)
                    zf.writestr(fname, pm.export(file_type='stl'))
            print(f'Exported v2 1.5x STL zip: {zip_path.name} ({len(stl_parts)} parts)')

    # -------------------------------------------------------------------------
    # PART B: Export Unified Smoothly Animated Timeline GLB (6.5 -> 12.5 years)
    #         Clip name: `DevelopmentTimeline` (0..288 frames = 0.0..12.0 s)
    # -------------------------------------------------------------------------
    print('Building unified continuously animated mixed-dentition-timeline.glb...')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = END_FRAME

    m_bone  = make_vcol_material('bone', roughness=0.58)
    m_ov    = make_vcol_material('bone_overlay', roughness=0.45, alpha=COL_BONE_OV[3], base_rgba=COL_BONE_OV)
    m_gum   = make_vcol_material('gum', roughness=0.40, alpha=COL_GUM[3], base_rgba=COL_GUM)
    m_adult = make_vcol_material('teeth', roughness=0.21)
    m_baby  = make_vcol_material('baby-teeth', roughness=0.25)

    # 2-bone skinned child-to-adolescent jaw rigs in Blender Z-up:
    #   +X = left, +Y = posterior (-Z_ant), +Z = superior (+Y_up)
    #   With jaw_back head->tail along +Y_bl (roll=0):
    #     bone local X = world X_bl (1.0)
    #     bone local Y = world Y_bl (posterior length scale kp!)
    #     bone local Z = world Z_bl (vertical ramus height scale rr!)
    def build_growing_jaw_rig(jaw, win_b, ov_b, gum_b, win_vc):
        arm_data = bpy.data.armatures.new(f'{jaw}_jaw_arm')
        arm_obj = bpy.data.objects.new(f'{jaw}_jaw_rig', arm_data)
        bpy.context.collection.objects.link(arm_obj)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode='EDIT')

        piv_mm = np.array([0.0, occ_lower_y if jaw == 'lower' else float(win_b.vertices[:, 1].mean()), pivot_z])
        piv_bl = to_bl((piv_mm - centre_mm) * MM)

        b_front = arm_data.edit_bones.new('jaw_front')
        b_front.head = (0.0, 0.0, 0.0)
        b_front.tail = (0.0, 0.02, 0.0)
        b_front.roll = 0.0

        b_back = arm_data.edit_bones.new('jaw_back')
        b_back.head = tuple(piv_bl.tolist())
        b_back.tail = (piv_bl[0], piv_bl[1] + 0.025, piv_bl[2])
        b_back.roll = 0.0
        b_back.parent = b_front
        bpy.ops.object.mode_set(mode='OBJECT')

        for suffix, mesh_b, mat, vcol_arr in (
            ('bone', win_b, m_bone, win_vc),
            ('bone-overlay', ov_b, m_ov, None),
            ('gum', gum_b, m_gum, None),
        ):
            obj = create_mesh_obj(
                f'{jaw}-{suffix}', mesh_b, mat,
                vcol_fn=(lambda _, vc=vcol_arr: vc) if vcol_arr is not None else None,
                centre_mm=centre_mm,
            )
            obj.parent = arm_obj
            vg_f = obj.vertex_groups.new(name='jaw_front')
            vg_b = obj.vertex_groups.new(name='jaw_back')
            behind = pivot_z - mesh_b.vertices[:, 2]
            w = np.clip(behind / 12.0, 0.0, 1.0)
            w = w * w * (3.0 - 2.0 * w)
            for vi, wi in enumerate(w):
                wf = float(1.0 - wi)
                wb = float(wi)
                if wf > 1e-4:
                    vg_f.add([vi], wf, 'REPLACE')
                if wb > 1e-4:
                    vg_b.add([vi], wb, 'REPLACE')
            mod = obj.modifiers.new('Armature', 'ARMATURE')
            mod.object = arm_obj

        pb = arm_obj.pose.bones['jaw_back']
        for k_idx in range(13):
            age = AGE_MIN + 0.5 * k_idx
            frame = int(round((age - AGE_MIN) / (AGE_MAX - AGE_MIN) * END_FRAME))
            rb = growth_fn(age, 'go_pg')
            rr = growth_fn(age, 'co_go')
            kp = 1.0 - (1.0 - rb) * adult_go_pg / max(pivot_z - float(gonion[2]), 10.0)
            sz = rr if jaw == 'lower' else 1.0
            pb.scale = (1.0, kp, sz)
            pb.keyframe_insert('scale', frame=frame)
        if arm_obj.animation_data and arm_obj.animation_data.action:
            for fc in arm_obj.animation_data.action.fcurves:
                for kp_pt in fc.keyframe_points:
                    kp_pt.interpolation = 'LINEAR'

    build_growing_jaw_rig('lower', lower_win_base, lower_ov_base, lower_gum_base, lower_win_vcols)
    build_growing_jaw_rig('upper', upper_win_base, upper_ov_base, upper_gum_base, upper_win_vcols)

    sample_ages = [AGE_MIN + 0.25 * k for k in range(25)]
    TINY = 1e-5

    for jaw in ('upper', 'lower'):
        adult_grp = bpy.data.objects.new(f'{jaw}-adult-teeth', None)
        bpy.context.collection.objects.link(adult_grp)
        baby_grp = bpy.data.objects.new(f'{jaw}-baby-teeth', None)
        bpy.context.collection.objects.link(baby_grp)

        # --- Animated Permanent Teeth ---
        for t in PERM_ALL:
            b = base_teeth[(jaw, t)]
            a, tip, cej = b['axis'], b['tip'], b['cej']
            a_bl = to_bl(a)
            q_axis = align_quat_from_axis(a_bl)
            q_inv = q_axis.inverted()

            piv = bpy.data.objects.new(f'{jaw}_perm_{t}', None)
            piv.parent = adult_grp
            bpy.context.collection.objects.link(piv)

            crown_piv = None
            if b['crown'] is not None:
                crown_piv = bpy.data.objects.new(f'{jaw}_perm_{t}_crown_piv', None)
                crown_piv.parent = piv
                crown_piv.location = mathutils.Vector(to_bl((tip - centre_mm) * MM))
                crown_piv.rotation_mode = 'QUATERNION'
                crown_piv.rotation_quaternion = q_axis
                bpy.context.collection.objects.link(crown_piv)

                cm_local = b['crown'].copy()
                v_rel_bl = to_bl((cm_local.vertices - tip) * MM)
                v_loc = np.array([q_inv @ mathutils.Vector(p) for p in v_rel_bl])
                cm_local.vertices = v_loc / MM
                vc_c = tooth_vcols(b['crown'].vertices, COL_ADULT_CROWN, COL_ADULT_ROOT, cej, a, is_crown=True)
                c_obj = create_mesh_obj(f'{jaw}_perm_{t}_crown', cm_local, m_adult, vcol_fn=lambda _, c=vc_c: c, centre_mm=None, auto_smooth_deg=36.0, convert_to_bl=False)
                c_obj.parent = crown_piv

            root_piv = None
            if b['root'] is not None:
                root_piv = bpy.data.objects.new(f'{jaw}_perm_{t}_root_piv', None)
                root_piv.parent = piv
                root_piv.location = mathutils.Vector(to_bl((cej - centre_mm) * MM))
                root_piv.rotation_mode = 'QUATERNION'
                root_piv.rotation_quaternion = q_axis
                bpy.context.collection.objects.link(root_piv)

                rm_local = b['root'].copy()
                v_rel_bl = to_bl((rm_local.vertices - cej) * MM)
                v_loc = np.array([q_inv @ mathutils.Vector(p) for p in v_rel_bl])
                rm_local.vertices = v_loc / MM
                vc_r = tooth_vcols(b['root'].vertices, COL_ADULT_CROWN, COL_ADULT_ROOT, cej, a, is_crown=False)
                r_obj = create_mesh_obj(f'{jaw}_perm_{t}_root', rm_local, m_adult, vcol_fn=lambda _, c=vc_r: c, centre_mm=None, auto_smooth_deg=36.0, convert_to_bl=False)
                r_obj.parent = root_piv

            for age in sample_ages:
                frame = int(round((age - AGE_MIN) / (AGE_MAX - AGE_MIN) * END_FRAME))
                st = perm_state(jaw, t, age, timings, base_teeth, pivot_z, growth_fn, adult_go_pg, float(gonion[2]))
                set_key(piv, frame, loc=tuple(to_bl(st['shift'] * MM).tolist()), interp='LINEAR')
                if crown_piv is not None:
                    if st['visible'] and st['crown_s'] > 0.01:
                        cw = lerp(0.58, 1.0, st['crown_s'])
                        sc = (cw, st['crown_s'], cw)
                    else:
                        sc = (TINY, TINY, TINY)
                    set_key(crown_piv, frame, scale=sc, interp='LINEAR')
                if root_piv is not None:
                    sr = (1.0, st['root_s'], 1.0) if (st['visible'] and st['root_s'] > 0.01) else (TINY, TINY, TINY)
                    set_key(root_piv, frame, scale=sr, interp='LINEAR')

        # --- Animated Baby Teeth ---
        for name, _ in BABY:
            b = baby_teeth[(jaw, name)]
            a, cej = b['axis'], b['cej']
            a_bl = to_bl(a)
            q_axis = align_quat_from_axis(a_bl)
            q_inv = q_axis.inverted()

            piv = bpy.data.objects.new(f'{jaw}_baby_{name}', None)
            piv.parent = baby_grp
            bpy.context.collection.objects.link(piv)

            if b['crown'] is not None:
                vc_c = tooth_vcols(b['crown'].vertices, COL_BABY_CROWN, COL_BABY_ROOT, cej, a, is_crown=True)
                c_obj = create_mesh_obj(f'{jaw}_baby_{name}_crown', b['crown'], m_baby, vcol_fn=lambda _, c=vc_c: c, centre_mm=centre_mm, auto_smooth_deg=36.0, convert_to_bl=True)
                c_obj.parent = piv

            root_piv = None
            if b['root'] is not None:
                root_piv = bpy.data.objects.new(f'{jaw}_baby_{name}_root_piv', None)
                root_piv.parent = piv
                root_piv.location = mathutils.Vector(to_bl((cej - centre_mm) * MM))
                root_piv.rotation_mode = 'QUATERNION'
                root_piv.rotation_quaternion = q_axis
                bpy.context.collection.objects.link(root_piv)

                rm_local = b['root'].copy()
                v_rel_bl = to_bl((rm_local.vertices - cej) * MM)
                v_loc = np.array([q_inv @ mathutils.Vector(p) for p in v_rel_bl])
                rm_local.vertices = v_loc / MM
                vc_r = tooth_vcols(b['root'].vertices, COL_BABY_CROWN, COL_BABY_ROOT, cej, a, is_crown=False)
                r_obj = create_mesh_obj(f'{jaw}_baby_{name}_root', rm_local, m_baby, vcol_fn=lambda _, c=vc_r: c, centre_mm=None, auto_smooth_deg=36.0, convert_to_bl=False)
                r_obj.parent = root_piv

            shed_age = timings[(jaw, name)]['shed']
            b_ages = sorted(set(sample_ages + [max(AGE_MIN, shed_age - 0.06), min(AGE_MAX, shed_age)]))
            for age in b_ages:
                frame = int(round((age - AGE_MIN) / (AGE_MAX - AGE_MIN) * END_FRAME))
                st = baby_state(jaw, name, age, timings)
                loc_v = tuple(to_bl(a * st['lift'] * MM).tolist())
                sc_p = 1.0 if st['visible'] else TINY
                interp_s = 'CONSTANT' if abs(age - shed_age) < 0.08 else 'LINEAR'
                set_key(piv, frame, loc=loc_v, scale=sc_p, interp=interp_s)
                if root_piv is not None:
                    sr = (1.0, st['root_s'], 1.0) if (st['visible'] and st['root_s'] > 0.02) else (TINY, TINY, TINY)
                    set_key(root_piv, frame, scale=sr, interp='LINEAR')

    # Merge every object's action into ONE unified 0..END_FRAME NLA track named 'DevelopmentTimeline'
    for obj in bpy.data.objects:
        if obj.animation_data and obj.animation_data.action:
            track = obj.animation_data.nla_tracks.new()
            track.name = 'DevelopmentTimeline'
            strip = track.strips.new('DevelopmentTimeline', 0, obj.animation_data.action)
            strip.frame_start = 0
            strip.frame_end = END_FRAME
            strip.extrapolation = 'HOLD'
            obj.animation_data.action = None

    if args.out_blend:
        bpy.ops.wm.save_as_mainfile(filepath=args.out_blend)
        print('Saved Blender scene:', args.out_blend)

    timeline_out = str(OUT / 'mixed-dentition-timeline.glb')
    bpy.ops.export_scene.gltf(
        filepath=timeline_out,
        export_format='GLB',
        export_animations=True,
        export_animation_mode='SCENE',
        export_frame_range=True,
        export_frame_step=4,
        export_force_sampling=True,
        export_optimize_animation_size=True,
        export_skins=True,
        export_normals=True,
        export_materials='EXPORT',
        export_yup=True,
    )
    # Merge all exported per-object animations into ONE unified 'DevelopmentTimeline' clip in ~0.15s
    import subprocess
    merge_js = """
const { NodeIO } = require('@gltf-transform/core');
const { ALL_EXTENSIONS } = require('@gltf-transform/extensions');
(async () => {
  const p = process.argv[1];
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
  const doc = await io.read(p);
  const root = doc.getRoot();
  const anims = root.listAnimations();
  if (anims.length > 1) {
    const merged = doc.createAnimation('DevelopmentTimeline');
    for (const a of anims) {
      for (const ch of a.listChannels()) {
        const s = ch.getSampler();
        merged.addSampler(s);
        merged.addChannel(ch);
      }
      a.dispose();
    }
  } else if (anims.length === 1) {
    anims[0].setName('DevelopmentTimeline');
  }
  await io.write(p, doc);
})();
"""
    repo_root = str(HERE.parent.parent)
    subprocess.run(['node', '-e', merge_js, timeline_out], cwd=repo_root, check=True)
    print('Exported unified animated timeline GLB:', timeline_out)


if __name__ == '__main__':
    main()
