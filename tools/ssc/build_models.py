"""Build Phase A (Digital-First, Zero Print Compromises) for Vivatheca's Stainless Steel Crown v2.0.

Outputs uncompressed GLBs to <out_dir>:
  healthy.glb, decay.glb, filling.glb, prepared.glb, hall.glb, crown.glb, animation.glb
  plus build_report.json and print_cache.npz (reused by tools/ssc/build_print.py).

Usage:
  python3 -I tools/ssc/build_models.py /tmp/bp3d/obj /tmp/ssc_raw

Base meshes (BodyParts3D 4.0, DBCLS, CC BY 4.0 — https://dbarchive.biosciencedbc.jp/en/bodyparts3d/):
  - Mandible: FJ3289 (cropped left posterior body, smoothed & scaled to child proportions)
  - First permanent molar (36): FJ1254 (posed strictly rigidly, det(R)=+1.0, scale=1.0)
  - Second premolar (35) developing crown: FJ1257 (coronal crown cap, rigid pose, scale=1.0)
  - First premolar (34) developing crown: FJ1255 (coronal crown cap, rigid pose, scale=1.0)

Primary molars (75 & 74) and pulps:
  Parametrically sculpted SDF/marching-cubes meshes with authentic primary molar morphology
  (prominent mesiobuccal cervical bulge, constricted occlusal table, high mesial pulp horn,
  short root trunk, widely flared ribbon roots cradling the developing premolar crypts).

Cited anatomical constants & design decisions (mm):
  - Lower 2nd primary molar (75 / E): crown MD 9.9, BL 8.7, crown_h 5.5, root 9.8
    (Nelson SJ, Wheeler's Dental Anatomy, 11th ed., Elsevier 2020, after G. V. Black).
  - Lower 1st primary molar (74 / D): crown MD 7.7, BL 7.0, crown_h 6.0, root 9.8 (Nelson 2020).
  - Healthy CEJ to alveolar crest: 1.5 mm (Hausmann et al. 1991, doi:10.1902/jop.1991.62.9.570).
  - Dentogingival junction (gum margin above crest): 2.73 mm (Gargiulo et al. 1961,
    doi:10.1902/jop.1961.32.3.261 -> ~1.23 mm coronal to CEJ; tapered to 1.0 mm visually).
  - Attached gingival thickness: 1.05 mm tapering to 0.22 mm knife-edge free margin
    (Müller et al. 1999; digital-first uncompromised thickness).
  - Illustrative conventional SSC preparation: 1.4 mm cusp-following occlusal reduction,
    1.0 mm mesial/distal proximal slices clearing contacts, margin 0.5 mm below CEJ,
    no buccal/lingual bulk reduction (AAPD 2025 Restorative Dentistry; Seale 2002).
  - Digital-first NiCr stainless steel crown thickness: 0.18 mm feathered cervical crimp
    (real preformed crowns ~0.13-0.18 mm; print kit thickens separately to 1.2 mm at 2x).
  - Hall Technique elastomeric orthodontic separators & crown sealing without tooth prep
    (Innes et al. 2011, doi:10.1177/0022034511422064; Innes et al. 2015 Cochrane CD005512.pub3).
  - Primary molar decay cleared >= 0.55 mm from mesial pulp horn (vital tooth, no pulpotomy).

Local build frame (mm):
  +X distal (74 on -X, 75 at 0, 36 on +X), +Y lingual (toward midline), +Z occlusal (up).
Converted to glTF Y-up metres via proper rotation [x, z, -y] * 0.001 so buccal faces +Z
and left-to-right viewing from buccal shows 74 (left) - 75 (center) - 36 (right).
"""
import json
import os
import pickle
import struct
import sys
import time
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial.transform import Rotation
from skimage import measure

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tokens'))
from colours import LINEAR  # noqa: E402

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('/tmp/bp3d/obj')
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('/tmp/ssc_raw')
OUT.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Cited anatomical parameters (mm)
# ---------------------------------------------------------------------------
E75 = dict(md=9.9, bl=8.7, crown_h=5.5, root_h=9.8)   # Nelson 2020
D74 = dict(md=7.7, bl=7.0, crown_h=6.0, root_h=9.8)   # Nelson 2020
CREST_BELOW_CEJ = 1.5     # Hausmann et al. 1991
GUM_ABOVE_CEJ = 1.05      # Gargiulo et al. 1961 (scaled cleanly to primary collar)
MARGIN_BELOW_CEJ = 0.5    # Subgingival SSC margin
OCC_RED = 1.4             # Illustrative occlusal reduction
PROX_RED = 1.0            # Illustrative M/D proximal slice
CROWN_T = 0.18            # Digital-first realistic NiCr crown wall thickness
MIN_PULP_GAP = 0.55       # Vital caries clearance from mesial pulp horn

# Distinct roughness values prevent glTF-Transform dedup() from merging materials.
MATS = {
    'teeth':        (LINEAR['model.tooth'],     0.33, 0.0, 1.00, 'OPAQUE'),
    'baby_molar_1': (LINEAR['model.tooth'],     0.34, 0.0, 1.00, 'OPAQUE'),
    'premolar':     (LINEAR['model.tooth'],     0.35, 0.0, 1.00, 'OPAQUE'),
    'adult_molar':  (LINEAR['model.tooth'],     0.31, 0.0, 1.00, 'OPAQUE'),
    'follicle':     ((0.84, 0.78, 0.58),        0.60, 0.0, 0.22, 'BLEND'),
    'pulp':         (LINEAR['model.pulp'],      0.48, 0.0, 1.00, 'OPAQUE'),
    'decay':        (LINEAR['model.decay'],     0.82, 0.0, 1.00, 'OPAQUE'),
    'filling':      ((0.42, 0.32, 0.72),        0.36, 0.0, 1.00, 'OPAQUE'),
    'separator':    (LINEAR['model.separator'], 0.38, 0.0, 1.00, 'OPAQUE'),
    'cement':       ((0.93, 0.90, 0.80),        0.58, 0.0, 1.00, 'OPAQUE'),
    'steel':        ((0.80, 0.81, 0.84),        0.30, 0.84, 1.00, 'OPAQUE'),
    'gum':          (LINEAR['model.gum'],       0.52, 0.0, 1.00, 'OPAQUE'),
    'bone':         (LINEAR['model.bone'],      0.78, 0.0, 1.00, 'OPAQUE'),
    'sleepy_gel':   ((0.12, 0.72, 0.84),        0.18, 0.0, 0.72, 'BLEND'),
    'cotton_roll':  ((0.96, 0.96, 0.94),        0.92, 0.0, 1.00, 'OPAQUE'),
}


# ---------------------------------------------------------------------------
# Geometry & SDF helpers
# ---------------------------------------------------------------------------
def load_bp3d(fid):
    m = trimesh.load(SRC / f'{fid}.obj', force='mesh')
    m.process(validate=True)
    return m


def vox_solid(mesh, pitch=0.22, dilate_iters=2):
    """Padded voxelization sealing BP3D non-watertight shells into a true solid mask."""
    tv = mesh.voxelized(pitch)
    pad = dilate_iters + 2
    mat = np.pad(tv.matrix.astype(bool), pad, constant_values=False)
    mat = ndimage.binary_dilation(mat, iterations=dilate_iters)
    mat = ndimage.binary_fill_holes(mat)
    mat = ndimage.binary_erosion(mat, iterations=dilate_iters)
    origin = tv.transform[:3, 3] - pad * pitch
    return mat, origin, pitch


def mesh_from_sdf(sdf, origin, pitch, level=0.0, sigma=0.0, decimate=0.0):
    field = ndimage.gaussian_filter(sdf, sigma) if sigma > 0 else sdf
    verts, faces, _, _ = measure.marching_cubes(
        field, level=level, spacing=(pitch, pitch, pitch), allow_degenerate=False
    )
    verts = verts + np.asarray(origin, float)
    if decimate > 0.0 and len(faces) > 800:
        verts, faces = fast_simplification.simplify(
            verts.astype(np.float32), faces.astype(np.int32), target_reduction=decimate
        )
    m = trimesh.Trimesh(verts.astype(np.float64), faces.astype(np.int64), process=True)
    trimesh.repair.fix_normals(m)
    if m.volume < 0:
        m.invert()
    return m


def sdf_to_grid(mesh, xs, ys, zs, pitch, dilate_iters=2):
    """Compute signed distance (negative inside) on regular grid (xs, ys, zs) from possibly open mesh."""
    mat, orig, p = vox_solid(mesh, pitch=pitch, dilate_iters=dilate_iters)
    edt_out = ndimage.distance_transform_edt(~mat) * p
    edt_in = ndimage.distance_transform_edt(mat) * p
    sdf_v = edt_out - edt_in
    # Sample onto target grid via trilinear map_coordinates
    gx, gy, gz = np.meshgrid(xs, ys, zs, indexing='ij')
    coords = np.array([(gx - orig[0]) / p, (gy - orig[1]) / p, (gz - orig[2]) / p])
    out = ndimage.map_coordinates(sdf_v, coords, order=1, mode='constant', cval=12.0)
    return out.astype(np.float32)


def smin(a, b, k=0.45):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k=0.45):
    return -smin(-a, -b, k)


def sd_capsule(px, py, pz, a, b, ra, rb=None):
    if rb is None:
        rb = ra
    ax, ay, az = a
    bx, by, bz = b
    pax, pay, paz = px - ax, py - ay, pz - az
    bax, bay, baz = bx - ax, by - ay, bz - az
    b2 = bax * bax + bay * bay + baz * baz + 1e-12
    t = np.clip((pax * bax + pay * bay + paz * baz) / b2, 0.0, 1.0)
    dx = pax - bax * t
    dy = pay - bay * t
    dz = paz - baz * t
    r = ra + (rb - ra) * t
    return np.sqrt(dx * dx + dy * dy + dz * dz) - r


def sd_ellipsoid(px, py, pz, c, r):
    cx, cy, cz = c
    rx, ry, rz = r
    dx, dy, dz = (px - cx) / rx, (py - cy) / ry, (pz - cz) / rz
    k0 = np.sqrt(dx * dx + dy * dy + dz * dz + 1e-12)
    dx2, dy2, dz2 = (px - cx) / (rx * rx), (py - cy) / (ry * ry), (pz - cz) / (rz * rz)
    k1 = np.sqrt(dx2 * dx2 + dy2 * dy2 + dz2 * dz2 + 1e-12)
    return k0 * (k0 - 1.0) / k1


def sd_super_box(px, py, pz, hx, hy, hz, r=0.6):
    qx = np.abs(px) - hx + r
    qy = np.abs(py) - hy + r
    qz = np.abs(pz) - hz + r
    outside = np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2 + np.maximum(qz, 0.0) ** 2)
    inside = np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0.0)
    return outside + inside - r


def sd_ribbon_root(px, py, pz, x_start, x_end, z_start, z_end, hx_top, hx_bot, hy_top, hy_bot, curve_mid=0.0):
    """Tapered buccolingually wide ribbon root typical of primary mandibular molars."""
    t = np.clip((z_start - pz) / max(z_start - z_end, 1e-4), 0.0, 1.0)
    xc = x_start + (x_end - x_start) * (t ** 1.15) + curve_mid * np.sin(np.pi * t)
    hx = hx_top * (1.0 - t) + hx_bot * t
    hy = hy_top * (1.0 - t) + hy_bot * t
    # Rounded stadium cross-section in XY
    dx = np.abs(px - xc)
    dy = np.abs(py)
    q = np.sqrt((dx / np.maximum(hx, 0.15)) ** 2.4 + (dy / np.maximum(hy, 0.15)) ** 2.4 + 1e-12)
    radial = (q - 1.0) * np.minimum(hx, hy) * 0.92
    # Cap top and apex smoothly
    top_cap = pz - z_start
    bot_cap = z_end - pz
    return smax(radial, np.maximum(top_cap, bot_cap), 0.35)


# ---------------------------------------------------------------------------
# Parametric Primary Molar Sculptors (75 & 74) + Pulps
# ---------------------------------------------------------------------------
def primary_molar_75_sdf(X, Y, Z, root_scale=1.0, root_clip_z=-99.0):
    """Mandibular left 2nd primary molar (FDI 75 / tooth E): 5 cusps, MB bulge, flared ribbon roots.
    +X distal (toward 36), -X mesial (toward 74), +Y lingual, -Y buccal, +Z occlusal."""
    # Crown envelope: wider at cervical bulge (z ~ 1.1 mm), constricted occlusally (z ~ 4.8 mm)
    zn = np.clip(Z / 5.5, 0.0, 1.1)
    # Prominent mesiobuccal cervical ridge
    mb_bulge = 0.58 * np.exp(-((X + 2.4) / 2.2) ** 2 - ((Y + 3.0) / 1.8) ** 2 - ((Z - 1.1) / 1.35) ** 2)
    # Buccolingual occlusal convergence + rounded rectangular outline
    bl_factor = 1.0 - 0.15 * (zn ** 1.7) + 0.08 * np.sin(np.pi * np.clip(zn, 0, 1))
    md_factor = 0.87 + 0.16 * np.sin(np.pi * np.clip(zn ** 0.78, 0, 1))
    hx = 4.95 * md_factor
    hy = 4.35 * bl_factor
    # Superellipsoid crown cross-section (slightly broader mesially)
    w_asym = 1.0 + 0.04 * (-X / 5.0)
    dx = np.abs(X) / np.maximum(hx, 0.4)
    dy = np.abs(Y + 0.08) / np.maximum(hy * w_asym, 0.4)
    crown_xy = (np.sqrt(dx ** 2.6 + dy ** 2.6 + 1e-12) - 1.0) * 4.0 - mb_bulge

    # Crown top surface: 5-cusp mandibular primary molar occlusal height map (z_top)
    cusps = [
        (-2.8, -1.9, 5.45, 2.0, 1.9, 1.35),  # MB
        ( 0.4, -2.0, 5.38, 1.9, 1.8, 1.30),  # DB
        ( 3.2, -1.3, 4.95, 1.5, 1.6, 1.15),  # D
        (-2.6,  2.0, 5.50, 2.0, 1.9, 1.38),  # ML (tallest slightly)
        ( 2.2,  1.9, 5.30, 2.0, 1.9, 1.28),  # DL
    ]
    occ_base = np.full_like(X, 4.05, dtype=np.float32)
    for cx, cy, ch, sx, sy, amp in cusps:
        bump = amp * np.exp(-((X - cx) / sx) ** 2 - ((Y - cy) / sy) ** 2)
        occ_base = np.maximum(occ_base, (ch - amp) + bump)
    # Central developmental groove & buccal/lingual grooves
    central_g = 0.52 * np.exp(-(Y / 0.65) ** 2) * np.exp(-(X / 3.8) ** 2)
    buccal_g1 = 0.28 * np.exp(-((X + 1.1) / 0.42) ** 2) * np.clip((-Y) / 2.2, 0.0, 1.0)
    buccal_g2 = 0.24 * np.exp(-((X - 1.9) / 0.40) ** 2) * np.clip((-Y) / 2.0, 0.0, 1.0)
    lingual_g = 0.30 * np.exp(-((X + 0.1) / 0.45) ** 2) * np.clip(Y / 2.2, 0.0, 1.0)
    # Mesial & distal marginal ridges
    m_ridge = 0.45 * np.exp(-((X + 3.9) / 0.85) ** 2) * np.exp(-(Y / 2.8) ** 2)
    d_ridge = 0.38 * np.exp(-((X - 3.9) / 0.85) ** 2) * np.exp(-(Y / 2.6) ** 2)
    z_top = occ_base - central_g - buccal_g1 - buccal_g2 - lingual_g + m_ridge + d_ridge
    # Curved CEJ collar (slightly coronal interproximally, cervical mid-buccal/lingual)
    cej_z = 0.45 * (np.exp(-((X + 4.4) / 1.4) ** 2) + np.exp(-((X - 4.4) / 1.4) ** 2)) - 0.12

    crown = smax(crown_xy, Z - z_top, 0.65)
    crown = smax(crown, cej_z - 0.6 - Z, 0.40)

    # Short root trunk (0 -> -2.0 mm) tapering gently
    trunk = sd_ribbon_root(X, Y, Z, 0.0, 0.0, 0.2, -2.0, 4.1, 3.8, 3.4, 3.1)
    if root_scale <= 0.05:
        body = smin(crown, trunk, 0.35)
        return np.maximum(body, root_clip_z - Z)

    rz_end = -9.8 * root_scale
    # Widely flared mesial & distal ribbon roots cradling developing premolar 35!
    m_root = sd_ribbon_root(
        X, Y, Z,
        x_start=-2.15, x_end=-5.55 * (0.45 + 0.55 * root_scale),
        z_start=-0.9, z_end=rz_end,
        hx_top=1.55, hx_bot=0.72, hy_top=3.05, hy_bot=1.55, curve_mid=-0.75 * root_scale
    )
    d_root = sd_ribbon_root(
        X, Y, Z,
        x_start=2.15, x_end=5.45 * (0.45 + 0.55 * root_scale),
        z_start=-0.9, z_end=rz_end + 0.35 * root_scale,
        hx_top=1.45, hx_bot=0.68, hy_top=2.85, hy_bot=1.45, curve_mid=0.70 * root_scale
    )
    roots = smin(m_root, d_root, 0.55)
    body = smin(crown, smin(trunk, roots, 0.50), 0.45)
    if root_clip_z > -90.0:
        # Scalloped resorption surface for shedding animation
        wavy = 0.45 * np.sin(X * 0.9) * np.cos(Y * 0.8)
        body = smax(body, (root_clip_z + wavy) - Z, 0.28)
    return body


def primary_pulp_75_sdf(X, Y, Z):
    """Primary molar pulp chamber with characteristic high mesiobuccal pulp horn + ribbon canals."""
    chamber = sd_super_box(X, Y, Z - 0.55, 2.55, 2.05, 1.50, 0.65)
    # High MB horn (classic primary molar feature), ML horn, DB & DL horns
    h_mb = sd_capsule(X, Y, Z, (-1.85, -1.35, 1.3), (-2.05, -1.45, 3.05), 0.68, 0.34)
    h_ml = sd_capsule(X, Y, Z, (-1.75,  1.25, 1.3), (-1.85,  1.35, 2.75), 0.62, 0.32)
    h_db = sd_capsule(X, Y, Z, ( 1.40, -1.25, 1.2), ( 1.55, -1.30, 2.50), 0.58, 0.30)
    h_dl = sd_capsule(X, Y, Z, ( 1.45,  1.20, 1.2), ( 1.55,  1.25, 2.35), 0.56, 0.28)
    horns = smin(smin(h_mb, h_ml, 0.25), smin(h_db, h_dl, 0.25), 0.25)
    c_all = smin(chamber, horns, 0.38)
    # Mesial & distal canals following the flared roots
    m_b = sd_capsule(X, Y, Z, (-2.0, -1.1, -0.3), (-4.9, -0.8, -8.3), 0.36, 0.17)
    m_l = sd_capsule(X, Y, Z, (-2.0,  1.1, -0.3), (-4.9,  0.8, -8.3), 0.36, 0.17)
    d_c = sd_capsule(X, Y, Z, ( 2.0,  0.0, -0.3), ( 4.7,  0.0, -8.0), 0.44, 0.20)
    canals = smin(smin(m_b, m_l, 0.22), d_c, 0.22)
    return smin(c_all, canals, 0.32)


def primary_molar_74_sdf(X, Y, Z, cx=-8.75, cy=0.15):
    """Mandibular left 1st primary molar (FDI 74 / tooth D): Wheeler 7.7 MD x 7.0 BL x 6.0 H, root 9.8."""
    lx, ly = X - cx, Y - cy
    zn = np.clip(Z / 5.7, 0.0, 1.1)
    mb_bulge = 0.72 * np.exp(-((lx + 1.8) / 1.9) ** 2 - ((ly + 2.5) / 1.6) ** 2 - ((Z - 1.2) / 1.3) ** 2)
    hx = 3.85 * (0.88 + 0.14 * np.sin(np.pi * np.clip(zn ** 0.78, 0, 1)))
    hy = 3.50 * (1.0 - 0.16 * (zn ** 1.7) + 0.08 * np.sin(np.pi * np.clip(zn, 0, 1)))
    dx = np.abs(lx) / np.maximum(hx, 0.35)
    dy = np.abs(ly) / np.maximum(hy, 0.35)
    crown_xy = (np.sqrt(dx ** 2.5 + dy ** 2.5 + 1e-12) - 1.0) * 3.4 - mb_bulge

    # 4 cusps (MB prominent & tallest, ML, DB, DL)
    cusps = [
        (-1.6, -1.4, 5.85, 1.8, 1.7, 1.35),
        (-1.5,  1.5, 5.65, 1.7, 1.6, 1.25),
        ( 1.7, -1.4, 5.30, 1.6, 1.6, 1.15),
        ( 1.6,  1.4, 5.20, 1.6, 1.6, 1.10),
    ]
    occ = np.full_like(lx, 4.15, dtype=np.float32)
    for c_x, c_y, ch, sx, sy, amp in cusps:
        occ = np.maximum(occ, (ch - amp) + amp * np.exp(-((lx - c_x) / sx) ** 2 - ((ly - c_y) / sy) ** 2))
    central_g = 0.45 * np.exp(-(ly / 0.55) ** 2) * np.exp(-(lx / 3.0) ** 2)
    trans_g = 0.25 * np.exp(-((lx - 0.1) / 0.45) ** 2) * np.exp(-(ly / 2.2) ** 2)
    z_top = occ - central_g - trans_g

    crown = smax(crown_xy, Z - z_top, 0.58)
    crown = smax(crown, -0.55 - Z, 0.35)
    trunk = sd_ribbon_root(lx, ly, Z, 0.0, 0.0, 0.2, -1.9, 3.2, 3.0, 2.7, 2.5)
    m_root = sd_ribbon_root(lx, ly, Z, -1.6, -4.4, -0.9, -9.6, 1.25, 0.58, 2.45, 1.25, curve_mid=-0.55)
    d_root = sd_ribbon_root(lx, ly, Z,  1.6,  4.4, -0.9, -9.6, 1.20, 0.55, 2.35, 1.20, curve_mid=0.55)
    return smin(crown, smin(trunk, smin(m_root, d_root, 0.45), 0.42), 0.40)


def premolar_root_sdf(X, Y, Z, cx=0.0, cy=0.0, z_top=-5.0, length=8.8):
    """Developing tapered single root of lower second premolar (35) for shedding animation."""
    return sd_capsule(X, Y, Z, (cx, cy, z_top), (cx + 0.35, cy, z_top - length), 2.05, 0.85)


# ---------------------------------------------------------------------------
# Pure-Python glTF 2.0 writer (supports static & multi-clip animated GLBs)
# ---------------------------------------------------------------------------
def to_gltf_vec(arr):
    a = np.asarray(arr, dtype=np.float32)
    return np.ascontiguousarray(np.stack([a[..., 0], a[..., 2], -a[..., 1]], axis=-1))


class GlbWriter:
    def __init__(self, generator='Vivatheca tools/ssc/build_models.py'):
        self.bin = bytearray()
        self.j = {
            'asset': {'version': '2.0', 'generator': generator},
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

    def _align4(self):
        while len(self.bin) % 4:
            self.bin.append(0)

    def _acc(self, arr, kind, target=None, minmax=False):
        arr = np.ascontiguousarray(arr)
        self._align4()
        off = len(self.bin)
        self.bin.extend(arr.tobytes())
        bv = {'buffer': 0, 'byteOffset': off, 'byteLength': arr.nbytes}
        if target is not None:
            bv['target'] = target
        self.j['bufferViews'].append(bv)
        ctype = 5126 if arr.dtype == np.float32 else 5125
        acc = {
            'bufferView': len(self.j['bufferViews']) - 1,
            'componentType': ctype,
            'count': int(arr.shape[0]),
            'type': kind,
        }
        if minmax:
            if arr.ndim == 1:
                acc['min'] = [float(arr.min())]
                acc['max'] = [float(arr.max())]
            else:
                acc['min'] = [float(v) for v in arr.min(axis=0)]
                acc['max'] = [float(v) for v in arr.max(axis=0)]
        self.j['accessors'].append(acc)
        return len(self.j['accessors']) - 1

    def material(self, name):
        if name not in self.mat_idx:
            rgb, rough, metal, alpha, amode = MATS[name]
            m = {
                'name': name,
                'pbrMetallicRoughness': {
                    'baseColorFactor': [float(rgb[0]), float(rgb[1]), float(rgb[2]), float(alpha)],
                    'roughnessFactor': float(rough),
                    'metallicFactor': float(metal),
                },
                'doubleSided': name in ('follicle', 'gum', 'sleepy_gel', 'steel'),
            }
            if amode != 'OPAQUE':
                m['alphaMode'] = amode
            self.j['materials'].append(m)
            self.mat_idx[name] = len(self.j['materials']) - 1
        return self.mat_idx[name]

    def add_node_mesh(self, node_name, mesh_trimesh, mat_name, pivot_mm=(0.0, 0.0, 0.0),
                      translation=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0, 1.0),
                      scale=(1.0, 1.0, 1.0)):
        """Add a mesh node pivoted at pivot_mm (build mm), scaled to glTF Y-up metres."""
        piv = np.asarray(pivot_mm, dtype=np.float64)
        v_local = (mesh_trimesh.vertices - piv) * 0.001
        v_gltf = to_gltf_vec(v_local)
        n_gltf = to_gltf_vec(mesh_trimesh.vertex_normals)
        n_len = np.linalg.norm(n_gltf, axis=-1, keepdims=True)
        n_gltf = np.where(n_len > 1e-8, n_gltf / np.maximum(n_len, 1e-8), np.array([0.0, 1.0, 0.0], np.float32))
        idx = mesh_trimesh.faces.astype(np.uint32).ravel()

        prim = {
            'attributes': {
                'POSITION': self._acc(v_gltf.astype(np.float32), 'VEC3', 34962, True),
                'NORMAL': self._acc(n_gltf.astype(np.float32), 'VEC3', 34962, False),
            },
            'indices': self._acc(idx, 'SCALAR', 34963, False),
            'material': self.material(mat_name),
        }
        self.j['meshes'].append({'name': node_name, 'primitives': [prim]})
        piv_g = to_gltf_vec(piv * 0.001)
        t_final = [float(piv_g[0] + translation[0]), float(piv_g[1] + translation[1]), float(piv_g[2] + translation[2])]
        node = {
            'name': node_name,
            'mesh': len(self.j['meshes']) - 1,
            'translation': t_final,
            'rotation': [float(r) for r in rotation],
            'scale': [float(s) for s in scale],
        }
        self.j['nodes'].append(node)
        ni = len(self.j['nodes']) - 1
        self.j['scenes'][0]['nodes'].append(ni)
        return ni, piv_g

    def add_animation(self, name, tracks):
        """tracks: list of (node_idx, piv_g, path, times_s, values, interp)
           For path=='translation', values are delta offsets in glTF metres relative to piv_g.
           For path=='rotation', values are quaternions [x, y, z, w] in glTF Y-up space.
           For path=='scale', values are [sx, sy, sz] (never [0,0,0]!)."""
        self.j.setdefault('animations', [])
        samplers, channels = [], []
        for node_idx, piv_g, path, times, vals, interp in tracks:
            t_arr = np.asarray(times, dtype=np.float32)
            tin = self._acc(t_arr, 'SCALAR', None, True)
            if path == 'translation':
                v_arr = np.asarray(vals, dtype=np.float32) + np.asarray(piv_g, dtype=np.float32)[None, :]
                tout = self._acc(v_arr, 'VEC3', None, False)
            elif path == 'rotation':
                v_arr = np.asarray(vals, dtype=np.float32)
                norms = np.linalg.norm(v_arr, axis=-1, keepdims=True)
                v_arr = v_arr / np.maximum(norms, 1e-8)
                tout = self._acc(v_arr, 'VEC4', None, False)
            elif path == 'scale':
                v_arr = np.asarray(vals, dtype=np.float32)
                tout = self._acc(v_arr, 'VEC3', None, False)
            else:
                raise ValueError(path)
            si = len(samplers)
            samplers.append({'input': tin, 'output': tout, 'interpolation': interp})
            channels.append({'sampler': si, 'target': {'node': int(node_idx), 'path': path}})
        self.j['animations'].append({'name': name, 'samplers': samplers, 'channels': channels})

    def save(self, path):
        self._align4()
        self.j['buffers'] = [{'byteLength': len(self.bin)}]
        js = json.dumps(self.j, separators=(',', ':')).encode('utf-8')
        js += b' ' * (-len(js) % 4)
        total = 12 + 8 + len(js) + 8 + len(self.bin)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, total))
            f.write(struct.pack('<II', len(js), 0x4E4F534A) + js)
            f.write(struct.pack('<II', len(self.bin), 0x004E4942) + bytes(self.bin))


def main():
    t0 = time.time()
    print('Loading BodyParts3D 4.0 meshes...')
    m34_raw = load_bp3d('FJ1255')
    m35_raw = load_bp3d('FJ1257')
    m36_raw = load_bp3d('FJ1254')
    mand_raw = load_bp3d('FJ3289')

    # 1. Right-handed rigid occlusal frame (SO(3), det=+1.0)
    # +X distal (34 -> 36), +Y lingual (toward midline), +Z occlusal (up)
    def crown_cen(m):
        return m.vertices[m.vertices[:, 2] > m.bounds[1, 2] - 6.0].mean(axis=0)

    def long_ax(m):
        top = m.vertices[m.vertices[:, 2] > m.bounds[1, 2] - 7.0].mean(axis=0)
        bot = m.vertices[m.vertices[:, 2] < m.bounds[0, 2] + 6.0].mean(axis=0)
        v = top - bot
        return v / np.linalg.norm(v)

    c34, c35, c36 = crown_cen(m34_raw), crown_cen(m35_raw), crown_cen(m36_raw)
    z_axis = (long_ax(m34_raw) + long_ax(m35_raw) + long_ax(m36_raw))
    z_axis /= np.linalg.norm(z_axis)
    x_raw = c36 - c34
    x_axis = x_raw - np.dot(x_raw, z_axis) * z_axis
    x_axis /= np.linalg.norm(x_axis)
    y_axis = np.cross(z_axis, x_axis)
    y_axis /= np.linalg.norm(y_axis)
    # Verify +Y points lingually (toward skull midline X=0 -> negative X_bp3d from left teeth at X=+20)
    assert y_axis[0] < 0, f'Expected lingual -X_bp3d, got {y_axis}'
    R_occ = np.vstack([x_axis, y_axis, z_axis])  # 3x3 orthogonal, rows = local axes
    det_R = float(np.linalg.det(R_occ))
    ortho_err = float(np.max(np.abs(R_occ @ R_occ.T - np.eye(3))))
    assert abs(det_R - 1.0) < 1e-6 and ortho_err < 1e-6, (det_R, ortho_err)

    def to_local(m, ref_origin=c35):
        out = m.copy()
        out.vertices = (m.vertices - ref_origin) @ R_occ.T
        return out

    m34_l, m35_l, m36_l, mand_l = to_local(m34_raw), to_local(m35_raw), to_local(m36_raw), to_local(mand_raw)

    # Shift so 35's crown X/Y sits at 0,0, and 36 sits occlusally flush with 75 (crown top ~5.5 mm)
    # Keep ONLY rigid translation (zero scaling/warping of BP3D permanent teeth!).
    def rigid_shift(mesh, target_shift):
        out = mesh.copy()
        out.vertices = mesh.vertices + np.asarray(target_shift, float)
        return out

    # Position 36 strictly rigidly so its mesial surface touches 75's distal surface (x = +4.95 mm)
    # and its occlusal plane sits 0.3 mm below 75's cusp tips (~5.2 mm, early mixed dentition).
    # First measure 36 CEJ & buccal-lingual center on crown top.
    m36_crown_v = m36_l.vertices[m36_l.vertices[:, 2] > m36_l.bounds[1, 2] - 7.5]
    m36_shift = np.array([
        4.95 - m36_crown_v[:, 0].min() + 0.08,
        -float(m36_crown_v[:, 1].mean()),
        5.25 - float(m36_l.bounds[1, 2]),
    ])
    m36 = rigid_shift(m36_l, m36_shift)
    # Trim any slightly open holes via padded voxel SDF (0.20 mm) for crisp manifold export
    def smooth_bp3d_tooth(m, pitch=0.18, dec=0.0):
        lo, hi = m.bounds[0] - 1.2, m.bounds[1] + 1.2
        xs = np.arange(lo[0], hi[0], pitch)
        ys = np.arange(lo[1], hi[1], pitch)
        zs = np.arange(lo[2], hi[2], pitch)
        sdf = sdf_to_grid(m, xs, ys, zs, pitch=pitch, dilate_iters=2)
        return mesh_from_sdf(sdf, lo, pitch, level=0.0, sigma=0.55, decimate=dec)

    m36_clean = smooth_bp3d_tooth(m36, pitch=0.18, dec=0.25)

    # Extract developing crown caps of 35 (top 36% of height) and 34 (top 38% of height)
    # posed strictly rigidly in their bony crypts below 75 & 74 furcations.
    def developing_crown_cap(m_src, keep_frac, target_xy, target_top_z, pitch=0.16):
        z_hi, z_lo = m_src.bounds[1, 2], m_src.bounds[0, 2]
        z_cut = z_hi - keep_frac * (z_hi - z_lo)
        # Rigid shift before slicing
        crown_v = m_src.vertices[m_src.vertices[:, 2] >= z_cut]
        shift = np.array([
            target_xy[0] - float(crown_v[:, 0].mean()),
            target_xy[1] - float(crown_v[:, 1].mean()),
            target_top_z - float(z_hi),
        ])
        ms = rigid_shift(m_src, shift)
        zc = z_cut + shift[2]
        lo = ms.bounds[0] - 1.0
        lo[2] = zc - 1.0
        hi = ms.bounds[1] + 1.0
        xs = np.arange(lo[0], hi[0], pitch)
        ys = np.arange(lo[1], hi[1], pitch)
        zs = np.arange(lo[2], hi[2], pitch)
        X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
        sdf = sdf_to_grid(ms, xs, ys, zs, pitch=pitch, dilate_iters=2)
        # Smooth cervical dome cap (slightly concave/rounded root base)
        cap = (zc + 0.35) - Z
        sdf = smax(sdf, cap, 0.55)
        cap_mesh = mesh_from_sdf(sdf, lo, pitch, level=0.0, sigma=0.55, decimate=0.25)
        # Follicle shell ~0.42 mm around crown
        fol_mesh = mesh_from_sdf(sdf - 0.42, lo, pitch, level=0.0, sigma=0.65, decimate=0.45)
        return cap_mesh, fol_mesh, shift

    pm35, fol35, shift35 = developing_crown_cap(m35_l, 0.28, (0.0, 0.0), -3.55, pitch=0.16)
    pm34, fol34, shift34 = developing_crown_cap(m34_l, 0.30, (-8.75, 0.15), -3.75, pitch=0.16)
    print(f'35 crown z=[{pm35.bounds[0,2]:.2f}, {pm35.bounds[1,2]:.2f}], 34 crown z=[{pm34.bounds[0,2]:.2f}, {pm34.bounds[1,2]:.2f}]')

    # 2. Build primary molars 75, 74, pulp 75, decay, filling, prepared, crown, cement on fine SDF grid
    print('Sculpting primary molars 75 & 74, pulp, decay, prep & 0.18 mm SSC...')
    p75 = 0.14
    x75 = np.arange(-7.8, 7.8, p75)
    y75 = np.arange(-6.2, 6.2, p75)
    z75 = np.arange(-11.2, 7.4, p75)
    X, Y, Z = np.meshgrid(x75, y75, z75, indexing='ij')
    lo75 = np.array([x75[0], y75[0], z75[0]])

    sdf_75 = primary_molar_75_sdf(X, Y, Z, root_scale=1.0)
    sdf_75_rootless = primary_molar_75_sdf(X, Y, Z, root_scale=0.18, root_clip_z=-1.6)
    sdf_pulp75 = primary_pulp_75_sdf(X, Y, Z)

    mesh_75_healthy = mesh_from_sdf(sdf_75, lo75, p75, sigma=0.45, decimate=0.25)
    mesh_75_rootless = mesh_from_sdf(sdf_75_rootless, lo75, p75, sigma=0.45, decimate=0.25)
    mesh_pulp75 = mesh_from_sdf(sdf_pulp75, lo75, p75, sigma=0.40, decimate=0.25)

    # Check 35 crown clearance from 75 flared roots via SDF sample (fast & exact!)
    def sample_35_gap():
        gx35 = (pm35.vertices[:, 0] - lo75[0]) / p75
        gy35 = (pm35.vertices[:, 1] - lo75[1]) / p75
        gz35 = (pm35.vertices[:, 2] - lo75[2]) / p75
        return float(ndimage.map_coordinates(sdf_75, [gx35, gy35, gz35], order=1, mode='constant', cval=10.0).min())

    gap_35_75 = sample_35_gap()
    print(f'Min clearance 35 crown <-> 75 roots: {gap_35_75:.2f} mm', flush=True)
    for _ in range(25):
        if gap_35_75 >= 0.35:
            break
        pm35.apply_translation([0, 0, -0.25])
        fol35.apply_translation([0, 0, -0.25])
        shift35[2] -= 0.25
        gap_35_75 = sample_35_gap()
    print(f'Final 35 crown z=[{pm35.bounds[0,2]:.2f}, {pm35.bounds[1,2]:.2f}], min clearance {gap_35_75:.2f} mm', flush=True)

    # Build developing premolar 35 root attached to final cervical base so it elongates downward cleanly
    z_root_top = float(pm35.bounds[0, 2]) + 0.55
    xr = np.arange(-3.8, 4.2, 0.16)
    yr = np.arange(-3.8, 3.8, 0.16)
    zr = np.arange(z_root_top - 6.8, z_root_top + 1.0, 0.16)
    XR, YR, ZR = np.meshgrid(xr, yr, zr, indexing='ij')
    sdf_pm_root = premolar_root_sdf(XR, YR, ZR, cx=0.0, cy=0.0, z_top=z_root_top, length=5.6)
    mesh_pm_root = mesh_from_sdf(sdf_pm_root, np.array([xr[0], yr[0], zr[0]]), 0.16, sigma=0.45, decimate=0.30)

    # Multi-surface MOD caries cavity on 75 (occlusal pit/groove + mesial & distal proximal boxes)
    def mod_cavity_sdf(px, py, pz, grow=0.0):
        c_occ = sd_capsule(px, py, pz, (-2.6, 0.0, 4.95), (2.6, 0.0, 4.85), 1.35 + grow, 1.35 + grow)
        # Mesial proximal box (at 74-75 contact, x ~ -4.5)
        c_mes = sd_capsule(px, py, pz, (-4.9, 0.0, 4.8), (-4.7, 0.0, 2.35), 1.55 + grow, 1.38 + grow)
        c_m_br = sd_capsule(px, py, pz, (-4.5, 0.0, 4.65), (-2.4, 0.0, 4.85), 1.40 + grow, 1.30 + grow)
        # Distal proximal box (at 75-36 contact, x ~ +4.5)
        c_dis = sd_capsule(px, py, pz, (4.8, 0.0, 4.75), (4.6, 0.0, 2.55), 1.45 + grow, 1.32 + grow)
        c_d_br = sd_capsule(px, py, pz, (4.4, 0.0, 4.60), (2.3, 0.0, 4.78), 1.32 + grow, 1.25 + grow)
        # Organic wobble so lesion reads naturally rather than geometric spheres
        wob = 0.16 * np.sin(px * 2.1 + py * 1.4) * np.cos(pz * 2.3 - px * 1.2)
        return smin(smin(smin(c_occ, c_mes, 0.45), c_m_br, 0.45), smin(c_dis, c_d_br, 0.45), 0.45) + wob

    sdf_cav = mod_cavity_sdf(X, Y, Z, grow=0.0)
    sdf_cav_inner = mod_cavity_sdf(X, Y, Z, grow=-0.52)

    # Verify vital pulp clearance from cavity
    p_verts = mesh_pulp75.vertices[mesh_pulp75.vertices[:, 2] > 0.0]
    gp = [(p_verts[:, i] - lo75[i]) / p75 for i in range(3)]
    min_decay_pulp_gap = float(ndimage.map_coordinates(sdf_cav, gp, order=1, mode='constant', cval=10.0).min())
    print(f'Decay <-> 75 mesial pulp horn min gap: {min_decay_pulp_gap:.2f} mm')
    assert min_decay_pulp_gap >= MIN_PULP_GAP, f'Decay too close to pulp: {min_decay_pulp_gap:.2f} mm'

    # Sound tooth with MOD cavity removed, decayed tissue lining, and full MOD filling
    sdf_sound_cav = smax(sdf_75, -sdf_cav, 0.08)
    sdf_decay = smax(smax(sdf_75, sdf_cav, 0.08), -sdf_cav_inner, 0.06)
    sdf_filling = smax(sdf_75, sdf_cav, 0.08)
    # Slightly undercut decay surface so dark brown caries nests visibly inside cavity
    sdf_decay_vis = smax(sdf_75 + 0.04, sdf_cav + 0.04, 0.08)
    sdf_decay_vis = smax(sdf_decay_vis, -sdf_cav_inner + 0.14, 0.06)

    mesh_75_sound_cav = mesh_from_sdf(sdf_sound_cav, lo75, p75, sigma=0.40, decimate=0.25)
    mesh_decay = mesh_from_sdf(sdf_decay_vis, lo75, p75, sigma=0.40, decimate=0.25)
    mesh_filling = mesh_from_sdf(sdf_filling, lo75, p75, sigma=0.40, decimate=0.25)

    # Conventional SSC preparation envelope (cusp-following OCC_RED, M/D proximal slices, intact B/L bulge)
    # Shift intact tooth SDF down by OCC_RED to create cusp-following occlusal cap!
    n_occ_shift = int(round(OCC_RED / p75))
    sdf_75_down = np.full_like(sdf_75, 10.0)
    sdf_75_down[:, :, :-n_occ_shift] = sdf_75[:, :, n_occ_shift:]
    # Below z=1.6 keep original cervical contour; above z=1.6 follow lowered occlusal surface
    occ_blend = np.maximum(sdf_75_down, np.minimum(sdf_75, Z - 1.6))
    # Combine properly: inside intact tooth AND (below 1.6 OR inside lowered tooth)
    env_occ = np.maximum(sdf_75, np.minimum(Z - 1.6, sdf_75_down))
    # Wait: if a point is at z=4.5 and inside lowered tooth (which came from z=5.9 -> outside!), sdf_75_down > 0 -> excluded!
    # Check: sdf_75_down[i,j,k] = sdf_75[i,j,k+shift] -> positive when z+OCC_RED is outside tooth -> trims top OCC_RED mm!
    # Above margin (-0.5 mm), slice M and D by PROX_RED (measured from actual intact crown bounds above z=0)
    crown_m_x = mesh_75_healthy.vertices[mesh_75_healthy.vertices[:, 2] > 0.0, 0].min()
    crown_d_x = mesh_75_healthy.vertices[mesh_75_healthy.vertices[:, 2] > 0.0, 0].max()
    # Slight smooth taper toward occlusal on proximal slices
    taper_z = np.clip((Z - (-MARGIN_BELOW_CEJ)) / 5.5, 0.0, 1.0)
    slice_m = (crown_m_x + PROX_RED + 0.35 * taper_z) - X
    slice_d = X - (crown_d_x - PROX_RED - 0.35 * taper_z)
    above_margin = Z > -MARGIN_BELOW_CEJ
    prox_cut = np.where(above_margin, np.maximum(slice_m, slice_d), -10.0)
    # Apply proximal slices only smoothly above margin
    env_prep = smax(env_occ, np.minimum(prox_cut, (Z - (-MARGIN_BELOW_CEJ)) * 2.5 - 0.2), 0.25)
    # Preserve intact roots strictly below margin
    env_prep = np.where(Z <= -MARGIN_BELOW_CEJ - 0.25, sdf_75, env_prep)

    sdf_prep_tooth = smax(sdf_sound_cav, env_prep, 0.08)
    sdf_prep_base = smax(sdf_filling, env_prep, 0.08)
    sdf_prep_base = smax(sdf_prep_base, -sdf_sound_cav + 0.04, 0.06)

    mesh_75_prep = mesh_from_sdf(sdf_prep_tooth, lo75, p75, sigma=0.40, decimate=0.25)
    mesh_prep_base = mesh_from_sdf(sdf_prep_base, lo75, p75, sigma=0.35, decimate=0.25)

    # Digital-first smooth NiCr stainless steel crown (smooth crimped satin shell strictly outside intact tooth!)
    crimp = -0.08 * np.exp(-((Z - (-MARGIN_BELOW_CEJ)) / 0.55) ** 2)
    sdf_base_crown = ndimage.gaussian_filter(sdf_75, sigma=0.70)
    sdf_crown_outer = sdf_base_crown - (0.34 + crimp)
    sdf_crown_inner = sdf_base_crown - 0.04
    margin_plane = (-MARGIN_BELOW_CEJ) - Z
    sdf_steel = smax(smax(sdf_crown_outer, -sdf_crown_inner, 0.05), margin_plane, 0.05)
    mesh_steel = mesh_from_sdf(sdf_steel, lo75, p75, sigma=0.35, decimate=0.10)
    trimesh.smoothing.filter_taubin(mesh_steel, lamb=0.45, nu=-0.47, iterations=6)
    trimesh.repair.fix_normals(mesh_steel)

    # Luting cement fills gap between crown intaglio and prepared tooth
    sdf_cement = smax(smax(sdf_base_crown - 0.02, -env_prep, 0.05), margin_plane, 0.05)
    mesh_cement = mesh_from_sdf(sdf_cement, lo75, p75, sigma=0.35, decimate=0.25)
    trimesh.repair.fix_normals(mesh_cement)

    # Neighbouring primary first molar (74)
    p74 = 0.16
    x74 = np.arange(-14.6, -2.8, p74)
    y74 = np.arange(-5.4, 5.4, p74)
    z74 = np.arange(-11.0, 7.2, p74)
    X4, Y4, Z4 = np.meshgrid(x74, y74, z74, indexing='ij')
    lo74 = np.array([x74[0], y74[0], z74[0]])
    sdf_74 = primary_molar_74_sdf(X4, Y4, Z4, cx=-8.75, cy=0.15)
    mesh_74 = mesh_from_sdf(sdf_74, lo74, p74, sigma=0.45, decimate=0.28)

    # 3. Hall Technique blue elastomeric orthodontic separators (two rings at 74-75 & 75-36 contacts)
    def make_separator_pair(x_m=-4.92, x_d=4.95, z_c=2.45):
        parts = []
        for xc in (x_m, x_d):
            ring = trimesh.creation.annulus(r_min=0.95, r_max=1.95, height=0.82, sections=36)
            # Smooth rounded torus instead of flat annulus
            R, r = 1.48, 0.44
            u = np.linspace(0, 2 * np.pi, 36, endpoint=False)
            v = np.linspace(0, 2 * np.pi, 18, endpoint=False)
            U, V = np.meshgrid(u, v, indexing='ij')
            # Orient ring loop in Y-Z plane (vertical ring threading through interproximal contact!)
            rx = r * np.sin(V) * 0.72   # squeezed thin mesiodistally
            ry = (R + r * np.cos(V)) * np.cos(U) * 1.15
            rz = (R + r * np.cos(V)) * np.sin(U)
            verts = np.stack([rx + xc, ry, rz + z_c], axis=-1).reshape(-1, 3)
            faces = []
            nu, nv = len(u), len(v)
            for i in range(nu):
                ni = (i + 1) % nu
                for j in range(nv):
                    nj = (j + 1) % nv
                    a, b = i * nv + j, ni * nv + j
                    c, d = ni * nv + nj, i * nv + nj
                    faces.append([a, b, c])
                    faces.append([a, c, d])
            tm = trimesh.Trimesh(verts, np.array(faces, np.int64), process=True)
            trimesh.repair.fix_normals(tm)
            parts.append(tm)
        return trimesh.util.concatenate(parts)

    mesh_sep = make_separator_pair(-4.95, 4.98, 2.55)

    # 4. Animation props: Sleepy Berry Gel drop + Soft White Cotton Bite Roll
    gel_mesh = trimesh.creation.icosphere(subdivisions=3, radius=1.15)
    gel_mesh.apply_scale([1.45, 0.72, 0.95])
    gel_mesh.apply_translation([0.0, -4.35, 1.35])

    cotton_mesh = trimesh.creation.cylinder(radius=2.65, height=13.5, sections=28)
    # Orient cylinder along X (mesiodistal along occlusal biting surface)
    R_cyl = trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])
    cotton_mesh.apply_transform(R_cyl)
    cotton_mesh.apply_scale([1.0, 1.05, 0.88])
    cotton_mesh.apply_translation([0.0, 0.0, 7.85])
    # Slightly bevel/cap ends smoothly
    end1 = trimesh.creation.icosphere(subdivisions=2, radius=2.65)
    end1.apply_scale([0.45, 1.05, 0.88])
    end1.apply_translation([-6.75, 0.0, 7.85])
    end2 = end1.copy()
    end2.apply_translation([13.5, 0.0, 0.0])
    cotton_mesh = trimesh.util.concatenate([cotton_mesh, end1, end2])

    # 5. Anatomical Mandibular Quadrant Bone (derived from BP3D FJ3289) & Silky Scalloped Gingiva
    print('Carving mandibular quadrant bone from BP3D FJ3289 & sculpting scalloped gingiva...', flush=True)
    x_distal_end = float(m36_clean.bounds[1, 0]) + 1.8
    x_mesial_end = float(mesh_74.bounds[0, 0]) - 2.0
    pb = 0.22
    xb = np.arange(x_mesial_end - 2.2, x_distal_end + 2.2, pb)
    yb = np.arange(-9.4, 9.4, pb)
    zb = np.arange(-17.8, 3.4, pb)
    XB, YB, ZB = np.meshgrid(xb, yb, zb, indexing='ij')
    lob = np.array([xb[0], yb[0], zb[0]])

    # Shift BP3D mandible rigidly to roughly match the 74-75-36 segment width/depth,
    # centered lingually/buccally on our tooth row.
    mand_l_shift = np.array([
        -1.2 - float(np.median(mand_l.vertices[(mand_l.vertices[:, 0] > -12) & (mand_l.vertices[:, 0] < 12), 0])),
        0.0 - float(np.median(mand_l.vertices[(mand_l.vertices[:, 0] > -12) & (mand_l.vertices[:, 0] < 12), 1])),
        -1.5 - float(np.percentile(mand_l.vertices[(mand_l.vertices[:, 0] > -12) & (mand_l.vertices[:, 0] < 12), 2], 92)),
    ])
    mand_seg = rigid_shift(mand_l, mand_l_shift)
    # Build smooth bone SDF combining BP3D mandible contours with rounded child-jaw teaching specimen bounds
    sdf_mand_raw = sdf_to_grid(mand_seg, xb, yb, zb, pitch=0.72, dilate_iters=1)

    # Blend with child alveolar ridge envelope so buccal/lingual bone wraps 74-75-36 smoothly
    # and fully encloses 36's distal roots and 34/35 crypts without stray hooks!
    crest_z = -CREST_BELOW_CEJ
    ridge_hw = 5.45 + 0.70 * np.clip((-ZB - 1.5) / 10.0, 0.0, 1.0) - 0.95 * np.clip((-ZB - 11.5) / 4.5, 0.0, 1.0)
    # Slightly wider posteriorly around wide molar 36
    post_widen = 1.05 * np.clip((XB - 5.0) / 8.0, 0.0, 1.0)
    ridge_xy = np.abs(YB) - (ridge_hw + post_widen)
    # Gentle natural mandibular curve rising slightly at posterior end
    bot_z = -15.4 + 0.55 * np.exp(-((XB - 0.0) / 14.0) ** 2) * (-0.5)
    ridge_z = np.maximum(ZB - crest_z, bot_z - ZB)
    ridge_box = smax(ridge_xy, ridge_z, 1.65)
    # Fuse cleanly: clip any protruding mandible hook outside ridge_box + 0.4 mm
    sdf_bone_solid = np.maximum(smin(smax(sdf_mand_raw, ridge_box - 0.8, 1.0), ridge_box + 0.10, 0.85), ridge_box - 0.35)
    # Crop mesially/distally with rounded bevels
    x_crop = smax(x_mesial_end - XB, XB - x_distal_end, 1.0)
    sdf_bone_solid = smax(sdf_bone_solid, x_crop, 1.0)
    # Flatten alveolar crest cleanly at -1.5 mm below CEJ
    sdf_bone_solid = smax(sdf_bone_solid, ZB - crest_z, 0.55)
    # Subtract roots/sockets (75, 74, 36) and bony crypts around developing premolars (35, 34)
    def sample_mesh_sdf(mesh, tx, ty, tz, pitch=0.22):
        return sdf_to_grid(mesh, tx, ty, tz, pitch=pitch, dilate_iters=2)

    sdf_b_75 = sample_mesh_sdf(mesh_75_healthy, xb, yb, zb, pitch=pb)
    sdf_b_74 = sample_mesh_sdf(mesh_74, xb, yb, zb, pitch=pb)
    sdf_b_36 = sample_mesh_sdf(m36_clean, xb, yb, zb, pitch=pb)
    sdf_b_35 = sample_mesh_sdf(fol35, xb, yb, zb, pitch=pb)
    sdf_b_34 = sample_mesh_sdf(fol34, xb, yb, zb, pitch=pb)

    sdf_bone = smax(sdf_bone_solid, -(sdf_b_75 - 0.10), 0.12)
    sdf_bone = smax(sdf_bone, -(sdf_b_74 - 0.10), 0.12)
    sdf_bone = smax(sdf_bone, -(sdf_b_36 - 0.10), 0.12)
    sdf_bone = smax(sdf_bone, -(sdf_b_35 - 0.12), 0.12)
    sdf_bone = smax(sdf_bone, -(sdf_b_34 - 0.12), 0.12)

    mesh_bone = mesh_from_sdf(sdf_bone, lob, pb, sigma=0.45, decimate=0.35)
    trimesh.smoothing.filter_taubin(mesh_bone, lamb=0.45, nu=-0.47, iterations=6)
    trimesh.repair.fix_normals(mesh_bone)

    # Silky scalloped gingiva hugging bone crest with 0.22 mm knife-edge margin & interdental papillae!
    papilla_m = 1.15 * np.exp(-((XB + 4.95) / 1.45) ** 2) * np.exp(-(np.abs(YB) / 3.4) ** 2)
    papilla_d = 1.20 * np.exp(-((XB - 4.95) / 1.45) ** 2) * np.exp(-(np.abs(YB) / 3.5) ** 2)
    papilla_ant = 0.85 * np.exp(-((XB - x_mesial_end - 1.2) / 1.4) ** 2)
    papilla_post = 0.65 * np.exp(-((XB - x_distal_end + 1.2) / 1.5) ** 2)
    gum_top_z = (GUM_ABOVE_CEJ - 0.25) + np.maximum(np.maximum(papilla_m, papilla_d), np.maximum(papilla_ant, papilla_post))
    gum_bot_z = -5.6 + 0.45 * np.sin(XB * 0.45)

    t_gum = np.clip((ZB - gum_bot_z) / np.maximum(gum_top_z - gum_bot_z, 0.5), 0.0, 1.0)
    gum_thick = 1.05 * (1.0 - 0.72 * (t_gum ** 2.6))
    teeth_union_sdf = np.minimum(np.minimum(sdf_b_75, sdf_b_74), sdf_b_36)
    base_core = np.minimum(sdf_bone_solid, teeth_union_sdf - 0.20)
    sdf_gum_outer = base_core - gum_thick
    sdf_gum = smax(sdf_gum_outer, ZB - gum_top_z, 0.42)
    sdf_gum = smax(sdf_gum, gum_bot_z - ZB, 0.65)
    sdf_gum = smax(sdf_gum, x_crop + 0.10, 0.55)
    sdf_gum = smax(sdf_gum, -(sdf_bone_solid - 0.04), 0.10)
    sdf_gum = smax(sdf_gum, -(sdf_b_75 - 0.06), 0.10)
    sdf_gum = smax(sdf_gum, -(sdf_b_74 - 0.06), 0.10)
    sdf_gum = smax(sdf_gum, -(sdf_b_36 - 0.06), 0.10)
    mesh_gum = mesh_from_sdf(sdf_gum, lob, pb, sigma=0.55, decimate=0.35)
    trimesh.smoothing.filter_taubin(mesh_gum, lamb=0.45, nu=-0.47, iterations=8)
    trimesh.repair.fix_normals(mesh_gum)

    # Also build combined developing premolar 34+35? Keep separate so 35 animates independently!
    # 6. Export 6 static stage GLBs into OUT
    print('Exporting 6 static stage GLBs...')
    common = [
        ('bone', mesh_bone, 'bone', (0, 0, 0)),
        ('gum', mesh_gum, 'gum', (0, 0, 0)),
        ('baby_molar_1', mesh_74, 'baby_molar_1', (0, 0, 0)),
        ('adult_molar', m36_clean, 'adult_molar', (0, 0, 0)),
        ('premolar_34', pm34, 'premolar', (0, 0, 0)),
        ('premolar', pm35, 'premolar', (0, 0, 0)),
        ('follicle', fol35, 'follicle', (0, 0, 0)),
        ('pulp', mesh_pulp75, 'pulp', (0, 0, 0)),
    ]

    # Hall stage shifts 74 slightly mesially (-0.22 mm) & 36 distally (+0.22 mm) so blue spacers pop!
    mesh_74_hall = rigid_shift(mesh_74, [-0.22, 0.0, 0.0])
    m36_hall = rigid_shift(m36_clean, [0.22, 0.0, 0.0])
    hall_common = [
        (n, mesh_74_hall if n == 'baby_molar_1' else (m36_hall if n == 'adult_molar' else m), mat, p)
        for n, m, mat, p in common
    ]

    stages = {
        'healthy':  common + [('teeth', mesh_75_healthy, 'teeth', (0, 0, 0))],
        'decay':    common + [('teeth', mesh_75_sound_cav, 'teeth', (0, 0, 0)), ('decay', mesh_decay, 'decay', (0, 0, 0))],
        'filling':  common + [('teeth', mesh_75_sound_cav, 'teeth', (0, 0, 0)), ('filling', mesh_filling, 'filling', (0, 0, 0))],
        'prepared': common + [('teeth', mesh_75_prep, 'teeth', (0, 0, 0)), ('filling', mesh_prep_base, 'filling', (0, 0, 0))],
        'hall':     hall_common + [('teeth', mesh_75_sound_cav, 'teeth', (0, 0, 0)), ('decay', mesh_decay, 'decay', (0, 0, 0)), ('separator', mesh_sep, 'separator', (0, 0, 0))],
        'crown':    common + [('teeth', mesh_75_prep, 'teeth', (0, 0, 0)), ('filling', mesh_prep_base, 'filling', (0, 0, 0)), ('cement', mesh_cement, 'cement', (0, 0, 0)), ('steel', mesh_steel, 'steel', (0, 0, 0))],
    }

    for st_name, items in stages.items():
        w = GlbWriter()
        for node_name, tm, mat_name, piv in items:
            w.add_node_mesh(node_name, tm, mat_name, pivot_mm=piv)
        w.save(OUT / f'{st_name}.glb')
        print(f'  wrote {st_name}.glb ({(OUT / f"{st_name}.glb").stat().st_size // 1024} KB)')

    # 7. Export multi-clip animated GLB (`animation.glb`: conventional, hall, shedding)
    print('Exporting multi-clip animation.glb (conventional 16s, hall 14s, shedding 12s)...')
    HIDE_S = [0.0001, 0.0001, 0.0001]
    HIDE_T = [0.0, -0.025, 0.0]
    SHOW_S = [1.0, 1.0, 1.0]
    ZERO_T = [0.0, 0.0, 0.0]

    def q_z(deg):
        """Rotation quaternion [x, y, z, w] around glTF Z axis (buccal-lingual wiggle)."""
        r = Rotation.from_euler('z', deg, degrees=True)
        return r.as_quat().tolist()

    wa = GlbWriter()
    # Static context nodes
    wa.add_node_mesh('bone', mesh_bone, 'bone')
    wa.add_node_mesh('gum', mesh_gum, 'gum')
    n_74, p_74 = wa.add_node_mesh('baby_molar_1', mesh_74, 'baby_molar_1')
    n_36, p_36 = wa.add_node_mesh('adult_molar', m36_clean, 'adult_molar')
    wa.add_node_mesh('premolar_34', pm34, 'premolar')
    n_35, p_35 = wa.add_node_mesh('premolar', pm35, 'premolar', pivot_mm=(0, 0, z_root_top))
    n_35r, p_35r = wa.add_node_mesh('premolar_root', mesh_pm_root, 'premolar', pivot_mm=(0, 0, z_root_top), translation=HIDE_T, scale=HIDE_S)
    n_fol, p_fol = wa.add_node_mesh('follicle', fol35, 'follicle')
    n_pulp, p_pulp = wa.add_node_mesh('pulp', mesh_pulp75, 'pulp')

    # Default rest pose of animation.glb = t=0 of conventional (decayed tooth 75, no overlapping duplicates!)
    n_75i, p_75i = wa.add_node_mesh('tooth_crown_intact', mesh_75_sound_cav, 'teeth')
    n_75p, p_75p = wa.add_node_mesh('tooth_prepared', mesh_75_prep, 'teeth', translation=HIDE_T, scale=HIDE_S)
    n_75r, p_75r = wa.add_node_mesh('tooth_crown_rootless', mesh_75_rootless, 'teeth', pivot_mm=(0, 0, 1.5), translation=HIDE_T, scale=HIDE_S)
    n_dec, p_dec = wa.add_node_mesh('decay', mesh_decay, 'decay')
    n_fil, p_fil = wa.add_node_mesh('filling', mesh_prep_base, 'filling', pivot_mm=(0, 0, 1.5), translation=HIDE_T, scale=HIDE_S)
    n_sep, p_sep = wa.add_node_mesh('separator', mesh_sep, 'separator', translation=HIDE_T, scale=HIDE_S)
    n_cem, p_cem = wa.add_node_mesh('cement', mesh_cement, 'cement', pivot_mm=(0, 0, 1.5), translation=HIDE_T, scale=HIDE_S)
    n_stl, p_stl = wa.add_node_mesh('steel', mesh_steel, 'steel', pivot_mm=(0, 0, 1.5), translation=HIDE_T, scale=HIDE_S)
    n_gel, p_gel = wa.add_node_mesh('sleepy_gel', gel_mesh, 'sleepy_gel', pivot_mm=(0, -4.35, 1.35), translation=HIDE_T, scale=HIDE_S)
    n_cot, p_cot = wa.add_node_mesh('cotton_roll', cotton_mesh, 'cotton_roll', pivot_mm=(0, 0, 7.85), translation=HIDE_T, scale=HIDE_S)

    # Clip 1: conventional (16.0 s)
    # 0-2.0: decayed tooth visible
    # 2.0-5.0: sleepy berry gel appears on buccal gum, lingers, fades gently
    # 5.0-8.0: decay lifts/clears away, purple filling base appears, intact transitions to prepared tooth
    # 9.2-13.5: cement + shiny steel crown glide smoothly down from +8.5 mm -> 0 mm and seat under gum!
    # 13.5-16.0: finished gleaming crown!
    t_conv = [0.0, 1.8, 2.5, 4.6, 5.2, 6.2, 7.2, 8.2, 9.2, 11.4, 13.3, 14.0, 16.0]
    wa.add_animation('conventional', [
        (n_gel, p_gel, 'translation', [0, 1.8, 2.6, 4.5, 5.2, 16.0], [HIDE_T, [0, 0.005, 0], [0, 0, 0], [0, 0, 0], HIDE_T, HIDE_T], 'LINEAR'),
        (n_gel, p_gel, 'scale',       [0, 1.8, 2.6, 4.5, 5.2, 16.0], [HIDE_S, [0.4, 0.4, 0.4], SHOW_S, SHOW_S, HIDE_S, HIDE_S], 'LINEAR'),
        (n_dec, p_dec, 'translation', [0, 5.0, 6.5, 7.2, 16.0], [ZERO_T, ZERO_T, [0, 0.008, 0], HIDE_T, HIDE_T], 'LINEAR'),
        (n_dec, p_dec, 'scale',       [0, 5.0, 6.5, 7.2, 16.0], [SHOW_S, SHOW_S, [0.25, 0.25, 0.25], HIDE_S, HIDE_S], 'LINEAR'),
        (n_fil, p_fil, 'translation', [0, 6.8, 7.3, 16.0], [HIDE_T, HIDE_T, ZERO_T, ZERO_T], 'STEP'),
        (n_fil, p_fil, 'scale',       [0, 6.8, 7.3, 16.0], [HIDE_S, HIDE_S, SHOW_S, SHOW_S], 'STEP'),
        (n_75i, p_75i, 'translation', [0, 7.9, 8.0, 16.0], [ZERO_T, ZERO_T, HIDE_T, HIDE_T], 'STEP'),
        (n_75i, p_75i, 'scale',       [0, 7.9, 8.0, 16.0], [SHOW_S, SHOW_S, HIDE_S, HIDE_S], 'STEP'),
        (n_75p, p_75p, 'translation', [0, 7.9, 8.0, 16.0], [HIDE_T, HIDE_T, ZERO_T, ZERO_T], 'STEP'),
        (n_75p, p_75p, 'scale',       [0, 7.9, 8.0, 16.0], [HIDE_S, HIDE_S, SHOW_S, SHOW_S], 'STEP'),
        (n_cem, p_cem, 'translation', [0, 9.0, 9.4, 13.2, 16.0], [HIDE_T, [0, 0.009, 0], [0, 0.0085, 0], ZERO_T, ZERO_T], 'LINEAR'),
        (n_cem, p_cem, 'scale',       [0, 9.0, 9.3, 13.2, 16.0], [HIDE_S, HIDE_S, SHOW_S, SHOW_S, SHOW_S], 'STEP'),
        (n_stl, p_stl, 'translation', [0, 9.0, 9.4, 13.2, 16.0], [HIDE_T, [0, 0.0095, 0], [0, 0.009, 0], ZERO_T, ZERO_T], 'LINEAR'),
        (n_stl, p_stl, 'scale',       [0, 9.0, 9.3, 13.2, 16.0], [HIDE_S, HIDE_S, SHOW_S, SHOW_S, SHOW_S], 'STEP'),
        # Ensure non-active props stay hidden explicitly
        (n_sep, p_sep, 'translation', [0, 16.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_sep, p_sep, 'scale',       [0, 16.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_cot, p_cot, 'translation', [0, 16.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_cot, p_cot, 'scale',       [0, 16.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_75r, p_75r, 'translation', [0, 16.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_75r, p_75r, 'scale',       [0, 16.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_35,  p_35,  'translation', [0, 16.0], [ZERO_T, ZERO_T], 'STEP'),
        (n_35r, p_35r, 'translation', [0, 16.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_35r, p_35r, 'scale',       [0, 16.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_pulp, p_pulp, 'scale',     [0, 16.0], [SHOW_S, SHOW_S], 'STEP'),
        (n_fol, p_fol, 'scale',       [0, 16.0], [SHOW_S, SHOW_S], 'STEP'),
        (n_74,  p_74,  'translation', [0, 16.0], [ZERO_T, ZERO_T], 'STEP'),
        (n_36,  p_36,  'translation', [0, 16.0], [ZERO_T, ZERO_T], 'STEP'),
    ])

    # Clip 2: hall (14.0 s) — NO numbing, NO decay removal, NO trimming!
    # 0-1.2: decayed tooth untouched
    # 1.2-3.4: blue elastomeric separator rings slip down into 74-75 & 75-36 contacts; 74/36 nudge apart ±0.24 mm
    # 3.4-5.2: separators stay making room -> lift out at 5.2-6.2
    # 6.6-10.5: silver crown + cement + soft white cotton bite roll glide down together over untrimmed tooth!
    # 10.5-12.0: cotton roll presses gently & lifts away; 74/36 settle back snugly.
    wa.add_animation('hall', [
        (n_75i, p_75i, 'translation', [0, 14.0], [ZERO_T, ZERO_T], 'STEP'),
        (n_75i, p_75i, 'scale',       [0, 14.0], [SHOW_S, SHOW_S], 'STEP'),
        (n_dec, p_dec, 'translation', [0, 14.0], [ZERO_T, ZERO_T], 'STEP'),
        (n_dec, p_dec, 'scale',       [0, 14.0], [SHOW_S, SHOW_S], 'STEP'),
        (n_sep, p_sep, 'translation', [0, 1.0, 1.3, 2.8, 4.9, 6.0, 6.2, 14.0],
         [HIDE_T, [0, 0.008, 0], [0, 0.007, 0], ZERO_T, ZERO_T, [0, 0.008, 0], HIDE_T, HIDE_T], 'LINEAR'),
        (n_sep, p_sep, 'scale',       [0, 1.0, 1.2, 6.1, 6.2, 14.0],
         [HIDE_S, HIDE_S, SHOW_S, SHOW_S, HIDE_S, HIDE_S], 'STEP'),
        (n_74,  p_74,  'translation', [0, 2.4, 3.2, 10.8, 12.2, 14.0],
         [ZERO_T, ZERO_T, [-0.00024, 0, 0], [-0.00024, 0, 0], ZERO_T, ZERO_T], 'LINEAR'),
        (n_36,  p_36,  'translation', [0, 2.4, 3.2, 10.8, 12.2, 14.0],
         [ZERO_T, ZERO_T, [0.00024, 0, 0], [0.00024, 0, 0], ZERO_T, ZERO_T], 'LINEAR'),
        (n_cem, p_cem, 'translation', [0, 6.4, 6.8, 10.3, 14.0],
         [HIDE_T, [0, 0.009, 0], [0, 0.0085, 0], ZERO_T, ZERO_T], 'LINEAR'),
        (n_cem, p_cem, 'scale',       [0, 6.4, 6.7, 14.0], [HIDE_S, HIDE_S, SHOW_S, SHOW_S], 'STEP'),
        (n_stl, p_stl, 'translation', [0, 6.4, 6.8, 10.3, 14.0],
         [HIDE_T, [0, 0.0092, 0], [0, 0.009, 0], ZERO_T, ZERO_T], 'LINEAR'),
        (n_stl, p_stl, 'scale',       [0, 6.4, 6.7, 14.0], [HIDE_S, HIDE_S, SHOW_S, SHOW_S], 'STEP'),
        (n_cot, p_cot, 'translation', [0, 6.4, 6.8, 10.3, 11.2, 12.4, 12.6, 14.0],
         [HIDE_T, [0, 0.011, 0], [0, 0.010, 0], [0, 0.0003, 0], [0, 0.0001, 0], [0, 0.0095, 0], HIDE_T, HIDE_T], 'LINEAR'),
        (n_cot, p_cot, 'scale',       [0, 6.4, 6.7, 12.5, 12.6, 14.0], [HIDE_S, HIDE_S, SHOW_S, SHOW_S, HIDE_S, HIDE_S], 'STEP'),
        # Hide unused nodes
        (n_gel, p_gel, 'translation', [0, 14.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_gel, p_gel, 'scale',       [0, 14.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_fil, p_fil, 'translation', [0, 14.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_fil, p_fil, 'scale',       [0, 14.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_75p, p_75p, 'translation', [0, 14.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_75p, p_75p, 'scale',       [0, 14.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_75r, p_75r, 'translation', [0, 14.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_75r, p_75r, 'scale',       [0, 14.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_35,  p_35,  'translation', [0, 14.0], [ZERO_T, ZERO_T], 'STEP'),
        (n_35r, p_35r, 'translation', [0, 14.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_35r, p_35r, 'scale',       [0, 14.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_pulp, p_pulp, 'scale',     [0, 14.0], [SHOW_S, SHOW_S], 'STEP'),
        (n_fol, p_fol, 'scale',       [0, 14.0], [SHOW_S, SHOW_S], 'STEP'),
    ])

    # Clip 3: shedding (12.0 s) — Natural exfoliation!
    # 0-2.0: crowned 75 sitting happily above developing premolar 35
    # 2.0-5.5: roots of 75 resorb -> transition to rootless 75 crown, follicle clears, 35 erupts upward with growing root!
    # 5.5-8.0: loose rootless baby crown + steel crown + cement wiggle gently (±6°)
    # 8.0-11.2: baby crown + steel crown + cement lift out together (+11.5 mm) as adult 35 takes the space!
    wa.add_animation('shedding', [
        (n_75p, p_75p, 'translation', [0, 2.2, 2.3, 12.0], [ZERO_T, ZERO_T, HIDE_T, HIDE_T], 'STEP'),
        (n_75p, p_75p, 'scale',       [0, 2.2, 2.3, 12.0], [SHOW_S, SHOW_S, HIDE_S, HIDE_S], 'STEP'),
        (n_pulp, p_pulp, 'translation', [0, 2.2, 2.3, 12.0], [ZERO_T, ZERO_T, HIDE_T, HIDE_T], 'STEP'),
        (n_pulp, p_pulp, 'scale',       [0, 2.2, 2.3, 12.0], [SHOW_S, SHOW_S, HIDE_S, HIDE_S], 'STEP'),
        (n_75r, p_75r, 'translation', [0, 2.2, 2.3, 7.8, 11.2, 12.0], [HIDE_T, HIDE_T, ZERO_T, ZERO_T, [0.0, 0.0115, 0.0], [0.0, 0.0115, 0.0]], 'LINEAR'),
        (n_75r, p_75r, 'scale',       [0, 2.2, 2.3, 12.0], [HIDE_S, HIDE_S, SHOW_S, SHOW_S], 'STEP'),
        (n_75r, p_75r, 'rotation',    [0, 5.4, 6.0, 6.6, 7.2, 7.8, 11.2, 12.0],
         [q_z(0), q_z(0), q_z(6), q_z(-6), q_z(5), q_z(0), q_z(4), q_z(4)], 'LINEAR'),
        (n_fil, p_fil, 'translation', [0, 7.8, 11.2, 12.0], [ZERO_T, ZERO_T, [0.0, 0.0115, 0.0], [0.0, 0.0115, 0.0]], 'LINEAR'),
        (n_fil, p_fil, 'scale',       [0, 12.0], [SHOW_S, SHOW_S], 'STEP'),
        (n_fil, p_fil, 'rotation',    [0, 5.4, 6.0, 6.6, 7.2, 7.8, 11.2, 12.0],
         [q_z(0), q_z(0), q_z(6), q_z(-6), q_z(5), q_z(0), q_z(4), q_z(4)], 'LINEAR'),
        (n_cem, p_cem, 'translation', [0, 7.8, 11.2, 12.0], [ZERO_T, ZERO_T, [0.0, 0.0115, 0.0], [0.0, 0.0115, 0.0]], 'LINEAR'),
        (n_cem, p_cem, 'scale',       [0, 12.0], [SHOW_S, SHOW_S], 'STEP'),
        (n_cem, p_cem, 'rotation',    [0, 5.4, 6.0, 6.6, 7.2, 7.8, 11.2, 12.0],
         [q_z(0), q_z(0), q_z(6), q_z(-6), q_z(5), q_z(0), q_z(4), q_z(4)], 'LINEAR'),
        (n_stl, p_stl, 'translation', [0, 7.8, 11.2, 12.0], [ZERO_T, ZERO_T, [0.0, 0.0115, 0.0], [0.0, 0.0115, 0.0]], 'LINEAR'),
        (n_stl, p_stl, 'scale',       [0, 12.0], [SHOW_S, SHOW_S], 'STEP'),
        (n_stl, p_stl, 'rotation',    [0, 5.4, 6.0, 6.6, 7.2, 7.8, 11.2, 12.0],
         [q_z(0), q_z(0), q_z(6), q_z(-6), q_z(5), q_z(0), q_z(4), q_z(4)], 'LINEAR'),
        # Developing premolar 35 erupts upward + elongates root!
        (n_fol, p_fol, 'translation', [0, 2.0, 3.6, 3.8, 12.0], [ZERO_T, ZERO_T, [0, 0.002, 0], HIDE_T, HIDE_T], 'LINEAR'),
        (n_fol, p_fol, 'scale',       [0, 2.0, 3.6, 3.8, 12.0], [SHOW_S, SHOW_S, [0.6, 0.6, 0.6], HIDE_S, HIDE_S], 'LINEAR'),
        (n_35,  p_35,  'translation', [0, 2.0, 5.6, 10.6, 12.0], [ZERO_T, ZERO_T, [0, 0.0038, 0], [0, 0.0076, 0], [0, 0.0076, 0]], 'LINEAR'),
        (n_35,  p_35,  'scale',       [0, 12.0], [SHOW_S, SHOW_S], 'STEP'),
        (n_35r, p_35r, 'translation', [0, 2.0, 2.3, 5.6, 10.6, 12.0], [HIDE_T, HIDE_T, ZERO_T, [0, 0.0038, 0], [0, 0.0076, 0], [0, 0.0076, 0]], 'LINEAR'),
        (n_35r, p_35r, 'scale',       [0, 2.0, 2.3, 5.6, 10.6, 12.0], [HIDE_S, HIDE_S, [0.85, 0.25, 0.85], [0.95, 0.62, 0.95], [1.0, 1.0, 1.0], [1.0, 1.0, 1.0]], 'LINEAR'),
        # Hide unused
        (n_75i, p_75i, 'translation', [0, 12.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_75i, p_75i, 'scale',       [0, 12.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_dec, p_dec, 'translation', [0, 12.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_dec, p_dec, 'scale',       [0, 12.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_sep, p_sep, 'translation', [0, 12.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_sep, p_sep, 'scale',       [0, 12.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_gel, p_gel, 'translation', [0, 12.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_gel, p_gel, 'scale',       [0, 12.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_cot, p_cot, 'translation', [0, 12.0], [HIDE_T, HIDE_T], 'STEP'),
        (n_cot, p_cot, 'scale',       [0, 12.0], [HIDE_S, HIDE_S], 'STEP'),
        (n_74,  p_74,  'translation', [0, 12.0], [ZERO_T, ZERO_T], 'STEP'),
        (n_36,  p_36,  'translation', [0, 12.0], [ZERO_T, ZERO_T], 'STEP'),
    ])
    wa.save(OUT / 'animation.glb')
    print(f'  wrote animation.glb ({(OUT / "animation.glb").stat().st_size // 1024} KB)')

    # Save print cache for Phase B (build_print.py) so STLs match exact v2.0 quadrant anatomy!
    cache = {
        'bone_solid_sdf': sdf_bone_solid.astype(np.float32),
        'lob': lob, 'pb': pb, 'xb': xb, 'yb': yb, 'zb': zb,
        'gum_top_z': gum_top_z.astype(np.float32),
        'gum_bot_z': gum_bot_z.astype(np.float32),
        'x_crop': x_crop.astype(np.float32),
        'sdf_b_75': sdf_b_75.astype(np.float32),
        'sdf_b_74': sdf_b_74.astype(np.float32),
        'sdf_b_36': sdf_b_36.astype(np.float32),
        'sdf_b_35': sdf_b_35.astype(np.float32),
        'sdf_b_34': sdf_b_34.astype(np.float32),
        'sdf_75': sdf_75.astype(np.float32),
        'lo75': lo75, 'p75': p75,
        'env_prep': env_prep.astype(np.float32),
        'margin_plane': margin_plane.astype(np.float32),
        'mesh_74': mesh_74, 'mesh_36': m36_clean,
        'pm35': pm35, 'pm34': pm34,
        'mesh_75_healthy': mesh_75_healthy,
        'mesh_75_sound_cav': mesh_75_sound_cav,
        'mesh_decay': mesh_decay,
        'mesh_filling': mesh_filling,
        'mesh_75_prep': mesh_75_prep,
        'mesh_prep_base': mesh_prep_base,
        'mesh_sep': mesh_sep,
    }
    with open(OUT / 'print_cache.pkl', 'wb') as f:
        pickle.dump(cache, f)

    # Crown dimensions check (above CEJ z > 0)
    cv75 = mesh_75_healthy.vertices[mesh_75_healthy.vertices[:, 2] >= 0.0]
    report = {
        'rigid_R_det': det_R,
        'rigid_R_ortho_err': ortho_err,
        'bp3d_36_shift_mm': [round(float(v), 3) for v in m36_shift],
        'bp3d_35_shift_mm': [round(float(v), 3) for v in shift35],
        'bp3d_34_shift_mm': [round(float(v), 3) for v in shift34],
        'tooth_75_crown_md_mm': round(float(np.ptp(cv75[:, 0])), 2),
        'tooth_75_crown_bl_mm': round(float(np.ptp(cv75[:, 1])), 2),
        'tooth_75_crown_h_mm': round(float(cv75[:, 2].max()), 2),
        'tooth_75_root_apex_z_mm': round(float(mesh_75_healthy.bounds[0, 2]), 2),
        'clearance_35_to_75_mm': round(gap_35_75, 2),
        'clearance_decay_to_pulp_mm': round(min_decay_pulp_gap, 2),
        'crown_wall_mm': CROWN_T,
        'animations': ['conventional', 'hall', 'shedding'],
        'build_seconds': round(time.time() - t0, 1),
    }
    (OUT / 'build_report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
