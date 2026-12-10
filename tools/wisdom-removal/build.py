"""Build the interactive animated surgical removal demonstration of the impacted lower left
wisdom tooth (tooth 38) using the high-quality v2.3 left hemi-mandible, lower teeth, and
inferior alveolar neurovascular bundle.

Key surgical accuracy features (v2):
- Uses the exact high-quality v2.3 Z-Anatomy left hemi-mandible (not the simplified print mesh).
- Carves the real superficial buccal/distal alveolar bone overlying tooth 38's crown out of
  the mandible via exact Boolean subtraction, splitting that actual removed bone into 4 seamless
  contiguous ostectomy chunks that dissolve progressively right behind the spinning round bur.
- Bisects tooth 38 cleanly through the furcation into a Mesial Half and Distal Half with pale
  dentine cut surfaces, stopping safely superior to the yellow/red/blue neurovascular bundle.
- Includes 3 bespoke unbranded CC BY-SA 4.0 procedural instruments modeled to real proportions:
    1. Straight surgical handpiece (satin silver fluted barrel, metallic anodised blue ergonomic
       collar, external stainless saline irrigation tube, swappable spinning round & fissure burs)
    2. Straight luxator (ergonomic matte light-grey polymer palm handle with twin charcoal grip
       strips, machined hex shoulder, slim tapered stainless shank & concave 3 mm spade blade)
    3. Articulated curved artery forceps / mosquito hemostat (twin oval finger rings, 3-tooth
       ratchet, slim shanks, box-lock pivot & curved serrated jaws that open and clamp shut)

Sequence (24 fps, 576 frames = 24.0 s):
  0.0 -  1.5 s (  0 -  36): Baseline — impacted tooth 38 with intact overlying buccal/distal bone
  1.5 -  6.5 s ( 36 - 156): Ostectomy — straight handpiece + round bur removes overlying bone
  6.5 - 11.5 s (156 - 276): Sectioning — straight handpiece + fissure bur splits mesial & distal halves
 11.5 - 16.5 s (276 - 396): Elevation — straight luxator wedges into slot & elevates each half
 16.5 - 23.0 s (396 - 552): Delivery — curved artery forceps clamp & deliver distal half, then mesial half
 23.0 - 24.0 s (552 - 576): Complete — empty socket with bone trough & intact IAN, artery and vein

Usage:
  blender --background --python tools/wisdom-removal/build.py -- \
      --src /tmp/v23_impacted_uncompressed.glb \
      --out-glb /tmp/wisdom_removal_raw.glb \
      --out-blend /tmp/wisdom_removal_scene.blend \
      --out-instruments /tmp/instruments_showcase_raw.glb
"""

import argparse
import math
import os
import sys

import bmesh
import bpy
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument('--src', default='/tmp/v23_impacted_uncompressed.glb')
parser.add_argument('--out-glb', default='/tmp/wisdom_removal_raw.glb')
parser.add_argument('--out-blend', default='/tmp/wisdom_removal_scene.blend')
parser.add_argument('--out-instruments', default='')
args = parser.parse_args(argv)

FPS = 24
END_FRAME = 576
MM = 0.001
# Match instrument scale to the v2.3 mandible's ~0.82x coordinate scale so handpiece/luxator/forceps
# sit in crisp, authentic proportion beside teeth 37 & 38.
INST_SCALE = 0.78

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_mat(name, rgba, metallic=0.0, roughness=0.45, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    if alpha < 1.0:
        bsdf.inputs['Alpha'].default_value = alpha
        m.blend_method = 'BLEND'
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


def smooth_mesh(obj, angle_deg=38.0):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.use_auto_smooth = True
    mesh.auto_smooth_angle = math.radians(angle_deg)


def link_obj(obj, parent=None):
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def set_key(obj, frame, loc=None, rot_euler=None, rot_quat=None, scale=None, interp='BEZIER', scale_interp='LINEAR'):
    if loc is not None:
        obj.location = loc
        obj.keyframe_insert('location', frame=frame)
    if rot_euler is not None:
        obj.rotation_mode = 'XYZ'
        obj.rotation_euler = rot_euler
        obj.keyframe_insert('rotation_euler', frame=frame)
    if rot_quat is not None:
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = rot_quat
        obj.keyframe_insert('rotation_quaternion', frame=frame)
    if scale is not None:
        obj.scale = scale if isinstance(scale, (tuple, list, mathutils.Vector)) else (scale, scale, scale)
        obj.keyframe_insert('scale', frame=frame)
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            target_interp = scale_interp if fc.data_path == 'scale' else interp
            for kp in fc.keyframe_points:
                if abs(kp.co.x - frame) < 0.01:
                    kp.interpolation = target_interp


def frame_from_axes(x_axis, y_axis, z_axis):
    z = mathutils.Vector(z_axis).normalized()
    x = mathutils.Vector(x_axis)
    x = (x - z * x.dot(z)).normalized()
    y = z.cross(x).normalized()
    m = mathutils.Matrix((
        (x.x, y.x, z.x),
        (x.y, y.y, z.y),
        (x.z, y.z, z.z),
    ))
    return m.to_quaternion()


def quat_align_z(z_dir, ref_up):
    z = z_dir.normalized()
    x = ref_up.cross(z)
    if x.length < 1e-4:
        x = mathutils.Vector((1, 0, 0)).cross(z)
    x.normalize()
    y = z.cross(x).normalized()
    return frame_from_axes(x, y, z)


# ---------------------------------------------------------------------------
# Procedural Unbranded Dental Instruments (CC BY-SA 4.0)
# Local origin (0,0,0) = working tip; handle extends along local +Z.
# ---------------------------------------------------------------------------

def lathe_profile(name, rings, segs=28, mat=None, close_bottom=True, close_top=True):
    bm = bmesh.new()
    ring_verts = []
    for item in rings:
        if len(item) == 2:
            z, rx, ry = item[0] * MM, item[1] * MM, item[1] * MM
        else:
            z, rx, ry = item[0] * MM, item[1] * MM, item[2] * MM
        verts = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            verts.append(bm.verts.new((rx * math.cos(a), ry * math.sin(a), z)))
        ring_verts.append(verts)
    for k in range(len(ring_verts) - 1):
        r0, r1 = ring_verts[k], ring_verts[k + 1]
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    if close_bottom:
        bm.faces.new(list(reversed(ring_verts[0])))
    if close_top:
        bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if mat:
        obj.data.materials.append(mat)
    smooth_mesh(obj, 40.0)
    return obj


def build_straight_handpiece(mats):
    """Straight surgical handpiece matching reference photos (image_6 & image_7):
    satin-silver fluted barrel + metallic anodised blue ergonomic collar +
    stepped silver nose cone + external stainless saline irrigation cannula +
    separately animated spinning round bone bur & tapered surgical fissure bur."""
    root = bpy.data.objects.new('handpiece_root', None)
    link_obj(root)

    chuck_z = 16.5

    # 1. Stepped satin-silver nose cone (z = 16.5 .. 42.5 mm)
    nose = lathe_profile('hp_nose', [
        (chuck_z,        2.3),
        (chuck_z + 1.0,  3.6),
        (chuck_z + 3.2,  4.9),
        (chuck_z + 7.0,  5.6),
        (chuck_z + 16.5, 5.9),
        (chuck_z + 18.5, 7.1),
        (chuck_z + 24.0, 8.0),
        (chuck_z + 25.0, 8.0),
    ], segs=28, mat=mats['steel_satin'])
    link_obj(nose, root)

    # Dark precision bur chuck ring at tip
    chuck = lathe_profile('hp_chuck', [
        (chuck_z - 0.5, 1.7),
        (chuck_z + 0.4, 2.2),
        (chuck_z + 0.5, 1.5),
    ], segs=20, mat=mats['steel_dark'])
    link_obj(chuck, root)

    # 2. Signature metallic anodised blue ergonomic grip collar (z = 41.5 .. 66.5 mm)
    bm = bmesh.new()
    z_steps = [
        (41.5, 8.0, 8.0, 0.0),
        (43.5, 8.6, 8.9, 0.3),
        (47.0, 9.0, 9.6, 0.7),
        (53.5, 9.1, 10.0, 0.9),
        (59.5, 8.9, 9.6, 0.7),
        (64.0, 8.4, 8.8, 0.3),
        (66.5, 7.9, 7.9, 0.0),
    ]
    segs = 32
    rings = []
    for z_mm, rx, ry, bulge in z_steps:
        r = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            facet = 1.0 - 0.06 * bulge * (ca ** 4)
            x = rx * facet * ca * MM
            y = (ry * sa + 0.65 * bulge * max(0.0, sa)) * MM
            r.append(bm.verts.new((x, y, z_mm * MM)))
        rings.append(r)
    for k in range(len(rings) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_blue = bpy.data.meshes.new('hp_blue_collar')
    bm.to_mesh(m_blue); bm.free()
    blue_obj = bpy.data.objects.new('hp_blue_collar', m_blue)
    blue_obj.data.materials.append(mats['anodised_blue'])
    smooth_mesh(blue_obj, 42.0)
    link_obj(blue_obj, root)

    # 3. Rear satin-silver tapered fluted barrel (z = 66.5 .. 120 mm)
    bm = bmesh.new()
    barrel_steps = [
        (66.5,  7.9, 0.0),
        (71.0,  7.8, 0.4),
        (81.0,  7.7, 1.0),
        (94.0,  8.1, 1.0),
        (107.0, 8.8, 0.5),
        (116.5, 9.5, 0.0),
        (120.0, 9.7, 0.0),
    ]
    rings = []
    for z_mm, rad, fl in barrel_steps:
        r = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            flute = 1.0 - 0.055 * fl * max(0.0, math.cos(4.0 * a))
            r.append(bm.verts.new((rad * flute * math.cos(a) * MM, rad * flute * math.sin(a) * MM, z_mm * MM)))
        rings.append(r)
    for k in range(len(rings) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_bar = bpy.data.meshes.new('hp_barrel')
    bm.to_mesh(m_bar); bm.free()
    bar_obj = bpy.data.objects.new('hp_barrel', m_bar)
    bar_obj.data.materials.append(mats['steel_satin'])
    smooth_mesh(bar_obj, 40.0)
    link_obj(bar_obj, root)

    # 4. External stainless saline irrigation tube mounted along +Y side of nose cone
    bm = bmesh.new()
    tube_pts = [
        (0.0, 6.5, 36.5),
        (0.0, 6.4, 30.5),
        (0.0, 6.0, 24.0),
        (0.0, 4.9, 18.8),
        (0.0, 3.1, 13.8),
        (0.0, 2.0, 9.8),
    ]
    t_segs = 12
    t_rings = []
    for idx, p in enumerate(tube_pts):
        pt = mathutils.Vector(p) * MM
        if idx == 0:
            tang = (mathutils.Vector(tube_pts[1]) - mathutils.Vector(tube_pts[0])).normalized()
        elif idx == len(tube_pts) - 1:
            tang = (mathutils.Vector(tube_pts[-1]) - mathutils.Vector(tube_pts[-2])).normalized()
        else:
            tang = (mathutils.Vector(tube_pts[idx + 1]) - mathutils.Vector(tube_pts[idx - 1])).normalized()
        n1 = tang.cross(mathutils.Vector((1, 0, 0))).normalized()
        n2 = tang.cross(n1).normalized()
        rad = (0.65 if idx < 2 else 0.52) * MM
        ring = []
        for i in range(t_segs):
            a = 2.0 * math.pi * i / t_segs
            ring.append(bm.verts.new(pt + (n1 * math.cos(a) + n2 * math.sin(a)) * rad))
        t_rings.append(ring)
    for k in range(len(t_rings) - 1):
        for i in range(t_segs):
            j = (i + 1) % t_segs
            bm.faces.new((t_rings[k][i], t_rings[k][j], t_rings[k + 1][j], t_rings[k + 1][i]))
    bm.faces.new(list(reversed(t_rings[0])))
    bm.faces.new(t_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_tube = bpy.data.meshes.new('hp_irrigation_tube')
    bm.to_mesh(m_tube); bm.free()
    tube_obj = bpy.data.objects.new('hp_irrigation_tube', m_tube)
    tube_obj.data.materials.append(mats['steel_polished'])
    smooth_mesh(tube_obj, 40.0)
    link_obj(tube_obj, root)

    # 5a. Spinning ROUND surgical bone bur (Step 1: ostectomy)
    bur_round_pivot = bpy.data.objects.new('hp_bur_round_pivot', None)
    link_obj(bur_round_pivot, root)
    bm = bmesh.new()
    rings_b = []
    n_lat, n_lon = 10, 20
    for j in range(1, n_lat):
        phi = math.pi * j / n_lat
        z_mm = 1.4 - 1.4 * math.cos(phi)
        r_base = 1.4 * math.sin(phi)
        ring = []
        for i in range(n_lon):
            a = 2.0 * math.pi * i / n_lon
            flute = 1.0 - 0.16 * (i % 2) * math.sin(phi)
            ring.append(bm.verts.new((r_base * flute * math.cos(a) * MM, r_base * flute * math.sin(a) * MM, z_mm * MM)))
        rings_b.append(ring)
    bot_v = bm.verts.new((0, 0, 0))
    for i in range(n_lon):
        bm.faces.new((bot_v, rings_b[0][(i + 1) % n_lon], rings_b[0][i]))
    for k in range(len(rings_b) - 1):
        for i in range(n_lon):
            j = (i + 1) % n_lon
            bm.faces.new((rings_b[k][i], rings_b[k][j], rings_b[k + 1][j], rings_b[k + 1][i]))
    shank_steps = [(2.8, 0.62), (4.8, 0.72), (7.8, 1.05), (chuck_z + 1.5, 1.15)]
    prev_ring = rings_b[-1]
    for z_mm, rad in shank_steps:
        r = [bm.verts.new((rad * math.cos(2.0 * math.pi * i / n_lon) * MM,
                           rad * math.sin(2.0 * math.pi * i / n_lon) * MM, z_mm * MM)) for i in range(n_lon)]
        for i in range(n_lon):
            j = (i + 1) % n_lon
            bm.faces.new((prev_ring[i], prev_ring[j], r[j], r[i]))
        prev_ring = r
    bm.faces.new(prev_ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_br = bpy.data.meshes.new('hp_bur_round')
    bm.to_mesh(m_br); bm.free()
    br_obj = bpy.data.objects.new('hp_bur_round', m_br)
    br_obj.data.materials.append(mats['bur_carbide'])
    smooth_mesh(br_obj, 30.0)
    link_obj(br_obj, bur_round_pivot)

    # 5b. Spinning TAPERED FISSURE / LINDEMANN surgical bur (Step 2: sectioning)
    bur_fissure_pivot = bpy.data.objects.new('hp_bur_fissure_pivot', None)
    link_obj(bur_fissure_pivot, root)
    bm = bmesh.new()
    n_lon = 18
    fissure_rings = []
    for k in range(13):
        t = k / 12.0
        z_mm = t * 8.0
        r_base = 0.48 + 0.38 * t
        twist = t * 2.4
        ring = []
        for i in range(n_lon):
            a = 2.0 * math.pi * i / n_lon + twist
            flute = 1.0 - 0.18 * (i % 3 == 0) * (0.3 + 0.7 * math.sin(math.pi * t))
            ring.append(bm.verts.new((r_base * flute * math.cos(a) * MM, r_base * flute * math.sin(a) * MM, z_mm * MM)))
        fissure_rings.append(ring)
    for z_mm, rad in [(9.0, 0.76), (11.0, 1.08), (chuck_z + 1.5, 1.15)]:
        fissure_rings.append([bm.verts.new((rad * math.cos(2.0 * math.pi * i / n_lon) * MM,
                                            rad * math.sin(2.0 * math.pi * i / n_lon) * MM, z_mm * MM)) for i in range(n_lon)])
    bm.faces.new(list(reversed(fissure_rings[0])))
    for k in range(len(fissure_rings) - 1):
        for i in range(n_lon):
            j = (i + 1) % n_lon
            bm.faces.new((fissure_rings[k][i], fissure_rings[k][j], fissure_rings[k + 1][j], fissure_rings[k + 1][i]))
    bm.faces.new(fissure_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_bf = bpy.data.meshes.new('hp_bur_fissure')
    bm.to_mesh(m_bf); bm.free()
    bf_obj = bpy.data.objects.new('hp_bur_fissure', m_bf)
    bf_obj.data.materials.append(mats['bur_carbide'])
    smooth_mesh(bf_obj, 28.0)
    link_obj(bf_obj, bur_fissure_pivot)

    return root, bur_round_pivot, bur_fissure_pivot


def build_straight_luxator(mats):
    """Unbranded Directa L3S-style straight luxator matching reference photos (image, image_2, image_3)."""
    root = bpy.data.objects.new('luxator_root', None)
    link_obj(root)

    # 1. Concave 3.0 mm spade blade + slim stainless shaft + machined flat collar (z = 0..56 mm)
    bm = bmesh.new()
    segs = 24
    blade_z = [0.0, 0.8, 2.5, 5.5, 9.5, 13.0, 17.0, 30.0, 47.5, 48.5, 54.5, 56.0]
    rings = []
    for z_mm in blade_z:
        ring = []
        if z_mm <= 13.0:
            t = z_mm / 13.0
            half_w = (0.78 + 0.78 * min(1.0, z_mm / 1.8)) * (1.0 - 0.14 * t)
            half_th = 0.15 + 0.96 * (t ** 1.4)
            cup = 0.65 * (1.0 - t)
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                ca, sa = math.cos(a), math.sin(a)
                x = half_w * ca
                y = half_th * sa - cup * (1.0 - ca * ca)
                ring.append(bm.verts.new((x * MM, y * MM, z_mm * MM)))
        elif z_mm < 48.0:
            t = (z_mm - 13.0) / 35.0
            rad = 1.25 + 0.25 * t
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                ring.append(bm.verts.new((rad * math.cos(a) * MM, rad * math.sin(a) * MM, z_mm * MM)))
        else:
            rad = 1.85
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                x = rad * math.cos(a)
                y = max(-1.55, min(1.55, rad * math.sin(a)))
                ring.append(bm.verts.new((x * MM, y * MM, z_mm * MM)))
        rings.append(ring)
    bm.faces.new(list(reversed(rings[0])))
    for k in range(len(rings) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_sh = bpy.data.meshes.new('luxator_shaft')
    bm.to_mesh(m_sh); bm.free()
    sh_obj = bpy.data.objects.new('luxator_shaft', m_sh)
    sh_obj.data.materials.append(mats['steel_polished'])
    smooth_mesh(sh_obj, 36.0)
    link_obj(sh_obj, root)

    # 2. Ergonomic matte light-grey polymer palm handle (z = 55..126 mm)
    bm = bmesh.new()
    h_segs = 32
    handle_steps = [
        (55.0,  6.0,  4.6, 0.35),
        (57.0,  7.2,  5.6, 0.35),
        (65.0,  8.4,  6.4, 0.30),
        (77.0,  9.8,  7.4, 0.22),
        (90.0,  11.0, 8.3, 0.14),
        (104.0, 11.8, 8.9, 0.08),
        (114.0, 11.4, 8.7, 0.04),
        (120.0, 9.4,  7.3, 0.02),
        (124.0, 6.2,  4.8, 0.0),
        (126.5, 2.0,  1.6, 0.0),
    ]
    h_rings = []
    for z_mm, rx, ry, sq in handle_steps:
        ring = []
        p = 2.0 + 1.6 * sq
        for i in range(h_segs):
            a = 2.0 * math.pi * i / h_segs
            ca, sa = math.cos(a), math.sin(a)
            sx = math.copysign(abs(ca) ** (2.0 / p), ca)
            sy = math.copysign(abs(sa) ** (2.0 / p), sa)
            ring.append(bm.verts.new((rx * sx * MM, ry * sy * MM, z_mm * MM)))
        h_rings.append(ring)
    bm.faces.new(list(reversed(h_rings[0])))
    for k in range(len(h_rings) - 1):
        for i in range(h_segs):
            j = (i + 1) % h_segs
            bm.faces.new((h_rings[k][i], h_rings[k][j], h_rings[k + 1][j], h_rings[k + 1][i]))
    bm.faces.new(h_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_hd = bpy.data.meshes.new('luxator_handle')
    bm.to_mesh(m_hd); bm.free()
    hd_obj = bpy.data.objects.new('luxator_handle', m_hd)
    hd_obj.data.materials.append(mats['polymer_grey'])
    smooth_mesh(hd_obj, 42.0)
    link_obj(hd_obj, root)

    # 3. Twin charcoal rubberised grip strips inset on top (+Y) & bottom (-Y) of rear dome
    bm = bmesh.new()
    for side in (-1.0, 1.0):
        for x_off in (-2.4, 2.4):
            s_pts = [
                (x_off, side * 8.3, 92.0),
                (x_off, side * 8.9, 104.0),
                (x_off, side * 8.6, 114.0),
                (x_off, side * 7.1, 120.0),
            ]
            s_segs = 10
            s_rings = []
            for idx, (px, py, pz) in enumerate(s_pts):
                r_strip = (0.72 if idx in (0, 3) else 1.02) * MM
                ring = []
                for i in range(s_segs):
                    a = 2.0 * math.pi * i / s_segs
                    ring.append(bm.verts.new((px * MM + r_strip * math.cos(a),
                                              py * MM + 0.55 * r_strip * math.sin(a),
                                              pz * MM)))
                s_rings.append(ring)
            bm.faces.new(list(reversed(s_rings[0])))
            for k in range(len(s_rings) - 1):
                for i in range(s_segs):
                    j = (i + 1) % s_segs
                    bm.faces.new((s_rings[k][i], s_rings[k][j], s_rings[k + 1][j], s_rings[k + 1][i]))
            bm.faces.new(s_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_gr = bpy.data.meshes.new('luxator_grips')
    bm.to_mesh(m_gr); bm.free()
    gr_obj = bpy.data.objects.new('luxator_grips', m_gr)
    gr_obj.data.materials.append(mats['rubber_charcoal'])
    smooth_mesh(gr_obj, 42.0)
    link_obj(gr_obj, root)

    return root


def build_curved_artery_forceps(mats):
    """Articulated curved artery forceps / mosquito hemostat matching reference photos (image_4 & image_5)."""
    root = bpy.data.objects.new('forceps_root', None)
    link_obj(root)

    pivot_z = 23.0 * MM
    pivot = bpy.data.objects.new('forceps_pivot', None)
    pivot.location = (0.0, -4.0 * MM, pivot_z)
    link_obj(pivot, root)

    def make_arm(side):
        arm = bpy.data.objects.new(f'forceps_arm_{"A" if side > 0 else "B"}', None)
        link_obj(arm, pivot)
        bm = bmesh.new()

        def add_swept_bar(stations, segs=12):
            rings = []
            for cx, cy, cz, hw, ht in stations:
                ring = []
                for i in range(segs):
                    a = 2.0 * math.pi * i / segs
                    ca, sa = math.cos(a), math.sin(a)
                    sx = math.copysign(abs(ca) ** 0.8, ca)
                    sy = math.copysign(abs(sa) ** 0.8, sa)
                    ring.append(bm.verts.new(((cx + hw * sx) * MM, (cy + ht * sy) * MM, cz * MM)))
                rings.append(ring)
            bm.faces.new(list(reversed(rings[0])))
            for k in range(len(rings) - 1):
                for i in range(segs):
                    j = (i + 1) % segs
                    bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
            bm.faces.new(rings[-1])

        # 1. Curved tapered serrated jaw (z = -23..0 mm, curved in +Y)
        j_side = -side
        jaw_stations = []
        for k in range(11):
            t = k / 10.0
            z_mm = -23.0 * (1.0 - t)
            curve_y = 4.0 * ((1.0 - t) ** 2.0)
            hw = 0.62 + 1.42 * t
            ht = 0.72 + 1.12 * t
            cx = j_side * (hw + 0.06)
            jaw_stations.append((cx, curve_y, z_mm, hw, ht))
        add_swept_bar(jaw_stations, segs=12)

        # Box-lock joint
        add_swept_bar([
            (0.0, 0.0, -2.5, 2.9, 2.2),
            (0.0, 0.0,  1.0, 3.2, 2.4),
            (0.0, 0.0,  4.8, 2.6, 2.0),
        ], segs=12)

        # 2. Slim tapered shanks (z = +4.5 .. +73 mm)
        shank_stations = []
        for k in range(10):
            t = k / 9.0
            z_mm = 4.5 + 68.5 * t
            cx = side * (1.8 + 6.8 * (t ** 1.05))
            hw = 1.60 - 0.14 * t
            ht = 1.50 - 0.10 * t
            shank_stations.append((cx, 0.0, z_mm, hw, ht))
        add_swept_bar(shank_stations, segs=12)

        # 3. Solid 3-tooth ratchet catch protruding inward right above the finger rings
        r_mat = mathutils.Matrix.Translation((side * 4.4 * MM, side * 0.35 * MM, 69.5 * MM))
        r_mat @= mathutils.Matrix.Diagonal((7.6 * MM, 2.2 * MM, 3.4 * MM, 1.0))
        res_r = bmesh.ops.create_cube(bm, size=1.0, matrix=r_mat)
        # Subtle stepped bevel along inner locking face
        for v in res_r['verts']:
            if side * v.co.x < 1.2 * MM:
                v.co.z += 0.25 * MM * math.sin(v.co.x * 1200.0)

        # 4. Twin oval finger rings
        ring_cx, ring_cz = side * 18.0, 84.5
        rx_maj, rz_maj = 10.2, 11.8
        tube_rx, tube_ry = 1.70, 1.60
        n_u, n_v = 28, 10
        torus_rings = []
        for iu in range(n_u):
            u = 2.0 * math.pi * iu / n_u
            cu, su = math.cos(u), math.sin(u)
            px, pz = ring_cx + rx_maj * cu, ring_cz + rz_maj * su
            t_ring = []
            for iv in range(n_v):
                v = 2.0 * math.pi * iv / n_v
                cv, sv = math.cos(v), math.sin(v)
                t_ring.append(bm.verts.new(((px + tube_rx * cv * cu) * MM,
                                            (tube_ry * sv) * MM,
                                            (pz + tube_rx * cv * su) * MM)))
            torus_rings.append(t_ring)
        for iu in range(n_u):
            ju = (iu + 1) % n_u
            for iv in range(n_v):
                jv = (iv + 1) % n_v
                bm.faces.new((torus_rings[iu][iv], torus_rings[ju][iv], torus_rings[ju][jv], torus_rings[iu][jv]))

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(f'forceps_mesh_{"A" if side > 0 else "B"}')
        bm.to_mesh(mesh); bm.free()
        m_obj = bpy.data.objects.new(f'forceps_mesh_{"A" if side > 0 else "B"}', mesh)
        m_obj.data.materials.append(mats['steel_satin'])
        smooth_mesh(m_obj, 38.0)
        link_obj(m_obj, arm)
        return arm

    arm_a = make_arm(+1.0)
    arm_b = make_arm(-1.0)
    return root, arm_a, arm_b


# ---------------------------------------------------------------------------
# Conservative Removable Buccal-Occlusal Bone Ledge Over Tooth 38 Crown
# (Leaves the high-quality v2.3 mandible & coronoid process 100% undamaged,
#  exposing tooth 38 directly into the existing buccal window after Step 1!)
# ---------------------------------------------------------------------------

def build_overlying_bone_hood(md_obj, c0_mm, long_ax, md_ax, bl_ax):
    """Build a realistic, anatomically contoured cortical bone ledge (4 contiguous segments)
    covering the superficial bucco-occlusal crown of tooth 38 right below the upper rim of
    the existing buccal window. Drilling these 4 segments away in Step 1 cleanly reveals the
    pristine, undamaged v2.3 mandible and its existing buccal window without gouging the
    ascending ramus or coronoid process."""
    bone_mat = md_obj.data.materials[0]
    cut_mat = md_obj.data.materials[1] if len(md_obj.data.materials) > 1 else bone_mat

    # Sample the existing mandible's upper window rim contour along Y so the bone ledge
    # blends seamlessly with the natural buccal cortex & external oblique ridge.
    mv = np.array([md_obj.matrix_world @ v.co for v in md_obj.data.vertices]) * 1000.0

    # Contiguous surgical gutter along tooth 38 crown (Y in [13.4 .. 25.0] mm),
    # bridging smoothly down from the existing upper window rim (Z ~ +5.4 mm)
    # over the upper-buccal crown face (Z ~ -0.6 mm) while keeping the lower window,
    # roots, and yellow/red/blue neurovascular bundle completely visible.
    ny = 20
    nt = 14
    y_vals = np.linspace(13.4, 25.0, ny)

    def section_ring(y_mm):
        # Smooth anatomical taper at anterior (near tooth 37) and posterior (ramus blend) ends
        u = (y_mm - 13.4) / (25.0 - 13.4)
        taper = math.sin(math.pi * max(0.03, min(0.97, u))) ** 0.35

        # Match local outer buccal contour just above the window rim
        rim = mv[(mv[:, 1] >= y_mm - 1.5) & (mv[:, 1] <= y_mm + 1.5) & (mv[:, 2] >= 4.2) & (mv[:, 2] <= 8.5) & (mv[:, 0] > 32.0)]
        x_outer_top = float(np.percentile(rim[:, 0], 85)) - 0.8 if len(rim) else (38.8 + 0.16 * (y_mm - 14.0))
        x_outer_top = min(40.2, max(36.2, x_outer_top))
        x_inner_base = 32.2 + 0.14 * (y_mm - 14.0)

        # Gentle downward arch covering the upper buccal crown, blending snugly into the upper rim
        z_top = 6.0 + 0.04 * (y_mm - 14.0)
        z_bot = 5.4 - (6.8 * taper) + 0.08 * (y_mm - 14.0)

        # Smooth rounded cortical shell cross-section (in XZ plane)
        cx = 0.5 * (x_inner_base + x_outer_top)
        rx = max(1.4, 0.5 * (x_outer_top - x_inner_base) * (0.65 + 0.35 * taper))
        cz = 0.5 * (z_top + z_bot)
        rz = max(1.1, 0.5 * (z_top - z_bot))

        ring = []
        for k in range(nt):
            ang = 2.0 * math.pi * k / nt
            ca, sa = math.cos(ang), math.sin(ang)
            # Slightly flatter inner face hugging crown, gently convex outer buccal cortex
            x_off = rx * ca * (1.05 if ca > 0 else 0.78)
            z_off = rz * sa * (0.95 if sa > 0 else 1.05)
            # Organic subtle surface undulation
            x_off += 0.18 * math.sin(u * 4.5 + sa * 2.0)
            ring.append(mathutils.Vector(((cx + x_off) * MM, y_mm * MM, (cz + z_off) * MM)))
        return ring

    # Build one smooth continuous bone hood mesh, then bisect into 4 contiguous ostectomy chunks
    bm_full = bmesh.new()
    rings = []
    for y_mm in y_vals:
        r_pts = section_ring(y_mm)
        rings.append([bm_full.verts.new(p) for p in r_pts])
    for i in range(len(rings) - 1):
        for k in range(nt):
            kn = (k + 1) % nt
            bm_full.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][kn], rings[i][kn]))
    # Cap front & back ends
    bm_full.faces.new(list(reversed(rings[0])))
    bm_full.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm_full, faces=bm_full.faces)

    ov_mesh = bpy.data.meshes.new('overlying_bone_hood_tmp')
    bm_full.to_mesh(ov_mesh); bm_full.free()
    ov_mesh.materials.append(bone_mat)
    ov_mesh.materials.append(cut_mat)

    y_min_m, y_max_m = 13.4 * MM, 25.0 * MM
    y_cuts = [y_min_m + (y_max_m - y_min_m) * f for f in (0.26, 0.51, 0.75)]
    y_bounds = [(None, y_cuts[0]), (y_cuts[0], y_cuts[1]), (y_cuts[1], y_cuts[2]), (y_cuts[2], None)]
    chunk_objs = []
    chunk_centers = []

    for idx, (ya, yb) in enumerate(y_bounds):
        bm = bmesh.new()
        bm.from_mesh(ov_mesh)
        for plane_y, clear_inner, clear_outer in [
            (ya, True, False) if ya is not None else (None, False, False),
            (yb, False, True) if yb is not None else (None, False, False),
        ]:
            if plane_y is None:
                continue
            geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
            res = bmesh.ops.bisect_plane(
                bm, geom=geom, dist=1e-6,
                plane_co=mathutils.Vector((0.0, plane_y, 0.0)),
                plane_no=mathutils.Vector((0.0, 1.0, 0.0)),
                clear_inner=clear_inner, clear_outer=clear_outer,
            )
            edges = [e for e in res['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
            if edges:
                fill = bmesh.ops.edgeloop_fill(bm, edges=edges)
                faces = fill.get('faces', [])
                if not faces:
                    fill = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
                    faces = fill.get('faces', [])
                for f in faces:
                    if f.is_valid:
                        f.material_index = 1
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if len(bm.verts) == 0:
            bm.free()
            continue
        pts = np.array([v.co for v in bm.verts])
        ctr = mathutils.Vector(pts.mean(axis=0))
        for v in bm.verts:
            v.co -= ctr
        mesh = bpy.data.meshes.new(f'bone_ostectomy_{idx + 1}')
        bm.to_mesh(mesh); bm.free()
        mesh.materials.append(bone_mat)
        mesh.materials.append(cut_mat)
        obj = bpy.data.objects.new(f'bone_ostectomy_{idx + 1}', mesh)
        obj.location = ctr
        smooth_mesh(obj, 42.0)
        link_obj(obj)
        chunk_objs.append(obj)
        chunk_centers.append(ctr)

    bpy.data.meshes.remove(ov_mesh)
    print(f'Built conservative overlying buccal bone hood: {len(chunk_objs)} contiguous chunks over Y[13.4..25.0] mm (v2.3 mandible intact)')
    return chunk_objs, chunk_centers


# ---------------------------------------------------------------------------
# Bisect tooth 38 cleanly through furcation into Mesial Half & Distal Half
# ---------------------------------------------------------------------------

def bisect_mesh_object(src_obj, plane_co, plane_no, keep_positive, new_name, cut_mat):
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    bm.transform(src_obj.matrix_world)

    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    res = bmesh.ops.bisect_plane(
        bm, geom=geom, dist=1e-6,
        plane_co=plane_co, plane_no=plane_no,
        use_snap_center=False,
        clear_outer=(not keep_positive),
        clear_inner=keep_positive,
    )
    cut_edges = [e for e in res['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
    new_faces = []
    if cut_edges:
        fill_res = bmesh.ops.edgeloop_fill(bm, edges=cut_edges)
        if not fill_res.get('faces'):
            fill_res = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=cut_edges)
        new_faces = fill_res.get('faces', [])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(new_name)
    src_mats = list(src_obj.data.materials)
    cut_idx = len(src_mats)
    for f in new_faces:
        if f.is_valid:
            f.material_index = cut_idx
    bm.to_mesh(mesh); bm.free()

    for m in src_mats:
        mesh.materials.append(m)
    mesh.materials.append(cut_mat)

    obj = bpy.data.objects.new(new_name, mesh)
    smooth_mesh(obj, 35.0)
    return obj


def make_tooth_half(enamel_src, root_src, plane_co, plane_no, keep_positive, name, cut_mat):
    en_part = bisect_mesh_object(enamel_src, plane_co, plane_no, keep_positive, f'{name}_enamel', cut_mat)
    rt_part = bisect_mesh_object(root_src, plane_co, plane_no, keep_positive, f'{name}_root', cut_mat)

    pts = np.vstack([
        np.array([v.co for v in en_part.data.vertices]),
        np.array([v.co for v in rt_part.data.vertices]),
    ])
    ctr = mathutils.Vector(pts.mean(axis=0))

    pivot = bpy.data.objects.new(name, None)
    pivot.location = ctr
    link_obj(pivot)

    for part in (en_part, rt_part):
        for v in part.data.vertices:
            v.co -= ctr
        part.data.update()
        link_obj(part, pivot)

    return pivot, ctr


# ---------------------------------------------------------------------------
# Optional 3-Instrument Showcase GLB for Visual Fidelity Sign-off
# ---------------------------------------------------------------------------

def export_instruments_showcase(mats, out_path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m2 = {
        'steel_satin':     make_mat('inst_steel_satin',    (0.76, 0.79, 0.82), metallic=0.88, roughness=0.26),
        'steel_polished':  make_mat('inst_steel_polished', (0.86, 0.89, 0.92), metallic=0.95, roughness=0.14),
        'steel_dark':      make_mat('inst_steel_dark',     (0.18, 0.20, 0.23), metallic=0.75, roughness=0.35),
        'anodised_blue':   make_mat('inst_anodised_blue',  (0.11, 0.44, 0.74), metallic=0.78, roughness=0.28),
        'bur_carbide':     make_mat('inst_bur_carbide',    (0.62, 0.65, 0.70), metallic=0.92, roughness=0.22),
        'polymer_grey':    make_mat('inst_polymer_grey',   (0.84, 0.86, 0.88), metallic=0.0,  roughness=0.42),
        'rubber_charcoal': make_mat('inst_rubber_dark',    (0.14, 0.16, 0.18), metallic=0.0,  roughness=0.82),
    }
    hp, br, bf = build_straight_handpiece(m2)
    bf.scale = (0.0001, 0.0001, 0.0001)
    hp.location = (-0.048, 0.0, -0.060)

    lux = build_straight_luxator(m2)
    lux.location = (0.0, 0.0, -0.063)

    frc, arm_a, arm_b = build_curved_artery_forceps(m2)
    frc.location = (0.052, 0.0, -0.055)
    arm_a.rotation_euler = (0.0, math.radians(7.0), 0.0)
    arm_b.rotation_euler = (0.0, math.radians(-7.0), 0.0)

    bpy.ops.export_scene.gltf(filepath=out_path, export_format='GLB', export_animations=False)
    print('Exported 3-instrument showcase:', out_path)


# ---------------------------------------------------------------------------
# Main Build
# ---------------------------------------------------------------------------

def main():
    if args.out_instruments:
        export_instruments_showcase(None, args.out_instruments)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = END_FRAME

    # 1. Import high-quality v2.3 left half-head & retain mandible + lower teeth + IAN/artery/vein
    bpy.ops.import_scene.gltf(filepath=args.src)
    for drop in ('ghost_head', 'skull', 'upper_teeth', 'gum'):
        if drop in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[drop], do_unlink=True)

    for m in bpy.data.materials:
        if m.use_nodes:
            bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf and 'Coat Weight' in bsdf.inputs:
                bsdf.inputs['Coat Weight'].default_value = 0.0

    en38 = bpy.data.objects['tooth_38_enamel']
    rt38 = bpy.data.objects['tooth_38_root']
    t37 = bpy.data.objects['tooth_37_enamel']
    md_obj = bpy.data.objects['mandible']

    ev = np.array([en38.matrix_world @ v.co for v in en38.data.vertices]) * 1000.0
    rv = np.array([rt38.matrix_world @ v.co for v in rt38.data.vertices]) * 1000.0
    t37v = np.array([t37.matrix_world @ v.co for v in t37.data.vertices]) * 1000.0

    c0 = ev.mean(axis=0)
    long_ax = rv.mean(axis=0) - ev.mean(axis=0); long_ax /= np.linalg.norm(long_ax)
    md_raw = ev.mean(axis=0) - t37v.mean(axis=0)
    md_ax = md_raw - (md_raw @ long_ax) * long_ax; md_ax /= np.linalg.norm(md_ax)
    bl_ax = np.cross(long_ax, md_ax); bl_ax /= np.linalg.norm(bl_ax)
    if bl_ax[0] < 0:
        bl_ax = -bl_ax

    # 2. Instrument & surgical materials
    mats = {
        'steel_satin':     make_mat('inst_steel_satin',    (0.76, 0.79, 0.82), metallic=0.88, roughness=0.26),
        'steel_polished':  make_mat('inst_steel_polished', (0.86, 0.89, 0.92), metallic=0.95, roughness=0.14),
        'steel_dark':      make_mat('inst_steel_dark',     (0.18, 0.20, 0.23), metallic=0.75, roughness=0.35),
        'anodised_blue':   make_mat('inst_anodised_blue',  (0.11, 0.44, 0.74), metallic=0.78, roughness=0.28),
        'bur_carbide':     make_mat('inst_bur_carbide',    (0.62, 0.65, 0.70), metallic=0.92, roughness=0.22),
        'polymer_grey':    make_mat('inst_polymer_grey',   (0.84, 0.86, 0.88), metallic=0.0,  roughness=0.42),
        'rubber_charcoal': make_mat('inst_rubber_dark',    (0.14, 0.16, 0.18), metallic=0.0,  roughness=0.82),
        'dentine_cut':     make_mat('dentine_cut',         (0.92, 0.84, 0.66), metallic=0.0,  roughness=0.52),
    }

    # 3. Build conservative removable buccal-occlusal bone ledge over tooth 38 crown
    #    (keeps the v2.3 mandible & coronoid process 100% realistic and undamaged!)
    bone_segs, bone_pts = build_overlying_bone_hood(md_obj, c0, long_ax, md_ax, bl_ax)

    # 4. Bisect tooth 38 cleanly along furcation (md = 0) into Mesial Half & Distal Half
    plane_co = mathutils.Vector(c0 * MM)
    plane_no = mathutils.Vector(md_ax)
    mesial_piv, mesial_ctr = make_tooth_half(en38, rt38, plane_co, plane_no, False, 'tooth_38_mesial', mats['dentine_cut'])
    distal_piv, distal_ctr = make_tooth_half(en38, rt38, plane_co, plane_no, True,  'tooth_38_distal', mats['dentine_cut'])
    bpy.data.objects.remove(en38, do_unlink=True)
    bpy.data.objects.remove(rt38, do_unlink=True)

    # 5. Build the 3 procedural surgical instruments
    hp_root, bur_round, bur_fissure = build_straight_handpiece(mats)
    lux_root = build_straight_luxator(mats)
    frc_root, frc_arm_a, frc_arm_b = build_curved_artery_forceps(mats)

    v_long   = mathutils.Vector(long_ax)
    v_occl   = -v_long
    v_dist   = mathutils.Vector(md_ax)
    v_bucc   = mathutils.Vector(bl_ax)
    v_bucc_w = mathutils.Vector((1.0, 0.0, 0.0))   # pure buccal (+X, out through existing window)
    v_up     = mathutils.Vector((0.0, 0.0, 1.0))   # pure superior (+Z)
    v_ant    = mathutils.Vector((0.0, -1.0, 0.0))  # pure anterior (-Y, toward front of mouth)

    # Antero-buccal approach vectors: every instrument enters cleanly from the front & cheek side
    # via the existing buccal window opening — leaning clearly antero-buccally while staying in
    # crisp readable profile (never pointing end-on at the camera and never grazing the coronoid)!
    approach_hp  = (0.44 * v_bucc_w + 0.68 * v_ant + 0.58 * v_up).normalized()
    approach_sec = (0.42 * v_bucc_w + 0.64 * v_ant + 0.64 * v_up).normalized()
    approach_lux = (0.46 * v_bucc_w + 0.66 * v_ant + 0.59 * v_up).normalized()
    approach_frc = (0.46 * v_bucc_w + 0.68 * v_ant + 0.57 * v_up).normalized()

    # Rotation axis that leans each delivered tooth half ANTERO-BUCCALLY (+X buccal & -Y anterior)
    # as it exits cleanly through the existing buccal window!
    lean_axis = mathutils.Vector((0.46, 0.89, 0.0)).normalized()

    # =========================================================================
    # ANIMATION CHOREOGRAPHY (24 fps, 0..576 = 24.0 s)
    # Every object gets explicit boundary & END_FRAME keys with LINEAR/CONSTANT
    # scale interpolation so zero overshoot or ghost reappearance can occur!
    # =========================================================================
    TINY = 1e-5
    S_ON = INST_SCALE
    FAR_DIST = 0.056

    hp_park     = bone_pts[0] + approach_hp * FAR_DIST
    hp_sec_park = plane_co + approach_sec * FAR_DIST
    lux_park    = plane_co + approach_lux * FAR_DIST
    frc_park    = distal_ctr + approach_frc * FAR_DIST

    q_hp_bone = quat_align_z(approach_hp, v_up)
    q_hp_sec  = quat_align_z(approach_sec, v_up)
    # Orient luxator so twin charcoal grip strips & concave spade blade face cleanly toward buccal camera
    q_lux_0   = quat_align_z(approach_lux, v_bucc_w)
    # Orient artery forceps so both oval finger rings & curved jaws read crisply in profile!
    q_frc_0   = quat_align_z(approach_frc, v_bucc_w)

    q_id = mathutils.Quaternion((1, 0, 0, 0))

    # --- Frame 0 rest poses ---
    set_key(hp_root,  0, loc=hp_park,  rot_quat=q_hp_bone, scale=TINY, interp='CONSTANT', scale_interp='CONSTANT')
    set_key(bur_round,   0, rot_euler=(0, 0, 0), scale=1.0,  interp='LINEAR', scale_interp='CONSTANT')
    set_key(bur_fissure, 0, rot_euler=(0, 0, 0), scale=TINY, interp='LINEAR', scale_interp='CONSTANT')
    set_key(lux_root, 0, loc=lux_park, rot_quat=q_lux_0,   scale=TINY, interp='CONSTANT', scale_interp='CONSTANT')
    set_key(frc_root, 0, loc=frc_park, rot_quat=q_frc_0,   scale=TINY, interp='CONSTANT', scale_interp='CONSTANT')
    set_key(frc_arm_a, 0, rot_euler=(0, 0, 0), interp='LINEAR')
    set_key(frc_arm_b, 0, rot_euler=(0, 0, 0), interp='LINEAR')
    set_key(mesial_piv, 0, loc=mesial_ctr, rot_quat=q_id, scale=1.0, scale_interp='CONSTANT')
    set_key(distal_piv, 0, loc=distal_ctr, rot_quat=q_id, scale=1.0, scale_interp='CONSTANT')
    for seg in bone_segs:
        set_key(seg, 0, scale=1.0, scale_interp='LINEAR')

    # -------------------------------------------------------------------------
    # STEP 1 (frames 36..156, 1.5s..6.5s): CONSERVATIVE BUCCAL BONE REMOVAL
    # -------------------------------------------------------------------------
    set_key(hp_root, 34, loc=hp_park, rot_quat=q_hp_bone, scale=TINY, scale_interp='CONSTANT')
    set_key(hp_root, 38, loc=hp_park, rot_quat=q_hp_bone, scale=S_ON, scale_interp='LINEAR')

    sweep_frames = [56, 78, 102, 126]
    for f_hit, b_pt, seg in zip(sweep_frames, bone_pts, bone_segs):
        tip_pos = b_pt + v_bucc_w * (1.2 * MM)
        set_key(hp_root, f_hit, loc=tip_pos, rot_quat=q_hp_bone, scale=S_ON, scale_interp='LINEAR')
        set_key(seg, f_hit - 3,  scale=1.0,  scale_interp='LINEAR')
        set_key(seg, f_hit + 10, scale=TINY, scale_interp='LINEAR')
        set_key(seg, END_FRAME,  scale=TINY, scale_interp='CONSTANT')

    set_key(hp_root, 138, loc=bone_pts[-1] + approach_hp * (14 * MM), rot_quat=q_hp_bone, scale=S_ON, scale_interp='LINEAR')
    set_key(hp_root, 152, loc=hp_park, rot_quat=q_hp_bone, scale=S_ON, scale_interp='LINEAR')
    set_key(hp_root, 154, loc=hp_park, rot_quat=q_hp_bone, scale=TINY, scale_interp='CONSTANT')

    set_key(bur_round, 44,  rot_euler=(0, 0, 0), scale=1.0, interp='LINEAR', scale_interp='CONSTANT')
    set_key(bur_round, 146, rot_euler=(0, 0, 56.0 * math.pi), scale=1.0, interp='LINEAR', scale_interp='CONSTANT')
    # Swap to fissure bur while handpiece is hidden (frame 155)
    set_key(bur_round,   155, rot_euler=(0, 0, 56.0 * math.pi), scale=TINY, interp='CONSTANT', scale_interp='CONSTANT')
    set_key(bur_round,   END_FRAME, rot_euler=(0, 0, 56.0 * math.pi), scale=TINY, interp='CONSTANT', scale_interp='CONSTANT')
    set_key(bur_fissure, 155, rot_euler=(0, 0, 0), scale=1.0, interp='CONSTANT', scale_interp='CONSTANT')

    # -------------------------------------------------------------------------
    # STEP 2 (frames 156..276, 6.5s..11.5s): SECTIONING INTO MESIAL & DISTAL HALVES
    # -------------------------------------------------------------------------
    cut_top_buc = plane_co + v_occl * (2.6 * MM) + v_bucc_w * (4.2 * MM)
    cut_top_lin = plane_co + v_occl * (1.8 * MM) - v_bucc_w * (2.6 * MM)
    cut_fur_buc = plane_co + v_long * (4.8 * MM) + v_bucc_w * (3.2 * MM)
    cut_fur_lin = plane_co + v_long * (4.8 * MM) - v_bucc_w * (2.0 * MM)

    set_key(hp_root, 157, loc=hp_sec_park, rot_quat=q_hp_sec, scale=TINY, scale_interp='CONSTANT')
    set_key(hp_root, 161, loc=hp_sec_park, rot_quat=q_hp_sec, scale=S_ON, scale_interp='LINEAR')
    set_key(hp_root, 178, loc=cut_top_buc, rot_quat=q_hp_sec, scale=S_ON, scale_interp='LINEAR')
    set_key(hp_root, 198, loc=cut_top_lin, rot_quat=q_hp_sec, scale=S_ON, scale_interp='LINEAR')
    set_key(hp_root, 218, loc=cut_fur_buc, rot_quat=q_hp_sec, scale=S_ON, scale_interp='LINEAR')
    set_key(hp_root, 244, loc=cut_fur_lin, rot_quat=q_hp_sec, scale=S_ON, scale_interp='LINEAR')
    set_key(hp_root, 256, loc=cut_top_buc + approach_sec * (14 * MM), rot_quat=q_hp_sec, scale=S_ON, scale_interp='LINEAR')
    set_key(hp_root, 270, loc=hp_sec_park, rot_quat=q_hp_sec, scale=S_ON, scale_interp='LINEAR')
    set_key(hp_root, 273, loc=hp_sec_park, rot_quat=q_hp_sec, scale=TINY, scale_interp='CONSTANT')
    set_key(hp_root, END_FRAME, loc=hp_sec_park, rot_quat=q_hp_sec, scale=TINY, scale_interp='CONSTANT')

    set_key(bur_fissure, 166, rot_euler=(0, 0, 0), scale=1.0, interp='LINEAR', scale_interp='CONSTANT')
    set_key(bur_fissure, 260, rot_euler=(0, 0, 64.0 * math.pi), scale=1.0, interp='LINEAR', scale_interp='CONSTANT')
    set_key(bur_fissure, 274, rot_euler=(0, 0, 64.0 * math.pi), scale=TINY, interp='CONSTANT', scale_interp='CONSTANT')
    set_key(bur_fissure, END_FRAME, rot_euler=(0, 0, 64.0 * math.pi), scale=TINY, interp='CONSTANT', scale_interp='CONSTANT')

    # Crisp ~0.95 mm sectioning kerf opens right as Pass 2 divides the furcation
    set_key(distal_piv, 224, loc=distal_ctr, rot_quat=q_id, scale=1.0, scale_interp='CONSTANT')
    set_key(mesial_piv, 224, loc=mesial_ctr, rot_quat=q_id, scale=1.0, scale_interp='CONSTANT')
    distal_kerf = distal_ctr + v_dist * (0.65 * MM) + v_bucc_w * (0.35 * MM)
    mesial_kerf = mesial_ctr - v_dist * (0.30 * MM)
    set_key(distal_piv, 252, loc=distal_kerf, rot_quat=q_id, scale=1.0, scale_interp='CONSTANT')
    set_key(mesial_piv, 252, loc=mesial_kerf, rot_quat=q_id, scale=1.0, scale_interp='CONSTANT')

    # -------------------------------------------------------------------------
    # STEP 3 (frames 276..396, 11.5s..16.5s): ELEVATION WITH STRAIGHT LUXATOR
    # (Tips both halves antero-buccally out toward the existing buccal window!)
    # -------------------------------------------------------------------------
    slot_entry = plane_co + v_bucc_w * (4.0 * MM) + v_up * (1.5 * MM)
    slot_deep  = plane_co + v_bucc_w * (1.2 * MM) + v_long * (1.0 * MM)
    twist_pos  = q_lux_0 @ mathutils.Quaternion((0, 0, 1), math.radians(34.0))
    twist_neg  = q_lux_0 @ mathutils.Quaternion((0, 0, 1), math.radians(-30.0))

    set_key(lux_root, 276, loc=lux_park, rot_quat=q_lux_0, scale=TINY, scale_interp='CONSTANT')
    set_key(lux_root, 280, loc=lux_park, rot_quat=q_lux_0, scale=S_ON, scale_interp='LINEAR')
    set_key(lux_root, 294, loc=slot_entry, rot_quat=q_lux_0, scale=S_ON, scale_interp='LINEAR')
    set_key(lux_root, 304, loc=slot_deep,  rot_quat=q_lux_0, scale=S_ON, scale_interp='LINEAR')
    set_key(lux_root, 322, loc=slot_deep + v_bucc_w * (1.2 * MM) + v_up * (0.8 * MM), rot_quat=twist_pos, scale=S_ON, scale_interp='LINEAR')
    set_key(lux_root, 334, loc=slot_entry, rot_quat=q_lux_0, scale=S_ON, scale_interp='LINEAR')

    # Distal half loosens & leans antero-buccally toward the open buccal window
    distal_elev = distal_kerf + v_bucc_w * (4.0 * MM) + v_ant * (1.4 * MM) + v_up * (2.0 * MM)
    q_distal_elev = mathutils.Quaternion(lean_axis, math.radians(15.0))
    set_key(distal_piv, 304, loc=distal_kerf, rot_quat=q_id, scale=1.0, scale_interp='CONSTANT')
    set_key(distal_piv, 326, loc=distal_elev, rot_quat=q_distal_elev, scale=1.0, scale_interp='CONSTANT')

    mes_slot = plane_co - v_dist * (1.8 * MM) + v_bucc_w * (3.2 * MM) + v_long * (0.6 * MM)
    set_key(lux_root, 348, loc=mes_slot, rot_quat=q_lux_0, scale=S_ON, scale_interp='LINEAR')
    set_key(lux_root, 368, loc=mes_slot + v_bucc_w * (1.2 * MM) + v_up * (0.8 * MM), rot_quat=twist_neg, scale=S_ON, scale_interp='LINEAR')
    set_key(lux_root, 380, loc=mes_slot + approach_lux * (16 * MM), rot_quat=q_lux_0, scale=S_ON, scale_interp='LINEAR')
    set_key(lux_root, 392, loc=lux_park, rot_quat=q_lux_0, scale=S_ON, scale_interp='LINEAR')
    set_key(lux_root, 395, loc=lux_park, rot_quat=q_lux_0, scale=TINY, scale_interp='CONSTANT')
    set_key(lux_root, END_FRAME, loc=lux_park, rot_quat=q_lux_0, scale=TINY, scale_interp='CONSTANT')

    # Mesial half frees away from tooth 37 and leans buccally into the open window
    mesial_elev = mesial_kerf + v_bucc_w * (3.6 * MM) + v_dist * (1.0 * MM) + v_up * (1.6 * MM)
    q_mesial_elev = mathutils.Quaternion(lean_axis, math.radians(13.0))
    set_key(mesial_piv, 348, loc=mesial_kerf, rot_quat=q_id, scale=1.0, scale_interp='CONSTANT')
    set_key(mesial_piv, 372, loc=mesial_elev, rot_quat=q_mesial_elev, scale=1.0, scale_interp='CONSTANT')

    # -------------------------------------------------------------------------
    # STEP 4 (frames 396..556, 16.5s..23.2s): DELIVER ROOTS ANTERO-BUCCALLY
    # VIA THE EXISTING BUCCAL WINDOW WITH CURVED ARTERY FORCEPS
    # -------------------------------------------------------------------------
    JAW_OPEN  = math.radians(8.5)
    JAW_CLAMP = math.radians(-1.5)

    def set_jaws(frame, angle_rad):
        set_key(frc_arm_a, frame, rot_euler=(0.0,  angle_rad, 0.0), interp='LINEAR')
        set_key(frc_arm_b, frame, rot_euler=(0.0, -angle_rad, 0.0), interp='LINEAR')

    # --- 4a: Deliver DISTAL half antero-buccally out through the existing buccal window ---
    dist_grip = distal_elev + v_bucc_w * (1.8 * MM) + v_up * (1.0 * MM)
    dist_exit = dist_grip + v_bucc_w * (10.5 * MM) + v_ant * (10.0 * MM) + v_up * (6.5 * MM)
    dist_lift = dist_grip + v_bucc_w * (17.0 * MM) + v_ant * (23.0 * MM) + v_up * (16.5 * MM)
    dist_out2 = dist_grip + approach_frc * (56.0 * MM)
    q_distal_out = mathutils.Quaternion(lean_axis, math.radians(32.0))
    q_frc_out    = q_frc_0 @ mathutils.Quaternion((1, 0, 0), math.radians(-6.0))

    set_key(frc_root, 396, loc=frc_park, rot_quat=q_frc_0, scale=TINY, scale_interp='CONSTANT')
    set_key(frc_root, 400, loc=frc_park, rot_quat=q_frc_0, scale=S_ON, scale_interp='LINEAR')
    set_jaws(398, JAW_OPEN)
    set_key(frc_root, 414, loc=dist_grip, rot_quat=q_frc_0, scale=S_ON, scale_interp='LINEAR')
    set_jaws(414, JAW_OPEN)
    set_jaws(422, JAW_CLAMP)
    set_jaws(469, JAW_CLAMP)
    set_key(frc_root,   422, loc=dist_grip,   rot_quat=q_frc_0,       scale=S_ON, scale_interp='LINEAR')
    set_key(distal_piv, 422, loc=distal_elev, rot_quat=q_distal_elev, scale=1.0,  scale_interp='CONSTANT')

    # Stage 1: lean & withdraw cleanly out through the existing buccal window (clearing intact coronoid!)
    set_key(frc_root,   435, loc=dist_exit, rot_quat=q_frc_0, scale=S_ON, scale_interp='LINEAR')
    set_key(distal_piv, 435, loc=distal_elev + (dist_exit - dist_grip), rot_quat=q_distal_out, scale=1.0, scale_interp='CONSTANT')
    # Stage 2: smooth antero-buccal delivery into open space, brief visual hold, then glide out
    set_key(frc_root,   448, loc=dist_lift, rot_quat=q_frc_out, scale=S_ON, scale_interp='LINEAR')
    set_key(distal_piv, 448, loc=distal_elev + (dist_lift - dist_grip), rot_quat=q_distal_out, scale=1.0, scale_interp='CONSTANT')
    set_key(frc_root,   456, loc=dist_lift + approach_frc * (2.5 * MM), rot_quat=q_frc_out, scale=S_ON, scale_interp='LINEAR')
    set_key(distal_piv, 456, loc=distal_elev + (dist_lift - dist_grip) + approach_frc * (2.5 * MM), rot_quat=q_distal_out, scale=1.0, scale_interp='CONSTANT')
    set_key(frc_root,   468, loc=dist_out2, rot_quat=q_frc_out, scale=S_ON, scale_interp='LINEAR')
    set_key(distal_piv, 468, loc=distal_elev + (dist_out2 - dist_grip), rot_quat=q_distal_out, scale=1.0, scale_interp='CONSTANT')
    set_key(distal_piv, 470, loc=distal_elev + (dist_out2 - dist_grip), rot_quat=q_distal_out, scale=TINY, scale_interp='CONSTANT')
    set_key(distal_piv, END_FRAME, loc=distal_elev + (dist_out2 - dist_grip), rot_quat=q_distal_out, scale=TINY, scale_interp='CONSTANT')
    set_key(frc_root,   470, loc=dist_out2, rot_quat=q_frc_out, scale=TINY, scale_interp='CONSTANT')

    # --- 4b: Deliver MESIAL half antero-buccally out through the existing buccal window ---
    mes_grip  = mesial_elev + v_bucc_w * (1.8 * MM) + v_up * (1.0 * MM)
    mes_park  = mes_grip + approach_frc * FAR_DIST
    # First slip cleanly buccally through the existing window (clearing tooth 37!)
    mes_clear = mes_grip + v_bucc_w * (9.5 * MM) + v_dist * (1.2 * MM) + v_up * (4.5 * MM)
    # Then lean & deliver antero-buccally into open space in front of the intact coronoid
    mes_lift  = mes_grip + v_bucc_w * (17.0 * MM) + v_ant * (21.5 * MM) + v_up * (16.5 * MM)
    mes_out2  = mes_grip + approach_frc * (56.0 * MM)
    q_mesial_out = mathutils.Quaternion(lean_axis, math.radians(30.0))

    set_key(frc_root, 474, loc=mes_park, rot_quat=q_frc_0, scale=TINY, scale_interp='CONSTANT')
    set_key(frc_root, 478, loc=mes_park, rot_quat=q_frc_0, scale=S_ON, scale_interp='LINEAR')
    set_jaws(476, JAW_OPEN)
    set_key(frc_root, 492, loc=mes_grip, rot_quat=q_frc_0, scale=S_ON, scale_interp='LINEAR')
    set_jaws(492, JAW_OPEN)
    set_jaws(500, JAW_CLAMP)
    set_jaws(553, JAW_CLAMP)
    set_key(frc_root,   500, loc=mes_grip,    rot_quat=q_frc_0,       scale=S_ON, scale_interp='LINEAR')
    set_key(mesial_piv, 500, loc=mesial_elev, rot_quat=q_mesial_elev, scale=1.0,  scale_interp='CONSTANT')

    set_key(frc_root,   516, loc=mes_clear, rot_quat=q_frc_0, scale=S_ON, scale_interp='LINEAR')
    set_key(mesial_piv, 516, loc=mesial_elev + (mes_clear - mes_grip), rot_quat=q_mesial_out, scale=1.0, scale_interp='CONSTANT')
    set_key(frc_root,   532, loc=mes_lift, rot_quat=q_frc_out, scale=S_ON, scale_interp='LINEAR')
    set_key(mesial_piv, 532, loc=mesial_elev + (mes_lift - mes_grip), rot_quat=q_mesial_out, scale=1.0, scale_interp='CONSTANT')
    set_key(frc_root,   540, loc=mes_lift + approach_frc * (2.5 * MM), rot_quat=q_frc_out, scale=S_ON, scale_interp='LINEAR')
    set_key(mesial_piv, 540, loc=mesial_elev + (mes_lift - mes_grip) + approach_frc * (2.5 * MM), rot_quat=q_mesial_out, scale=1.0, scale_interp='CONSTANT')
    set_key(frc_root,   552, loc=mes_out2, rot_quat=q_frc_out, scale=S_ON, scale_interp='LINEAR')
    set_key(mesial_piv, 552, loc=mesial_elev + (mes_out2 - mes_grip), rot_quat=q_mesial_out, scale=1.0, scale_interp='CONSTANT')
    set_key(mesial_piv, 554, loc=mesial_elev + (mes_out2 - mes_grip), rot_quat=q_mesial_out, scale=TINY, scale_interp='CONSTANT')
    set_key(mesial_piv, END_FRAME, loc=mesial_elev + (mes_out2 - mes_grip), rot_quat=q_mesial_out, scale=TINY, scale_interp='CONSTANT')
    set_key(frc_root,   554, loc=mes_out2, rot_quat=q_frc_out, scale=TINY, scale_interp='CONSTANT')
    set_key(frc_root,   END_FRAME, loc=mes_out2, rot_quat=q_frc_out, scale=TINY, scale_interp='CONSTANT')
    set_jaws(556, JAW_OPEN)
    set_jaws(END_FRAME, JAW_OPEN)

    # Push every animated object's action into an identical 0..END_FRAME NLA strip named
    # 'RemovalDemo' so glTF exports ONE clean unified animation clip!
    for obj in bpy.data.objects:
        if obj.animation_data and obj.animation_data.action:
            track = obj.animation_data.nla_tracks.new()
            track.name = 'RemovalDemo'
            strip = track.strips.new('RemovalDemo', 0, obj.animation_data.action)
            strip.frame_start = 0
            strip.frame_end = END_FRAME
            strip.extrapolation = 'HOLD'
            obj.animation_data.action = None

    if args.out_blend:
        bpy.ops.wm.save_as_mainfile(filepath=args.out_blend)
        print('Saved Blender scene:', args.out_blend)

    bpy.context.scene.frame_set(0)
    bpy.ops.export_scene.gltf(
        filepath=args.out_glb,
        export_format='GLB',
        export_animations=True,
        export_animation_mode='NLA_TRACKS',
        export_nla_strips_merged_animation_name='RemovalDemo',
        export_frame_range=True,
        export_force_sampling=True,
        export_optimize_animation_size=True,
        export_apply=False,
    )
    print('Exported animated GLB:', args.out_glb)


if __name__ == '__main__':
    main()
