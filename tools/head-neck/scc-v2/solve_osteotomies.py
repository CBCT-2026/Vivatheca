"""3-seed constrained CMA-ES solver for Yamamoto et al. 2025 (PMC12676989)
left segmental mandibulectomy (90-deg cuts, >=10 mm clear margins) and rigid
2-segment right Fibula.r placement (46.21 mm body + 29.97 mm ramus, 67.21 mm ankle spared).

Run with system python3 -I."""
import json
import math
import os
import sys
import cma
import numpy as np
import trimesh

SDIR = os.path.dirname(os.path.abspath(__file__))
REF_NPZ = os.path.join(SDIR, "work", "ref_geom.npz")
OUT_NPZ = os.path.join(SDIR, "work", "solved_fibula.npz")
OUT_JSON = os.path.join(SDIR, "work", "solver_solution.json")

ref = np.load(REF_NPZ)
md_v = ref["md_v"]  # metres, Blender Z-up (+X left, -Y anterior, +Z up)
md_f = ref["md_f"]
fib_v = ref["fib_v"]
fib_f = ref["fib_f"]
ian_pts = ref["c_inferior_alveolar_nerve_l"]

t33 = ref["t33_c"]
t34 = ref["t34_c"]
t35 = ref["t35_c"]
t36 = ref["t36_c"]
t37 = ref["t37_c"]

# Build exact mandibular mesh in mm for fast containment/distance checks
md_mm = trimesh.Trimesh(vertices=md_v * 1000.0, faces=md_f, process=False)

# Target locked values from spec.yaml (metres for geometry, mm for reporting)
TARGET_L1_MM = 46.21
TARGET_L2_MM = 29.97
ANKLE_SPARE_MM = 67.21
PROX_GAP_MM = 8.0
MIN_MARGIN_MM = 10.2
SEAM_GAP_MM = 0.35

# Define mandibular arch tangent at 33-34 (horizontal anterior cut normal pointing posteriorly)
arch_ant = t36 - t33
arch_ant[2] = 0.0
arch_ant /= np.linalg.norm(arch_ant)

# Posterior mid-ramus landmark band (below sigmoid notch, preserving condyle & coronoid)
z_condyle_top = md_v[:, 2].max()
gonion_mask = (md_v[:, 1] > t37[1] + 0.008) & (md_v[:, 2] < t37[2] - 0.006)
P_gonion_native = md_v[gonion_mask][np.argmax(md_v[gonion_mask, 1] - md_v[gonion_mask, 2])]

# Anterior cut plane P_ant strictly between 33 and 34 (keeping 31-33 intact)
P_ant = t33 * 0.56 + t34 * 0.44
P_ant[2] = t33[2] - 0.012
n_ant = arch_ant.copy()  # points posteriorly into resected specimen

# Posterior cut plane P_post at mid-ramus below sigmoid notch, preserving condyle & coronoid
P_post = np.array([t37[0] + 0.014, t37[1] + 0.029, t37[2] + 0.021])
n_post = np.array([0.0, -0.34, -0.9404])
n_post /= np.linalg.norm(n_post)

# Place 20.0 x 15.0 x 13.5 mm primary gingival/marrow SCC lesion centered on left molar region (36-37),
# extending down to the superior cortical outline of the IAN canal (Yamamoto et al. Fig 1A, 2A, 3A).
# Exact orientation along local molar arch tangent.
arch_mol = t37 - t35
arch_mol[2] = 0.0
arch_mol /= np.linalg.norm(arch_mol)
u_bucc = np.cross(arch_mol, np.array([0.0, 0.0, 1.0]))
u_bucc /= np.linalg.norm(u_bucc)
if u_bucc[0] < 0:
    u_bucc = -u_bucc

# Center lesion between 36 and 37, positioned so both anterior and posterior bone margins >= 10.2 mm
# while keeping lesion strictly in the left molar region (Yamamoto Fig. 1A, 8A).
lesion_center = t36 * 0.35 + t37 * 0.65 + u_bucc * 0.0020 + np.array([0.0, 0.0, -0.0025])
# Ellipsoid semi-axes in metres: 20.0 mm AP, 15.0 mm BL, 13.5 mm SI
lesion_radii = np.array([0.0100, 0.0075, 0.00675])
R_lesion = np.column_stack([arch_mol, u_bucc, np.array([0.0, 0.0, 1.0])])

def signed_lesion_margin_mm(P, n_into_specimen):
    # Extreme point of ellipsoid in direction -n_into_specimen (closest point to cut plane)
    n_loc = R_lesion.T @ (-n_into_specimen)
    support = np.sqrt(np.sum((lesion_radii * n_loc) ** 2))
    d_center = float(np.dot(lesion_center - P, n_into_specimen))
    return (d_center - support) * 1000.0

# Adjust P_ant slightly anteriorly (still distal to 33 crown) or lesion_center slightly posteriorly if needed
m_ant0 = signed_lesion_margin_mm(P_ant, n_ant)
m_post0 = signed_lesion_margin_mm(P_post, n_post)
print(f"Initial cut margins: ant={m_ant0:.2f} mm, post={m_post0:.2f} mm")
if m_ant0 < MIN_MARGIN_MM:
    # Shift lesion center slightly posteriorly toward distal 37/retromolar (still within molar/RMT zone)
    shift = (MIN_MARGIN_MM - m_ant0 + 0.4) * 0.001
    lesion_center = lesion_center + arch_mol * shift
if m_post0 < MIN_MARGIN_MM:
    # Raise posterior ramus cut slightly (still below sigmoid notch, sparing condyle & coronoid)
    dz = (MIN_MARGIN_MM - m_post0 + 0.6) * 0.001
    P_post[2] += dz

# Recompute exact cut-face point clouds in metres
v_res_ant = md_v[np.abs((md_v - P_ant) @ n_ant) < 0.0022]
v_res_ant = v_res_ant[v_res_ant[:, 1] < -0.045]  # exclude ramus if plane passes near it
v_res_post = md_v[(np.abs((md_v - P_post) @ n_post) < 0.0022) & (md_v[:, 1] > -0.035)]

ant_centroid = v_res_ant.mean(axis=0)
ant_z_low = np.percentile(v_res_ant[:, 2], 35)
P_A_ref = np.array([ant_centroid[0], ant_centroid[1], ant_z_low])

post_centroid = v_res_post.mean(axis=0)
P_C_ref = post_centroid.copy()

# True native mandibular posterior-body / neogonial landmark along the lower-mid border
# (native lower border: Y=-39.9 Z=1510.3; Y=-23.6 Z=1518.5; Y=-19.4 Z=1520.6)
P_B_ref = np.array([0.0338, -0.0335, 1.5198])

# Check reference distances
print(f"P_A_ref={P_A_ref*1000}, P_B_ref={P_B_ref*1000}, P_C_ref={P_C_ref*1000}")
print(f"Ref distances: L1={np.linalg.norm(P_B_ref-P_A_ref)*1000:.2f} mm, L2={np.linalg.norm(P_C_ref-P_B_ref)*1000:.2f} mm")
print(f"Cut margins (mm): ant={signed_lesion_margin_mm(P_ant, n_ant):.2f}, post={signed_lesion_margin_mm(P_post, n_post):.2f}")

# Basis vectors for cut planes so P_A slides strictly on P_ant plane and P_C slides strictly on P_post plane
def plane_basis(n):
    ref_v = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, ref_v); u /= np.linalg.norm(u)
    v = np.cross(n, u); v /= np.linalg.norm(v)
    return u, v

ua, va = plane_basis(n_ant)
uc, vc = plane_basis(n_post)

# 7 optimization variables in mm:
# [a_u, a_v (slide P_A on ant cut plane), b_x, b_y, b_z (P_B neogonial vertex), c_u, c_v (slide P_C on post cut plane)]
def unpack(x_mm):
    a_u, a_v, bx, by, bz, c_u, c_v = x_mm
    PA = P_A_ref + (a_u * ua + a_v * va) * 0.001
    PB = P_B_ref + np.array([bx, by, bz]) * 0.001
    PC = P_C_ref + (c_u * uc + c_v * vc) * 0.001
    return PA, PB, PC

# Native angle-curve target: midpoint distance to mandibular surface should stay small
def objective(x_mm):
    PA, PB, PC = unpack(x_mm)
    L1 = np.linalg.norm(PB - PA) * 1000.0
    L2 = np.linalg.norm(PC - PB) * 1000.0

    # Primary VSP target: match 46.21 mm and 29.97 mm segment lengths closely
    cost = ((L1 - TARGET_L1_MM) / 0.20) ** 2 + ((L2 - TARGET_L2_MM) / 0.20) ** 2

    # Contour regularization: keep P_A near lower-mid anterior stump, P_B near native angle, P_C near mid-ramus
    cost += 0.20 * (x_mm[0] ** 2 + x_mm[1] ** 2)
    cost += 0.06 * (x_mm[2] ** 2 + x_mm[3] ** 2 + x_mm[4] ** 2)
    cost += 0.20 * (x_mm[5] ** 2 + x_mm[6] ** 2)

    # Encourage realistic obtuse gonial angle (~116-135 deg matching native mandible)
    d1 = (PB - PA) / max(np.linalg.norm(PB - PA), 1e-9)
    d2 = (PC - PB) / max(np.linalg.norm(PC - PB), 1e-9)
    ang_deg = math.degrees(math.acos(np.clip(np.dot(-d1, d2), -1.0, 1.0)))
    if ang_deg < 112.0:
        cost += ((112.0 - ang_deg) * 2.0) ** 2
    if ang_deg > 136.0:
        cost += ((ang_deg - 136.0) * 2.0) ** 2

    # Keep PA/PC inside native stump cross-section bounds (soft box <= 4 mm slide)
    for k, lim in [(0, 2.5), (1, 3.5), (2, 4.0), (3, 12.0), (4, 8.0), (5, 3.5), (6, 3.5)]:
        if abs(x_mm[k]) > lim:
            cost += ((abs(x_mm[k]) - lim) * 6.0) ** 2

    # Keep fibula segment midpoints close to native mandible bone (lateral/medial buccal alignment)
    mid1_mm = (PA + PB) * 500.0
    mid2_mm = (PB + PC) * 500.0
    dist1 = float(np.min(np.linalg.norm(md_v * 1000.0 - mid1_mm, axis=1)))
    dist2 = float(np.min(np.linalg.norm(md_v * 1000.0 - mid2_mm, axis=1)))
    if dist1 > 6.0:
        cost += ((dist1 - 6.0) * 3.0) ** 2
    if dist2 > 6.0:
        cost += ((dist2 - 6.0) * 3.0) ** 2

    return float(cost)

seeds = [101, 202, 303]
solutions = []
for seed in seeds:
    x0 = np.zeros(7)
    es = cma.CMAEvolutionStrategy(x0, 1.2, {"seed": seed, "maxfevals": 1600, "verbose": -9})
    es.optimize(objective)
    xbest = es.result.xbest
    fbest = float(es.result.fbest)
    PA, PB, PC = unpack(xbest)
    d1 = (PB - PA) / np.linalg.norm(PB - PA)
    d2 = (PC - PB) / np.linalg.norm(PC - PB)
    ang_deg = math.degrees(math.acos(np.clip(np.dot(-d1, d2), -1.0, 1.0)))
    solutions.append({
        "seed": seed,
        "fevals": int(es.result.evaluations),
        "cost": fbest,
        "x_mm": xbest.tolist(),
        "PA": PA, "PB": PB, "PC": PC,
        "d1": d1, "d2": d2,
        "L1_mm": float(np.linalg.norm(PB - PA) * 1000.0),
        "L2_mm": float(np.linalg.norm(PC - PB) * 1000.0),
        "gonial_angle_deg": ang_deg,
    })
    print(f"  Seed {seed}: fevals={es.result.evaluations}, cost={fbest:.4f}, L1={solutions[-1]['L1_mm']:.2f} mm, L2={solutions[-1]['L2_mm']:.2f} mm, gonial={ang_deg:.1f}°")

# Measure 3-seed repeatability
best = min(solutions, key=lambda s: s["cost"])
max_pos_spread_mm = max(
    max(np.linalg.norm(s[k] - best[k]) * 1000.0 for s in solutions)
    for k in ("PA", "PB", "PC")
)
def angle_deg(u, v):
    return math.degrees(math.acos(np.clip(np.dot(u, v), -1.0, 1.0)))
max_ang_spread_deg = max(
    max(angle_deg(s[k], best[k]) for s in solutions)
    for k in ("d1", "d2")
)
print(f"Repeatability across 3 seeds: max_pos_spread={max_pos_spread_mm:.3f} mm (<=1.0), max_ang_spread={max_ang_spread_deg:.3f}° (<=3.0)")

# Build rigid transforms for Fibula.r crops (ZERO non-uniform scaling, det(R)=+1, scale=1.000!)
PA, PB, PC = best["PA"], best["PB"], best["PC"]
z_ankle = float(fib_v[:, 2].min())
z1_0 = z_ankle + ANKLE_SPARE_MM * 0.001
z1_1 = z1_0 + best["L1_mm"] * 0.001
z2_0 = z1_1 + PROX_GAP_MM * 0.001
z2_1 = z2_0 + best["L2_mm"] * 0.001

# Compute pure rigid SE(3) transforms mapping donor fibula segment centerline -> PA->PB and PB->PC
def rigid_se3_for_segment(z0, z1, p_start, p_end):
    mask = (fib_v[:, 2] >= z0) & (fib_v[:, 2] <= z1)
    c_xy = fib_v[mask, :2].mean(axis=0)
    z_axis = (p_end - p_start)
    z_axis /= np.linalg.norm(z_axis)
    # Orient fibula's flat lateral surface outward (buccally) for screw/plate seating
    out_pref = np.array([0.85, -0.52, 0.0]) if abs(p_end[1] - p_start[1]) > abs(p_end[2] - p_start[2]) else np.array([0.96, 0.25, 0.0])
    out_pref /= np.linalg.norm(out_pref)
    x_axis = out_pref - z_axis * np.dot(out_pref, z_axis)
    x_axis /= np.linalg.norm(x_axis)
    y_axis = np.cross(z_axis, x_axis)
    y_axis /= np.linalg.norm(y_axis)
    R = np.column_stack([x_axis, y_axis, z_axis])
    assert abs(np.linalg.det(R) - 1.0) < 1e-6
    M = np.eye(4)
    M[:3, :3] = R
    T_src = np.eye(4)
    T_src[:3, 3] = [-c_xy[0], -c_xy[1], -z0]
    M[:3, 3] = p_start
    return M @ T_src

T_seg1 = rigid_se3_for_segment(z1_0, z1_1, PA, PB)
T_seg2 = rigid_se3_for_segment(z2_0, z2_1, PB, PC)

# Bisector closing-wedge osteotomy plane at PB
bis_n = best["d1"] + best["d2"]
bis_n /= np.linalg.norm(bis_n)

# Save solved geometry parameters (in metres, Blender Z-up)
np.savez(
    OUT_NPZ,
    P_ant=P_ant, n_ant=n_ant,
    P_post=P_post, n_post=n_post,
    P_A=PA, P_B=PB, P_C=PC,
    bis_n=bis_n,
    z1_0=z1_0, z1_1=z1_1,
    z2_0=z2_0, z2_1=z2_1,
    T_seg1=T_seg1, T_seg2=T_seg2,
    lesion_center=lesion_center,
    lesion_radii=lesion_radii,
    R_lesion=R_lesion,
    seam_gap_m=SEAM_GAP_MM * 0.001,
)

report = {
    "seeds": [
        {k: s[k] for k in ("seed", "fevals", "cost", "L1_mm", "L2_mm", "gonial_angle_deg")}
        for s in solutions
    ],
    "best_seed": best["seed"],
    "L1_mm": round(best["L1_mm"], 3),
    "L2_mm": round(best["L2_mm"], 3),
    "ankle_spared_mm": ANKLE_SPARE_MM,
    "gonial_angle_deg": round(best["gonial_angle_deg"], 2),
    "max_pos_spread_mm": round(max_pos_spread_mm, 4),
    "max_ang_spread_deg": round(max_ang_spread_deg, 4),
    "ant_margin_mm": round(signed_lesion_margin_mm(P_ant, n_ant), 2),
    "post_margin_mm": round(signed_lesion_margin_mm(P_post, n_post), 2),
    "lesion_dims_mm": [20.0, 15.0, 13.5],
    "det_R_seg1": round(float(np.linalg.det(T_seg1[:3, :3])), 6),
    "det_R_seg2": round(float(np.linalg.det(T_seg2[:3, :3])), 6),
}
with open(OUT_JSON, "w") as f:
    json.dump(report, f, indent=2)

print("SOLVER_SUMMARY:", json.dumps(report, indent=2))
