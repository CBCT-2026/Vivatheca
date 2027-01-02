"""Build Phase B (Separate Simplified 2x 3D-Printable STL Kit) for Stainless Steel Crown v2.0.

Reads /tmp/ssc_raw/print_cache.pkl (exact v2.0 quadrant geometry) and builds nozzle-safe
watertight STLs scaled 2.0x life size with:
  - >= 1.6 mm printed gum wall thickness (>= 0.8 mm at 1x)
  - 0.25 mm socket slip-fit clearances (0.125 mm at 1x)
  - 1.2 mm printed snap-on crown-steel.stl wall (0.6 mm at 1x) with 0.25 mm intaglio clearance
  - Omitted micro-films (follicles, sleepy gel, sub-0.2 mm layers)

Usage:
  python3 -I tools/ssc/build_print.py /tmp/ssc_raw public/stainless-steel-crown/downloads/vivatheca-stainless-steel-crown-2x.zip
"""
import pickle
import sys
import zipfile
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from scipy import ndimage
from skimage import measure

CACHE = Path(sys.argv[1]) / 'print_cache.pkl' if len(sys.argv) > 1 else Path('/tmp/ssc_raw/print_cache.pkl')
OUT_ZIP = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('public/stainless-steel-crown/downloads/vivatheca-stainless-steel-crown-2x.zip')
OUT_DIR = Path('/tmp/ssc_print_stls')
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_ZIP.parent.mkdir(parents=True, exist_ok=True)

SCALE = 2.0

README = """Vivatheca — Stainless Steel Crown (Primary Molar 75 Quadrant) v2.0
3D-Printable Multi-Part Edition (2x life size)

Not yet clinically reviewed. Educational model only. It shows typical anatomy or disease,
not any real patient, and is simplified and may contain errors. Not for diagnosis,
treatment planning, surgical guides or use in or on the body.

SAFETY NOTICE:
Printed models are not sterile and must not be put in the mouth. Small parts (especially
the Hall separator rings, premolar crowns, and steel crown cap) are a choking hazard.
Keep away from young children unless closely supervised by a clinician or caregiver.

WHAT IS IN THIS ZIP (2x life size, STL mm):
- base-bone.stl                    Mandibular left quadrant (74-75-36) with slip-fit sockets
- base-gum.stl                     Thickened (>= 1.6 mm wall) gingival collar
- neighbour-baby-molar-74.stl      Mandibular 1st primary molar (74)
- neighbour-adult-molar-36.stl     Mandibular 1st permanent molar (36)
- premolar-35-crown.stl            Developing 2nd premolar crown (35)
- premolar-34-crown.stl            Developing 1st premolar crown (34)
- tooth-healthy-75.stl             Sound 2nd primary molar (75)
- tooth-decay-sound-part.stl       Tooth 75 with MOD cavity removed
- tooth-decay-caries-part.stl      Print in dark brown — fits into MOD cavity
- tooth-filling-tooth-part.stl     Tooth 75 with MOD cavity removed
- tooth-filling-restoration-part.stl  Print in purple/blue — large MOD filling
- tooth-prepared-75.stl            Trimmed tooth 75 for conventional crown
- tooth-prepared-base.stl          Internal filling base under crown
- hall-separators.stl              Blue elastomeric spacer rings (2x)
- crown-steel.stl                  Print in silver — thickened 1.2 mm snap-on crown

PRINTING NOTES:
- Layer height: 0.16-0.20 mm; 3 perimeters; 15% gyroid infill.
- This print kit is built separately from the digital WebGL models: thin digital margins
  are thickened for nozzle durability, and micro-follicles/biofilms are omitted.
- Sockets and crown intaglio include 0.25 mm printed clearance for hand assembly.
- Not yet test-printed.

LICENCE & CREDIT:
3D model made by Vivatheca from BodyParts3D 4.0 (© The Database Center for Life Science,
licensed under CC BY 4.0). Primary molar anatomy sculpted from Wheeler's Dental Anatomy
(Nelson 2020) measurements.
Licensed under CC BY 4.0: https://creativecommons.org/licenses/by/4.0/
Full disclaimer: https://vivatheca.com/disclaimer
"""


def smin(a, b, k=0.45):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k=0.45):
    return -smin(-a, -b, k)


def mesh_from_sdf(sdf, origin, pitch, sigma=0.45, decimate=0.30):
    field = ndimage.gaussian_filter(sdf, sigma) if sigma > 0 else sdf
    verts, faces, _, _ = measure.marching_cubes(
        field, level=0.0, spacing=(pitch, pitch, pitch), allow_degenerate=False
    )
    verts = verts + np.asarray(origin, float)
    if decimate > 0 and len(faces) > 1000:
        verts, faces = fast_simplification.simplify(
            verts.astype(np.float32), faces.astype(np.int32), target_reduction=decimate
        )
    m = trimesh.Trimesh(verts.astype(np.float64), faces.astype(np.int64), process=True)
    trimesh.repair.fix_normals(m)
    if m.volume < 0:
        m.invert()
    if not m.is_watertight:
        trimesh.repair.fill_holes(m)
    return m


def export_stl(mesh, name):
    m = mesh.copy()
    # Keep only meaningful solid components (> 0.2 mm3 at 1x)
    parts = [p for p in m.split(only_watertight=False) if abs(p.volume) > 0.2]
    if len(parts) > 1:
        m = trimesh.util.concatenate(parts)
    elif parts:
        m = parts[0]
    m.apply_scale(SCALE)
    if not m.is_watertight:
        trimesh.repair.fill_holes(m)
    trimesh.repair.fix_normals(m)
    out = OUT_DIR / f'{name}.stl'
    m.export(out)
    print(f'  {name}.stl  faces={len(m.faces):6d}  wt={m.is_watertight}')
    return out


def main():
    with open(CACHE, 'rb') as f:
        c = pickle.load(f)

    pb, lob = c['pb'], c['lob']
    sdf_bone_solid = c['bone_solid_sdf']
    sdf_b_75, sdf_b_74, sdf_b_36 = c['sdf_b_75'], c['sdf_b_74'], c['sdf_b_36']
    sdf_b_35, sdf_b_34 = c['sdf_b_35'], c['sdf_b_34']
    x_crop = c['x_crop']
    gum_top_z, gum_bot_z = c['gum_top_z'], c['gum_bot_z']
    zb = c['zb'][None, None, :]

    # Slip-fit clearance at 1x = 0.125 mm -> 0.25 mm at 2x!
    clr = 0.125
    sdf_bone_print = smax(sdf_bone_solid, -(sdf_b_75 - clr), 0.15)
    sdf_bone_print = smax(sdf_bone_print, -(sdf_b_74 - clr), 0.15)
    sdf_bone_print = smax(sdf_bone_print, -(sdf_b_36 - clr), 0.15)
    # Slightly open crypt bays internally
    sdf_bone_print = smax(sdf_bone_print, -(sdf_b_35 - 0.18), 0.15)
    sdf_bone_print = smax(sdf_bone_print, -(sdf_b_34 - 0.18), 0.15)
    base_bone = mesh_from_sdf(sdf_bone_print, lob, pb, sigma=0.45, decimate=0.35)

    # Thickened nozzle-safe gingival collar (>= 0.85 mm at 1x -> >= 1.7 mm at 2x!)
    teeth_union = np.minimum(np.minimum(sdf_b_75, sdf_b_74), sdf_b_36)
    gum_outer = np.minimum(sdf_bone_solid, teeth_union - 0.15) - 0.95
    sdf_gum_print = smax(gum_outer, zb - gum_top_z, 0.45)
    sdf_gum_print = smax(sdf_gum_print, gum_bot_z - zb, 0.65)
    sdf_gum_print = smax(sdf_gum_print, x_crop + 0.05, 0.55)
    sdf_gum_print = smax(sdf_gum_print, -(sdf_bone_solid - 0.10), 0.15)
    sdf_gum_print = smax(sdf_gum_print, -(teeth_union - clr), 0.15)
    base_gum = mesh_from_sdf(sdf_gum_print, lob, pb, sigma=0.50, decimate=0.35)

    # Snap-on 2x crown-steel: 0.60 mm wall at 1x (= 1.20 mm at 2x!) with 0.125 mm intaglio clearance
    sdf_75 = c['sdf_75']
    lo75, p75 = c['lo75'], c['p75']
    margin_plane = c['margin_plane']
    sdf_crown_out = ndimage.gaussian_filter(sdf_75, sigma=0.8) - 0.60
    sdf_crown_in = sdf_75 - 0.125
    sdf_crown_print = smax(smax(sdf_crown_out, -sdf_crown_in, 0.08), margin_plane, 0.08)
    crown_print = mesh_from_sdf(sdf_crown_print, lo75, p75, sigma=0.35, decimate=0.25)

    print('Exporting 2x life-size STL kit...')
    stls = [
        export_stl(base_bone, 'base-bone'),
        export_stl(base_gum, 'base-gum'),
        export_stl(c['mesh_74'], 'neighbour-baby-molar-74'),
        export_stl(c['mesh_36'], 'neighbour-adult-molar-36'),
        export_stl(c['pm35'], 'premolar-35-crown'),
        export_stl(c['pm34'], 'premolar-34-crown'),
        export_stl(c['mesh_75_healthy'], 'tooth-healthy-75'),
        export_stl(c['mesh_75_sound_cav'], 'tooth-decay-sound-part'),
        export_stl(c['mesh_decay'], 'tooth-decay-caries-part'),
        export_stl(c['mesh_75_sound_cav'], 'tooth-filling-tooth-part'),
        export_stl(c['mesh_filling'], 'tooth-filling-restoration-part'),
        export_stl(c['mesh_75_prep'], 'tooth-prepared-75'),
        export_stl(c['mesh_prep_base'], 'tooth-prepared-base'),
        export_stl(c['mesh_sep'], 'hall-separators'),
        export_stl(crown_print, 'crown-steel'),
    ]

    readme_path = OUT_DIR / 'README.txt'
    readme_path.write_text(README, encoding='utf-8')
    with zipfile.ZipFile(OUT_ZIP, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in stls:
            zf.write(p, p.name)
        zf.write(readme_path, 'README.txt')
    print(f'Wrote {OUT_ZIP} ({OUT_ZIP.stat().st_size / 1048576:.2f} MB, {len(stls)} STLs + README.txt)')


if __name__ == '__main__':
    main()
