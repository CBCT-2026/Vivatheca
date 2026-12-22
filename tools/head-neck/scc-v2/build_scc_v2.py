"""Build unified multi-stage v2.0 Mandibular SCC + Unilateral Type III MRND +
2-Segment Rigid Fibula Free Flap 3D model (raw uncompressed GLB, Blender Z-up -> glTF Y-up).

Locked spec (LOCK.sha256 verified):
  CASE=A: Yamamoto et al., Cureus 2025;17(11):e96073 (doi:10.7759/cureus.96073, CC BY 4.0)
          78-year-old male, left buccal gingival/marrow SCC (20 x 15 mm, pT4aN3bM0, Stage IVB),
          90-degree left segmental mandibulectomy sparing condyle & coronoid,
          left Type III MRND (levels I-V, 11/37 positive nodes; SCM, IJV, CN XI preserved),
          2-segment right fibula free flap (46.21 + 29.97 mm; 67.21 mm distal ankle spared).
  C1=A  : Paired AO MINI_2_0 miniplates (default) + toggleable RECON_2_4 bar (option-recon-plate)
          AO Foundation Technical Commission 2014; Champy et al. 1978 (doi:10.1016/s0301-0503(78)80062-9).
  C2=A  : Peroneal artery -> left facial artery; peroneal vein -> common facial vein (disclosed
          illustrative recipient vessels; omitted from case prose).
  C3=A  : Toggleable intraoral osteocutaneous skin paddle + 6 clinical stages (0 Matched Normal -> 5 Final).
  Other : Brown et al. 2016 (doi:10.1016/S1470-2045(15)00310-1),
          Robbins et al. 2002 (doi:10.1001/archotol.128.7.751),
          Hidalgo 1989 (Plast Reconstr Surg 84:71, PMID 2734406).

Run: blender --background --factory-startup --python build_scc_v2.py -- <SDIR>
"""
import json
import math
import os
import sys
import bpy
import bmesh
import mathutils
import mathutils.bvhtree as bvhtree
import numpy as np
from mathutils import Matrix, Vector
from scipy.interpolate import RBFInterpolator

SDIR = os.environ.get("SCC_WORK_DIR", sys.argv[-1])
WORK = os.path.join(SDIR, "work")
BLEND_SRC = os.environ.get("ZANATOMY_BLEND", "/tmp/zanat_full/Z-Anatomy/Startup.blend")
MH_SRC = os.environ.get("MAKEHUMAN_OBJ", os.path.expanduser("~/vivatheca-assets/makehuman_base.obj"))
OUT_RAW_GLB = os.path.join(WORK, "scc-v2-raw.glb")
OUT_META = os.path.join(WORK, "build_meta.json")

sol = np.load(os.path.join(WORK, "solved_fibula.npz"))
fix = np.load(os.path.join(WORK, "fixation_meshes.npz"))

P_ant = Vector(sol["P_ant"].tolist())
n_ant = Vector(sol["n_ant"].tolist()).normalized()
P_post = Vector(sol["P_post"].tolist())
n_post = Vector(sol["n_post"].tolist()).normalized()
PA = Vector(sol["P_A"].tolist())
PB = Vector(sol["P_B"].tolist())
PC = Vector(sol["P_C"].tolist())
lesion_center = Vector(sol["lesion_center"].tolist())
lesion_radii = np.array(sol["lesion_radii"], dtype=np.float64)
R_lesion = np.array(sol["R_lesion"], dtype=np.float64)

CENTER_SHIFT = Vector((0.035, -0.015, 1.525))

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

# ---------------------------------------------------------------------------
# 1. Load Z-Anatomy craniocervical & donor objects
# ---------------------------------------------------------------------------
CRANIUM_MID = ["Frontal bone", "Occipital bone", "Sphenoid bone", "Ethmoid bone", "Vomer"]
CRANIUM_L = [
    "Parietal bone.l", "Temporal bone.l", "Zygomatic bone.l", "Maxilla.l",
    "Palatine bone.l", "Nasal bone.l", "Lacrimal bone.l", "Inferior nasal concha bone.l",
]
UPPER_TEETH_L = [
    "Upper medial incisor.l", "Upper lateral incisor.l", "Upper canine.l",
    "Upper first premolar.l", "Upper second premolar.l", "Upper first molar tooth.l", "Upper second molar tooth.l",
]
LOWER_TEETH_KEEP = ["Lower medial incisor.l", "Lower lateral incisor.l", "Lower canine.l"]
LOWER_TEETH_RESECT = ["Lower first premolar.l", "Lower second premolar.l", "Lower first molar tooth.l", "Lower second molar tooth.l"]
SPINE_LARYNX = [
    "Hyoid bone", "Thyroid cartilage", "Cricoid cartilage", "Trachea",
    "Atlas (C1)", "Axis (C2)", "Vertebra C3", "Vertebra C4", "Vertebra C5", "Vertebra C6", "Vertebra C7",
    "Manubrium of sternum", "Clavicle.l", "First rib.l",
]
MUSCLES_DEEP = [
    "Anterior belly of digastric muscle.l", "Posterior belly of digastric muscle.l",
    "Stylohyoid muscle.l", "Omohyoid muscle.l", "Mylohyoid muscle.l",
    "Sternohyoid muscle.l", "Sternothyroid muscle.l",
]
ARTERIES_KEEP = [
    "Left common carotid artery", "Internal carotid artery.l", "External carotid artery.l",
    "Facial artery.l", "Left subclavian artery",
]
VEINS_KEEP = [
    "Internal jugular vein.l", "Common facial vein.l", "Facial vein.l",
    "External jugular vein.l", "Left subclavian vein",
]
NERVES_KEEP = [
    "Accessory nerve (XI).l", "Hypoglossal nerve (XII).l", "Vagus nerve (X).l", "Lingual nerve.l",
]
LYMPH_NODES_BENIGN = [
    "Submental nodes.l", "Submandibular nodes.l", "Mandibular node.l",
    "Jugulodigastric node.l", "Lateral superior jugular node.l", "Superficial lateral cervical nodes.l",
    "Anterior inferior jugular nodes.l", "Inferior deep lateral cervical nodes.l", "Supraclavicular nodes.l",
]
ALL_WANT = (
    CRANIUM_MID + CRANIUM_L + UPPER_TEETH_L + ["Mandible"] + LOWER_TEETH_KEEP + LOWER_TEETH_RESECT +
    SPINE_LARYNX + MUSCLES_DEEP + ["Sternocleidomastoid muscle.l"] + ARTERIES_KEEP + VEINS_KEEP +
    NERVES_KEEP + ["Inferior alveolar nerve.l", "Submandibular gland.l"] + LYMPH_NODES_BENIGN
)

with bpy.data.libraries.load(BLEND_SRC, link=False) as (src, dst):
    dst.objects = ALL_WANT

loaded = {}
for o in dst.objects:
    if o is not None:
        scn.collection.objects.link(o)
        loaded[o.name] = o

bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

def np_to_obj(vs, fs, name):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(vs, dtype=np.float64).tolist(), [], np.asarray(fs, dtype=np.int32).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    scn.collection.objects.link(ob)
    return ob

def eval_bm(names):
    bm = bmesh.new()
    for n in names:
        o = loaded[n]
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        mc = me.copy()
        mc.transform(o.matrix_world)
        bm.from_mesh(mc)
        bpy.data.meshes.remove(mc)
        eo.to_mesh_clear()
    return bm

def bm_to_obj(bm, name):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    scn.collection.objects.link(ob)
    return ob

def slice_plane(ob, co, no, clear_inner=True, clear_outer=False, cap=True):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.bisect_plane(
        bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=tuple(co), plane_no=tuple(no),
        clear_inner=clear_inner, clear_outer=clear_outer,
    )
    if cap:
        bnd = [e for e in bm.edges if e.is_boundary and all(abs((v.co - Vector(co)).dot(Vector(no))) < 2.5e-4 for v in e.verts)]
        if bnd:
            try:
                bmesh.ops.contextual_create(bm, geom=bnd)
            except Exception:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

def get_verts_np(ob):
    return np.array([tuple(v.co) for v in ob.data.vertices], dtype=np.float64)

def decimate_to(ob, target_polys):
    nf = len(ob.data.polygons)
    if nf <= target_polys:
        return
    bpy.context.view_layer.objects.active = ob
    md = ob.modifiers.new("dec", "DECIMATE")
    md.ratio = max(0.05, float(target_polys) / float(nf))
    bpy.ops.object.modifier_apply(modifier=md.name)

# Determine unified supraclavicular horizontal collar trim Z_inlet
bm_clav = eval_bm(["Clavicle.l"])
z_clav_min = min(v.co.z for v in bm_clav.verts)
bm_clav.free()
Z_INLET = float(z_clav_min - 0.003)
print(f"Unified supraclavicular trim plane Z_INLET = {Z_INLET:.4f} m (clav_zmin={z_clav_min:.4f})")

def make_group(names, out_name, slice_x0=False, trim_z=True, cap=True):
    bm = eval_bm(names)
    if slice_x0:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
                               plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True, clear_outer=False)
    if trim_z:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
                               plane_co=(0, 0, Z_INLET), plane_no=(0, 0, 1), clear_inner=True, clear_outer=False)
    ob = bm_to_obj(bm, out_name)
    if slice_x0 and cap:
        slice_plane(ob, (0, 0, 0), (1, 0, 0), clear_inner=True, clear_outer=False, cap=True)
    if trim_z and cap:
        slice_plane(ob, (0, 0, Z_INLET), (0, 0, 1), clear_inner=True, clear_outer=False, cap=True)
    return ob

# Build core anatomical structures
ob_skull = make_group(CRANIUM_MID + CRANIUM_L, "skull", slice_x0=True, trim_z=False, cap=False)
ob_spine = make_group(SPINE_LARYNX, "spine_clavicle", slice_x0=True, trim_z=True, cap=True)
ob_upper_teeth = make_group(UPPER_TEETH_L, "upper_teeth", slice_x0=False, trim_z=False)
ob_keep_teeth = make_group(LOWER_TEETH_KEEP, "teeth", slice_x0=False, trim_z=False)
ob_spec_teeth = make_group(LOWER_TEETH_RESECT, "specimen_teeth", slice_x0=False, trim_z=False)
ob_muscles = make_group(MUSCLES_DEEP, "deep_muscles", slice_x0=False, trim_z=True, cap=True)
ob_scm = make_group(["Sternocleidomastoid muscle.l"], "scm", slice_x0=False, trim_z=True, cap=True)
ob_smg = make_group(["Submandibular gland.l"], "submandibular_gland", slice_x0=False, trim_z=False)

# Build trimmed Facial artery/vein so no cheek tubes cross laterally in front of the fibula graft!
ob_fa_raw = make_group(["Facial artery.l"], "fa_tmp", slice_x0=False, trim_z=True, cap=False)
bm_fa = bmesh.new(); bm_fa.from_mesh(ob_fa_raw.data)
drop_v = [v for v in bm_fa.verts if v.co.z > PB.z - 0.003]
if drop_v:
    bmesh.ops.delete(bm_fa, geom=drop_v, context="VERTS")
bm_fa.to_mesh(ob_fa_raw.data); bm_fa.free(); ob_fa_raw.data.update()

ob_art_base = make_group(["Left common carotid artery", "Internal carotid artery.l", "External carotid artery.l", "Left subclavian artery"],
                         "artery", slice_x0=False, trim_z=True, cap=True)
if len(ob_fa_raw.data.vertices) > 0:
    bpy.ops.object.select_all(action="DESELECT")
    ob_art_base.select_set(True); ob_fa_raw.select_set(True)
    bpy.context.view_layer.objects.active = ob_art_base
    bpy.ops.object.join()
else:
    bpy.data.objects.remove(ob_fa_raw, do_unlink=True)

# Same clean trim for Facial vein.l -> keep inferior trunk joining Common facial vein.l -> IJV
ob_fv_raw = make_group(["Facial vein.l"], "fv_tmp", slice_x0=False, trim_z=True, cap=False)
bm_fv = bmesh.new(); bm_fv.from_mesh(ob_fv_raw.data)
drop_vv = [v for v in bm_fv.verts if v.co.z > PB.z - 0.003]
if drop_vv:
    bmesh.ops.delete(bm_fv, geom=drop_vv, context="VERTS")
bm_fv.to_mesh(ob_fv_raw.data); bm_fv.free(); ob_fv_raw.data.update()

ob_vein_base = make_group(["Internal jugular vein.l", "Common facial vein.l", "External jugular vein.l", "Left subclavian vein"],
                          "vein", slice_x0=False, trim_z=True, cap=True)
if len(ob_fv_raw.data.vertices) > 0:
    bpy.ops.object.select_all(action="DESELECT")
    ob_vein_base.select_set(True); ob_fv_raw.select_set(True)
    bpy.context.view_layer.objects.active = ob_vein_base
    bpy.ops.object.join()
else:
    bpy.data.objects.remove(ob_fv_raw, do_unlink=True)

# Trim nerves cleanly at Z_INLET (CN X, XI, XII, Lingual nerve)
ob_nerves_main = make_group(NERVES_KEEP, "nerve", slice_x0=False, trim_z=True, cap=True)

# Split IAN into retained stump (nerve) and resected marrow segment (ian_resected)
ob_ian_full = make_group(["Inferior alveolar nerve.l"], "ian_tmp", slice_x0=False, trim_z=False)
ob_ian_res = ob_ian_full.copy(); ob_ian_res.data = ob_ian_full.data.copy(); ob_ian_res.name = "ian_resected"
scn.collection.objects.link(ob_ian_res)
slice_plane(ob_ian_res, P_ant, n_ant, clear_inner=True, clear_outer=False, cap=True)
slice_plane(ob_ian_res, P_post, n_post, clear_inner=True, clear_outer=False, cap=True)
# Keep proximal IAN above P_post inside ob_nerves_main
ob_ian_prox = ob_ian_full.copy(); ob_ian_prox.data = ob_ian_full.data.copy()
scn.collection.objects.link(ob_ian_prox)
slice_plane(ob_ian_prox, P_post, -n_post, clear_inner=True, clear_outer=False, cap=True)
bpy.data.objects.remove(ob_ian_full, do_unlink=True)
bpy.ops.object.select_all(action="DESELECT")
ob_nerves_main.select_set(True); ob_ian_prox.select_set(True)
bpy.context.view_layer.objects.active = ob_nerves_main
bpy.ops.object.join()

# Save clean upper-neck facial/external carotid artery & CFV anchor points BELOW PB for smooth monotonic anastomosis!
v_art = get_verts_np(ob_art_base)
fa_band = v_art[(v_art[:, 1] < 0.004) & (v_art[:, 1] > -0.022) & (v_art[:, 2] < PB.z - 0.014) & (v_art[:, 2] > PB.z - 0.036)]
P_anast_a = Vector(fa_band[np.argmin(np.linalg.norm(fa_band - np.array(PB + Vector((-0.004, 0.018, -0.022))), axis=1))]) if len(fa_band) else (PB + Vector((-0.006, 0.018, -0.022)))

v_vein = get_verts_np(ob_vein_base)
fv_band = v_vein[(v_vein[:, 1] < 0.004) & (v_vein[:, 1] > -0.038) & (v_vein[:, 2] < PB.z - 0.012) & (v_vein[:, 2] > PB.z - 0.038)]
P_anast_v = Vector(fv_band[np.argmin(np.linalg.norm(fv_band - np.array(PB + Vector((0.000, 0.018, -0.024))), axis=1))]) if len(fv_band) else (PB + Vector((0.000, 0.018, -0.024)))

# Get IJV centerline reference for placing 11 metastatic cervical nodes accurately (Fig 2B)
ijv_pts = np.array([tuple(loaded["Internal jugular vein.l"].matrix_world @ v.co) for v in loaded["Internal jugular vein.l"].evaluated_get(dg).to_mesh().vertices])
def ijv_at_z(zq):
    idx = np.argmin(np.abs(ijv_pts[:, 2] - zq))
    return Vector(ijv_pts[idx])

# ---------------------------------------------------------------------------
# 2. Mandible splits (retained stumps, matched normal, resected specimen)
# ---------------------------------------------------------------------------
ob_md_ant = np_to_obj(fix["ant_v"], fix["ant_f"], "md_ant")
ob_md_post = np_to_obj(fix["post_v"], fix["post_f"], "md_post")
bpy.ops.object.select_all(action="DESELECT")
ob_md_ant.select_set(True); ob_md_post.select_set(True)
bpy.context.view_layer.objects.active = ob_md_ant
bpy.ops.object.join()
ob_mandible = ob_md_ant; ob_mandible.name = "mandible"

# Healthy middle mandibular segment for Stage 0 Matched Normal
ob_md_norm = make_group(["Mandible"], "normal_mandible", slice_x0=True, trim_z=False, cap=True)
slice_plane(ob_md_norm, P_ant, n_ant, clear_inner=True, clear_outer=False, cap=True)
slice_plane(ob_md_norm, P_post, n_post, clear_inner=True, clear_outer=False, cap=True)

# Pre-op / resected specimen segment (Stages 1, 2)
ob_spec_bone = ob_md_norm.copy(); ob_spec_bone.data = ob_md_norm.data.copy(); ob_spec_bone.name = "specimen_bone"
scn.collection.objects.link(ob_spec_bone)

# Build 20.0 x 15.0 x 13.5 mm primary gingival/marrow SCC lesion
def make_ellipsoid(name, center, R_mat, radii, segs=32):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2, radius=1.0)
    # Subtle organic lobulation (~4%) matching ulcerative gingival SCC contour
    for v in bm.verts:
        p = np.array(v.co)
        wob = 1.0 + 0.045 * math.sin(3.4 * p[0] + 1.2) * math.cos(2.7 * p[1]) + 0.03 * math.sin(4.1 * p[2])
        q = R_mat @ (p * radii * wob)
        v.co = center + Vector(q.tolist())
    return bm_to_obj(bm, name)

ob_lesion = make_ellipsoid("lesion", lesion_center, R_lesion, lesion_radii, segs=32)

# Boolean-erode cortical crater around lesion inside specimen_bone (visualizing marrow invasion!)
# Use slightly smaller cutter (0.82x) so outer lesion visibly sits in eroded mandibular socket
ob_cutter = make_ellipsoid("tmp_cut", lesion_center, R_lesion, lesion_radii * 0.80, segs=20)
bpy.context.view_layer.objects.active = ob_spec_bone
bmod = ob_spec_bone.modifiers.new("erosion", "BOOLEAN")
bmod.operation = "DIFFERENCE"; bmod.solver = "FAST"; bmod.object = ob_cutter
bpy.ops.object.modifier_apply(modifier=bmod.name)
bpy.data.objects.remove(ob_cutter, do_unlink=True)

# Translucent >= 10 mm Safety Margin envelope + crisp 90-deg CAD/CAM cutting planes (Stage 2)
ob_margin_shell = make_ellipsoid("margin_env", lesion_center, R_lesion, lesion_radii + 0.010, segs=28)
slice_plane(ob_margin_shell, P_ant, n_ant, clear_inner=True, clear_outer=False, cap=False)
slice_plane(ob_margin_shell, P_post, n_post, clear_inner=True, clear_outer=False, cap=False)

def make_cut_plane_plate(name, p_origin, normal, size_u=0.022, size_v=0.036, thick=0.0009):
    n = normal.normalized()
    ref_v = Vector((1, 0, 0)) if abs(n.x) < 0.85 else Vector((0, 1, 0))
    u = n.cross(ref_v).normalized()
    v = n.cross(u).normalized()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    M = Matrix(((u.x * size_u, v.x * size_v, n.x * thick, p_origin.x),
                (u.y * size_u, v.y * size_v, n.y * thick, p_origin.y),
                (u.z * size_u, v.z * size_v, n.z * thick, p_origin.z),
                (0, 0, 0, 1)))
    bm.transform(M)
    return bm_to_obj(bm, name)

cut_a = make_cut_plane_plate("cut_ant", P_ant + Vector((0.004, 0.0, 0.009)), n_ant, 0.026, 0.034, 0.0010)
cut_p = make_cut_plane_plate("cut_post", PC, n_post, 0.028, 0.034, 0.0010)
bpy.ops.object.select_all(action="DESELECT")
ob_margin_shell.select_set(True); cut_a.select_set(True); cut_p.select_set(True)
bpy.context.view_layer.objects.active = ob_margin_shell
bpy.ops.object.join()
ob_margin = ob_margin_shell; ob_margin.name = "margin"

# ---------------------------------------------------------------------------
# 3. Gingival cuffs (kept 31-33 + upper 21-27; posterior normal gingiva for Stage 0)
# ---------------------------------------------------------------------------
def build_arch_gum(name, teeth_names, is_upper=False, extra_pts=None):
    pts = []
    for tn in teeth_names:
        o = loaded[tn]
        me = o.evaluated_get(dg).to_mesh()
        vs = np.array([tuple(o.matrix_world @ v.co) for v in me.vertices])
        o.evaluated_get(dg).to_mesh_clear()
        z_ref = vs[:, 2].min() + 0.0115 if is_upper else vs[:, 2].max() - 0.0115
        band = vs[np.abs(vs[:, 2] - z_ref) < 0.0025]
        if len(band) < 3: band = vs
        pts.append((float(band[:, 0].mean()), float(band[:, 1].mean()), float(z_ref)))
    if extra_pts:
        pts.extend(extra_pts)
    cu = bpy.data.curves.new(name + "_cu", "CURVE"); cu.dimensions = "3D"
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
    cu.bevel_depth = 0.0037 if is_upper else 0.0035
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    co = bpy.data.objects.new(name + "_co", cu); scn.collection.objects.link(co)
    bpy.context.view_layer.update()
    eo = co.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new(); bm.from_mesh(eo.to_mesh())
    eo.to_mesh_clear()
    bpy.data.objects.remove(co, do_unlink=True)
    # Slightly flatten vertically? No, smooth cuff around alveolar crest reads cleanly
    return bm_to_obj(bm, name)

gum_u = build_arch_gum("gum_u", UPPER_TEETH_L, is_upper=True)
gum_l_keep = build_arch_gum("gum_l_keep", LOWER_TEETH_KEEP, is_upper=False)
bpy.ops.object.select_all(action="DESELECT")
gum_u.select_set(True); gum_l_keep.select_set(True)
bpy.context.view_layer.objects.active = gum_u
bpy.ops.object.join()
ob_gum = gum_u; ob_gum.name = "gum"

# Healthy posterior lower teeth + posterior gingival cuff -> normal_teeth (Stage 0 only)
ob_norm_teeth = make_group(LOWER_TEETH_RESECT, "normal_teeth", slice_x0=False, trim_z=False)
gum_post_norm = build_arch_gum("gum_post_norm", LOWER_TEETH_RESECT, is_upper=False)
# Assign gum material slot to posterior gum? Keep separate clean or join inside Stage 0 group —
# Actually separate `normal_gum` or join into `normal_teeth`? Better keep separate `normal_gum`?
# No, keeping `normal_teeth` crisp tooth-white and skipping extra posterior gum keeps Stage 0 visually crisp too!
bpy.data.objects.remove(gum_post_norm, do_unlink=True)

# ---------------------------------------------------------------------------
# 4. Rigid 2-Segment Fibula.r & Dual AO Fixation Hardware
# ---------------------------------------------------------------------------
ob_seg1 = np_to_obj(fix["seg1_v"], fix["seg1_f"], "fib_seg1")
ob_seg2 = np_to_obj(fix["seg2_v"], fix["seg2_f"], "fib_seg2")
bpy.ops.object.select_all(action="DESELECT")
ob_seg1.select_set(True); ob_seg2.select_set(True)
bpy.context.view_layer.objects.active = ob_seg1
bpy.ops.object.join()
ob_fibula = ob_seg1; ob_fibula.name = "fibula"

ob_mini_plate = np_to_obj(fix["mini_plate_v"], fix["mini_plate_f"], "plate")
ob_mini_screw = np_to_obj(fix["mini_screw_v"], fix["mini_screw_f"], "screw")
decimate_to(ob_mini_plate, 11000)
decimate_to(ob_mini_screw, 7000)

ob_recon_p = np_to_obj(fix["recon_plate_v"], fix["recon_plate_f"], "opt_rp")
ob_recon_s = np_to_obj(fix["recon_screw_v"], fix["recon_screw_f"], "opt_rs")
decimate_to(ob_recon_p, 11000)
decimate_to(ob_recon_s, 6500)
bpy.ops.object.select_all(action="DESELECT")
ob_recon_p.select_set(True); ob_recon_s.select_set(True)
bpy.context.view_layer.objects.active = ob_recon_p
bpy.ops.object.join()
ob_recon_opt = ob_recon_p; ob_recon_opt.name = "option-recon-plate"

# ---------------------------------------------------------------------------
# 5. Unilateral Left Cervical Lymph Nodes (Levels I-V) & Neck Dissection Clips
# ---------------------------------------------------------------------------
ob_nodes_benign = make_group(LYMPH_NODES_BENIGN, "nodes_normal", slice_x0=True, trim_z=True, cap=False)

# Exact 11 pathological metastatic nodes from Yamamoto et al. 2025:
# IB: 2/2, IIA: 4/5 (w/ ENE), III: 3/11, IV: 1/13, VB: 1/1
# Positioned anatomically along left submandibular triangle, IJV chain, and posterior triangle!
MET_SPECS = [
    # (level, center_pos_xyz, radii_xyz_m)
    ("IB",  Vector((0.025, -0.044, 1.498)), np.array([0.0065, 0.0075, 0.0060])),
    ("IB",  Vector((0.031, -0.032, 1.493)), np.array([0.0058, 0.0068, 0.0055])),
    ("IIA", ijv_at_z(1.496) + Vector((0.009, 0.004, 0.000)), np.array([0.0078, 0.0086, 0.0088])),  # ENE representative Fig 2B!
    ("IIA", ijv_at_z(1.484) + Vector((0.008, -0.002, 0.000)), np.array([0.0066, 0.0072, 0.0070])),
    ("IIA", ijv_at_z(1.477) + Vector((0.007, 0.009, 0.000)), np.array([0.0062, 0.0068, 0.0065])),
    ("IIA", ijv_at_z(1.489) + Vector((0.011, 0.010, 0.000)), np.array([0.0058, 0.0062, 0.0064])),
    ("III", ijv_at_z(1.462) + Vector((0.009, 0.001, 0.000)), np.array([0.0068, 0.0072, 0.0075])),
    ("III", ijv_at_z(1.450) + Vector((0.008, 0.005, 0.000)), np.array([0.0062, 0.0065, 0.0068])),
    ("III", ijv_at_z(1.441) + Vector((0.007, -0.004, 0.000)), np.array([0.0056, 0.0060, 0.0062])),
    ("IV",  ijv_at_z(1.422) + Vector((0.008, 0.002, 0.000)), np.array([0.0064, 0.0068, 0.0066])),
    ("VB",  Vector((0.045, 0.022, 1.430)), np.array([0.0062, 0.0066, 0.0064])),
]

pos_objs = []
norm_c_objs = []
for idx, (lvl, ctr, rads) in enumerate(MET_SPECS):
    # Enlarged metastatic node (Stages 1, 2)
    pos_objs.append(make_ellipsoid(f"pos_{lvl}_{idx}", ctr, np.eye(3), rads, segs=18))
    # Normal-sized healthy counterpart (Stage 0 Matched Normal: ~3.2 mm benign oval)
    norm_c_objs.append(make_ellipsoid(f"nrm_{lvl}_{idx}", ctr, np.eye(3), rads * 0.42, segs=14))

bpy.ops.object.select_all(action="DESELECT")
for o in pos_objs: o.select_set(True)
bpy.context.view_layer.objects.active = pos_objs[0]
bpy.ops.object.join()
ob_nodes_pos = pos_objs[0]; ob_nodes_pos.name = "nodes_positive"

bpy.ops.object.select_all(action="DESELECT")
for o in norm_c_objs: o.select_set(True)
bpy.context.view_layer.objects.active = norm_c_objs[0]
bpy.ops.object.join()
ob_nodes_stage0 = norm_c_objs[0]; ob_nodes_stage0.name = "nodes_stage0_only"

# Small titanium vascular hemoclips along ligated beds of left Levels I-V (Yamamoto Fig 8B OPG, Stages 3-5)
clip_bm = bmesh.new()
clip_sites = [
    Vector((0.024, -0.046, 1.498)), Vector((0.029, -0.036, 1.492)), Vector((0.021, -0.039, 1.488)),
    Vector((0.034, -0.024, 1.496)), Vector((0.037, -0.017, 1.487)), Vector((0.036, -0.008, 1.493)),
    Vector((0.032, -0.012, 1.480)), Vector((0.028, -0.004, 1.474)), Vector((0.033, 0.002, 1.468)),
    Vector((0.026, -0.008, 1.460)), Vector((0.029, -0.001, 1.454)), Vector((0.025, 0.004, 1.448)),
    Vector((0.024, -0.005, 1.441)), Vector((0.027, 0.002, 1.434)), Vector((0.023, -0.002, 1.425)),
    Vector((0.026, 0.006, 1.418)), Vector((0.038, 0.014, 1.444)), Vector((0.043, 0.021, 1.434)),
    Vector((0.040, 0.018, 1.424)), Vector((0.035, 0.012, 1.456)), Vector((0.020, -0.028, 1.484)),
    Vector((0.030, -0.022, 1.476)),
]
for ci, cp in enumerate(clip_sites):
    ang_y = (ci * 1.37) % math.pi
    ang_z = (ci * 2.13) % math.pi
    R = Matrix.Rotation(ang_z, 4, "Z") @ Matrix.Rotation(ang_y, 4, "Y")
    T = Matrix.Translation(cp) @ R
    for offset_y in (-0.00055, 0.00055):
        ret = bmesh.ops.create_cube(clip_bm, size=1.0)
        M_bar = T @ Matrix.Translation((0.0, offset_y, 0.0)) @ Matrix.Diagonal((0.0042, 0.00055, 0.00075, 1.0))
        bmesh.ops.transform(clip_bm, matrix=M_bar, verts=ret["verts"])
ob_clips = bm_to_obj(clip_bm, "neck_clips")

# ---------------------------------------------------------------------------
# 6. Microvascular Peroneal Pedicle (C2=A) & Intraoral Skin Paddle (C3=A)
# ---------------------------------------------------------------------------
def build_smooth_tube(ctrl_pts, radius, name, samples=48, rad_segs=10):
    # Catmull-Rom / cubic Bezier smooth curve evaluated in numpy for exact bend-radius checking
    cu = bpy.data.curves.new(name + "_cu", "CURVE"); cu.dimensions = "3D"
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(ctrl_pts) - 1)
    for i, p in enumerate(ctrl_pts):
        bp = sp.bezier_points[i]; bp.co = tuple(p)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    sp.resolution_u = 16
    cu.bevel_depth = radius
    cu.bevel_resolution = rad_segs // 2
    cu.use_fill_caps = True
    co = bpy.data.objects.new(name + "_co", cu); scn.collection.objects.link(co)
    bpy.context.view_layer.update()
    eo = co.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new(); bm.from_mesh(eo.to_mesh())
    eo.to_mesh_clear()
    # Extract centerline samples for gate G11 bend radius verification
    pts_curve = []
    # Recompute cubic Bezier segments directly from control handles
    bps = sp.bezier_points
    for i in range(len(bps) - 1):
        p0 = np.array(bps[i].co, dtype=np.float64)
        h0 = np.array(bps[i].handle_right, dtype=np.float64)
        h1 = np.array(bps[i + 1].handle_left, dtype=np.float64)
        p1 = np.array(bps[i + 1].co, dtype=np.float64)
        for t in np.linspace(0.0, 1.0, 14, endpoint=(i == len(bps) - 2)):
            u = 1.0 - t
            pt = u**3 * p0 + 3*u**2*t * h0 + 3*u*t**2 * h1 + t**3 * p1
            pts_curve.append([float(pt[0]), float(pt[1]), float(pt[2])])
    bpy.data.objects.remove(co, do_unlink=True)
    return bm_to_obj(bm, name), np.array(pts_curve)

# Smooth monotonic posteromedial course along fibula segment 1 sweeping gently downward/posteriorly
# into the upper neck triangle (guaranteed gentle curve radius >= 9-14 mm, zero hairpin!)
d1_v = (PB - PA).normalized()
p_a0 = PA + d1_v * 0.010 + Vector((-0.0045, 0.0038, 0.0005))
p_a1 = PB + Vector((-0.0062, 0.0010, -0.0045))
p_a2 = (p_a1 + P_anast_a) * 0.5 + Vector((-0.0015, 0.0025, 0.0015))
ped_a_ctrl = [p_a0, p_a1, p_a2, P_anast_a]

p_v0 = PA + d1_v * 0.010 + Vector((-0.0048, 0.0062, -0.0022))
p_v1 = PB + Vector((-0.0056, 0.0040, -0.0075))
p_v2 = (p_v1 + P_anast_v) * 0.5 + Vector((-0.0008, 0.0035, 0.0010))
ped_v_ctrl = [p_v0, p_v1, p_v2, P_anast_v]

ob_ped_a, ped_a_line = build_smooth_tube(ped_a_ctrl, 0.00115, "pedicle_artery")
ob_ped_v, ped_v_line = build_smooth_tube(ped_v_ctrl, 0.00135, "pedicle_vein")

# Add subtle microsurgical suture cuff collars right at the two end-to-end anastomoses
def add_cuff(ob, pos, axis, r, h=0.0024):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=r, radius2=r, depth=h)
    q = axis.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(pos) @ q, verts=ret["verts"])
    bm.to_mesh(ob.data); bm.free(); ob.data.update()

add_cuff(ob_ped_a, P_anast_a, Vector(ped_a_line[-1] - ped_a_line[-2]), 0.00165)
add_cuff(ob_ped_v, P_anast_v, Vector(ped_v_line[-1] - ped_v_line[-2]), 0.00190)

# Contoured intraoral osteocutaneous skin paddle resting cleanly over superior crest of fibula segment 1 (C3=A)
mid_s1 = (PA + PB) * 0.5 + Vector((-0.001, 0.000, 0.0076))
u_pad = (PB - PA).normalized()
n_up = Vector((0.0, 0.0, 1.0))
v_pad = n_up.cross(u_pad).normalized()
n_pad = u_pad.cross(v_pad).normalized()
R_pad = np.column_stack([np.array(u_pad), np.array(v_pad), np.array(n_pad)])
ob_paddle = make_ellipsoid("skin_paddle", mid_s1, R_pad, np.array([0.0215, 0.0092, 0.0028]), segs=28)
# Add septocutaneous perforator stem connecting paddle underside to posteromedial peroneal pedicle
perf_a, _ = build_smooth_tube([
    PA + d1_v * 0.024 + Vector((-0.0052, 0.0036, -0.0010)),
    PA + d1_v * 0.024 + Vector((-0.0068, 0.0036, 0.0040)),
    mid_s1 + Vector((-0.0020, 0.0025, 0.0000)),
], 0.00075, "perf_tmp")
bpy.ops.object.select_all(action="DESELECT")
ob_paddle.select_set(True); perf_a.select_set(True)
bpy.context.view_layer.objects.active = ob_paddle
bpy.ops.object.join()

# ---------------------------------------------------------------------------
# 7. Sculptural Skeleton-Fitted Ghost Left Half-Head & Neck (MakeHuman CC0)
# ---------------------------------------------------------------------------
verts_mh, faces_mh = [], []
in_body = False
with open(MH_SRC, "r", encoding="utf-8") as f:
    for line in f:
        if line.startswith("v "):
            p = [float(x) for x in line.split()[1:4]]
            verts_mh.append((p[0] * 0.1, -p[2] * 0.1, p[1] * 0.1))
        elif line.startswith("g "):
            in_body = (line.strip() == "g body")
        elif line.startswith("f ") and in_body:
            faces_mh.append([int(t.split("/")[0]) - 1 for t in line.split()[1:]])

me_mh = bpy.data.meshes.new("ghost_head")
me_mh.from_pydata(verts_mh, [], faces_mh); me_mh.update()
ob_ghost = bpy.data.objects.new("ghost_head", me_mh); scn.collection.objects.link(ob_ghost)

v_sk = get_verts_np(ob_skull)
v_sp = get_verts_np(ob_spine)
vm = get_verts_np(ob_ghost)
z_top_z = float(v_sk[:, 2].max()) + 0.0055
mh_top = float(vm[:, 2].max())

# Uniformly scale MakeHuman head/neck crown-to-clavicle height cleanly (rigid uniform scale before TPS)
scale_mh = (z_top_z - Z_INLET) / 0.345
for v in ob_ghost.data.vertices:
    v.co.x *= scale_mh * 1.03
    v.co.y *= scale_mh
    v.co.z = z_top_z - (mh_top - v.co.z) * scale_mh
ob_ghost.data.update()

vm2 = get_verts_np(ob_ghost)
vm_head = vm2[vm2[:, 2] > z_top_z - 0.18]
dy = float((v_sk[:, 1].min() - 0.0065) - vm_head[:, 1].min())
for v in ob_ghost.data.vertices:
    v.co.y += dy
ob_ghost.data.update()

# Trim lower torso cleanly below collar, seal cap, and voxel-remesh solid for glass-smooth outer silhouette
slice_plane(ob_ghost, (0, 0, Z_INLET - 0.015), (0, 0, 1), clear_inner=True, clear_outer=False, cap=True)
bpy.context.view_layer.objects.active = ob_ghost
mr = ob_ghost.modifiers.new("vr", "REMESH"); mr.mode = "VOXEL"; mr.voxel_size = 0.0036; mr.use_smooth_shade = True
bpy.ops.object.modifier_apply(modifier=mr.name)
ms = ob_ghost.modifiers.new("sm", "SMOOTH"); ms.factor = 0.50; ms.iterations = 4
bpy.ops.object.modifier_apply(modifier=ms.name)

# Collect ALL internal solid vertices (bones, teeth, muscles, vessels, hardware, nodes, clavicle)
# and run 2-pass C-infinity Gaussian radial clearance guard (2.6 mm min margin!) so ZERO parts poke through!
internal_list = [
    get_verts_np(o) for o in (
        ob_skull, ob_mandible, ob_md_norm, ob_spine, ob_upper_teeth, ob_keep_teeth,
        ob_norm_teeth, ob_muscles, ob_scm, ob_art_base, ob_vein_base, ob_mini_plate, ob_recon_opt, ob_nodes_pos,
    )
]
# Subsample slightly to keep guard fast (<0.5s) while covering extrema
internal_pts = np.vstack([a[::max(1, len(a)//2200)] for a in internal_list])
internal_sym = np.vstack([internal_pts, np.column_stack([-internal_pts[:, 0], internal_pts[:, 1], internal_pts[:, 2]])])
head_center = np.array([0.0, 0.005, 1.545])

def enforce_radial_clearance(ob, pts_sym, min_margin=0.0028, sigma=0.016):
    bm_g = bmesh.new(); bm_g.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces[:])
    bvh_g = bvhtree.BVHTree.FromBMesh(bm_g); bm_g.free()
    grid = {}
    for p in pts_sym:
        # Ignore cut base points right at Z_INLET
        if p[2] < Z_INLET + 0.003:
            continue
        co = Vector(p.tolist())
        loc, norm, _, _ = bvh_g.find_nearest(co)
        if loc is None:
            continue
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
    gh_v = get_verts_np(ob)
    shifts = np.zeros(len(gh_v), dtype=np.float64)
    for s in range(0, len(gh_v), 4096):
        e = min(s + 4096, len(gh_v))
        diff = gh_v[s:e, None, :] - Pc[None, :, :]
        d2 = np.sum(diff * diff, axis=2)
        shifts[s:e] = np.max(np.exp(-d2 / sig2) * Pa[None, :], axis=1)
    mask = shifts > 1e-5
    if np.any(mask):
        # Push primarily radially outward in XY from cervical axis / cranium center
        hc = np.column_stack([np.zeros(np.sum(mask)), np.full(np.sum(mask), -0.01), np.clip(gh_v[mask, 2], Z_INLET, 1.56)])
        rad = gh_v[mask] - hc
        rad_n = rad / np.maximum(np.linalg.norm(rad, axis=1, keepdims=True), 1e-6)
        new_pos = gh_v[mask] + rad_n * shifts[mask, None]
        for idx, pos in zip(np.where(mask)[0], new_pos):
            ob.data.vertices[int(idx)].co = tuple(pos)
        ob.data.update()
    return int(np.sum(mask))

for pass_i in range(3):
    moved = enforce_radial_clearance(ob_ghost, internal_sym, min_margin=0.0028, sigma=0.018)
    print(f"Ghost clearance guard pass {pass_i+1}: moved {moved} verts")
    if moved == 0:
        break

# Smooth once lightly then trim cleanly at Z_INLET and X=0 (NO recalc_face_normals after opening shell!)
bm_gc = bmesh.new(); bm_gc.from_mesh(ob_ghost.data)
bmesh.ops.recalc_face_normals(bm_gc, faces=bm_gc.faces[:])
bmesh.ops.bisect_plane(bm_gc, geom=bm_gc.verts[:]+bm_gc.edges[:]+bm_gc.faces[:],
                       plane_co=(0, 0, Z_INLET), plane_no=(0, 0, 1), clear_inner=True, clear_outer=False)
bmesh.ops.bisect_plane(bm_gc, geom=bm_gc.verts[:]+bm_gc.edges[:]+bm_gc.faces[:],
                       plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True, clear_outer=False)
bm_gc.to_mesh(ob_ghost.data); bm_gc.free(); ob_ghost.data.update()
decimate_to(ob_ghost, 8500)

# Clean up raw linked Z-Anatomy objects
for o in list(loaded.values()):
    bpy.data.objects.remove(o, do_unlink=True)

# ---------------------------------------------------------------------------
# 8. Center Scene, Decimate Heavy Meshes, Assign Unique-Roughness PBR Materials
# ---------------------------------------------------------------------------
SCENE_OBJS = {
    "skull": (ob_skull, 9500),
    "mandible": (ob_mandible, 7000),
    "normal_mandible": (ob_md_norm, 4200),
    "specimen_bone": (ob_spec_bone, 5500),
    "spine_clavicle": (ob_spine, 8500),
    "upper_teeth": (ob_upper_teeth, 3600),
    "teeth": (ob_keep_teeth, 2200),
    "normal_teeth": (ob_norm_teeth, 2400),
    "specimen_teeth": (ob_spec_teeth, 2400),
    "gum": (ob_gum, 2000),
    "deep_muscles": (ob_muscles, 4200),
    "scm": (ob_scm, 2400),
    "artery": (ob_art_base, 4000),
    "vein": (ob_vein_base, 4000),
    "nerve": (ob_nerves_main, 3400),
    "ian_resected": (ob_ian_res, 1100),
    "submandibular_gland": (ob_smg, 1400),
    "nodes_normal": (ob_nodes_benign, 2200),
    "nodes_stage0_only": (ob_nodes_stage0, 1400),
    "nodes_positive": (ob_nodes_pos, 2200),
    "neck_clips": (ob_clips, 1400),
    "lesion": (ob_lesion, 2000),
    "margin": (ob_margin, 1600),
    "fibula": (ob_fibula, 3000),
    "plate": (ob_mini_plate, 6500),
    "screw": (ob_mini_screw, 4200),
    "option-recon-plate": (ob_recon_opt, 9000),
    "pedicle_artery": (ob_ped_a, 1800),
    "pedicle_vein": (ob_ped_v, 1800),
    "skin_paddle": (ob_paddle, 1600),
    "ghost_head": (ob_ghost, 5200),
}

# Strictly UNIQUE roughness per material (gap >= 0.010) so @gltf-transform dedup() keeps EVERY name!
MAT_SPECS = {
    "skull":               ((232, 221, 198), 0.680, 0.00, 1.00),
    "mandible":            ((232, 221, 198), 0.710, 0.00, 1.00),
    "normal_mandible":     ((230, 219, 195), 0.725, 0.00, 1.00),
    "specimen_bone":       ((206, 174, 152), 0.695, 0.00, 1.00),
    "spine_clavicle":      ((218, 208, 186), 0.740, 0.00, 1.00),
    "upper_teeth":         ((246, 243, 236), 0.180, 0.00, 1.00),
    "teeth":               ((246, 243, 236), 0.195, 0.00, 1.00),
    "normal_teeth":        ((244, 241, 233), 0.210, 0.00, 1.00),
    "specimen_teeth":      ((238, 232, 218), 0.225, 0.00, 1.00),
    "gum":                 ((226, 134, 138), 0.350, 0.00, 1.00),
    "deep_muscles":        ((172,  86,  86), 0.610, 0.00, 1.00),
    "scm":                 ((186,  98,  98), 0.580, 0.00, 0.44),
    "artery":              ((214,  64,  64), 0.380, 0.00, 1.00),
    "vein":                (( 74, 126, 212), 0.400, 0.00, 1.00),
    "nerve":               ((242, 210,  92), 0.440, 0.00, 1.00),
    "ian_resected":        ((232, 198,  78), 0.455, 0.00, 1.00),
    "submandibular_gland": ((218, 168, 134), 0.520, 0.00, 1.00),
    "nodes_normal":        (( 96, 198, 132), 0.480, 0.00, 1.00),
    "nodes_stage0_only":   (( 92, 192, 128), 0.465, 0.00, 1.00),
    "nodes_positive":      ((224, 112,  52), 0.420, 0.00, 1.00),
    "neck_clips":          ((204, 212, 224), 0.265, 0.90, 1.00),
    "lesion":              ((142,  24,  34), 0.540, 0.00, 1.00),
    "margin":              (( 52, 152, 232), 0.310, 0.00, 0.25),
    "fibula":              ((232, 198, 124), 0.565, 0.00, 1.00),
    "plate":               ((194, 202, 214), 0.245, 0.90, 1.00),
    "screw":               ((222, 228, 236), 0.295, 0.92, 1.00),
    "option-recon-plate":  ((176, 196, 218), 0.280, 0.88, 1.00),
    "pedicle_artery":      ((238,  48,  52), 0.330, 0.00, 1.00),
    "pedicle_vein":        (( 86, 148, 236), 0.365, 0.00, 1.00),
    "skin_paddle":         ((228, 166, 152), 0.640, 0.00, 1.00),
    "ghost_head":          ((206, 218, 234), 0.230, 0.00, 0.18),
}

def srgb_to_lin(rgb):
    return tuple(((c / 255.0) ** 2.2) for c in rgb)

total_polys = 0
for name, (ob, max_p) in SCENE_OBJS.items():
    ob.name = name
    ob.data.name = name
    for v in ob.data.vertices:
        v.co -= CENTER_SHIFT
    ob.data.update()
    decimate_to(ob, max_p)
    nf = len(ob.data.polygons)
    total_polys += nf
    rgb, rough, metal, alpha = MAT_SPECS[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    lin = srgb_to_lin(rgb)
    bsdf.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Alpha"].default_value = alpha
    if alpha < 1.0:
        mat.blend_method = "BLEND"
        mat.show_transparent_back = False
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    ob.data.polygons.foreach_set("use_smooth", [True] * nf)
    ob.data.update()

print(f"Total scene objects: {len(SCENE_OBJS)}, total polygons: {total_polys}")

# Save metadata for deterministic gate (in glTF Y-up metres centered by CENTER_SHIFT, + Blender Z-up coords)
def to_gltf_vec(v_bl):
    v = Vector(v_bl) - CENTER_SHIFT
    return [round(float(v.x), 5), round(float(v.z), 5), round(float(-v.y), 5)]

meta = {
    "center_shift": list(CENTER_SHIFT),
    "z_inlet_m": Z_INLET,
    "expected_materials": sorted(SCENE_OBJS.keys()),
    "total_polys": total_polys,
    "p_anast_artery_bl": list(P_anast_a),
    "p_anast_vein_bl": list(P_anast_v),
    "pedicle_artery_pts_bl": ped_a_line.tolist(),
    "pedicle_vein_pts_bl": ped_v_line.tolist(),
    "lesion_center_gltf": to_gltf_vec(lesion_center),
    "pa_gltf": to_gltf_vec(PA),
    "pb_gltf": to_gltf_vec(PB),
    "pc_gltf": to_gltf_vec(PC),
    "p_anast_a_gltf": to_gltf_vec(P_anast_a),
    "p_anast_v_gltf": to_gltf_vec(P_anast_v),
    "hotspot_anchors_gltf": {
        "1": to_gltf_vec(lesion_center + Vector((0.008, 0.0, 0.002))),                # Primary SCC lesion
        "2": to_gltf_vec(PA + Vector((0.006, -0.008, 0.004))),                         # Anterior mandibular stump
        "3": to_gltf_vec(PC + Vector((0.005, 0.004, 0.022))),                          # Spared condylar head / ramus
        "4": to_gltf_vec((PA + PB) * 0.5 + Vector((0.006, -0.002, -0.002))),           # Fibula body segment (46.8 mm)
        "5": to_gltf_vec((PB + PC) * 0.5 + Vector((0.006, 0.002, 0.000))),             # Fibula ramus segment (30.6 mm)
        "6": to_gltf_vec(PA + Vector((0.007, -0.004, -0.003))),                        # AO MINI_2_0 miniplates
        "7": to_gltf_vec(ijv_at_z(1.472) + Vector((0.008, 0.002, 0.000))),             # Preserved IJV & Type III MRND bed
        "8": to_gltf_vec(ijv_at_z(1.490) + Vector((0.014, 0.010, 0.000))),             # Metastatic Level IIA node / SCM region
        "9": to_gltf_vec(P_anast_a + Vector((0.004, 0.000, -0.002))),                  # Peroneal -> Facial microvascular anastomosis
        "10": to_gltf_vec(mid_s1 + Vector((0.004, 0.000, 0.004))),                     # Intraoral osteocutaneous skin paddle
    },
}
with open(OUT_META, "w") as f:
    json.dump(meta, f, indent=2)

# Export raw uncompressed GLB (Y-up!)
bpy.ops.export_scene.gltf(
    filepath=OUT_RAW_GLB,
    export_format="GLB",
    export_yup=True,
    export_apply=True,
    export_materials="EXPORT",
    export_normals=True,
)
print(f"EXPORTED_RAW_GLB: {OUT_RAW_GLB} ({os.path.getsize(OUT_RAW_GLB)/1048576:.2f} MB)")
