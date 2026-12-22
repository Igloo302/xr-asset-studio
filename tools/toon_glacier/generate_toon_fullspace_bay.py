#!/usr/bin/env python3
"""
Generator for Asset 3: 360° Full Space Storybook Melt Bay Modular Kit (toon_fullspace_bay/)
Matching IMG_9531.jpeg & Prompt 3 specifications (1:1 XR physical meter scale).
"""

from __future__ import annotations

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from generate_toon_glacier_2026 import build_penguin, build_pine
from toon_glb_core import ToonGlbScene, Vec2


def gen_center_floe(out_dir: str) -> dict:
    scene = ToonGlbScene("ToonCenterFloe")
    scene.define_default_palette()

    # Main 7.5m diameter standing floe, top at y=0.0
    floe = scene.part("center_floe_mesh")
    poly: list[Vec2] = []
    segs = 28
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        r = 3.75 * (1.0 + 0.12 * math.sin(a * 3.0 + 0.5) + 0.06 * math.cos(a * 5.0))
        poly.append((r * math.cos(a), r * math.sin(a)))

    floe.begin_outline()
    floe.add_polygon_slab("Snow_Cream", "Snow_Shade", poly, 0.0, -0.55, mat_rim="Accent_Pink", rim_h=0.09, jitter=0.02)
    floe.end_outline("Outline_Navy", thickness=0.020)

    # 0.65m tall looking-up baby penguin at front-left (-1.1m, 0, -1.2m) -> ~1.6m from origin
    peng = scene.part("baby_penguin")
    build_penguin(peng, (-1.10, 0.0, -1.20), yaw=0.65, s=26.0)

    # 3 snowy wooden supply crates behind penguin
    crates = scene.part("supply_crates")
    crates.begin_outline()
    for cx, cy, cz, sz, ry in [(-1.65, 0.25, -1.75, 0.50, 0.2), (-1.15, 0.22, -1.90, 0.44, -0.3), (-1.42, 0.70, -1.82, 0.40, 0.45)]:
        crates.add_box("Warm_Wood", (cx, cy, cz), (sz, sz, sz), ry=ry)
        crates.add_box("Snow_Cream", (cx, cy + sz * 0.52, cz), (sz * 1.02, 0.08, sz * 1.02), ry=ry)
    crates.end_outline("Outline_Navy", thickness=0.018)

    # Warm lantern post
    lp = scene.part("lantern_post", translation=(-0.45, 0.0, -1.55))
    lp.begin_outline()
    lp.add_frustum("Wood_Dark", (0, 0.60, 0), 0.06, 0.05, 1.20, segs=10)
    lp.add_box("Wood_Dark", (0.18, 1.15, 0), (0.42, 0.07, 0.07))
    lp.add_ellipsoid("Warm_Light", (0.34, 0.98, 0), (0.12, 0.16, 0.12), rings=8, segs=12)
    lp.end_outline("Outline_Navy", thickness=0.016)
    lp.add_ellipsoid("Beacon_Halo", (0.34, 0.98, 0), (0.36, 0.36, 0.36), rings=8, segs=12)

    return scene.export_glb(os.path.join(out_dir, "toon_center_floe.glb"))


def gen_outer_floe_pack(out_dir: str) -> dict:
    scene = ToonGlbScene("ToonOuterFloePack")
    scene.define_default_palette()

    floe_coords = [
        (5.5, -3.5, 2.2), (7.2, 2.5, 1.9), (-5.8, -4.2, 2.4),
        (-7.5, 1.8, 2.0), (1.8, -7.8, 2.6), (-2.5, 6.8, 2.1),
    ]
    for i, (fx, fz, fr) in enumerate(floe_coords):
        fl = scene.part(f"outer_floe_{i}", translation=(fx, 0.0, fz))
        poly: list[Vec2] = []
        for s in range(8):
            a = 2.0 * math.pi * s / 8 + i * 0.6
            r = fr * (1.0 + 0.20 * math.sin(s * 2.3 + i))
            poly.append((r * math.cos(a), r * math.sin(a)))
        fl.begin_outline()
        fl.add_polygon_slab("Snow_Cream", "Snow_Shade", poly, -0.05, -0.45, mat_rim="Accent_Pink", rim_h=0.08, jitter=0.02)
        fl.end_outline("Outline_Navy", thickness=0.020)

    # Splash group
    sp = scene.part("splash_group", translation=(4.2, -0.1, -2.0))
    sp.begin_outline()
    for k in range(5):
        a = k * 0.5 - 1.0
        sp.add_ellipsoid("Crevice_Cyan", (math.cos(a) * 0.4, 0.35 + 0.25 * math.sin(k), math.sin(a) * 0.4), (0.14, 0.24, 0.10), rings=6, segs=10, rz=a * 0.4)
    sp.end_outline("Outline_Navy", thickness=0.016)
    sp.add_torus("Crevice_Cyan", (0, -0.02, 0), 1.1, 0.05, major_segs=24, minor_segs=6)

    # Weather buoy
    buoy = scene.part("weather_buoy", translation=(-5.2, 0.0, -5.8))
    buoy.begin_outline()
    buoy.add_frustum("Coral_Red", (0, 0.2, 0), 0.55, 0.45, 0.55, segs=14, rz=0.12)
    buoy.add_frustum("Snow_Cream", (-0.08, 0.70, 0), 0.45, 0.22, 0.65, segs=14, rz=0.12)
    buoy.add_frustum("Coral_Red", (-0.16, 1.25, 0), 0.22, 0.08, 0.55, segs=10, rz=0.12)
    buoy.end_outline("Outline_Navy", thickness=0.020)

    # Rowboat
    boat = scene.part("rowboat", translation=(3.2, 0.0, -6.5))
    boat.begin_outline()
    boat.add_ellipsoid("Warm_Wood", (0, 0.15, 0), (1.35, 0.42, 0.68), rings=10, segs=16, ry=0.35)
    boat.add_box("Wood_Dark", (0, 0.35, 0), (1.40, 0.12, 0.62), ry=0.35)
    boat.end_outline("Outline_Navy", thickness=0.020)

    return scene.export_glb(os.path.join(out_dir, "toon_outer_floe_pack.glb"))


def gen_cliff_waterfall_ring(out_dir: str) -> dict:
    scene = ToonGlbScene("ToonCliffWaterfallRing")
    scene.define_default_palette()

    cliffs = scene.part("cliff_ring")
    # 180° arc from -170° to -10° (front-facing semicircle around -Z)
    num_cliffs = 9
    for i in range(num_cliffs):
        t = i / (num_cliffs - 1)
        ang = -math.pi * (0.08 + 0.84 * t)
        rad = 26.0 + 5.0 * math.sin(i * 1.7)
        cx, cz = rad * math.cos(ang), rad * math.sin(ang)
        h = 18.0 + 7.5 * math.cos(i * 1.3)
        w = 8.5 + 2.0 * math.sin(i * 2.1)
        cliffs.begin_outline()
        cliffs.add_frustum("Crevice_Cyan" if i % 2 == 0 else "Snow_Shade", (cx, h * 0.45, cz), w, w * 0.62, h, segs=7, ry=ang, jitter=0.35)
        cliffs.add_frustum("Snow_Cream", (cx, h * 0.92, cz), w * 0.65, w * 0.48, h * 0.14, segs=7, ry=ang, jitter=0.2)
        cliffs.end_outline("Outline_Navy", thickness=0.10)

        # 3 waterfalls on cliffs 2, 4, 6
        if i in (2, 4, 6):
            inward = (-math.cos(ang) * (w * 0.55), 0.0, -math.sin(ang) * (w * 0.55))
            wx, wz = cx + inward[0], cz + inward[2]
            cliffs.add_ribbon("Melt_Teal", [(wx, h * 0.85, wz), (wx * 0.96, h * 0.45, wz * 0.96), (wx * 0.93, 0.2, wz * 0.93)], [2.2, 2.8, 3.6])
            cliffs.begin_outline()
            cliffs.add_ellipsoid("Snow_Cream", (wx * 0.93, 0.6, wz * 0.93), (2.6, 1.1, 2.2), rings=6, segs=10)
            cliffs.end_outline("Outline_Navy", thickness=0.08)

        # Mint pine clusters at cliff base flanks
        if i in (0, 1, 7, 8):
            px, pz = cx * 0.80, cz * 0.80
            build_pine(cliffs, (px, 0.0, pz), 75.0)
            build_pine(cliffs, (px + 2.5, 0.0, pz + 1.8), 60.0)

    # Cliff lighthouse on right-side cliff (i=1)
    lh_ang = -math.pi * (0.08 + 0.84 * (1 / (num_cliffs - 1)))
    lh_rad = 26.0 + 5.0 * math.sin(1.7)
    lh_h = 18.0 + 7.5 * math.cos(1.3)
    lh = scene.part("cliff_lighthouse", translation=(lh_rad * math.cos(lh_ang), lh_h * 0.98, lh_rad * math.sin(lh_ang)))
    lh.begin_outline()
    lh.add_frustum("Coral_Red", (0, 1.5, 0), 1.4, 1.2, 3.0, segs=18)
    lh.add_frustum("Snow_Cream", (0, 4.2, 0), 1.2, 1.0, 2.4, segs=18)
    lh.add_frustum("Coral_Red", (0, 6.4, 0), 1.0, 0.9, 2.0, segs=18)
    lh.add_frustum("Warm_Light", (0, 8.2, 0), 0.85, 0.85, 1.6, segs=16)
    lh.add_frustum("Coral_Red", (0, 9.8, 0), 1.2, 0.1, 1.6, segs=16)
    lh.end_outline("Outline_Navy", thickness=0.10)
    lh.add_ellipsoid("Beacon_Halo", (0, 8.2, 0), (3.4, 3.4, 3.4), rings=10, segs=14)

    return scene.export_glb(os.path.join(out_dir, "toon_cliff_waterfall_ring.glb"))


def gen_aurora_sky_ribbons(out_dir: str) -> dict:
    scene = ToonGlbScene("ToonAuroraSkyRibbons")
    scene.define_default_palette()

    for i in range(4):
        au = scene.part(f"aurora_{i}")
        mat = "Aurora_Pink_Soft" if i % 2 == 0 else "Aurora_Mint_Soft"
        y0 = 19.0 + i * 2.4
        spine = []
        widths = []
        for s in range(10):
            t = s / 9.0
            ang = -math.pi * (0.15 + 0.70 * t) + (i - 1.5) * 0.12
            rad = 24.0 + 3.0 * math.sin(t * math.pi * 2.0 + i)
            spine.append((rad * math.cos(ang), y0 + 2.5 * math.sin(t * math.pi + i), rad * math.sin(ang)))
            widths.append(2.5 + 1.8 * math.sin(t * math.pi))
        au.add_ribbon(mat, spine, widths)

    # Pale blue crescent moon
    moon = scene.part("crescent_moon", translation=(-4.5, 24.0, -24.0))
    moon.begin_outline()
    moon.add_ellipsoid("Moon_Blue", (0, 0, 0), (1.4, 1.4, 0.4), rings=10, segs=16)
    moon.end_outline("Outline_Navy", thickness=0.08)

    # 20 floating 4-point sparkle stars
    stars = scene.part("sparkles_dome")
    for k in range(20):
        ang = -math.pi * (0.05 + 0.90 * (k / 19.0))
        rad = 20.0 + (k % 3) * 3.5
        sy = 18.0 + (k % 5) * 2.6
        mat = "Warm_Light" if k % 2 == 0 else "Sparkle_White"
        stars.add_sparkle_star(mat, (rad * math.cos(ang), sy, rad * math.sin(ang)), 0.55 + (k % 3) * 0.2, ry=ang)

    return scene.export_glb(os.path.join(out_dir, "toon_aurora_sky_ribbons.glb"))


def generate_all(out_dir: str) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    return {
        "center_floe": gen_center_floe(out_dir),
        "outer_floe_pack": gen_outer_floe_pack(out_dir),
        "cliff_waterfall_ring": gen_cliff_waterfall_ring(out_dir),
        "aurora_sky_ribbons": gen_aurora_sky_ribbons(out_dir),
    }


if __name__ == "__main__":
    res = generate_all("preview/assets/toon_glacier/toon_fullspace_bay")
    print(json.dumps(res, indent=2, ensure_ascii=False))
