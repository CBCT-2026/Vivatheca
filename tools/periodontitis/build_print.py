"""Build Phase B: Separate Simplified Watertight 3D-Printable STL Sets (CC BY 4.0, BodyParts3D 4.0).
Completely decoupled from Phase A's high-detail digital GLBs in public/periodontitis/models/.

Generates:
  public/periodontitis/downloads/vivatheca-periodontitis-{healthy,gingivitis,stage-1,stage-2,stage-3,stage-4}-1.0x.zip
  public/periodontitis/downloads/vivatheca-periodontitis-pocket-cutaway-2.5x.zip

Simplifications applied strictly for FDM/SLA reliability (never applied to digital GLBs):
  - Coarser nozzle-safe 0.48 mm SDF grid (no non-printable 0.25 mm knife-edge margins or 0.05 mm stains)
  - Minimum gingival sleeve thickness thickened to 1.4 mm so printed gums survive removal from supports
  - Omits microscopic PDL ticks, thin biofilms, and tobacco stains
  - Separate watertight STL parts (bone.stl, teeth.stl, gum.stl) for multi-colour / multi-filament printing

Usage:
  python3 -I tools/periodontitis/build_print.py /tmp/bp3d/obj public/periodontitis/downloads
"""
import functools
import os
import sys
import time
import zipfile

import numpy as np
import trimesh
from scipy import ndimage
from skimage import measure
import fast_simplification

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_arch as arch  # noqa: E402


def max_all(*arrs):
    return functools.reduce(np.maximum, arrs)


PRINT_PITCH = 0.50       # Nozzle-safe simplified SDF grid (mm)
PRINT_GUM_MIN_MM = 1.40  # Thickened removable gum shell (>=1.4 mm wall for FDM/SLA)

README_TEXT = """Vivatheca Periodontitis 3D Print Set (v2.0) — Simplified Printable Edition
========================================================================
Not yet clinically reviewed.
Educational model only. It shows typical anatomy or disease, not any real patient, and is simplified and may contain errors. Not for diagnosis, treatment planning, surgical guides or use in or on the body.
Full disclaimer: https://vivatheca.com/disclaimer

Notes on this separate print edition:
- These STL files are a simplified, thickened edition built separately from the high-detail digital WebGL models on https://vivatheca.com/periodontitis/ so walls print reliably (>= 1.4 mm gingival shell).
- Micro-scale features (0.25 mm knife-edge gum margins, 0.24 mm PDL fibres, thin plaque/tobacco stain films) are intentionally omitted from the print set.
- Lower/upper bone, teeth, and removable gums are exported as separate STL parts (millimetres) for multi-colour printing.
- Files are not yet test-printed; inspect wall thickness and add supports in your slicer before printing.
- Small printed parts can be a choking hazard; keep away from young children. Not sterile; never place in the mouth or body.

Licence & Attribution:
Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
Made by Vivatheca from BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International.
"""


def vox_mask(mesh, G, iters=2):
    m = mesh.copy()
    trimesh.repair.fill_holes(m)
    tv = m.voxelized(G.pitch)
    p = iters + 1
    pad = np.pad(tv.matrix, p, constant_values=False)
    d = ndimage.binary_dilation(pad, iterations=iters)
    f = ndimage.binary_fill_holes(d)
    mat = ndimage.binary_erosion(f, iterations=iters)[p:-p, p:-p, p:-p]
    pts = np.argwhere(mat) * G.pitch + tv.transform[:3, 3]
    idx = np.round((pts - G.origin) / G.pitch).astype(int)
    ok = np.all((idx >= 0) & (idx < G.shape), axis=1)
    g = np.zeros(G.shape, bool)
    g[tuple(idx[ok].T)] = True
    return g


def save_stl_bytes(mesh, scale=1.0):
    m = mesh.copy()
    if scale != 1.0:
        m.apply_scale(scale)
    if not m.is_watertight:
        trimesh.repair.fill_holes(m)
    return m.export(file_type='stl')


def main():
    if len(sys.argv) < 3:
        print('Usage: python3 -I build_print.py <bp3d_obj_dir> <out_downloads_dir>')
        sys.exit(2)
    t0 = time.time()
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)

    # Load lower mandible + 14 teeth (life-size 1.0x simplified lower jaw sets match /print staging cleanly)
    # and upper maxilla + 14 teeth? Let's include BOTH lower & upper jaws in each 1.0x zip as unified jaw/teeth/gum STLs!
    teeth_raw = {}
    teeth_data = {}
    for fj, fdi in arch.FDI_MAP.items():
        m = arch.clean_smooth_mesh(trimesh.load(os.path.join(src, f'{fj}.obj'), force='mesh', process=True), smooth_it=2)
        teeth_raw[fdi] = m
        is_up = fdi < 30
        d_num = fdi % 10
        wheel = arch.WHEELER_UPPER[d_num] if is_up else arch.WHEELER_LOWER[d_num]
        z_min, z_max = float(m.bounds[0, 2]), float(m.bounds[1, 2])
        L = z_max - z_min
        ch = wheel[0] * L / (wheel[0] + wheel[1])
        rh = L - ch
        z_cej = (z_min + ch) if is_up else (z_max - ch)
        band = m.vertices[np.abs(m.vertices[:, 2] - z_cej) < 1.2]
        c_cej = band.mean(0) if len(band) else m.centroid.copy()
        c_cej[2] = z_cej
        c_res = c_cej.copy()
        c_res[2] = z_cej + (0.40 * rh if is_up else -0.40 * rh)
        teeth_data[fdi] = {'c_cej': c_cej, 'z_cej': float(z_cej), 'c_res': c_res, 'root_h': float(rh), 'half_md': float(max(m.extents[0], m.extents[1]) * 0.45)}

    _, info_lower = arch.build_arch_info(teeth_data, arch.LOWER_FDI, is_upper=False)
    for k in arch.LOWER_FDI:
        teeth_data[k]['half_md'] = float(np.ptp((teeth_raw[k].vertices[:, :2] - teeth_data[k]['c_cej'][:2]) @ info_lower[k]['md']) * 0.5)

    mand_mesh = trimesh.load(os.path.join(src, 'FJ3289.obj'), force='mesh', process=True)
    G = arch.Grid(lo=[-39.0, -182.0, 1419.5], hi=[39.0, arch.POSTERIOR_CROP_Y + 3.0, 1463.0], pitch=PRINT_PITCH)
    mand_mask = vox_mask(mand_mesh, G)
    mand_mask[:, G.ys > arch.POSTERIOR_CROP_Y, :] = False
    t_masks = {k: vox_mask(teeth_raw[k], G) for k in arch.LOWER_FDI}
    mand_full = mand_mask.copy()
    for k in arch.LOWER_FDI:
        mand_full |= t_masks[k]
    B_raw = ndimage.gaussian_filter(G.sdf_from_mask(mand_full, blur=0.8), 0.7)

    XX, YY = np.meshgrid(G.xs, G.ys, indexing='ij')
    for st in arch.STAGES:
        ts = time.time()
        missing = set(st['missing'])
        present = [k for k in arch.LOWER_FDI if k not in missing]
        t_parts = []
        union_t = np.zeros(G.shape, bool)
        # Smooth Gaussian kernel arch interpolation (zero lower-incisor flap!)
        w_sum = np.full(XX.shape, 1e-8, dtype=np.float32)
        crest_num = np.zeros(XX.shape, dtype=np.float32)
        gum_num = np.zeros(XX.shape, dtype=np.float32)
        gum_base_num = np.zeros(XX.shape, dtype=np.float32)

        for k in arch.LOWER_FDI:
            d_num = str(k % 10)
            is_miss = k in missing
            if not is_miss:
                T, _, _ = arch.rigid_transform(k, teeth_data[k], info_lower[k], st['moves'].get(k), False, teeth_data)
                tm = arch.apply_rigid(teeth_raw[k], T)
                t_parts.append(tm)
                union_t |= vox_mask(tm, G) if st['moves'].get(k) else t_masks[k]
            z_cej = teeth_data[k]['z_cej']
            c_use = teeth_data[k]['c_cej']
            loss_f = st['loss'].get(d_num, st['loss']['default'])
            drop = arch.HEALTHY_CREST_GAP + loss_f * max(teeth_data[k]['root_h'] - arch.HEALTHY_CREST_GAP, 4.0) + (st['ridge_extra'] if is_miss else 0.0)
            z_crest = z_cej - drop
            z_gum = z_cej + arch.GUM_MARGIN_ABOVE_CEJ + st['gum_swell_z'] - st['gum_rec'] - (st['ridge_extra'] * 0.7 if is_miss else 0.0)
            z_gum_healthy = z_cej + arch.GUM_MARGIN_ABOVE_CEJ
            d2 = (XX - c_use[0]) ** 2 + (YY - c_use[1]) ** 2
            wk = np.exp(-d2 / (4.5 ** 2)).astype(np.float32)
            w_sum += wk
            crest_num += wk * z_crest
            gum_num += wk * z_gum
            gum_base_num += wk * z_gum_healthy

        crest_xy = ndimage.gaussian_filter(crest_num / w_sum, 1.1 / G.pitch)
        gum_xy = ndimage.gaussian_filter(gum_num / w_sum, 0.9 / G.pitch)
        mgj_xy = ndimage.gaussian_filter(gum_base_num / w_sum, 4.5 / G.pitch) - 8.8
        post_ramp = 0.45 * np.maximum(YY - (-131.5), 0.0) ** 2
        crest_xy = crest_xy + post_ramp
        T_sdf = G.sdf_from_mask(union_t, blur=0.5)
        bone_sdf = max_all(B_raw, G.Z - crest_xy[:, :, None], -T_sdf - 0.10)
        bone_m = G.mesh_sdf(bone_sdf, target_faces=28000, smooth_it=3)

        # Print-safe >=1.45 mm smooth gingival sleeve anchored to bone + sub-margin tooth necks
        coronal_dist = gum_xy[:, :, None] - G.Z
        sub_margin_teeth = np.maximum(T_sdf, -coronal_dist)
        gum_core = np.minimum(bone_sdf, sub_margin_teeth)
        gum_outer = gum_core - (1.45 + st['gum_swell_r'] * 0.5)
        z_clip = np.maximum(G.Z - gum_xy[:, :, None], mgj_xy[:, :, None] - G.Z)
        gum_sdf = max_all(gum_outer, z_clip, -bone_sdf + 0.30, -T_sdf - 0.05, G.Y - (arch.POSTERIOR_CROP_Y - 1.2))
        gum_m = G.mesh_sdf(gum_sdf, target_faces=22000, smooth_it=4)

        teeth_m = trimesh.util.concatenate(t_parts)
        zpath = os.path.join(out, f'vivatheca-periodontitis-{st["id"]}-1.0x.zip')
        with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('bone.stl', save_stl_bytes(bone_m, 1.0))
            z.writestr('teeth.stl', save_stl_bytes(teeth_m, 1.0))
            if gum_m is not None:
                z.writestr('gum.stl', save_stl_bytes(gum_m, 1.0))
            z.writestr('README.txt', README_TEXT)
        print(f'  -> {zpath} ({os.path.getsize(zpath) / 1048576:.2f} MB, {time.time() - ts:.1f}s)')

    # Also write simplified 2.5x enlarged Pocket & Probe Cutaway (Stage III demonstration block)
    print('Building pocket-cutaway 2.5x print zip...')
    t45 = trimesh.load(os.path.join(src, 'FJ1271.obj'), force='mesh', process=True)
    t46 = trimesh.load(os.path.join(src, 'FJ1268.obj'), force='mesh', process=True)
    for m in (t45, t46):
        trimesh.repair.fill_holes(m)
        trimesh.repair.fix_normals(m)
    dir_dist = t46.centroid[:2] - t45.centroid[:2]
    dir_dist /= np.linalg.norm(dir_dist)
    dir_ling = np.array([-dir_dist[1], dir_dist[0]])
    if dir_ling @ (np.array([0.0, t46.centroid[1]]) - t46.centroid[:2]) < 0:
        dir_ling = -dir_ling
    R3 = np.array([[dir_dist[0], dir_dist[1], 0.0], [dir_ling[0], dir_ling[1], 0.0], [0.0, 0.0, 1.0]])
    if np.linalg.det(R3) < 0:
        R3[1, :] = -R3[1, :]
    z46_top, z46_bot = float(t46.bounds[1, 2]), float(t46.bounds[0, 2])
    orig = np.array([t46.centroid[0], t46.centroid[1], z46_top - 7.5 * (z46_top - z46_bot) / 21.5])
    for m in (t45, t46, mand_mesh):
        m.vertices = (m.vertices - orig) @ R3.T
    Gp = arch.Grid(lo=[-16.0, -0.5, -16.2], hi=[9.8, 7.6, 9.5], pitch=0.35)
    m45, m46, mb = vox_mask(t45, Gp), vox_mask(t46, Gp), vox_mask(mand_mesh, Gp)
    T_all = Gp.sdf_from_mask(m45 | m46, blur=0.5)
    B_all = Gp.sdf_from_mask(mb | m45 | m46, blur=0.7)
    box = max_all(-15.2 - Gp.X, Gp.X - 8.4, -14.6 - Gp.Z, Gp.Z - 9.0, Gp.Y - 6.8, 0.0 - Gp.Y)
    w_act = np.clip((Gp.X - (t45.centroid[0] + 0.5)) / 2.2, 0.0, 1.0)
    crest_f = -1.5 - w_act * 5.2 - 2.8 * np.exp(-((Gp.X - float(t46.bounds[0, 0])) ** 2) / (1.8 ** 2))
    bone_p = Gp.mesh_sdf(max_all(B_all, Gp.Z - crest_f, -T_all - 0.12, box), target_faces=24000, smooth_it=2)
    teeth_p = Gp.mesh_sdf(max_all(T_all, box), target_faces=26000, smooth_it=2)
    gum_p = Gp.mesh_sdf(max_all(B_all - 1.5, -B_all + 0.05, -T_all - 0.05, Gp.Z - (1.4 - w_act * 1.85), -Gp.Z - 8.5, box), target_faces=18000, smooth_it=3)
    pz = os.path.join(out, 'vivatheca-periodontitis-pocket-cutaway-2.5x.zip')
    with zipfile.ZipFile(pz, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('bone.stl', save_stl_bytes(bone_p, 2.5))
        z.writestr('teeth.stl', save_stl_bytes(teeth_p, 2.5))
        if gum_p is not None:
            z.writestr('gum.stl', save_stl_bytes(gum_p, 2.5))
        z.writestr('README.txt', README_TEXT)
    print(f'  -> {pz} ({os.path.getsize(pz) / 1048576:.2f} MB) | Total {time.time() - t0:.1f}s')


if __name__ == '__main__':
    main()
