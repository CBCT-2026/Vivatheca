"""Generate dual AO titanium fixation hardware using Vivatheca's shared tools/fixation/fixation.py:
  - C1=A default: paired 2.0 mm 4-hole miniplates & monocortical screws (MINI_2_0)
  - C1=A option : continuous 2.4 mm locking reconstruction bar & bicortical screws (RECON_2_4)

Run with system python3 -I."""
import json
import os
import sys
import numpy as np
import trimesh

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "fixation"))
import fixation as fx

SDIR = os.environ.get("SCC_WORK_DIR", os.path.dirname(os.path.abspath(__file__)))
ref = np.load(os.path.join(SDIR, "work", "ref_geom.npz"))
sol = np.load(os.path.join(SDIR, "work", "solved_fibula.npz"))
OUT_NPZ = os.path.join(SDIR, "work", "fixation_meshes.npz")
OUT_JSON = os.path.join(SDIR, "work", "fixation_stats.json")

# Load mandible (already sliced X>=0) in mm
md_mm = trimesh.Trimesh(vertices=ref["md_v"] * 1000.0, faces=ref["md_f"], process=True)
fib_raw = trimesh.Trimesh(vertices=ref["fib_v"] * 1000.0, faces=ref["fib_f"], process=True)

P_ant = sol["P_ant"] * 1000.0
n_ant = sol["n_ant"]
P_post = sol["P_post"] * 1000.0
n_post = sol["n_post"]
PA = sol["P_A"] * 1000.0
PB = sol["P_B"] * 1000.0
PC = sol["P_C"] * 1000.0
bis_n = sol["bis_n"]
seam_mm = float(sol["seam_gap_m"]) * 1000.0

def slice_keep(mesh, p, n_keep, cap=True):
    return trimesh.intersections.slice_mesh_plane(mesh, plane_normal=n_keep, plane_origin=p, cap=cap)

# Split native mandible into retained stumps (mm)
ant_stump = slice_keep(md_mm, P_ant, -n_ant, cap=True)
post_stump = slice_keep(md_mm, P_post, -n_post, cap=True)
# Remove tiny floating fragments on posterior stump if any
for name, m in [("ant_stump", ant_stump), ("post_stump", post_stump)]:
    parts = m.split(only_watertight=False)
    if len(parts) > 1:
        parts.sort(key=lambda c: len(c.faces), reverse=True)
        if name == "ant_stump":
            ant_stump = parts[0]
        else:
            post_stump = parts[0]

# Crop Fibula.r strictly rigidly (T_seg1 / T_seg2 in metres -> scale translation to mm)
def make_fib_seg(z0_m, z1_m, T_m, is_seg1):
    # First crop raw fibula in mm along its native Z shaft
    m = slice_keep(fib_raw, [0.0, 0.0, z0_m * 1000.0], [0.0, 0.0, 1.0], cap=True)
    m = slice_keep(m, [0.0, 0.0, z1_m * 1000.0], [0.0, 0.0, -1.0], cap=True)
    T_mm = T_m.copy()
    T_mm[:3, 3] *= 1000.0
    m.apply_transform(T_mm)
    # Miter closing-wedge joint at PB with tiny visible osteotomy seam gap
    if is_seg1:
        m = slice_keep(m, P_ant + n_ant * (seam_mm * 0.5), n_ant, cap=True)
        m = slice_keep(m, PB - bis_n * (seam_mm * 0.5), -bis_n, cap=True)
    else:
        m = slice_keep(m, PB + bis_n * (seam_mm * 0.5), bis_n, cap=True)
        m = slice_keep(m, P_post + n_post * (seam_mm * 0.5), n_post, cap=True)
    return m

seg1 = make_fib_seg(float(sol["z1_0"]), float(sol["z1_1"]), sol["T_seg1"], True)
seg2 = make_fib_seg(float(sol["z2_0"]), float(sol["z2_1"]), sol["T_seg2"], False)

# Also build slightly wider bone_all for closest_point queries
bones = [ant_stump, seg1, seg2, post_stump]
bone_all = trimesh.util.concatenate(bones)

def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v)

d1 = unit(PB - PA)
d2 = unit(PC - PB)

# Lateral outward surface normals along anterior stump, body, angle, ramus
out_ant = unit([0.74, -0.67, 0.0])
out_mid1 = unit([0.84, -0.54, 0.0])
out_ang = unit([0.95, 0.30, 0.0])
out_ram = unit([0.97, 0.22, 0.0])

# Helper to verify screw engagement & plate-to-bone seating gap
def check_screw_engagement(screws_list, bones_concat):
    engaged = 0
    for sc in screws_list:
        # Check if the tip/shank overlaps the bone bounding/surface closely (interior vertices)
        pts = sc.vertices
        # Use nearest-vertex distance fast check + bounding overlap with closest bone triangle
        _, dists, _ = trimesh.proximity.closest_point(bones_concat, pts[::max(1, len(pts)//25)])
        if float(np.min(dists)) < 0.8:
            engaged += 1
    return engaged

def plate_seating_gap_mm(plate_mesh, bones_concat):
    # Inner face of plate is closest to bone: sample 300 vertices, take lower 45% (inner surface facing bone)
    pts = plate_mesh.vertices
    step = max(1, len(pts) // 320)
    _, dists, _ = trimesh.proximity.closest_point(bones_concat, pts[::step])
    inner = np.sort(dists)[: max(10, int(len(dists) * 0.40))]
    return float(np.median(inner)), float(np.percentile(inner, 90))

# ---------------------------------------------------------------------------
# 1. C1=A Default: Paired 2.0 mm 4-hole miniplates (MINI_2_0, monocortical)
# ---------------------------------------------------------------------------
mini_plates, mini_screws = [], []
mini_info = {}
plate_defs = [
    ("ant_sup", PA + np.array([0.0, 0.0, 3.0]), d1, out_ant, 4, 5.2, 6.8),
    ("ant_inf", PA + np.array([0.0, 0.0, -3.4]), d1, out_ant, 4, 5.2, 6.8),
    ("ang_sup", PB + np.array([-0.5, -1.5, 2.4]), unit(d1 + d2), out_ang, 4, 5.2, 6.6),
    ("ang_inf", PB + np.array([0.0, 0.5, -3.2]), unit(d1 + d2), out_ang, 4, 5.2, 6.6),
    ("ram_mid", PC + np.array([0.0, -0.5, -0.5]), d2, out_ram, 4, 5.0, 6.4),
]

for pname, q, along_v, out_v, nh, pitch, gap in plate_defs:
    c_surf = trimesh.proximity.closest_point(bone_all, [q])[0][0]
    info_i = {}
    pl, sc = fx.make_plate(bones, c_surf, along_v, out_v, fx.straight(nh, pitch=pitch, gap=gap),
                           fx.MINI_2_0, bicortical=False, info=info_i)
    mini_plates.append(pl)
    mini_screws.extend(sc)
    med_g, p90_g = plate_seating_gap_mm(pl, bone_all)
    eng = check_screw_engagement(sc, bone_all)
    mini_info[pname] = {"n_screws": len(sc), "engaged": eng, "median_gap_mm": round(med_g, 3), "p90_gap_mm": round(p90_g, 3)}
    print(f"  MINI_2_0 {pname:8s}: screws={eng}/{len(sc)}, median_gap={med_g:.3f} mm, p90={p90_g:.3f} mm")

# ---------------------------------------------------------------------------
# 2. C1=A Option: Continuous 2.4 mm locking reconstruction bar (RECON_2_4)
# ---------------------------------------------------------------------------
def surf_pt(p_query, out_dir):
    # Cast ray from 20 mm lateral to bone inward along -out_dir to land squarely on outer buccal cortex
    orig = p_query + out_dir * 25.0
    locs, _, _ = bone_all.ray.intersects_location([orig], [-out_dir])
    if len(locs):
        return locs[np.argmin(np.linalg.norm(locs - orig, axis=1))]
    return trimesh.proximity.closest_point(bone_all, [p_query])[0][0]

# Sample smooth 11-hole chain along lower lateral border:
# 3 on ant_stump, 3 on seg1, 2 on seg2, 3 on post_stump
chain_raw = [
    (PA - d1 * 15.0 + np.array([0, 0, -1.5]), out_ant),
    (PA - d1 * 9.5 + np.array([0, 0, -1.8]), out_ant),
    (PA - d1 * 4.2 + np.array([0, 0, -2.0]), out_ant),
    (PA + (PB - PA) * 0.22 + np.array([0, 0, -2.2]), out_mid1),
    (PA + (PB - PA) * 0.50 + np.array([0, 0, -2.4]), out_mid1),
    (PA + (PB - PA) * 0.78 + np.array([0, 0, -2.5]), out_ang),
    (PB + (PC - PB) * 0.28 + np.array([0, 0, -1.0]), out_ang),
    (PB + (PC - PB) * 0.68 + np.array([0, 0, -0.5]), out_ram),
    (PC + d2 * 4.5, out_ram),
    (PC + d2 * 10.0, out_ram),
    (PC + d2 * 15.5, out_ram),
]
chain_pts = [surf_pt(p, o) for p, o in chain_raw]
chain_outs = [o for _, o in chain_raw]
recon_info_raw = {}
recon_pl, recon_sc = fx.make_plate_along(bones, chain_pts, chain_outs, fx.RECON_2_4, bicortical=True, info=recon_info_raw)
rmed, rp90 = plate_seating_gap_mm(recon_pl, bone_all)
reng = check_screw_engagement(recon_sc, bone_all)
print(f"  RECON_2_4 bar    : screws={reng}/{len(recon_sc)}, median_gap={rmed:.3f} mm, p90={rp90:.3f} mm")

mp_cat = trimesh.util.concatenate(mini_plates)
ms_cat = trimesh.util.concatenate(mini_screws)
rp_cat = recon_pl
rs_cat = trimesh.util.concatenate(recon_sc)

print(f"Raw hardware tris: MINI_2_0 plate={len(mp_cat.faces)} screw={len(ms_cat.faces)} | RECON_2_4 plate={len(rp_cat.faces)} screw={len(rs_cat.faces)}")

np.savez(
    OUT_NPZ,
    # All coordinates converted back to metres (Blender Z-up)
    ant_v=ant_stump.vertices * 0.001, ant_f=ant_stump.faces.astype(np.int32),
    post_v=post_stump.vertices * 0.001, post_f=post_stump.faces.astype(np.int32),
    seg1_v=seg1.vertices * 0.001, seg1_f=seg1.faces.astype(np.int32),
    seg2_v=seg2.vertices * 0.001, seg2_f=seg2.faces.astype(np.int32),
    mini_plate_v=mp_cat.vertices * 0.001, mini_plate_f=mp_cat.faces.astype(np.int32),
    mini_screw_v=ms_cat.vertices * 0.001, mini_screw_f=ms_cat.faces.astype(np.int32),
    recon_plate_v=rp_cat.vertices * 0.001, recon_plate_f=rp_cat.faces.astype(np.int32),
    recon_screw_v=rs_cat.vertices * 0.001, recon_screw_f=rs_cat.faces.astype(np.int32),
)

stats = {
    "mini_2_0": mini_info,
    "mini_2_0_total_screws": sum(v["n_screws"] for v in mini_info.values()),
    "mini_2_0_engaged_screws": sum(v["engaged"] for v in mini_info.values()),
    "mini_2_0_max_median_gap_mm": max(v["median_gap_mm"] for v in mini_info.values()),
    "recon_2_4": {
        "n_screws": len(recon_sc),
        "engaged": reng,
        "median_gap_mm": round(rmed, 3),
        "p90_gap_mm": round(rp90, 3),
    },
    "seg1_len_mm": round(float(np.linalg.norm(PB - PA)), 3),
    "seg2_len_mm": round(float(np.linalg.norm(PC - PB)), 3),
    "tris": {
        "mini_plate": len(mp_cat.faces),
        "mini_screw": len(ms_cat.faces),
        "recon_plate": len(rp_cat.faces),
        "recon_screw": len(rs_cat.faces),
    },
}
with open(OUT_JSON, "w") as f:
    json.dump(stats, f, indent=2)
print("FIXATION_DONE:", json.dumps(stats, indent=2))
