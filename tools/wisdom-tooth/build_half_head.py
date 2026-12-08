"""Build paired rotatable left half-head wisdom tooth 3D models (impacted + matched normal)
AND simplified watertight 3D-printable multi-part STL sets (1.5x life size, mm).

Usage:
  blender --background --python tools/wisdom-tooth/build_half_head.py -- --mode impacted --out-glb /tmp/impacted.glb --out-stl-dir /tmp/stl_impacted
  blender --background --python tools/wisdom-tooth/build_half_head.py -- --mode normal   --out-glb /tmp/normal.glb   --out-stl-dir /tmp/stl_normal

Sources (all openly licensed):
- Lower teeth 31-38 & IA neurovascular core: University of Dundee (CC BY 4.0) and
  STS-Tooth ROI_L_006 (Wang et al., Sci Data 2025, CC BY 4.0), from frozen v17 assembly.
- Uncut left hemi-mandible contour: Z-Anatomy (CC BY-SA 4.0), modified (watertight voxel remesh,
  midsagittal slice at X=0, precision depth-bounded buccal cortical window with intact lingual plate,
  mental foramen).
- Left half-skull & upper left teeth (21-27): BodyParts3D (DBCLS, CC BY 4.0), sliced at X=0.
- Outer ghost left half-head shell: MakeHuman base.obj (CC0 1.0 Universal), body group only,
  internal oral/throat cavity removed via BVH raycast, cropped at mid-neck and sliced at X=0.
- Matched normal erupted tooth 38: derived from University of Dundee tooth 37 scaled to third-molar
  proportions (Wheeler's Dental Anatomy), upright in occlusion with roots cleanly above the IAN.
"""

import bpy
import bmesh
import mathutils
import mathutils.bvhtree as bvhtree
import numpy as np
from scipy.interpolate import PchipInterpolator, RBFInterpolator
import argparse
import math
import os
import sys

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument('--mode', choices=['impacted', 'normal'], default='impacted')
parser.add_argument('--out-glb', default=os.environ.get('VT_OUT_GLB', '/tmp/wisdom_half_head_raw.glb'))
parser.add_argument('--out-stl-dir', default='')
args = parser.parse_args(argv)

V17_PATH = os.environ.get('VT_V17_GLB', os.path.expanduser('~/vivatheca-assets/part2/vivatheca-handoff-2026-12-07/project-files/wisdom-tooth-3d/full-jaw-2026-11-24/outline-build/hemi_mandible_outline_build_v17.glb'))
ZANAT_MD = os.environ.get('VT_ZANAT_MANDIBLE_GLB', '/tmp/zanat_mandible_raw.glb')
TMD_PATH = os.environ.get('VT_TMD_GLB', '/tmp/tmd_raw.glb')
MH_OBJ = os.environ.get('VT_MAKEHUMAN_OBJ', os.path.expanduser('~/vivatheca-assets/makehuman_base.obj'))
MH_BODY_OBJ = os.environ.get('VT_MAKEHUMAN_BODY_OBJ', '/tmp/makehuman_body_only.obj')
OUT_GLB = args.out_glb
MODE = args.mode

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def extract_mh_body_only(src_obj, dst_obj):
    verts, faces = [], []
    in_body = False
    with open(src_obj, 'r', encoding='utf-8') as f:
        for line in f:
            if line.startswith('v '):
                verts.append(line)
            elif line.startswith('g '):
                in_body = (line.strip() == 'g body')
            elif line.startswith('f ') and in_body:
                toks = line.strip().split()[1:]
                faces.append('f ' + ' '.join(t.split('/')[0] for t in toks) + '\n')
    with open(dst_obj, 'w', encoding='utf-8') as f:
        f.writelines(verts); f.writelines(faces)

def procrustes_sim(src, dst, allow_scale=True):
    mu_s, mu_d = src.mean(axis=0), dst.mean(axis=0)
    X, Y = src - mu_s, dst - mu_d
    U, S, Vt = np.linalg.svd(Y.T @ X)
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, -1] *= -1; R = U @ Vt
    s = (np.sum((X @ R.T) * Y) / np.sum(X * X)) if allow_scale else 1.0
    t = mu_d - s * (R @ mu_s)
    M = np.eye(4); M[:3, :3] = s * R; M[:3, 3] = t
    err = np.linalg.norm((s * (src @ R.T) + t) - dst, axis=1)
    return M, s, err

def bake_transform(obj):
    bpy.context.view_layer.update()
    M = obj.matrix_world.copy()
    obj.parent = None
    obj.data.transform(M)
    obj.matrix_world = mathutils.Matrix.Identity(4)

def apply_matrix(obj, M_np):
    obj.matrix_world = mathutils.Matrix(M_np.tolist()) @ obj.matrix_world
    bake_transform(obj)

def get_verts(obj):
    bpy.context.view_layer.update()
    M = obj.matrix_world
    return np.array([tuple(M @ v.co) for v in obj.data.vertices])

def duplicate_obj(src, name):
    mesh = src.data.copy()
    obj = bpy.data.objects.new(name, mesh)
    obj.matrix_world = src.matrix_world.copy()
    bpy.context.scene.collection.objects.link(obj)
    return obj

def bisect_keep_positive_x(obj, x_plane=0.0, fill=True):
    bake_transform(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.bisect_plane(
        bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(x_plane, 0.0, 0.0), plane_no=(1.0, 0.0, 0.0),
        clear_inner=True, clear_outer=False, use_snap_center=False
    )
    if fill:
        bnd = [e for e in bm.edges if e.is_boundary and all(abs(v.co.x - x_plane) < 5e-4 for v in e.verts)]
        if bnd:
            try: bmesh.ops.contextual_create(bm, geom=bnd)
            except Exception: pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data); bm.free(); obj.data.update()

def keep_largest_component(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    visited = set()
    islands = []
    for f in bm.faces:
        if f.index in visited: continue
        stack = [f]; comp = []
        visited.add(f.index)
        while stack:
            cur = stack.pop(); comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index); stack.append(nf)
        islands.append(comp)
    if len(islands) > 1:
        islands.sort(key=len, reverse=True)
        drop = [f for isl in islands[1:] for f in isl]
        bmesh.ops.delete(bm, geom=drop, context='FACES')
    bm.to_mesh(obj.data); bm.free(); obj.data.update()

def mandible_landmarks_full(v):
    vL = v[v[:, 0] >= -0.001]; vR = v[v[:, 0] <= 0.001]
    y0, y1 = vL[:, 1].min(), vL[:, 1].max()
    condL = vL[np.argmax(vL[:, 2] + 0.5 * vL[:, 1])]
    condR = vR[np.argmax(vR[:, 2] + 0.5 * vR[:, 1])]
    cm = (vL[:, 1] > y0 + 0.35 * (y1 - y0)) & (vL[:, 1] < y0 + 0.72 * (y1 - y0))
    corL = vL[cm][np.argmax(vL[cm, 2])]
    sm = (np.abs(v[:, 0]) < 0.004) & (v[:, 1] < y0 + 0.25 * (y1 - y0))
    symBot = v[sm][np.argmin(v[sm, 2])]
    gm = (vL[:, 0] > vL[:, 0].max() * 0.55) & (vL[:, 1] > y0 + 0.55 * (y1 - y0))
    gonL = vL[gm][np.argmin(vL[gm, 2] - 0.8 * vL[gm, 1])]
    return condL, condR, corL, symBot, gonL

def decimate_obj(obj, target_faces):
    n = len(obj.data.polygons)
    if n <= target_faces: return
    mod = obj.modifiers.new("Decimate", 'DECIMATE')
    mod.ratio = target_faces / n
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)

def make_tube_mesh(name, pts, radii, n_seg=12):
    pts = np.asarray(pts, dtype=float)
    radii = np.full(len(pts), float(radii)) if np.isscalar(radii) else np.asarray(radii, dtype=float)
    bm = bmesh.new()
    tangents = np.zeros_like(pts)
    tangents[0] = pts[1] - pts[0]; tangents[-1] = pts[-1] - pts[-2]
    for i in range(1, len(pts) - 1): tangents[i] = pts[i + 1] - pts[i - 1]
    tangents /= np.maximum(np.linalg.norm(tangents, axis=1, keepdims=True), 1e-9)
    ref = np.array([1.0, 0.0, 0.0]) if abs(tangents[0, 0]) < 0.8 else np.array([0.0, 0.0, 1.0])
    nrm = np.cross(tangents[0], ref); nrm /= np.linalg.norm(nrm)
    rings = []
    for i, (p, t, r) in enumerate(zip(pts, tangents, radii)):
        if i > 0:
            nrm = nrm - np.dot(nrm, t) * t
            ln = np.linalg.norm(nrm)
            if ln > 1e-8: nrm /= ln
        binrm = np.cross(t, nrm)
        rings.append([bm.verts.new(tuple(p + r * (math.cos(2*math.pi*k/n_seg)*nrm + math.sin(2*math.pi*k/n_seg)*binrm))) for k in range(n_seg)])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    c0, c1 = bm.verts.new(tuple(pts[0])), bm.verts.new(tuple(pts[-1]))
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        bm.faces.new((rings[0][kn], rings[0][k], c0))
        bm.faces.new((rings[-1][k], rings[-1][kn], c1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj

def catmull_rom(ctrl_pts, samples_per_seg=6):
    P = np.asarray(ctrl_pts, dtype=float)
    if len(P) < 2: return P
    Pext = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(Pext) - 2):
        p0, p1, p2, p3 = Pext[i - 1], Pext[i], Pext[i + 1], Pext[i + 2]
        for s in range(samples_per_seg):
            t = s / samples_per_seg; t2, t3 = t*t, t*t*t
            out.append(0.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t2+(-p0+3*p1-3*p2+p3)*t3))
    out.append(P[-1])
    return np.array(out)

def join_objects(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    res = bpy.context.view_layer.objects.active
    res.name = name
    return res

def srgb_to_lin(c):
    return tuple(((x / 255.0) ** 2.2) for x in c)

def hash_noise(pts, scale=300.0):
    p = pts * scale
    i = np.floor(p).astype(np.int64)
    f = p - i; f = f * f * (3.0 - 2.0 * f)
    def h(gx, gy, gz):
        n = gx * 374761393 + gy * 668265263 + gz * 2147483647
        n = (n ^ (n >> 13)) * 1274126177
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    c000, c100 = h(i[:,0], i[:,1], i[:,2]), h(i[:,0]+1, i[:,1], i[:,2])
    c010, c110 = h(i[:,0], i[:,1]+1, i[:,2]), h(i[:,0]+1, i[:,1]+1, i[:,2])
    c001, c101 = h(i[:,0], i[:,1], i[:,2]+1), h(i[:,0]+1, i[:,1], i[:,2]+1)
    c011, c111 = h(i[:,0], i[:,1]+1, i[:,2]+1), h(i[:,0]+1, i[:,1]+1, i[:,2]+1)
    c00 = c000*(1-f[:,0]) + c100*f[:,0]; c10 = c010*(1-f[:,0]) + c110*f[:,0]
    c01 = c001*(1-f[:,0]) + c101*f[:,0]; c11 = c011*(1-f[:,0]) + c111*f[:,0]
    return (c00*(1-f[:,1]) + c10*f[:,1])*(1-f[:,2]) + (c01*(1-f[:,1]) + c11*f[:,1])*f[:,2]

def paint_vertex_colours(obj, color_fn):
    mesh = obj.data
    while mesh.color_attributes:
        mesh.color_attributes.remove(mesh.color_attributes[0])
    ca = mesh.color_attributes.new(name='Col', type='FLOAT_COLOR', domain='POINT')
    verts = np.array([tuple(v.co) for v in mesh.vertices])
    norms = np.array([tuple(v.normal) for v in mesh.vertices])
    vcols = color_fn(verts, norms)
    ca.data.foreach_set('color', vcols.astype(np.float32).ravel())
    mesh.update()

def build_pbr_mat(name, base_srgb, rough=0.5, metal=0.0, alpha=1.0, use_vcol=False, coat=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    lin = srgb_to_lin(base_srgb)
    if use_vcol:
        vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
        nt.links.new(vc.outputs['Color'], bsdf.inputs['Base Color'])
    else:
        bsdf.inputs['Base Color'].default_value = (*lin, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    if coat > 0 and 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = 0.14
    if alpha < 1.0:
        bsdf.inputs['Alpha'].default_value = alpha
        m.blend_method = 'BLEND'
        m.use_backface_culling = True
    return m

# ---------------------------------------------------------------------------
# 1. Load & Register Base Anatomy in Canonical Left Half-Head Frame
# ---------------------------------------------------------------------------

extract_mh_body_only(MH_OBJ, MH_BODY_OBJ)
bpy.ops.wm.read_factory_settings(use_empty=True)

bpy.ops.import_scene.gltf(filepath=TMD_PATH)
bpy.context.view_layer.update()
for o in list(bpy.context.scene.objects):
    if o.type == 'MESH': bake_transform(o)
for o in list(bpy.context.scene.objects):
    if o.name not in ('skull', 'upper_teeth', 'mandible', 'lower_teeth'):
        bpy.data.objects.remove(o, do_unlink=True)

tmd_skull = bpy.data.objects['skull']
tmd_ut = bpy.data.objects['upper_teeth']
tmd_md = bpy.data.objects['mandible']; tmd_md.name = 'tmd_mandible'
tmd_lt = bpy.data.objects['lower_teeth']; tmd_lt.name = 'tmd_lower_teeth'

SHIFT = np.array([0.0, -0.145, 1.460])
for o in (tmd_skull, tmd_ut, tmd_md, tmd_lt):
    M_s = np.eye(4); M_s[:3, 3] = -SHIFT
    apply_matrix(o, M_s)

v_md = get_verts(tmd_md); v_lt = get_verts(tmd_lt)
v_lt_L = v_lt[v_lt[:, 0] >= -0.001]
tmd_condL, tmd_condR, tmd_corL, tmd_symBot, tmd_gonL = mandible_landmarks_full(v_md)
im = (v_lt_L[:, 0] < 0.006) & (v_lt_L[:, 1] < v_lt_L[:, 1].min() + 0.008)
tmd_inc31 = v_lt_L[im][np.argmax(v_lt_L[im, 2])]
mm = (v_lt_L[:, 0] > 0.016) & (v_lt_L[:, 1] > v_lt_L[:, 1].max() - 0.015)
tmd_mol37 = v_lt_L[mm].mean(axis=0)

# 2. Load & align Z-Anatomy uncut mandible -> TMD mandible
before = set(bpy.context.scene.objects)
bpy.ops.import_scene.gltf(filepath=ZANAT_MD)
z_md = [o for o in bpy.context.scene.objects if o not in before and o.type == 'MESH'][0]
z_md.name = 'mandible'
bake_transform(z_md)
z_condL, z_condR, z_corL, z_symBot, z_gonL = mandible_landmarks_full(get_verts(z_md))
M_z, s_z, err_z = procrustes_sim(
    np.array([z_condL, z_condR, z_corL, z_symBot, z_gonL]),
    np.array([tmd_condL, tmd_condR, tmd_corL, tmd_symBot, tmd_gonL]),
    allow_scale=True
)
apply_matrix(z_md, M_z)

# 3. Load & align v17 lower teeth (31-38) + IA bundle -> canonical frame
before = set(bpy.context.scene.objects)
bpy.ops.import_scene.gltf(filepath=V17_PATH)
v17_objs = {}
for o in list(bpy.context.scene.objects):
    if o not in before and o.type == 'MESH':
        base = o.name.split('.')[0]
        o.name = 'v17_' + base
        bake_transform(o)
        v17_objs[base] = o

vm17 = get_verts(v17_objs['mandible'])
vt31 = get_verts(v17_objs['tooth_31'])
vt37 = get_verts(v17_objs['tooth_37_enamel'])
v17_cond = vm17[np.argmax(vm17[:, 2] + 0.5 * vm17[:, 1])]
cm = (vm17[:, 1] > 0.0) & (vm17[:, 1] < 0.030)
v17_cor = vm17[cm][np.argmax(vm17[cm, 2])]
v17_sym = vm17[np.argmin(vm17[:, 1] + 0.5 * vm17[:, 2])]
v17_inc31 = vt31[np.argmax(vt31[:, 2])]
v17_mol37 = vt37.mean(axis=0)
gm = (vm17[:, 1] > 0.015) & (vm17[:, 2] < 0.005)
v17_gon = vm17[gm][np.argmin(vm17[gm, 2] - 0.8 * vm17[gm, 1])]

M_v17, s_v17, err_v17 = procrustes_sim(
    np.array([v17_cond, v17_cor, v17_sym, v17_inc31, v17_mol37, v17_gon]),
    np.array([tmd_condL, tmd_corL, tmd_symBot, tmd_inc31, tmd_mol37, tmd_gonL]),
    allow_scale=True
)
M_nudge = np.eye(4)
M_nudge[:3, 3] = [-0.0004, -0.0018, 0.0022]
for o in v17_objs.values():
    apply_matrix(o, M_nudge @ M_v17)

bpy.data.objects.remove(tmd_md, do_unlink=True)
bpy.data.objects.remove(tmd_lt, do_unlink=True)
bpy.data.objects.remove(v17_objs['mandible'], do_unlink=True)

bisect_keep_positive_x(v17_objs['tooth_31'], 0.0, fill=True)

# 4. Slice skull, upper_teeth, and pure Z-Anatomy mandible at X = 0
bisect_keep_positive_x(tmd_skull, 0.0, fill=False)
bisect_keep_positive_x(tmd_ut, 0.0, fill=False)
bisect_keep_positive_x(z_md, 0.0, fill=True)

# Keep impacted 38 bounds for shared canonical buccal window geometry so impacted & normal compare 1:1!
v37r = get_verts(v17_objs['tooth_37_root'])
v37e = get_verts(v17_objs['tooth_37_enamel'])
v38e_imp = get_verts(v17_objs['tooth_38_enamel'])
v38r_imp = get_verts(v17_objs['tooth_38_root'])
vner = get_verts(v17_objs['nerve'])
v_art = get_verts(v17_objs['artery'])
vvei = get_verts(v17_objs['vein'])
v_bundle = np.vstack([vner, v_art, vvei])

# If MODE == 'normal': replace impacted 38 with an upright, fully erupted third molar
# immediately distal to tooth 37 along the dental arch (slightly smaller third-molar crown &
# shorter roots per Wheeler's Dental Anatomy, sitting cleanly >= 1.8 mm ABOVE the untouched IA bundle!).
if MODE == 'normal':
    old_e_mesh = v17_objs['tooth_38_enamel'].data
    old_r_mesh = v17_objs['tooth_38_root'].data
    bpy.data.objects.remove(v17_objs['tooth_38_enamel'], do_unlink=True)
    bpy.data.objects.remove(v17_objs['tooth_38_root'], do_unlink=True)
    if old_e_mesh.users == 0:
        bpy.data.meshes.remove(old_e_mesh)
    if old_r_mesh.users == 0:
        bpy.data.meshes.remove(old_r_mesh)
    n38_e = duplicate_obj(v17_objs['tooth_37_enamel'], 'v17_tooth_38_enamel')
    n38_r = duplicate_obj(v17_objs['tooth_37_root'], 'v17_tooth_38_root')

    v36e = get_verts(v17_objs['tooth_36_enamel'])
    c36 = v36e.mean(axis=0)
    c37 = v37e.mean(axis=0)
    cej37 = float(v37e[:, 2].min() + 0.0008)
    pivot = np.array([c37[0], c37[1], cej37])

    # Step distally from 37 along the arch tangent (compact upright 3rd molar centered on the alveolar ridge)
    step_vec = c37 - c36
    dx = step_vec[0] * 0.78 + 0.0018
    dy = step_vec[1] * 0.78   # places 38 across y ~ [11.3, 20.6]mm, cleanly ahead of ascending ramus canal!
    dz = step_vec[2] * 0.30
    target_pivot = pivot + np.array([dx, dy, dz])

    theta_z = math.radians(-5.0)
    Rz = np.array([
        [math.cos(theta_z), -math.sin(theta_z), 0.0],
        [math.sin(theta_z),  math.cos(theta_z), 0.0],
        [0.0,                0.0,               1.0],
    ])

    for o, scale_xyz in ((n38_e, np.array([0.86, 0.80, 0.88])), (n38_r, np.array([0.84, 0.78, 0.86]))):
        verts = get_verts(o)
        rel = (verts - pivot) * scale_xyz
        new_v = (rel @ Rz.T) + target_pivot
        for v, nv in zip(o.data.vertices, new_v):
            v.co = tuple(nv)
        o.data.update()

    # Keep full anatomical twin-root silhouette while ensuring >= 2.0 mm vertical clearance above IA bundle
    vne_now = get_verts(n38_e)
    vnr_now = get_verts(n38_r)
    z_cej_new = float(vne_now[:, 2].min() + 0.0006)
    z_root_min = float(vnr_now[:, 2].min())
    v_bundle_low = v_bundle[v_bundle[:, 2] < z_cej_new - 0.001]
    # Compute smooth per-y allowed depth so mesial root stays long (~12mm) and distal root gently clears ascending canal
    min_gap = 1.0
    for v in n38_r.data.vertices:
        if v.co.z < z_cej_new:
            bm_y = np.abs(v_bundle_low[:, 1] - v.co.y) < 0.0018
            if np.sum(bm_y):
                b_top = float(v_bundle_low[bm_y, 2].max())
                # Measure actual lowest root point at this y-band so only the part that would dip too low scales
                rm_y = np.abs(vnr_now[:, 1] - v.co.y) < 0.0022
                local_min = float(vnr_now[rm_y, 2].min()) if np.sum(rm_y) else z_root_min
                local_len = max(z_cej_new - local_min, 0.004)
                avail = max(0.0035, z_cej_new - (b_top + 0.0020))
                if local_len > avail:
                    depth = z_cej_new - v.co.z
                    v.co.z = z_cej_new - depth * (avail / local_len)
                d3 = np.linalg.norm(v_bundle_low - np.array([v.co.x, v.co.y, v.co.z]), axis=1)
                min_gap = min(min_gap, float(d3.min()))
    n38_r.data.update()
    vnr = get_verts(n38_r)
    vne = get_verts(n38_e)
    print(f"Normal erupted 38 placed: enamel y=[{vne[:,1].min()*1000:.1f},{vne[:,1].max()*1000:.1f}] z=[{vne[:,2].min()*1000:.1f},{vne[:,2].max()*1000:.1f}]mm, root z=[{vnr[:,2].min()*1000:.1f},{vnr[:,2].max()*1000:.1f}]mm, min 3D canal gap={min_gap*1000:.2f}mm")

    v17_objs['tooth_38_enamel'] = n38_e
    v17_objs['tooth_38_root'] = n38_r

v38e = get_verts(v17_objs['tooth_38_enamel'])
v38r = get_verts(v17_objs['tooth_38_root'])

# ---------------------------------------------------------------------------
# 5. Pure Watertight Z-Anatomy Mandible + Precision Depth-Bounded Buccal Window
# ---------------------------------------------------------------------------
# First remesh to clean manifold
bpy.context.view_layer.objects.active = z_md
mod_vr = z_md.modifiers.new("MakeManifold", 'REMESH')
mod_vr.mode = 'VOXEL'; mod_vr.voxel_size = 0.00040; mod_vr.use_smooth_shade = True
bpy.ops.object.modifier_apply(modifier=mod_vr.name)

# In normal mode, smoothly retract the anterior border of the ascending ramus posteriorly (~5 mm)
# to create natural anatomical Pell & Gregory Class I retromolar space behind erupted tooth 38,
# keeping the condyle, mandibular body, alveolar crest and lingual wall 100% organic and watertight!
if MODE == 'normal':
    vne = get_verts(v17_objs['tooth_38_enamel'])
    z_cej_38 = float(vne[:, 2].min() - 0.0004)
    y_38_back = float(vne[:, 1].max() + 0.0018)
    for v in z_md.data.vertices:
        # Smooth ramp upward above 38's CEJ, fading out toward posterior ramus/condyle (y > 0.036)
        if v.co.z > z_cej_38 - 0.003 and 0.011 < v.co.y < 0.038:
            wz = 1.0 / (1.0 + math.exp(-(v.co.z - (z_cej_38 + 0.001)) / 0.0022))
            # Strongest retraction on the anterior ramus border (y ~ 16..27mm), tapering smoothly to 0 by y=38mm
            wy_back = 1.0 / (1.0 + math.exp((v.co.y - 0.031) / 0.0028))
            wy_front = 1.0 / (1.0 + math.exp(-(v.co.y - 0.014) / 0.0020))
            shift_y = 0.0065 * wz * wy_back * wy_front
            v.co.y += shift_y
    z_md.data.update()
    mod_vr2 = z_md.modifiers.new("RemeshCrest", 'REMESH')
    mod_vr2.mode = 'VOXEL'; mod_vr2.voxel_size = 0.00040; mod_vr2.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=mod_vr2.name)
    keep_largest_component(z_md)

mod_sm = z_md.modifiers.new("LightSmooth", 'SMOOTH')
mod_sm.factor = 0.40; mod_sm.iterations = 3
bpy.ops.object.modifier_apply(modifier=mod_sm.name)
bisect_keep_positive_x(z_md, 0.0, fill=True)
vz = get_verts(z_md)

bm_z = bmesh.new(); bm_z.from_mesh(z_md.data)
bvh_z = bvhtree.BVHTree.FromBMesh(bm_z)
bm_z.free()

def exact_lingual_x(py, pz):
    xs = []
    for dy in (-0.0015, 0.0, 0.0015):
        for dz in (-0.0015, 0.0, 0.0015):
            loc, _, _, _ = bvh_z.ray_cast(mathutils.Vector((0.0005, py + dy, pz + dz)), mathutils.Vector((1.0, 0.0, 0.0)), 0.08)
            if loc is not None:
                xs.append(loc.x)
    if xs:
        return float(max(xs))
    m = (np.abs(vz[:, 1] - py) < 0.0040) & (np.abs(vz[:, 2] - pz) < 0.0040)
    return float(np.percentile(vz[m, 0], 10)) if np.sum(m) >= 5 else 0.028

def exact_buccal_x(py, pz):
    loc, _, _, _ = bvh_z.ray_cast(mathutils.Vector((0.08, py, pz)), mathutils.Vector((-1.0, 0.0, 0.0)), 0.08)
    return loc.x if loc is not None else 0.040

# Keep the Z-Anatomy lingual cortical plate slim and natural: instead of thickening the bone,
# smoothly shave/trim ONLY the lingual corner of tooth 38 (and any adjacent root vertex) that would
# poke through the natural lingual plate so it stays cleanly seated inside the jawbone.
z_cej_38_trim = float(v38e[:, 2].min() + 0.0005)
for t_key in ('tooth_38_enamel', 'tooth_38_root'):
    t_obj = v17_objs[t_key]
    trimmed = 0
    for v in t_obj.data.vertices:
        # In normal mode, leave the erupted occlusal crown above the bone crest untouched
        if MODE == 'normal' and t_key == 'tooth_38_enamel' and v.co.z > z_cej_38_trim + 0.0030:
            continue
        loc_l, _, _, _ = bvh_z.ray_cast(mathutils.Vector((0.0005, v.co.y, v.co.z)), mathutils.Vector((1.0, 0.0, 0.0)), 0.08)
        loc_b, _, _, _ = bvh_z.ray_cast(mathutils.Vector((0.08, v.co.y, v.co.z)), mathutils.Vector((-1.0, 0.0, 0.0)), 0.08)
        if loc_l is not None and loc_b is not None and (loc_b.x - loc_l.x) > 0.0020:
            min_safe_x = loc_l.x + 0.0007
            if v.co.x < min_safe_x:
                v.co.x = min_safe_x
                trimmed += 1
    if trimmed:
        t_obj.data.update()
        print(f"[{MODE}] Trimmed lingual corner of {t_key} ({trimmed} verts tucked inside slim lingual plate)")

v38e = get_verts(v17_objs['tooth_38_enamel'])
v38r = get_verts(v17_objs['tooth_38_root'])

def local_inf_z(py):
    m = np.abs(vz[:, 1] - py) < 0.0030
    return float(vz[m, 2].min()) if np.sum(m) >= 5 else -0.028

def safe_bot_z(py, desired_z):
    return max(desired_z, local_inf_z(py) + 0.0044)

# Shared canonical buccal window bounds (identical convex contour on both impacted & normal for 1:1 comparison!)
y_ant = v37r[:, 1].min() - 0.0016
y_37_dist = v37r[:, 1].max()
y_38_mes = v38e_imp[:, 1].min()
y_38_mid = v38e_imp[:, 1].mean()
y_38_dist = v38r_imp[:, 1].max()
y_post_top = v_bundle[np.argmax(v_bundle[:, 2]), 1] + 0.0008
y_post_mid = v_bundle[:, 1].max() + 0.0008

z_top_37 = v37r[:, 2].max() + 0.0006
z_top_38_win = float(v38e_imp[:, 2].max() + 0.0030)
z_top_canal = max(v38e_imp[:, 2].max() + 0.0028, v_bundle[:, 2].max() - 0.0014)

z_bot_ant = safe_bot_z(y_ant, v_bundle[:, 2].min() - 0.0014)
z_bot_mid = safe_bot_z(y_38_mid, v_bundle[:, 2].min() - 0.0008)
z_bot_post = safe_bot_z(y_38_dist, v38r_imp[:, 2].min() - 0.0018)

win_poly_yz = [
    (y_ant, z_bot_ant),
    (y_ant, z_top_37),
    (y_37_dist + 0.0002, z_top_37 + 0.0038),
    (y_38_mes + 0.0008, z_top_38_win + 0.0022),
    (y_post_top + 0.0006, z_top_canal + 0.0014),
    (y_post_mid + 0.0006, (z_bot_post + z_top_canal) * 0.45),
    (y_38_dist + 0.0008, z_bot_post),
    (y_38_mid, z_bot_mid),
]

pts2d = np.array(win_poly_yz)
for _ in range(3):
    new_pts = []
    n = len(pts2d)
    for i in range(n):
        p0, p1 = pts2d[i], pts2d[(i + 1) % n]
        new_pts.append(0.75 * p0 + 0.25 * p1)
        new_pts.append(0.25 * p0 + 0.75 * p1)
    pts2d = np.array(new_pts)

def cutter_back_x(py, pz):
    xl = exact_lingual_x(py, pz)
    xb = exact_buccal_x(py, pz)
    pad = 0.0028
    return min(max(xl + pad, 0.017), xb - 0.0005) if xb > xl + pad + 0.0005 else xl + pad

bm_cut = bmesh.new()
x_out = float(vz[:, 0].max() + 0.030)
c_yz = pts2d.mean(axis=0)
n = len(pts2d)
n_rings = 6
r_vals = np.linspace(1.0, 0.14, n_rings)

ring_out = [bm_cut.verts.new((x_out, float(py), float(pz))) for py, pz in pts2d]
rings_in = []
for rv in r_vals:
    raw_xs, ring_pts = [], []
    for py, pz in pts2d:
        ry = c_yz[0] + rv * (py - c_yz[0])
        rz = c_yz[1] + rv * (pz - c_yz[1])
        ring_pts.append((ry, rz))
        raw_xs.append(cutter_back_x(ry, rz))
    arr = np.array(raw_xs)
    sm = np.convolve(np.pad(arr, 2, mode='wrap'), np.ones(5)/5, mode='valid')
    safe_xs = np.maximum(arr, sm)
    rings_in.append([bm_cut.verts.new((float(xb), float(ry), float(rz))) for (ry, rz), xb in zip(ring_pts, safe_xs)])

c_in = bm_cut.verts.new((float(cutter_back_x(c_yz[0], c_yz[1])), float(c_yz[0]), float(c_yz[1])))
c_out = bm_cut.verts.new((x_out, float(c_yz[0]), float(c_yz[1])))

for i in range(n):
    inext = (i + 1) % n
    bm_cut.faces.new((rings_in[0][i], rings_in[0][inext], ring_out[inext], ring_out[i]))
    for r_idx in range(n_rings - 1):
        bm_cut.faces.new((rings_in[r_idx + 1][i], rings_in[r_idx + 1][inext], rings_in[r_idx][inext], rings_in[r_idx][i]))
    bm_cut.faces.new((rings_in[-1][inext], rings_in[-1][i], c_in))
    bm_cut.faces.new((ring_out[i], ring_out[inext], c_out))

bmesh.ops.recalc_face_normals(bm_cut, faces=bm_cut.faces[:])
cut_mesh = bpy.data.meshes.new("win_cutter"); bm_cut.to_mesh(cut_mesh); bm_cut.free()
win_cutter = bpy.data.objects.new("win_cutter", cut_mesh)
bpy.context.scene.collection.objects.link(win_cutter)

m_md_outer = bpy.data.materials.new("mandible")
m_md_cut = bpy.data.materials.new("mandible_cut_faces")
z_md.data.materials.clear()
z_md.data.materials.append(m_md_outer)
z_md.data.materials.append(m_md_cut)
win_cutter.data.materials.append(m_md_cut)

bpy.context.view_layer.objects.active = z_md
mod_bool = z_md.modifiers.new("WindowCut", 'BOOLEAN')
mod_bool.operation = 'DIFFERENCE'; mod_bool.solver = 'EXACT'; mod_bool.object = win_cutter
bpy.ops.object.modifier_apply(modifier=mod_bool.name)
bpy.data.objects.remove(win_cutter, do_unlink=True)
print(f"[{MODE}] Buccal window cut: total={len(z_md.data.polygons)}, outer={sum(p.material_index==0 for p in z_md.data.polygons)}, cut={sum(p.material_index==1 for p in z_md.data.polygons)}")

# ---------------------------------------------------------------------------
# 6. Mental Foramen + Branching Mental Nerve, Artery & Vein
# ---------------------------------------------------------------------------
v35 = get_verts(v17_objs['tooth_35'])
y_mf = v35[:, 1].mean()
vz_now = get_verts(z_md)
mf_band = vz_now[(np.abs(vz_now[:, 1] - y_mf) < 0.0025) & (vz_now[:, 0] > 0.012)]
z_mf_bot = mf_band[:, 2].min()
z_mf = z_mf_bot + 0.0132
near_mf = vz_now[(np.abs(vz_now[:, 1] - y_mf) < 0.002) & (np.abs(vz_now[:, 2] - z_mf) < 0.002)]
x_mf = near_mf[:, 0].max() if len(near_mf) else 0.022
mf_pos = np.array([x_mf, y_mf, z_mf])

bm_mf = bmesh.new()
ret = bmesh.ops.create_uvsphere(bm_mf, u_segments=16, v_segments=10, radius=1.0)
for v in ret['verts']:
    v.co.x = v.co.x * 0.0026 + mf_pos[0]
    v.co.y = v.co.y * 0.0017 + mf_pos[1]
    v.co.z = v.co.z * 0.0013 + mf_pos[2]
mf_mesh = bpy.data.meshes.new("mf_cut"); bm_mf.to_mesh(mf_mesh); bm_mf.free()
mf_cut = bpy.data.objects.new("mf_cut", mf_mesh)
bpy.context.scene.collection.objects.link(mf_cut)
mf_cut.data.materials.append(m_md_cut)

bpy.context.view_layer.objects.active = z_md
mod_mf = z_md.modifiers.new("MentalForamen", 'BOOLEAN')
mod_mf.operation = 'DIFFERENCE'; mod_mf.solver = 'EXACT'; mod_mf.object = mf_cut
bpy.ops.object.modifier_apply(modifier=mod_mf.name)
bpy.data.objects.remove(mf_cut, do_unlink=True)

# ---------------------------------------------------------------------------
# 6b. Optional Simplified Watertight 3D-Printable Multi-Part STL Export (1.5x mm)
# ---------------------------------------------------------------------------
if args.out_stl_dir:
    import struct
    os.makedirs(args.out_stl_dir, exist_ok=True)
    PRINT_SCALE = 1500.0  # meters -> 1.5x life-size millimeters (fits 180mm+ build plates!)
    vz_pr_min = get_verts(z_md).min(axis=0)
    PRINT_SHIFT_MM = -vz_pr_min * PRINT_SCALE

    def write_binary_stl(mesh, filepath):
        mesh.calc_loop_triangles()
        verts = mesh.vertices
        tris = mesh.loop_triangles
        header = b'Vivatheca CC BY-SA 4.0 (1.5x life size, mm)'.ljust(80, b'\x00')[:80]
        with open(filepath, 'wb') as f:
            f.write(header)
            f.write(struct.pack('<I', len(tris)))
            for t in tris:
                n = t.normal
                v0, v1, v2 = verts[t.vertices[0]].co, verts[t.vertices[1]].co, verts[t.vertices[2]].co
                f.write(struct.pack('<12fH', n.x, n.y, n.z, v0.x, v0.y, v0.z, v1.x, v1.y, v1.z, v2.x, v2.y, v2.z, 0))

    def export_watertight_stl(objs_to_clone, out_name, voxel_m=0.00032, thicken_m=0.0):
        clones = [duplicate_obj(o, f"pr_{i}") for i, o in enumerate(objs_to_clone)]
        merged = join_objects(clones, f"pr_{out_name}")
        if thicken_m > 0:
            for v in merged.data.vertices:
                v.co += v.normal * thicken_m
            merged.data.update()
        bpy.context.view_layer.objects.active = merged
        mod_r = merged.modifiers.new("PrintRemesh", 'REMESH')
        mod_r.mode = 'VOXEL'; mod_r.voxel_size = voxel_m; mod_r.use_smooth_shade = False
        bpy.ops.object.modifier_apply(modifier=mod_r.name)
        mod_s = merged.modifiers.new("PrintSmooth", 'SMOOTH')
        mod_s.factor = 0.35; mod_s.iterations = 2
        bpy.ops.object.modifier_apply(modifier=mod_s.name)
        decimate_obj(merged, 28000 if out_name == 'bone' else 18000)
        # Ensure consistent outward normals, 1.5x mm scale & shared build-plate origin (Z >= 0)
        bm_chk = bmesh.new(); bm_chk.from_mesh(merged.data)
        bmesh.ops.recalc_face_normals(bm_chk, faces=bm_chk.faces[:])
        bm_chk.to_mesh(merged.data); bm_chk.free(); merged.data.update()
        M_pr = np.eye(4)
        M_pr[0, 0] = PRINT_SCALE; M_pr[1, 1] = PRINT_SCALE; M_pr[2, 2] = PRINT_SCALE
        M_pr[:3, 3] = PRINT_SHIFT_MM
        apply_matrix(merged, M_pr)
        out_path = os.path.join(args.out_stl_dir, f"{out_name}.stl")
        write_binary_stl(merged.data, out_path)
        print(f"Exported print STL: {out_path} ({os.path.getsize(out_path)/1024:.1f} KB, tris={len(merged.data.loop_triangles)})")
        bpy.data.objects.remove(merged, do_unlink=True)

    export_watertight_stl([z_md], 'bone', voxel_m=0.00038)
    export_watertight_stl(
        [v17_objs[k] for k in ['tooth_31', 'tooth_32', 'tooth_33', 'tooth_34', 'tooth_35', 'tooth_36_enamel', 'tooth_36_root', 'tooth_37_enamel', 'tooth_37_root']],
        'teeth', voxel_m=0.00028
    )
    export_watertight_stl([v17_objs['tooth_38_enamel'], v17_objs['tooth_38_root']], 'wisdom-tooth', voxel_m=0.00024)
    export_watertight_stl([v17_objs['nerve'], v17_objs['artery'], v17_objs['vein']], 'nerve', voxel_m=0.00024, thicken_m=0.00025)

vz_surf = get_verts(z_md)
bucc_mask = (vz_surf[:, 1] < y_mf + 0.006) & (vz_surf[:, 0] > 0.002)
surf_pts = vz_surf[bucc_mask]

def hug_bone(ctrl_yz_list, offset=0.00038):
    out = []
    for y, z in ctrl_yz_list:
        cand = surf_pts[(np.abs(surf_pts[:, 1] - y) < 0.0025) & (np.abs(surf_pts[:, 2] - z) < 0.0025)]
        if len(cand):
            idx = np.argmax(cand[:, 0] - 0.45 * cand[:, 1])
            p = cand[idx].copy()
            n = np.array([1.0, -0.45, 0.0]); n /= np.linalg.norm(n)
            out.append(p + n * offset)
    return np.array(out)

mf_in = mf_pos + np.array([-0.0025, 0.0010, -0.0003])
nerve_branches = [
    ([mf_in, mf_pos + [0.0004, -0.0012, 0.0005]] + hug_bone([(y_mf-0.0040, z_mf+0.0018), (y_mf-0.0080, z_mf+0.0038), (y_mf-0.0115, z_mf+0.0052)]).tolist(), 0.00058, 0.00014),
    (hug_bone([(y_mf-0.0038, z_mf+0.0016), (y_mf-0.0068, z_mf+0.0046), (y_mf-0.0085, z_mf+0.0068)]).tolist(), 0.00030, 0.00011),
    ([mf_pos + [0.0003, -0.0010, 0.0002]] + hug_bone([(y_mf-0.0045, z_mf+0.0002), (y_mf-0.0090, z_mf-0.0005), (y_mf-0.0130, z_mf-0.0008)]).tolist(), 0.00044, 0.00013),
    ([mf_pos + [0.0003, -0.0008, -0.0002]] + hug_bone([(y_mf-0.0042, z_mf-0.0020), (y_mf-0.0078, z_mf-0.0045), (y_mf-0.0108, z_mf-0.0065)]).tolist(), 0.00040, 0.00012),
]
mental_nerves = [make_tube_mesh(f"mn_{i}", catmull_rom(p, 6), np.linspace(r0, r1, len(catmull_rom(p, 6))), 10) for i, (p, r0, r1) in enumerate(nerve_branches) if len(p) >= 2]

art_branches = [
    ([mf_in + [0, 0, -0.0004], mf_pos + [0.0004, -0.0009, -0.0005]] + hug_bone([(y_mf-0.0030, z_mf-0.0022), (y_mf-0.0052, z_mf-0.0052), (y_mf-0.0065, z_mf-0.0082)], 0.00033).tolist(), 0.00035, 0.00010),
    (hug_bone([(y_mf-0.0032, z_mf-0.0025), (y_mf-0.0062, z_mf-0.0038), (y_mf-0.0085, z_mf-0.0048)], 0.00033).tolist(), 0.00023, 0.00010),
]
mental_arts = [make_tube_mesh(f"ma_{i}", catmull_rom(p, 6), np.linspace(r0, r1, len(catmull_rom(p, 6))), 10) for i, (p, r0, r1) in enumerate(art_branches) if len(p) >= 2]

vein_branches = [
    ([mf_in + [0, 0, 0.0004], mf_pos + [0.0004, -0.0010, 0.0006]] + hug_bone([(y_mf-0.0032, z_mf+0.0026), (y_mf-0.0056, z_mf+0.0052), (y_mf-0.0072, z_mf+0.0076)], 0.00033).tolist(), 0.00035, 0.00010),
]
mental_veins = [make_tube_mesh(f"mv_{i}", catmull_rom(p, 6), np.linspace(r0, r1, len(catmull_rom(p, 6))), 10) for i, (p, r0, r1) in enumerate(vein_branches) if len(p) >= 2]

obj_nerve = join_objects([v17_objs['nerve']] + mental_nerves, 'nerve')
obj_artery = join_objects([v17_objs['artery']] + mental_arts, 'artery')
obj_vein = join_objects([v17_objs['vein']] + mental_veins, 'vein')

# ---------------------------------------------------------------------------
# 7. Bone-Hugging Sleek Anatomical Gingiva (Clean on BOTH buccal AND lingual!)
# ---------------------------------------------------------------------------
def build_sleek_gingiva_loft(name, bone_verts, tooth_centers_xyz, is_upper=False,
                             n_u=84, n_v=22, window_y_start=None, window_z_top=None, mf_pt=None):
    tc = np.asarray(tooth_centers_xyz, dtype=float)
    p_start = tc[0].copy(); p_start[0] = -0.0005; p_start[1] = tc[0, 1] - 0.0004
    t_dir_end = tc[-1, :2] - tc[-2, :2]; t_dir_end /= np.linalg.norm(t_dir_end)
    end_ext = 0.0038 if is_upper else 0.0026
    p_end = tc[-1].copy(); p_end[:2] = tc[-1, :2] + t_dir_end * end_ext

    pts_full = np.vstack([p_start, tc, p_end])
    seg_f = np.linalg.norm(np.diff(pts_full[:, :2], axis=0), axis=1)
    s_f = np.concatenate([[0.0], np.cumsum(seg_f)]); s_f /= s_f[-1]

    fx = PchipInterpolator(s_f, pts_full[:, 0])
    fy = PchipInterpolator(s_f, pts_full[:, 1])
    fz = PchipInterpolator(s_f, pts_full[:, 2])
    fw = PchipInterpolator(s_f, pts_full[:, 3])
    s_teeth = s_f[1:-1]

    z_band = (bone_verts[:, 2] > tc[:, 2].min() - 0.022) & (bone_verts[:, 2] < tc[:, 2].max() + 0.024) & (bone_verts[:, 0] >= -0.001)
    b_sub = bone_verts[z_band]

    def sample_bone_r(cx, cy, z, nx, ny, side_sign):
        dz = np.abs(b_sub[:, 2] - z)
        dx = b_sub[:, 0] - cx; dy = b_sub[:, 1] - cy
        along_t = np.abs(-dx * ny + dy * nx)
        along_n = dx * nx + dy * ny
        m = (dz < 0.0038) & (along_t < 0.0042)
        if side_sign > 0:
            m &= (along_n > -0.002) & (along_n < 0.015)
            if np.sum(m) >= 3:
                return float(np.percentile(along_n[m], 96))
        else:
            m &= (along_n < 0.002) & (along_n > -0.015)
            if np.sum(m) >= 3:
                return float(np.percentile(along_n[m], 4))
        return None

    us = np.linspace(0.0, 1.0, n_u)
    sign = 1.0 if is_upper else -1.0
    vs = np.linspace(0.0, 1.0, n_v)
    grid = np.zeros((n_u, n_v, 3))

    for iu, u in enumerate(us):
        cx, cy, zc, hw = float(fx(u)), float(fy(u)), float(fz(u)), float(fw(u))
        du = 0.005
        tx = float(fx(min(1.0, u + du)) - fx(max(0.0, u - du)))
        ty = float(fy(min(1.0, u + du)) - fy(max(0.0, u - du)))
        tl = math.hypot(tx, ty) + 1e-9; tx /= tl; ty /= tl
        nx, ny = ty, -tx
        if nx * (cx - 0.0) + ny * (cy - 0.015) < 0:
            nx, ny = -nx, -ny

        dists = np.abs(u - s_teeth)
        nearest_idx = int(np.argmin(dists))
        half_spacing = 0.5 / max(len(s_teeth) - 1, 1)
        phase = min(dists[nearest_idx] / (half_spacing + 1e-9), 1.0)
        scallop = math.cos(phase * math.pi)
        eminence = 0.00028 * max(0.0, scallop)

        z_marg_b = zc + sign * (0.0004 + 0.00105 * scallop)
        z_marg_l = zc + sign * (0.0008 + 0.00065 * scallop)

        if is_upper:
            drape_b = 0.0108 + 0.0012 * math.sin(u * math.pi)
            drape_l = 0.0095
        else:
            drape_b = 0.0082
            if mf_pt is not None:
                d_mf = abs(cy - mf_pt[1])
                if d_mf < 0.012:
                    max_allowed = max(0.0038, (zc - mf_pt[2]) - 0.0028)
                    w_mf = math.exp(-(d_mf / 0.0055) ** 2)
                    drape_b = drape_b * (1.0 - w_mf) + min(drape_b, max_allowed) * w_mf
            if window_y_start is not None:
                t_win = 1.0 / (1.0 + math.exp(-(cy - (window_y_start - 0.0008)) / 0.0024))
                drape_b = drape_b * (1.0 - t_win) + 0.0024 * t_win
            drape_l = 0.0072

        dist_taper = 1.0 - max(0.0, (u - 0.93) / 0.07) ** 2
        bucc_keep = 1.0
        if not is_upper and window_y_start is not None:
            bucc_keep = 1.0 / (1.0 + math.exp((cy - (window_y_start - 0.0018)) / 0.0014))

        for iv, v in enumerate(vs):
            if v <= 0.32:
                t = v / 0.32
                z = z_marg_l + sign * drape_l * (1.0 - t)
                thick = (0.00085 + 0.00095 * math.sin(t * math.pi * 0.70)) * dist_taper
                r_nom = -(hw * (0.88 + 0.12 * t) + thick)
                rb = sample_bone_r(cx, cy, z, nx, ny, -1.0)
                if rb is not None:
                    r = min(r_nom, rb - thick - 0.0005)
                else:
                    r = r_nom
            elif v <= 0.68:
                t = (v - 0.32) / 0.36
                dip = math.sin(t * math.pi) * 0.0009
                z = (z_marg_l * (1 - t) + z_marg_b * t) + sign * dip
                r_end = (hw + 0.0007) * bucc_keep - (hw * 0.30) * (1.0 - bucc_keep)
                r = ((-hw - 0.0007) * (1 - t) + r_end * t) * dist_taper
            else:
                t = (v - 0.68) / 0.32
                if not is_upper and window_y_start is not None:
                    z = z_marg_b + sign * (drape_b * bucc_keep) * t
                else:
                    z = z_marg_b + sign * drape_b * t
                thick = (0.00078 * (1.0 - t) + 0.00025 * t + 0.00042 * math.sin(t * math.pi) + eminence * math.sin(t * math.pi)) * dist_taper
                r_nom = (hw + thick - 0.0004 * t) * dist_taper
                rb = sample_bone_r(cx, cy, z, nx, ny, +1.0)
                if rb is not None:
                    r_full = max(r_nom, rb + thick) if is_upper else (0.35 * r_nom + 0.65 * max(r_nom, rb + thick))
                else:
                    r_full = r_nom
                r = r_full * bucc_keep - (hw * 0.30) * dist_taper * (1.0 - bucc_keep)
            grid[iu, iv] = (cx + r * nx, cy + r * ny, z)

    for iv in range(n_v):
        for axis in range(3):
            col = grid[:, iv, axis]
            grid[:, iv, axis] = np.convolve(np.pad(col, 2, mode='edge'), np.array([0.1, 0.2, 0.4, 0.2, 0.1]), mode='valid')

    bm = bmesh.new()
    vgrid = [[bm.verts.new(tuple(grid[iu, iv])) for iv in range(n_v)] for iu in range(n_u)]
    for iu in range(n_u - 1):
        for iv in range(n_v - 1):
            bm.faces.new((vgrid[iu][iv], vgrid[iu+1][iv], vgrid[iu+1][iv+1], vgrid[iu][iv+1]))
        bm.faces.new((vgrid[iu][n_v-1], vgrid[iu+1][n_v-1], vgrid[iu+1][0], vgrid[iu][0]))
    c0 = bm.verts.new(tuple(grid[0].mean(axis=0)))
    c1 = bm.verts.new(tuple(grid[-1].mean(axis=0)))
    for iv in range(n_v):
        ivn = (iv + 1) % n_v
        bm.faces.new((vgrid[0][ivn], vgrid[0][iv], c0))
        bm.faces.new((vgrid[-1][iv], vgrid[-1][ivn], c1))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    gum = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(gum)

    bpy.context.view_layer.objects.active = gum
    mod_s = gum.modifiers.new("Smooth", 'SMOOTH')
    mod_s.factor = 0.35; mod_s.iterations = 2
    bpy.ops.object.modifier_apply(modifier=mod_s.name)
    bisect_keep_positive_x(gum, 0.0, fill=True)
    return gum

lower_keys = ['tooth_31', 'tooth_32', 'tooth_33', 'tooth_34', 'tooth_35', 'tooth_36_enamel', 'tooth_37_enamel']
if MODE == 'normal':
    lower_keys.append('tooth_38_enamel')

lower_tc = []
for k in lower_keys:
    vt = get_verts(v17_objs[k])
    if 'enamel' in k:
        z_cej = vt[:, 2].min() + 0.0006
        band = vt[vt[:, 2] < vt[:, 2].min() + 0.0030]
    else:
        z_top = vt[:, 2].max()
        z_cej = z_top - (0.0080 if k in ('tooth_31', 'tooth_32') else 0.0088 if k == 'tooth_33' else 0.0072)
        band = vt[np.abs(vt[:, 2] - z_cej) < 0.0022]
    if len(band) < 5: band = vt
    cx, cy = float(band[:, 0].mean()), float(band[:, 1].mean())
    pts2 = band[:, :2] - np.array([cx, cy])
    evals = np.linalg.eigvalsh(np.cov(pts2.T))
    hw = float(np.clip(math.sqrt(max(evals[0], 1e-8)) * 1.50, 0.0025, 0.0042))
    lower_tc.append([cx, cy, z_cej, hw])

vu = get_verts(tmd_ut); vu = vu[vu[:, 0] >= 0.0002]
ang_u = np.arctan2(vu[:, 0], -(vu[:, 1] - 0.010))
bins_u = np.linspace(0.0, ang_u.max(), 8)
upper_tc = []
for i in range(7):
    pts = vu[(ang_u >= bins_u[i]) & (ang_u <= bins_u[i + 1])]
    if len(pts) < 10: continue
    z_bot = pts[:, 2].min()
    z_cej = float(z_bot + (0.0086 if i < 3 else 0.0072))
    band = pts[np.abs(pts[:, 2] - z_cej) < 0.0030]
    if len(band) < 5: band = pts
    cx, cy = float(band[:, 0].mean()), float(band[:, 1].mean())
    pts2 = band[:, :2] - np.array([cx, cy])
    evals = np.linalg.eigvalsh(np.cov(pts2.T))
    hw = float(np.clip(math.sqrt(max(evals[0], 1e-8)) * 1.55, 0.0028, 0.0046))
    upper_tc.append([cx, cy, z_cej, hw])

gum_lower = build_sleek_gingiva_loft('gum_lower', get_verts(z_md), lower_tc, is_upper=False,
                                     window_y_start=y_ant, window_z_top=z_top_37, mf_pt=mf_pos)
gum_upper = build_sleek_gingiva_loft('gum_upper', get_verts(tmd_skull), upper_tc, is_upper=True)
obj_gum = join_objects([gum_upper, gum_lower], 'gum')
print(f"[{MODE}] Bone-hugging anatomical gingiva: faces={len(obj_gum.data.polygons)}")

# ---------------------------------------------------------------------------
# 8. Ghost Outer Left Half-Head (Sculptural, Skeleton-Fitted & Voxel-Cleaned!)
# ---------------------------------------------------------------------------
before = set(bpy.context.scene.objects)
bpy.ops.wm.obj_import(filepath=MH_BODY_OBJ)
mh = [o for o in bpy.context.scene.objects if o not in before and o.type == 'MESH'][0]
mh.name = 'ghost_head'
bake_transform(mh)

# Keep head & upper neck, drop lower torso, and seal neck bottom flat so voxel remesh makes
# ONE clean, glass-smooth sculptural outer shell (eliminating folded inner ears/eyelids/mouth cavity).
bm = bmesh.new()
bm.from_mesh(mh.data)
bmesh.ops.bisect_plane(
    bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
    plane_co=(0.0, 0.0, 5.75), plane_no=(0.0, 0.0, 1.0),
    clear_inner=True, clear_outer=False
)
# Seal neck bottom cap
bnd_neck = [e for e in bm.edges if e.is_boundary and all(abs(v.co.z - 5.75) < 0.02 for v in e.verts)]
if bnd_neck:
    try: bmesh.ops.contextual_create(bm, geom=bnd_neck)
    except Exception: pass
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(mh.data); bm.free(); mh.data.update()

# Voxel-remesh the clean MakeHuman solid FIRST in its native scale to remove internal oral/eye/ear
# folds completely while preserving the crisp human forehead, nose, lips, chin, jaw, and neck profile!
bpy.context.view_layer.objects.active = mh
mod_mh_vr = mh.modifiers.new("CleanHeadSolid", 'REMESH')
mod_mh_vr.mode = 'VOXEL'; mod_mh_vr.voxel_size = 0.028; mod_mh_vr.use_smooth_shade = True
bpy.ops.object.modifier_apply(modifier=mod_mh_vr.name)
mod_mh_sm = mh.modifiers.new("CleanHeadSmooth", 'SMOOTH')
mod_mh_sm.factor = 0.50; mod_mh_sm.iterations = 4
bpy.ops.object.modifier_apply(modifier=mod_mh_sm.name)
keep_largest_component(mh)

# Measure actual skeleton craniometric landmarks in meters (Blender Z-up: +X=left, -Y=front, +Z=up)
v_sk = get_verts(tmd_skull)
v_zm = get_verts(z_md)
v_ut = get_verts(tmd_ut)
v_lt_all = np.vstack([get_verts(v17_objs[k]) for k in ['tooth_31', 'tooth_32', 'tooth_33', 'tooth_34', 'tooth_35', 'tooth_36_enamel', 'tooth_37_enamel', 'tooth_38_enamel']])
v_gum = get_verts(obj_gum)

sk_mid = v_sk[v_sk[:, 0] < 0.010]
sk_vertex = v_sk[np.argmax(v_sk[:, 2])]
sk_occiput = v_sk[np.argmax(v_sk[:, 1])]
sk_lat = v_sk[np.argmax(v_sk[:, 0])]
sk_brow_band = sk_mid[(sk_mid[:, 2] > 0.088) & (sk_mid[:, 2] < 0.100) & (sk_mid[:, 1] < 0.0)]
sk_glabella = sk_brow_band[np.argmin(sk_brow_band[:, 1])]
sk_fh_band = sk_mid[(sk_mid[:, 2] > 0.118) & (sk_mid[:, 2] < 0.132) & (sk_mid[:, 1] < 0.0)]
sk_forehead = sk_fh_band[np.argmin(sk_fh_band[:, 1])]
sk_nas_band = sk_mid[(sk_mid[:, 2] > 0.074) & (sk_mid[:, 2] < 0.085) & (sk_mid[:, 1] < 0.0)]
sk_nasion = sk_nas_band[np.argmin(sk_nas_band[:, 1])]
sk_rhin_band = sk_mid[(sk_mid[:, 2] > 0.044) & (sk_mid[:, 2] < 0.056) & (sk_mid[:, 1] < 0.0)]
sk_rhinion = sk_rhin_band[np.argmin(sk_rhin_band[:, 1])]
sk_orb_top_band = v_sk[(v_sk[:, 0] > 0.020) & (v_sk[:, 0] < 0.040) & (v_sk[:, 2] > 0.078) & (v_sk[:, 2] < 0.096) & (v_sk[:, 1] < 0.010)]
sk_orb_top = sk_orb_top_band[np.argmin(sk_orb_top_band[:, 1])]
sk_lat_orb_band = v_sk[(v_sk[:, 0] > 0.040) & (v_sk[:, 0] < 0.060) & (v_sk[:, 2] > 0.060) & (v_sk[:, 2] < 0.086) & (v_sk[:, 1] < 0.010)]
sk_lat_orb = sk_lat_orb_band[np.argmin(sk_lat_orb_band[:, 1])]
sk_inf_orb_band = v_sk[(v_sk[:, 0] > 0.020) & (v_sk[:, 0] < 0.045) & (v_sk[:, 2] > 0.044) & (v_sk[:, 2] < 0.066) & (v_sk[:, 1] < 0.010)]
sk_inf_orb = sk_inf_orb_band[np.argmin(sk_inf_orb_band[:, 1])]
sk_zyg_band = v_sk[(v_sk[:, 2] > 0.036) & (v_sk[:, 2] < 0.064) & (v_sk[:, 1] < 0.025)]
sk_zygoma = sk_zyg_band[np.argmax(sk_zyg_band[:, 0])]

ut_front = v_ut[np.argmin(v_ut[:, 1])]
lt_front = v_lt_all[np.argmin(v_lt_all[:, 1])]
chin_front = v_zm[np.argmin(v_zm[:, 1])]
chin_bot = v_zm[np.argmin(v_zm[:, 2])]
gon_band = v_zm[(v_zm[:, 2] < 0.005) & (v_zm[:, 1] > 0.015)]
md_gonion = gon_band[np.argmax(gon_band[:, 0])]

# Step 1: Tight, realistic symmetric craniometric Thin-Plate Spline warp so the translucent outer
# head hugs the skull, orbital rim, nasal bridge, zygoma, lips and chin naturally (humanising
# orientation cue, never an inflated forehead/orbital bubble).
src_lm = []
dst_lm = []
def add_mid(s_yz, d_yz):
    src_lm.append([0.0, s_yz[0], s_yz[1]])
    dst_lm.append([0.0, d_yz[0], d_yz[1]])
def add_sym(s_xyz, d_xyz):
    for sgn in (1.0, -1.0):
        src_lm.append([sgn * s_xyz[0], s_xyz[1], s_xyz[2]])
        dst_lm.append([sgn * d_xyz[0], d_xyz[1], d_xyz[2]])

add_mid((-0.696, 8.491), (sk_vertex[1], sk_vertex[2] + 0.0045))                      # Vertex (+4.5 mm scalp)
add_mid((+0.392, 7.442), (sk_occiput[1] + 0.0050, sk_occiput[2]))                    # Occiput (+5 mm scalp)
add_mid((-1.445, 7.920), (sk_forehead[1] - 0.0045, sk_forehead[2]))                  # Forehead (+4.5 mm)
add_mid((-1.533, 7.560), (sk_glabella[1] - 0.0045, sk_glabella[2]))                  # Glabella (+4.5 mm)
add_mid((-1.509, 7.419), (sk_nasion[1] - 0.0040, sk_nasion[2]))                      # Nasion notch (+4 mm)
add_mid((-1.585, 7.120), (sk_rhinion[1] - 0.0040, sk_rhinion[2]))                    # Nasal dorsum over nasal bone tip (+4 mm)
add_mid((-1.681, 6.909), (sk_rhinion[1] - 0.0115, sk_rhinion[2] - 0.0120))           # Pronasale (natural nose tip)
add_mid((-1.602, 6.683), (ut_front[1] - 0.0075, ut_front[2] + 0.0045))               # Upper lip (+7.5 mm)
add_mid((-1.566, 6.556), (lt_front[1] - 0.0080, lt_front[2] - 0.0030))               # Lower lip (+8 mm)
add_mid((-1.499, 6.327), (chin_front[1] - 0.0065, chin_front[2] - 0.0035))           # Pogonion (+6.5 mm)
add_mid((-1.455, 6.227), (chin_bot[1] - 0.0040, chin_bot[2] - 0.0055))               # Menton (+5.5 mm)
add_mid((-0.746, 6.070), (chin_bot[1] + 0.0280, chin_bot[2] - 0.0140))               # Submental throat
add_mid((-0.710, 5.760), (chin_bot[1] + 0.0340, chin_bot[2] - 0.0420))               # Lower anterior neck
add_mid((+0.180, 6.050), (sk_occiput[1] - 0.0220, chin_bot[2] - 0.0180))             # Posterior neck
add_mid((+0.210, 5.760), (sk_occiput[1] - 0.0160, chin_bot[2] - 0.0440))             # Lower posterior neck

# Tight orbital rim & facial contour landmarks (eliminates the orbital air gap!)
add_sym((0.293, -1.424, 7.409), (sk_orb_top[0], sk_orb_top[1] - 0.0045, sk_orb_top[2] + 0.0010))   # Supraorbital brow
add_sym((0.500, -1.300, 7.285), (sk_lat_orb[0] + 0.0035, sk_lat_orb[1] - 0.0045, sk_lat_orb[2]))   # Lateral orbital rim
add_sym((0.311, -1.405, 7.240), (sk_inf_orb[0], sk_inf_orb[1] - 0.0045, sk_inf_orb[2]))            # Infraorbital rim
add_sym((0.874, -0.402, 7.261), (sk_lat[0] + 0.0050, sk_lat[1], sk_lat[2]))                        # Parietal temple
add_sym((0.700, -1.100, 7.080), (sk_zygoma[0] + 0.0050, sk_zygoma[1], sk_zygoma[2]))               # Zygoma / cheekbone
add_sym((0.580, -0.826, 6.613), (md_gonion[0] + 0.0080, md_gonion[1], md_gonion[2]))               # Gonion / masseter
add_sym((0.620, -0.450, 5.800), (md_gonion[0] + 0.0090, md_gonion[1] + 0.024, chin_bot[2] - 0.040))

rbf = RBFInterpolator(np.array(src_lm), np.array(dst_lm), kernel='thin_plate_spline', smoothing=0.018)
vmh_src = get_verts(mh)
vmh_dst = rbf(vmh_src)
for v, co in zip(mh.data.vertices, vmh_dst):
    v.co = tuple(co)
mh.data.update()

# Step 2: Whisper-light local clearance guard (1.6 mm margin, tight 11 mm sigma) so zero bone/tooth
# vertices poke through without puffing up the orbit, cheek or forehead!
other_pts = np.vstack([v_zm, v_ut, v_lt_all, v_gum])
if len(other_pts) > 6000:
    other_pts = other_pts[np.linspace(0, len(other_pts) - 1, 6000, dtype=int)]
internal_pts = np.vstack([v_sk, other_pts])
internal_sym = np.vstack([internal_pts, np.column_stack([-internal_pts[:, 0], internal_pts[:, 1], internal_pts[:, 2]])])

head_center = np.array([0.0, 0.035, 0.065])

def enforce_radial_clearance(obj, pts_sym, min_margin, sigma=0.018):
    bm_g = bmesh.new(); bm_g.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces[:])
    bvh_g = bvhtree.BVHTree.FromBMesh(bm_g)
    bm_g.free()
    # Deduplicate needed clearance onto a 4 mm grid keeping max needed push per cell -> ~50-200 control
    # points, making exact full-Gaussian C-infinity smooth inflation run in <0.1s with ZERO wrinkles!
    grid = {}
    for p in pts_sym:
        co = mathutils.Vector(p)
        loc, norm, _, _ = bvh_g.find_nearest(co)
        if loc is None: continue
        signed = (co - loc).dot(norm)
        need = signed + min_margin
        if need > 0.0:
            key = (int(loc.x / 0.004), int(loc.y / 0.004), int(loc.z / 0.004))
            prev = grid.get(key)
            if prev is None or need > prev[1]:
                grid[key] = (np.array([loc.x, loc.y, loc.z]), float(need))
    if not grid:
        return 0
    Pc = np.array([v[0] for v in grid.values()])
    Pa = np.array([v[1] for v in grid.values()])
    sig2 = 2.0 * (sigma ** 2)
    gh_v = np.array([tuple(v.co) for v in obj.data.vertices])
    # Vectorized chunked exact Gaussian max-shift over ALL control points (C-infinity smooth!)
    shifts = np.zeros(len(gh_v), dtype=np.float64)
    chunk = 4096
    for s in range(0, len(gh_v), chunk):
        e = min(s + chunk, len(gh_v))
        diff = gh_v[s:e, None, :] - Pc[None, :, :]
        d2 = np.sum(diff * diff, axis=2)
        w = np.exp(-d2 / sig2)
        shifts[s:e] = np.max(w * Pa[None, :], axis=1)
    mask = shifts > 1e-5
    moved = int(np.sum(mask))
    if moved:
        rad = gh_v[mask] - head_center[None, :]
        rad_n = rad / np.maximum(np.linalg.norm(rad, axis=1, keepdims=True), 1e-6)
        new_pos = gh_v[mask] + rad_n * shifts[mask, None]
        for idx, pos in zip(np.where(mask)[0], new_pos):
            obj.data.vertices[int(idx)].co = tuple(pos)
        obj.data.update()
    return moved

for _p in range(2):
    if not enforce_radial_clearance(mh, internal_sym, min_margin=0.0036, sigma=0.014):
        break

bpy.context.view_layer.objects.active = mh
mod_mh_vr2 = mh.modifiers.new("FinalGhostRemesh", 'REMESH')
mod_mh_vr2.mode = 'VOXEL'; mod_mh_vr2.voxel_size = 0.0024; mod_mh_vr2.use_smooth_shade = True
bpy.ops.object.modifier_apply(modifier=mod_mh_vr2.name)
mod_mh_sm2 = mh.modifiers.new("FinalGhostSmooth", 'SMOOTH')
mod_mh_sm2.factor = 0.50; mod_mh_sm2.iterations = 4
bpy.ops.object.modifier_apply(modifier=mod_mh_sm2.name)
keep_largest_component(mh)

# Post-smooth C-infinity clearance guard (exact smooth Gaussian, zero wrinkles, zero orbital protrusion)
for _p in range(2):
    if not enforce_radial_clearance(mh, internal_sym, min_margin=0.0022, sigma=0.014):
        break

# Recalculate outward normals on the CLOSED solid BEFORE trimming neck and sagittal plane
# so every concave face (submental chin, nose underside, ear) keeps true outward orientation!
bm_closed = bmesh.new(); bm_closed.from_mesh(mh.data)
bmesh.ops.recalc_face_normals(bm_closed, faces=bm_closed.faces[:])
bm_closed.to_mesh(mh.data); bm_closed.free(); mh.data.update()

# Trim flat bottom neck plane & slice cleanly at X = 0 WITHOUT recalc_face_normals on open shell
z_neck_cut = float(chin_bot[2] - 0.026)
bm_n = bmesh.new(); bm_n.from_mesh(mh.data)
bmesh.ops.bisect_plane(
    bm_n, geom=bm_n.verts[:] + bm_n.edges[:] + bm_n.faces[:],
    plane_co=(0.0, 0.0, z_neck_cut), plane_no=(0.0, 0.0, 1.0),
    clear_inner=True, clear_outer=False
)
bmesh.ops.bisect_plane(
    bm_n, geom=bm_n.verts[:] + bm_n.edges[:] + bm_n.faces[:],
    plane_co=(0.0, 0.0, 0.0), plane_no=(1.0, 0.0, 0.0),
    clear_inner=True, clear_outer=False
)
bm_n.to_mesh(mh.data); bm_n.free(); mh.data.update()
keep_largest_component(mh)
decimate_obj(mh, 8000)
# Sanity check: ensure overall orientation points outward (flip ALL uniformly only if majority point inward)
bm_chk = bmesh.new(); bm_chk.from_mesh(mh.data)
out_votes = sum(1 if f.normal.dot(f.calc_center_median() - mathutils.Vector(tuple(head_center))) > 0 else -1 for f in bm_chk.faces)
if out_votes < 0:
    for f in bm_chk.faces:
        f.normal_flip()
bm_chk.to_mesh(mh.data); bm_chk.free(); mh.data.update()
print(f"[{MODE}] Sculptural skeleton-fitted ghost_head ready: faces={len(mh.data.polygons)}, out_votes={out_votes}")

# ---------------------------------------------------------------------------
# 9. Decimate & Apply Distinct Rich PBR + Vertex Colours
# ---------------------------------------------------------------------------
decimate_obj(tmd_skull, 28000)
decimate_obj(z_md, 46000)
decimate_obj(tmd_ut, 12000)

t38_e = v17_objs['tooth_38_enamel']; t38_e.name = 'tooth_38_enamel'; t38_e.data.name = 'tooth_38_enamel'
t38_r = v17_objs['tooth_38_root']; t38_r.name = 'tooth_38_root'; t38_r.data.name = 'tooth_38_root'
t37_e = v17_objs['tooth_37_enamel']; t37_e.name = 'tooth_37_enamel'; t37_e.data.name = 'tooth_37_enamel'
t37_r = v17_objs['tooth_37_root']; t37_r.name = 'tooth_37_root'; t37_r.data.name = 'tooth_37_root'
t36_e = v17_objs['tooth_36_enamel']; t36_e.name = 'tooth_36_enamel'; t36_e.data.name = 'tooth_36_enamel'
t36_r = v17_objs['tooth_36_root']; t36_r.name = 'tooth_36_root'; t36_r.data.name = 'tooth_36_root'
for k in ['tooth_31', 'tooth_32', 'tooth_33', 'tooth_34', 'tooth_35']:
    v17_objs[k].name = k
    v17_objs[k].data.name = k

def bone_vcol(verts, norms):
    n1 = hash_noise(verts, 260.0)
    n2 = hash_noise(verts, 850.0)
    grain = 0.92 + 0.10 * n1 + 0.05 * (n2 - 0.5)
    base = np.array(srgb_to_lin((232, 221, 198)))
    col = np.clip(base[None, :] * grain[:, None], 0.0, 1.0)
    return np.column_stack([col, np.ones(len(verts))])

paint_vertex_colours(tmd_skull, bone_vcol)
paint_vertex_colours(z_md, bone_vcol)

mat_skull = build_pbr_mat('skull', (232, 221, 198), rough=0.69, use_vcol=True)
mat_mandible = build_pbr_mat('mandible', (232, 221, 198), rough=0.72, use_vcol=True)
mat_cut = build_pbr_mat('mandible_cut_faces', (196, 174, 142), rough=0.84, use_vcol=False)

tmd_skull.data.materials.clear(); tmd_skull.data.materials.append(mat_skull)
z_md.data.materials[0] = mat_mandible
z_md.data.materials[1] = mat_cut

def enamel_vcol(verts, norms):
    z = verts[:, 2]
    t = (z - z.min()) / max(z.max() - z.min(), 1e-5)
    c_cerv = np.array(srgb_to_lin((232, 224, 204)))
    c_tip = np.array(srgb_to_lin((248, 246, 241)))
    col = c_cerv[None, :] * (1 - t[:, None]) + c_tip[None, :] * t[:, None]
    return np.column_stack([col, np.ones(len(verts))])

def root_vcol(verts, norms):
    n1 = hash_noise(verts, 420.0)
    base = np.array(srgb_to_lin((210, 176, 122)))
    col = np.clip(base[None, :] * (0.93 + 0.11 * n1[:, None]), 0.0, 1.0)
    return np.column_stack([col, np.ones(len(verts))])

mat_enamel = build_pbr_mat('enamel', (244, 240, 232), rough=0.18, coat=0.55, use_vcol=True)
mat_root = build_pbr_mat('root', (210, 176, 122), rough=0.50, use_vcol=True)
mat_w_enamel = build_pbr_mat('wisdom tooth', (244, 240, 232), rough=0.17, coat=0.58, use_vcol=True)
mat_w_root = build_pbr_mat('wisdom root', (210, 176, 122), rough=0.49, use_vcol=True)
mat_ut = build_pbr_mat('upper_teeth', (245, 242, 235), rough=0.19, coat=0.55, use_vcol=False)

for o in (t36_e, t37_e):
    paint_vertex_colours(o, enamel_vcol); o.data.materials.clear(); o.data.materials.append(mat_enamel)
for o in (t36_r, t37_r):
    paint_vertex_colours(o, root_vcol); o.data.materials.clear(); o.data.materials.append(mat_root)
paint_vertex_colours(t38_e, enamel_vcol); t38_e.data.materials.clear(); t38_e.data.materials.append(mat_w_enamel)
paint_vertex_colours(t38_r, root_vcol); t38_r.data.materials.clear(); t38_r.data.materials.append(mat_w_root)
for k in ['tooth_31', 'tooth_32', 'tooth_33', 'tooth_34', 'tooth_35']:
    o = v17_objs[k]
    paint_vertex_colours(o, enamel_vcol)
    for slot in o.material_slots:
        if slot.material and 'root' in slot.material.name.lower(): slot.material = mat_root
        else: slot.material = mat_enamel
tmd_ut.data.materials.clear(); tmd_ut.data.materials.append(mat_ut)

def gum_vcol(verts, norms):
    stipple = hash_noise(verts, 900.0)
    d = np.clip(np.abs(verts[:, 2] - 0.000) / 0.015, 0.0, 1.0)
    c_margin = np.array(srgb_to_lin((242, 166, 166)))
    c_mucosa = np.array(srgb_to_lin((218, 118, 122)))
    col = c_margin[None, :] * (1 - d[:, None]) + c_mucosa[None, :] * d[:, None]
    col = np.clip(col * (0.94 + 0.10 * stipple[:, None]), 0.0, 1.0)
    return np.column_stack([col, np.ones(len(verts))])

paint_vertex_colours(obj_gum, gum_vcol)
mat_gum = build_pbr_mat('gum', (232, 146, 146), rough=0.36, coat=0.35, use_vcol=True)
obj_gum.data.materials.clear(); obj_gum.data.materials.append(mat_gum)

mat_nerve = build_pbr_mat('nerve', (236, 212, 134), rough=0.45)
mat_artery = build_pbr_mat('artery', (214, 114, 114), rough=0.40)
mat_vein = build_pbr_mat('vein', (114, 144, 198), rough=0.40)
obj_nerve.data.materials.clear(); obj_nerve.data.materials.append(mat_nerve)
obj_artery.data.materials.clear(); obj_artery.data.materials.append(mat_artery)
obj_vein.data.materials.clear(); obj_vein.data.materials.append(mat_vein)

mat_ghost = build_pbr_mat('ghost_head', (214, 222, 232), rough=0.22, metal=0.0, alpha=0.22, coat=0.45)
mh.data.materials.clear(); mh.data.materials.append(mat_ghost)

for o in bpy.context.scene.objects:
    if o.type == 'MESH':
        o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
        o.data.update()

bpy.ops.export_scene.gltf(
    filepath=OUT_GLB,
    export_format='GLB',
    export_yup=True,
    export_apply=True,
    export_materials='EXPORT',
    export_colors=True,
    export_normals=True,
)
print(f"[{MODE}] Exported {OUT_GLB} ({os.path.getsize(OUT_GLB)/1048576:.2f} MB)")
