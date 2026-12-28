#!/usr/bin/env python3
"""Export ORION printable STL files, part STEP files and the assembly STEP."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cadquery as cq
import params as P
import parts
import assembly

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STL_DIR = os.path.join(ROOT, "cad", "exports", "stl")
STEP_PARTS = os.path.join(ROOT, "cad", "exports", "step", "parts")
STEP_ASSY = os.path.join(ROOT, "cad", "exports", "step")
QUANTITY = {"base_splice": 2, "flywheel": 2}


def export_part(name, shape, manifest):
    bb = shape.BoundingBox()
    # STL in print orientation: min Z on bed, original XY retained.
    stl_shape = shape.translate(cq.Vector(0, 0, -bb.zmin))
    stl_path = os.path.join(STL_DIR, f"orion_{name}.stl")
    cq.exporters.export(stl_shape, stl_path, tolerance=0.05, angularTolerance=0.2)
    step_path = os.path.join(STEP_PARTS, f"orion_{name}.step")
    cq.exporters.export(shape, step_path)
    vol_cm3 = shape.Volume() / 1000.0
    mat = P.PART_MATERIAL[name]
    mass_g = shape.Volume() * P.DENSITY[mat] / 1000.0  # mm3 * g/mm3? density given g/mm3: 1.24e-3 g/mm3
    # P.DENSITY is g/cm3? Defined 1.24e-3 with comment g/mm3; volume mm3 -> grams = vol_mm3*1.24e-3
    mass_g = shape.Volume() * P.DENSITY[mat]
    manifest["parts"].append({
        "name": name,
        "quantity": QUANTITY.get(name, 1),
        "material": mat,
        "volume_cm3": round(vol_cm3, 2),
        "mass_g_each": round(mass_g, 1),
        "bbox_mm": [round(bb.xlen, 2), round(bb.ylen, 2), round(bb.zlen, 2)],
        "stl": f"cad/exports/stl/orion_{name}.stl",
        "step": f"cad/exports/step/parts/orion_{name}.step",
        "stl_bytes": os.path.getsize(stl_path),
        "step_bytes": os.path.getsize(step_path),
    })


def main():
    t0 = time.time()
    os.makedirs(STL_DIR, exist_ok=True)
    os.makedirs(STEP_PARTS, exist_ok=True)
    for d in (STL_DIR, STEP_PARTS, STEP_ASSY):
        for f in os.listdir(d):
            if f.endswith((".stl", ".step")):
                os.remove(os.path.join(d, f))
    manifest = {"project": "ORION", "units": "mm", "printer_bed_assumed_mm": list(P.PRINTER_BED),
                "parts": []}
    built = parts.build_all()
    for name in parts.BUILDERS:
        shape = built[name].val()
        if not shape.isValid() or shape.Volume() <= 0 or len(built[name].solids().vals()) != 1:
            raise RuntimeError(f"invalid part: {name}")
        export_part(name, shape, manifest)
        print(f"exported {name}: {manifest['parts'][-1]['bbox_mm']} mm, {manifest['parts'][-1]['mass_g_each']} g", flush=True)
    # STEP assemblies
    asm = assembly.build_assembly(0.0, 0.0)
    asm_step = os.path.join(STEP_ASSY, "orion_assembly.step")
    asm.save(asm_step)
    manifest["assembly_step"] = "cad/exports/step/orion_assembly.step"
    manifest["assembly_step_bytes"] = os.path.getsize(asm_step)
    # articulated verification pose (pan 35 deg, tilt +15 deg)
    asm_pose = assembly.build_assembly(35.0, 15.0)
    pose_step = os.path.join(STEP_ASSY, "orion_assembly_articulated.step")
    asm_pose.save(pose_step)
    manifest["assembly_articulated_step"] = "cad/exports/step/orion_assembly_articulated.step"
    manifest["assembly_articulated_step_bytes"] = os.path.getsize(pose_step)
    manifest["total_printed_parts_counted"] = sum(p["quantity"] for p in manifest["parts"])
    manifest["total_printed_mass_g"] = round(sum(p["mass_g_each"] * p["quantity"] for p in manifest["parts"]), 1)
    manifest["build_seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(ROOT, "cad", "exports", "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"done: {len(manifest['parts'])} unique STL/STEP parts, total printed mass {manifest['total_printed_mass_g']} g, {manifest['build_seconds']} s")


if __name__ == "__main__":
    main()
