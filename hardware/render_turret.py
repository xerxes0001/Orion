#!/usr/bin/env python3
"""Render a headless, z-buffered CAD hero image of ORION (no display server needed).

Usage: python3 hardware/render_turret.py
Writes: hardware/orion_turret_render.png
"""
import argparse
import math
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "cad"))
import assembly  # noqa: E402

# Printed parts: blue PLA; flywheels amber; hardware in realistic colours.
PALETTE = {
    "base_left": (0.20, 0.33, 0.49),
    "base_right": (0.20, 0.33, 0.49),
    "base_splice": (0.17, 0.29, 0.44),
    "base_splice_front": (0.17, 0.29, 0.44),
    "base_splice_rear": (0.17, 0.29, 0.44),
    "bearing_clamp": (0.27, 0.43, 0.59),
    "pan_servo_bracket": (0.27, 0.43, 0.59),
    "pan_deck": (0.21, 0.43, 0.67),
    "yoke_left": (0.20, 0.47, 0.76),
    "yoke_right": (0.23, 0.50, 0.79),
    "tilt_servo_cap": (0.25, 0.47, 0.70),
    "cradle_frame": (0.32, 0.57, 0.83),
    "launcher_sled": (0.25, 0.48, 0.73),
    "barrel": (0.12, 0.24, 0.39),
    "flywheel": (0.92, 0.55, 0.18),
    "flywheel_top": (0.92, 0.55, 0.18),
    "flywheel_bottom": (0.92, 0.55, 0.18),
    "hopper_magazine": (0.43, 0.66, 0.84),
    "feed_chute": (0.36, 0.59, 0.82),
    # Reference hardware envelopes
    "pan_servo_ref": (0.16, 0.17, 0.20),
    "tilt_servo_ref": (0.16, 0.17, 0.20),
    "motor_130_top": (0.20, 0.21, 0.24),
    "motor_130_bottom": (0.20, 0.21, 0.24),
    "motor_shaft_top": (0.72, 0.75, 0.79),
    "motor_shaft_bottom": (0.72, 0.75, 0.79),
    "pan_bearing_ref": (0.63, 0.67, 0.72),
    "bearing_608_ref": (0.66, 0.70, 0.75),
    "pan_horn_ref": (0.95, 0.72, 0.22),
    "tilt_horn_ref": (0.95, 0.72, 0.22),
    "battery_3s_ref": (0.82, 0.28, 0.22),
    "relay_module_ref": (0.16, 0.48, 0.33),
    "esp32_ref": (0.12, 0.38, 0.29),
    "rubber_foot_1": (0.08, 0.09, 0.10),
    "rubber_foot_2": (0.08, 0.09, 0.10),
    "rubber_foot_3": (0.08, 0.09, 0.10),
    "rubber_foot_4": (0.08, 0.09, 0.10),
}

# Per-part specular strength and exponent (matte PLA default).
SPECULAR = {
    "pan_horn_ref": (0.35, 34),
    "tilt_horn_ref": (0.35, 34),
    "pan_bearing_ref": (0.22, 40),
    "bearing_608_ref": (0.22, 40),
    "motor_shaft_top": (0.22, 40),
    "motor_shaft_bottom": (0.22, 40),
    "pan_servo_ref": (0.12, 24),
    "tilt_servo_ref": (0.12, 24),
    "motor_130_top": (0.14, 26),
    "motor_130_bottom": (0.14, 26),
    "barrel": (0.10, 24),
}


def norm(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v)
    return v / n if n else v


def make_background(width, height):
    """Soft cool-grey studio gradient with a gentle glow and vignette."""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    u = xx / max(1, width - 1)
    v = yy / max(1, height - 1)
    top = np.array([0.955, 0.972, 0.990], np.float32)
    bottom = np.array([0.835, 0.880, 0.930], np.float32)
    bg = top[None, None, :] * (1 - v[..., None]) + bottom[None, None, :] * v[..., None]
    r = np.sqrt(((u - 0.52) / 0.62) ** 2 + ((v - 0.46) / 0.72) ** 2)
    bg += (np.clip(1.0 - r, 0.0, 1.0) ** 2 * 0.075)[..., None]
    vig = 1.0 - 0.07 * (u - 0.5) ** 2 * 4 - 0.06 * (v - 0.5) ** 2 * 4
    return np.clip(bg * vig[..., None], 0, 1)


def build_mesh(scene, tolerance, angular_tolerance):
    """Tessellate scene shapes into outward-oriented, flat-shaded triangles."""
    tris_all, normals_all, colors_all = [], [], []
    spec_all, power_all = [], []
    counts = {}
    for group in scene.values():
        for name, shape in group.items():
            try:
                verts, faces = shape.tessellate(tolerance, angular_tolerance)
            except Exception:
                continue
            if not faces:
                continue
            V = np.array([[v.x, v.y, v.z] for v in verts], dtype=np.float64)
            F = np.array(faces, dtype=np.int32)
            a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
            signed_volume = np.einsum("ij,ij->i", a, np.cross(b - c, a - c)).sum() / 6.0
            if signed_volume < 0:
                F = F[:, [0, 2, 1]]
            a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
            nvec = np.cross(b - a, c - a)
            nlen = np.linalg.norm(nvec, axis=1)
            keep = nlen > 1e-9
            a, b, c, nvec, nlen = a[keep], b[keep], c[keep], nvec[keep], nlen[keep]
            if not len(a):
                continue
            nvec /= nlen[:, None]
            color = np.array(PALETTE.get(name, (0.45, 0.55, 0.68)), dtype=np.float64)
            spec, power = SPECULAR.get(name, (0.03, 18))
            tris_all.append(np.stack([a, b, c], axis=1))
            normals_all.append(nvec)
            colors_all.append(np.broadcast_to(color, (len(a), 3)).copy())
            spec_all.append(np.full(len(a), spec))
            power_all.append(np.full(len(a), power))
            counts[name] = counts.get(name, 0) + len(a)
    return (
        np.concatenate(tris_all),
        np.concatenate(normals_all),
        np.concatenate(colors_all),
        np.concatenate(spec_all),
        np.concatenate(power_all),
        counts,
    )


def render(width=1200, height=1500, supersample=2, preview=False, tolerance=0.28,
           angular_tolerance=0.32):
    t0 = time.time()
    scene = assembly.build_scene(0.0, 0.0, include_refs=True)
    tris, normals, colors, specs, powers, counts = build_mesh(
        scene, tolerance, angular_tolerance)
    cout = f"  {len(tris)} triangles"
    top_shapes = sorted(counts.items(), key=lambda kv: -kv[1])[:5]
    print(f"scene built in {time.time() - t0:.1f} s;{cout} (largest: {top_shapes})")

    # Camera: front-right three-quarter view (+Y is forward, +X is right, +Z is up).
    target = np.array([0.0, 2.0, 144.0])
    view = norm([0.86, 1.36, 0.76])  # target -> camera
    world_up = np.array([0.0, 0.0, 1.0])
    right = norm(np.cross(world_up, view))
    up_cam = norm(np.cross(view, right))
    rel = tris - target
    xc = rel @ right
    yc = rel @ up_cam
    zc = rel @ view

    # Backface culling.
    ndotv = normals @ view
    front = ndotv > 1e-5
    tris, normals, colors, specs, powers = (
        tris[front], normals[front], colors[front], specs[front], powers[front])
    xc, yc, zc, ndotv = xc[front], yc[front], zc[front], ndotv[front]

    # Key upper-left-front light, soft fill from right-front, subtle rim.
    key = norm(0.55 * view + 0.62 * up_cam - 0.52 * right)
    fill = norm(0.35 * view - 0.15 * up_cam + 0.85 * right)
    d_key = np.clip(normals @ key, 0, None)
    d_fill = np.clip(normals @ fill, 0, None)
    intensity = 0.30 + 0.60 * d_key + 0.20 * d_fill
    intensity += 0.09 * np.clip(1.0 - ndotv, 0, 1) ** 2.2
    halfvec = norm(key + view)
    spec = np.clip(normals @ halfvec, 0, None) ** powers * specs
    rgb = np.clip(colors * intensity[:, None] + spec[:, None] * 0.55, 0, 1)
    rgb8 = (rgb * 255.0 + 0.5).astype(np.uint8)

    # Fit projection into the framed canvas.
    hs, ws = height * supersample, width * supersample
    avail_w = ws * 0.80
    avail_h = hs * 0.73
    xmin, xmax = xc.min(), xc.max()
    ymin, ymax = yc.min(), yc.max()
    scale = min(avail_w / (xmax - xmin), avail_h / (ymax - ymin))
    cx, cy = ws * 0.50, hs * 0.515
    sx = cx + (xc - (xmin + xmax) / 2.0) * scale
    sy = cy - (yc - (ymin + ymax) / 2.0) * scale

    canvas = (make_background(ws, hs) * 255.0 + 0.5).astype(np.uint8)
    zbuf = np.full((hs, ws), -1e9, dtype=np.float32)
    zs = zc.astype(np.float32)
    drawn = 0

    # Per-triangle z-buffer rasteriser (orthographic projection -> linear depth).
    for i in range(len(tris)):
        x0, x1, x2 = sx[i]
        y0, y1, y2 = sy[i]
        minx = max(int(math.floor(min(x0, x1, x2))), 0)
        maxx = min(int(math.ceil(max(x0, x1, x2))), ws - 1)
        miny = max(int(math.floor(min(y0, y1, y2))), 0)
        maxy = min(int(math.ceil(max(y0, y1, y2))), hs - 1)
        if maxx < minx or maxy < miny:
            continue
        x0, y0, x1, y1, x2, y2 = map(float, (x0, y0, x1, y1, x2, y2))
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        X, Y = np.meshgrid(
            np.arange(minx, maxx + 1, dtype=np.float32) + 0.5,
            np.arange(miny, maxy + 1, dtype=np.float32) + 0.5,
        )
        l0 = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / den
        l1 = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / den
        l2 = 1.0 - l0 - l1
        mask = (l0 >= -1e-5) & (l1 >= -1e-5) & (l2 >= -1e-5)
        if not mask.any():
            continue
        z = l0 * zs[i, 0] + l1 * zs[i, 1] + l2 * zs[i, 2]
        sub_z = zbuf[miny:maxy + 1, minx:maxx + 1]
        upd = mask & (z > sub_z)
        if not upd.any():
            continue
        sub_z[upd] = z[upd]
        canvas[miny:maxy + 1, minx:maxx + 1][upd] = rgb8[i]
        drawn += 1

    img = Image.fromarray(canvas, "RGB")
    if supersample != 1:
        img = img.resize((width, height), Image.LANCZOS)

    if preview:
        out = "/tmp/opencode/orion_preview.png"
    else:
        out = os.path.join(ROOT, "hardware", "orion_turret_render.png")
        add_caption(img)

    img.save(out, optimize=True)
    print(f"rasterised {drawn} front faces in {time.time() - t0:.1f} s -> {out} "
          f"({os.path.getsize(out)} bytes)")
    return out


def add_caption(img):
    """Draw the wordmark, subtitle and footer onto the final image."""
    draw = ImageDraw.Draw(img)
    width, height = img.size
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    regular = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    try:
        f_title = ImageFont.truetype(bold, 76)
        f_sub = ImageFont.truetype(regular, 23)
        f_small = ImageFont.truetype(regular, 17)
    except OSError:
        f_title = f_sub = f_small = ImageFont.load_default()
    x, y = 62, 48
    for char in "ORION":
        draw.text((x, y), char, font=f_title, fill=(20, 39, 64))
        x += draw.textlength(char, font=f_title) + 7
    draw.rounded_rectangle((64, 142, 136, 146), radius=2, fill=(220, 146, 48))
    draw.text((64, 158),
              "Automated BB turret  ·  MG996R pan/tilt  ·  dual-flywheel launcher",
              font=f_sub, fill=(59, 81, 106))
    caption = "ORION CAD assembly render  ·  v1.1.0"
    tw = draw.textlength(caption, font=f_small)
    draw.text((width - 62 - tw, height - 54), caption, font=f_small,
              fill=(93, 112, 134))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="write low-res preview to /tmp/opencode")
    parser.add_argument("--w", type=int, default=1200, help="output width")
    parser.add_argument("--h", type=int, default=1500, help="output height")
    parser.add_argument("--ss", type=int, default=2, help="supersampling factor")
    args = parser.parse_args()
    if args.preview:
        render(width=800, height=1000, supersample=1, preview=True)
    else:
        render(width=args.w, height=args.h, supersample=args.ss, preview=False)


if __name__ == "__main__":
    main()
