"""Extract world-space reference geometry from Z-Anatomy Startup.blend into ref_geom.npz
for the 3-seed CMA-ES osteotomy and rigid fibula solver (system python3)."""
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector

OUT_NPZ = sys.argv[-1]
os.makedirs(os.path.dirname(OUT_NPZ), exist_ok=True)
BLEND_SRC = os.environ.get("ZANATOMY_BLEND", "/tmp/zanat_full/Z-Anatomy/Startup.blend")

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

LOWER_TEETH = [
    ("31", "Lower medial incisor.l"),
    ("32", "Lower lateral incisor.l"),
    ("33", "Lower canine.l"),
    ("34", "Lower first premolar.l"),
    ("35", "Lower second premolar.l"),
    ("36", "Lower first molar tooth.l"),
    ("37", "Lower second molar tooth.l"),
]
CURVES = [
    "Inferior alveolar nerve.l",
    "Facial artery.l",
    "Common facial vein.l",
    "Facial vein.l",
    "Internal jugular vein.l",
]
EXTRA_MESHES = ["Clavicle.l", "Mandible", "Fibula.r", "Sternocleidomastoid muscle.l", "Submandibular gland.l"]

want = [name for _, name in LOWER_TEETH] + CURVES + EXTRA_MESHES
with bpy.data.libraries.load(BLEND_SRC, link=False) as (src, dst):
    dst.objects = want

loaded = {}
for o in dst.objects:
    if o is not None:
        scn.collection.objects.link(o)
        loaded[o.name] = o

bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

def obj_world_tri(name, slice_x0=False, cap=False):
    o = loaded[name]
    eo = o.evaluated_get(dg)
    me = eo.to_mesh()
    mc = me.copy()
    mc.transform(o.matrix_world)
    bm = bmesh.new()
    bm.from_mesh(mc)
    bpy.data.meshes.remove(mc)
    eo.to_mesh_clear()
    if slice_x0:
        bmesh.ops.bisect_plane(
            bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
            plane_co=(0.0, 0.0, 0.0), plane_no=(1.0, 0.0, 0.0),
            clear_inner=True, clear_outer=False,
        )
        if cap:
            bnd = [e for e in bm.edges if e.is_boundary and all(abs(v.co.x) < 2e-4 for v in e.verts)]
            if bnd:
                try:
                    bmesh.ops.contextual_create(bm, geom=bnd)
                except Exception:
                    pass
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    vs = np.array([tuple(v.co) for v in bm.verts], dtype=np.float64)
    fs = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int32)
    bm.free()
    return vs, fs

def curve_pts(name):
    o = loaded[name]
    eo = o.evaluated_get(dg)
    me = eo.to_mesh()
    pts = np.array([tuple(o.matrix_world @ v.co) for v in me.vertices], dtype=np.float64)
    eo.to_mesh_clear()
    return pts

data = {}
md_v, md_f = obj_world_tri("Mandible", slice_x0=True, cap=True)
data["md_v"] = md_v
data["md_f"] = md_f

fib_v, fib_f = obj_world_tri("Fibula.r", slice_x0=False)
data["fib_v"] = fib_v
data["fib_f"] = fib_f

clav_v, clav_f = obj_world_tri("Clavicle.l", slice_x0=False)
data["clav_v"] = clav_v
data["clav_f"] = clav_f

scm_v, _ = obj_world_tri("Sternocleidomastoid muscle.l", slice_x0=False)
data["scm_v"] = scm_v

smg_v, _ = obj_world_tri("Submandibular gland.l", slice_x0=False)
data["smg_v"] = smg_v

for fdi, name in LOWER_TEETH:
    tv, tf = obj_world_tri(name, slice_x0=False)
    data[f"t{fdi}_v"] = tv
    data[f"t{fdi}_c"] = tv.mean(axis=0)

for cname in CURVES:
    key = cname.lower().replace(" ", "_").replace(".", "_")
    data[f"c_{key}"] = curve_pts(cname)

np.savez(OUT_NPZ, **data)
print(f"Saved {OUT_NPZ}: md={md_v.shape}, fib={fib_v.shape}, clav_zmin={clav_v[:,2].min():.4f}, fib_z=[{fib_v[:,2].min():.4f},{fib_v[:,2].max():.4f}]")
for fdi, _ in LOWER_TEETH:
    c = data[f"t{fdi}_c"]
    print(f"  t{fdi}: [{c[0]:.4f}, {c[1]:.4f}, {c[2]:.4f}]")
