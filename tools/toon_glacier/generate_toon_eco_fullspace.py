#!/usr/bin/env python3
"""
Generate all six 1:1 real-world human-scale Full Space Storybook Toon scenes
corresponding to the desktop eco-biome dioramas:
  - toon_eco_polar_fullspace.glb
  - toon_eco_amazon_fullspace.glb
  - toon_eco_savanna_fullspace.glb
  - toon_eco_alpine_fullspace.glb
  - toon_eco_valley_fullspace.glb
  - toon_eco_beach_fullspace.glb

Origin (0, 0, 0) in every scene is the viewer's standing position (Y = 0),
with eye height ~1.55m looking toward -Z.
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys
from typing import Callable, Dict, List, Tuple

sys.path.insert(0, os.path.dirname(__file__))
from generate_toon_eco_series import (  # noqa: E402
    add_flower_tuft,
    build_compact_island,
    build_deer,
    build_elephant,
    build_giraffe,
    build_macaw,
    build_sea_lagoon_png,
    build_sea_turtle,
    build_snow_hare,
    build_tree_frog,
    define_eco_palette,
    qs,
)
from generate_toon_glacier_2026 import (  # noqa: E402
    build_penguin,
    build_pine,
    build_polar_bear,
)
from toon_glb_core import ToonGlbScene, Vec2, Vec3, rot_y  # noqa: E402

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_MODELS = os.path.join(REPO_ROOT, "app", "src", "main", "assets", "models")

MAX_FULLSPACE_KB = 3500.0


def add_crate_stack(part, pos: Vec3, scale: float = 1.0) -> None:
    x, y, z = pos
    s = 0.56 * scale
    part.begin_outline()
    part.add_box("Warm_Wood", (x - s * 0.58, y + s * 0.5, z), (s, s, s), ry=0.18)
    part.add_box("Mint_Pine", (x + s * 0.58, y + s * 0.44, z + s * 0.14), (s * 0.9, s * 0.88, s * 0.9), ry=-0.14)
    part.add_box("Warm_Wood", (x, y + s * 1.38, z + s * 0.06), (s * 0.86, s * 0.84, s * 0.86), ry=0.42)
    part.add_box("Snow_Cream", (x, y + s * 1.83, z + s * 0.06), (s * 0.90, 0.08 * scale, s * 0.90), ry=0.42)
    part.end_outline("Outline_Navy", thickness=0.025 * scale)


def add_sky_stars(scene: ToonGlbScene, count: int = 14, y_min: float = 14.0, color_a: str = "Warm_Light", color_b: str = "Sparkle_White") -> None:
    stars = scene.part("sparkles_group")
    for k in range(count):
        ang = -math.pi * (0.05 + 0.90 * (k / max(1, count - 1)))
        rad = 17.5 + (k % 3) * 3.0
        sy = y_min + (k % 5) * 2.2
        mat = color_a if k % 2 == 0 else color_b
        stars.add_sparkle_star(mat, (rad * math.cos(ang), sy, rad * math.sin(ang)), 0.42 + (k % 3) * 0.16, ry=ang)


# ---------------------------------------------------------------------------
# 1. POLAR GLACIER FULL SPACE (1:1)
# ---------------------------------------------------------------------------
def generate_polar_fullspace(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoPolarFullSpace")
    define_eco_palette(scene)

    lagoon_png = build_sea_lagoon_png(512)
    scene.define_material("Sea_Textured", "#3AD4DA", alpha=0.86, double_sided=True, png_bytes=lagoon_png)

    y_water = -0.35
    y_left = 0.0
    y_right = 0.25
    y_upper = 1.45

    lagoon = scene.part("lagoon_sea")
    lagoon_poly: List[Vec2] = [
        (-19.5, 14.0), (19.5, 14.0), (22.0, -4.0), (18.0, -22.0),
        (-18.0, -22.0), (-22.0, -4.0),
    ]
    lagoon.add_polygon_slab("Sea_Textured", "Melt_Deep", lagoon_poly, y_water, y_water - 0.55, jitter=0.04)

    islands = scene.part("island_base")
    left_poly: List[Vec2] = [
        (-4.8, 1.4), (-4.2, 3.6), (-1.4, 4.2), (1.8, 3.2),
        (2.3, 0.4), (1.6, -3.2), (-0.8, -4.8), (-4.2, -3.6),
    ]
    right_poly: List[Vec2] = [
        (3.4, 3.2), (7.6, 3.6), (10.4, 1.2), (10.8, -2.4),
        (8.6, -5.2), (4.6, -5.6), (3.1, -2.8), (3.8, 0.4),
    ]
    upper_poly: List[Vec2] = [
        (-7.6, -5.0), (-6.8, -12.8), (-1.2, -14.6), (6.8, -13.2),
        (9.2, -7.8), (5.8, -4.6), (0.6, -5.2), (-3.8, -4.8),
    ]
    islands.begin_outline()
    islands.add_polygon_slab("Snow_Cream", "Snow_Shade", left_poly, y_left, y_water - 0.35, mat_rim="Accent_Pink", rim_h=0.10, jitter=0.03)
    islands.add_polygon_slab("Snow_Cream", "Snow_Shade", right_poly, y_right, y_water - 0.35, mat_rim="Accent_Pink", rim_h=0.10, jitter=0.03)
    islands.add_polygon_slab("Snow_Cream", "Snow_Shade", upper_poly, y_upper, y_left - 0.15, mat_rim="Accent_Pink", rim_h=0.11, jitter=0.035)
    islands.end_outline("Outline_Navy", thickness=0.045)

    chasm_poly: List[Vec2] = [
        (1.6, 3.2), (3.4, 3.2), (3.8, 0.4), (3.1, -2.8),
        (1.6, -4.6), (-0.8, -4.8), (1.6, -3.2), (2.3, 0.4),
    ]
    islands.add_polygon_slab("Crevice_Cyan", "Melt_Teal", chasm_poly, y_water + 0.06, y_water - 0.25, jitter=0.02)

    icicle_pts = [
        (-3.6, 3.3), (-2.2, 3.9), (-0.4, 3.7), (1.2, 2.8),
        (4.2, 3.1), (6.4, 3.3), (8.8, 2.1),
    ]
    islands.begin_outline()
    for ix, iz in icicle_pts:
        h = 1.05 + 0.35 * math.sin(ix * 1.4)
        islands.add_frustum("Crevice_Cyan", (ix, y_water - 0.15 - h * 0.35, iz), 0.03, 0.22, h, segs=8)
    islands.end_outline("Outline_Navy", thickness=0.025)

    outer_floes = [
        (-1.2, 5.4, 0.85, 0.38), (0.9, 6.2, 1.05, 0.42), (2.8, 5.1, 0.78, 0.34),
        (-3.6, 5.2, 0.92, 0.36), (6.4, 5.4, 1.45, 0.45), (-7.4, 2.6, 1.80, 0.48),
        (12.2, -1.8, 1.95, 0.52),
    ]
    for fx, fz, fr, fh in outer_floes:
        fl = scene.part(f"floe_chunk_{int((fx+20)*10)}_{int((fz+20)*10)}")
        poly: List[Vec2] = [
            (fx + fr * (1.0 + 0.16 * math.sin(a * 2.5 + fx)) * math.cos(a),
             fz + fr * (1.0 + 0.16 * math.cos(a * 3.0 + fz)) * math.sin(a))
            for a in [2.0 * math.pi * k / 7 for k in range(7)]
        ]
        fl.begin_outline()
        fl.add_polygon_slab("Snow_Cream", "Crevice_Cyan", poly, y_water + fh, y_water - 0.18, mat_rim="Accent_Pink", rim_h=0.06, jitter=0.02)
        fl.end_outline("Outline_Navy", thickness=0.030)

    wf = scene.part("waterfall_mesh")
    wf.begin_outline()
    wf.add_box("Melt_Teal", (2.15, y_upper - 0.12, -5.05), (2.2, 0.28, 1.35), rx=0.28)
    wf.add_box("Crevice_Cyan", (2.30, 0.58, -3.55), (2.3, 0.24, 2.65), rx=0.52)
    wf.add_box("Melt_Teal", (2.42, y_water + 0.14, -0.30), (2.4, 0.24, 4.40))
    wf.add_ellipsoid("Crevice_Cyan", (2.45, y_water + 0.20, 2.25), (1.35, 0.42, 1.05), rings=8, segs=14)
    wf.add_ellipsoid("Snow_Cream", (2.25, y_water + 0.34, -2.15), (1.10, 0.30, 0.65), rings=6, segs=12)
    wf.end_outline("Outline_Navy", thickness=0.030)

    ripples = scene.part("water_ripples")
    for rr, thick in [(1.65, 0.06), (2.35, 0.05), (3.10, 0.04)]:
        ripples.add_torus("Crevice_Cyan", (2.45, y_water + 0.04, 2.25), rr, thick, major_segs=28, minor_segs=6)

    bridge = scene.part("chasm_bridge")
    bridge.begin_outline()
    for i in range(6):
        t = i / 5.0
        bx = 1.75 + t * 2.15
        bz = -0.35 + 0.10 * math.sin(t * math.pi)
        by = y_left + 0.14 + 0.16 * math.sin(t * math.pi) + t * (y_right - y_left)
        bridge.add_box("Warm_Wood", (bx, by, bz), (0.36, 0.09, 1.25), rz=(0.12 - t * 0.24))
    for sx in (1.75, 2.82, 3.90):
        by_base = y_left + (sx - 1.75) / 2.15 * (y_right - y_left)
        for sz in (-0.95, 0.25):
            bridge.add_frustum("Wood_Dark", (sx, by_base + 0.48, sz), 0.06, 0.05, 0.96, segs=8)
    bridge.end_outline("Outline_Navy", thickness=0.024)

    lh = scene.part("lighthouse_body", translation=(-4.2, y_upper, -9.8))
    lh.begin_outline()
    lh.add_frustum("Outline_Navy", (0, 0.55, 0), 2.15, 1.98, 1.10, segs=22)
    bands = [
        ("Coral_Red", 1.82, 1.66, 1.45),
        ("Snow_Cream", 1.66, 1.50, 1.38),
        ("Coral_Red", 1.50, 1.36, 1.38),
        ("Snow_Cream", 1.36, 1.24, 1.28),
    ]
    cy = 1.10
    for mat, r0, r1, h in bands:
        lh.add_frustum(mat, (0, cy + h * 0.5, 0), r0, r1, h, segs=22, rz=0.035)
        cy += h
    lh.add_frustum("Outline_Navy", (-0.16, cy + 0.25, 0), 1.56, 1.64, 0.34, segs=22, rz=0.035)
    lh.add_torus("Outline_Navy", (-0.18, cy + 0.72, 0), 1.48, 0.09, major_segs=20, minor_segs=6, rz=0.035)
    lh.add_frustum("Warm_Light", (-0.20, cy + 1.15, 0), 0.98, 0.98, 1.18, segs=18, rz=0.035)
    lh.add_frustum("Coral_Red", (-0.26, cy + 2.15, 0), 1.42, 0.14, 1.25, segs=18, rz=0.035)
    lh.add_ellipsoid("Warm_Amber", (-0.28, cy + 2.82, 0), (0.24, 0.32, 0.24), rings=6, segs=10)
    lh.end_outline("Outline_Navy", thickness=0.075)

    lh.add_box("Warm_Wood", (0.55, 1.65, 1.58), (0.72, 1.15, 0.28), ry=0.32)
    for wy in (3.85, 5.35):
        lh.add_ellipsoid("Outline_Navy", (0.45, wy, 1.38), (0.36, 0.36, 0.20), rings=6, segs=10)
        lh.add_ellipsoid("Warm_Light", (0.48, wy, 1.46), (0.24, 0.24, 0.14), rings=6, segs=10)

    beacon = scene.part("beacon_pivot", parent="lighthouse_body", translation=(-0.20, cy + 1.15, 0))
    beacon.add_ellipsoid("Beacon_Halo", (0, 0, 0), (2.75, 2.15, 2.75), rings=10, segs=16)

    cabin = scene.part("cabin_group", translation=(3.6, y_upper, -9.0))
    cabin.begin_outline()
    cabin.add_box("Warm_Wood", (0, 1.35, 0), (3.9, 2.6, 3.2), ry=-0.25)
    cabin.add_box("Snow_Cream", (-0.95, 2.95, 0), (2.65, 0.48, 3.75), rz=0.50, ry=-0.25)
    cabin.add_box("Snow_Cream", (0.95, 2.95, 0), (2.65, 0.48, 3.75), rz=-0.50, ry=-0.25)
    cabin.add_box("Coral_Dark", (1.10, 3.75, -0.75), (0.72, 1.45, 0.72), ry=-0.25)
    cabin.end_outline("Outline_Navy", thickness=0.065)
    cabin.add_box("Warm_Light", (0.58, 1.40, 1.64), (0.92, 0.88, 0.08), ry=-0.25)
    cabin.add_box("Warm_Light", (1.98, 1.45, 0.25), (0.08, 0.88, 1.05), ry=-0.25)
    cabin.add_box("Wood_Dark", (-0.90, 1.10, 1.50), (0.82, 1.50, 0.16), ry=-0.25)

    smoke = scene.part("smoke_rings", parent="cabin_group", translation=(1.10, 5.05, -0.75))
    for i, (sy, sr) in enumerate([(0.0, 0.52), (1.15, 0.78), (2.45, 1.02)]):
        smoke.begin_outline()
        smoke.add_torus("Snow_Cream", (i * 0.25, sy, -i * 0.18), sr, 0.26, major_segs=16, minor_segs=8)
        smoke.end_outline("Outline_Navy", thickness=0.045)

    pines = scene.part("pines_group")
    for px, py, pz, psc in [
        (-0.8, y_upper, -11.8, 92.0), (-6.2, y_upper, -7.2, 74.0), (6.8, y_upper, -8.2, 84.0),
        (7.8, y_right, -3.4, 70.0), (1.2, y_upper, -12.6, 68.0), (-3.6, y_left, -3.5, 58.0),
    ]:
        build_pine(pines, (px, py, pz), psc)

    dock = scene.part("dock_group")
    dock_ang = 0.55
    dock.begin_outline()
    for i in range(6):
        d = 0.62 * i
        px = -3.8 - d * math.sin(dock_ang)
        pz = 1.6 + d * math.cos(dock_ang)
        dock.add_box("Warm_Wood", (px, y_left + 0.10, pz), (1.85, 0.16, 0.48), ry=-dock_ang)
    for sx in (-0.75, 0.75):
        px = -3.8 - 3.1 * math.sin(dock_ang) + sx * math.cos(dock_ang)
        pz = 1.6 + 3.1 * math.cos(dock_ang) + sx * math.sin(dock_ang)
        dock.add_frustum("Wood_Dark", (px, y_left - 0.35, pz), 0.14, 0.14, 1.35, segs=8)
    lx, lz = -3.2, 0.85
    dock.add_frustum("Wood_Dark", (lx, y_left + 1.15, lz), 0.10, 0.08, 2.30, segs=10)
    dock.add_box("Wood_Dark", (lx + 0.35, y_left + 2.22, lz), (0.80, 0.12, 0.12))
    dock.add_ellipsoid("Warm_Light", (lx + 0.66, y_left + 1.95, lz), (0.22, 0.28, 0.22), rings=8, segs=10)
    dock.end_outline("Outline_Navy", thickness=0.035)
    dock.add_ellipsoid("Beacon_Halo", (lx + 0.66, y_left + 1.95, lz), (0.55, 0.55, 0.55), rings=8, segs=10)

    add_crate_stack(scene.part("supply_crates"), (-2.5, y_left, -1.2), scale=1.0)

    boat = scene.part("boat_group", translation=(-5.6, y_water + 0.22, 3.6))
    boat.begin_outline()
    boat.add_ellipsoid("Coral_Red", (0, 0, 0), (1.45, 0.45, 0.72), rings=10, segs=16, ry=0.45)
    boat.add_box("Warm_Light", (0, 0.24, 0), (1.55, 0.16, 0.68), ry=0.45)
    boat.add_box("Warm_Wood", (0.25, 0.38, 0.45), (1.35, 0.10, 0.14), ry=0.85)
    boat.end_outline("Outline_Navy", thickness=0.032)

    build_polar_bear(scene.part("polar_bear_cub"), (-1.45, y_left, -2.25), yaw=0.52, s=34.0)

    penguins = scene.part("penguin_pair")
    build_penguin(penguins, (4.6, y_right, -1.5), yaw=-0.55, s=30.0)
    build_penguin(penguins, (5.5, y_right, -0.7), yaw=-0.85, s=26.0)
    build_penguin(penguins, (6.4, y_right, -2.2), yaw=-0.25, s=24.0)
    for tx, tz in [(5.2, 0.2), (5.5, 0.8), (5.9, 1.3), (6.1, 1.9)]:
        penguins.add_ellipsoid("Snow_Shade", (tx, y_right + 0.015, tz), (0.14, 0.02, 0.18), rings=4, segs=6)

    cliffs = scene.part("glacier_cliff_ring")
    num_cliffs = 9
    for i in range(num_cliffs):
        t = i / (num_cliffs - 1)
        ang = -math.pi * (0.06 + 0.88 * t)
        rad = 24.0 + 4.0 * math.sin(i * 1.7)
        cx, cz = rad * math.cos(ang), rad * math.sin(ang)
        h = 15.0 + 6.5 * math.cos(i * 1.3)
        w = 7.5 + 1.8 * math.sin(i * 2.1)
        cliffs.begin_outline()
        cliffs.add_frustum("Snow_Shade" if i % 2 == 0 else "Crevice_Cyan", (cx, h * 0.42, cz), w, w * 0.58, h, segs=7, ry=ang, jitter=0.28)
        cliffs.add_frustum("Snow_Cream", (cx, h * 0.88, cz), w * 0.62, w * 0.44, h * 0.15, segs=7, ry=ang, jitter=0.16)
        cliffs.end_outline("Outline_Navy", thickness=0.09)
        if i in (2, 6):
            inward = (-math.cos(ang) * (w * 0.52), 0.0, -math.sin(ang) * (w * 0.52))
            wx, wz = cx + inward[0], cz + inward[2]
            cliffs.add_box("Melt_Teal", (wx * 0.96, h * 0.45, wz * 0.96), (2.2, h * 0.88, 0.9), ry=ang)
            cliffs.begin_outline()
            cliffs.add_ellipsoid("Crevice_Cyan", (wx * 0.92, y_water + 0.35, wz * 0.92), (2.4, 0.75, 2.0), rings=6, segs=10)
            cliffs.end_outline("Outline_Navy", thickness=0.06)

    aurora = scene.part("aurora_sky")
    for i in range(4):
        mat = "Aurora_Pink_Soft" if i % 2 == 0 else "Aurora_Mint_Soft"
        y0 = 15.5 + i * 2.1
        spine: List[Vec3] = []
        widths: List[float] = []
        for s in range(10):
            t = s / 9.0
            ang = -math.pi * (0.12 + 0.76 * t) + (i - 1.5) * 0.10
            rad = 22.0 + 2.5 * math.sin(t * math.pi * 2.0 + i)
            spine.append((rad * math.cos(ang), y0 + 2.2 * math.sin(t * math.pi + i), rad * math.sin(ang)))
            widths.append(2.2 + 1.5 * math.sin(t * math.pi))
        aurora.add_ribbon(mat, spine, widths)

    moon = scene.part("crescent_moon", translation=(-5.5, 20.5, -21.0))
    moon.begin_outline()
    moon.add_ellipsoid("Moon_Blue", (0, 0, 0), (1.35, 1.35, 0.35), rings=10, segs=14)
    moon.end_outline("Outline_Navy", thickness=0.07)

    add_sky_stars(scene, count=16, y_min=14.5)

    scene.animate("beacon_pivot", "spin", amount=math.pi * 2, period=5.0)
    scene.animate("smoke_rings", "bob", amount=0.22, period=3.2)
    scene.animate("boat_group", "bob", amount=0.10, period=2.6)
    scene.animate("sparkles_group", "bob", amount=0.25, period=3.4)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 2. AMAZON RAINFOREST FULL SPACE (1:1)
# ---------------------------------------------------------------------------
def generate_amazon_fullspace(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoAmazonFullSpace")
    define_eco_palette(scene)

    y_water = -0.35
    y_left = 0.0
    y_right = 0.25
    y_ridge = 1.45

    lagoon = scene.part("river_sea")
    lagoon_poly: List[Vec2] = [
        (-19.5, 14.0), (19.5, 14.0), (21.5, -4.0), (17.5, -21.0),
        (-17.5, -21.0), (-21.5, -4.0),
    ]
    lagoon.add_polygon_slab("Melt_Teal", "Melt_Deep", lagoon_poly, y_water, y_water - 0.50, jitter=0.04)

    islands = scene.part("island_base")
    left_bank: List[Vec2] = [
        (-5.2, 1.6), (-4.4, 3.8), (-1.2, 4.2), (1.5, 3.0),
        (1.8, -0.4), (1.0, -3.6), (-1.8, -4.8), (-4.8, -3.2),
    ]
    right_bank: List[Vec2] = [
        (3.4, 3.0), (7.8, 3.2), (10.5, 0.8), (10.4, -2.8),
        (7.8, -5.2), (3.8, -5.0), (2.9, -1.6), (3.6, 1.2),
    ]
    upper_ridge: List[Vec2] = [
        (-8.2, -4.8), (-7.2, -13.2), (-0.8, -14.8), (7.4, -13.2),
        (9.5, -7.2), (5.2, -4.4), (-1.6, -4.6),
    ]
    build_compact_island(
        islands,
        [
            (left_bank, y_left, y_water - 0.35, "Moss_Green", "Wood_Dark", "Leaf_Bright"),
            (right_bank, y_right, y_water - 0.35, "Moss_Green", "Wood_Dark", "Leaf_Bright"),
            (upper_ridge, y_ridge, y_left - 0.15, "Leaf_Bright", "Moss_Green", "Bud_Yellow"),
        ],
        outline_thick=0.045,
    )

    chasm_river: List[Vec2] = [
        (1.5, 3.0), (3.4, 3.0), (3.6, 1.2), (2.9, -1.6),
        (1.0, -3.6), (1.8, -0.4),
    ]
    islands.add_polygon_slab("Crevice_Cyan", "Melt_Teal", chasm_river, y_water + 0.08, y_water - 0.25, jitter=0.02)

    wf = scene.part("waterfall_mesh")
    wf.begin_outline()
    wf.add_box("Melt_Teal", (1.85, y_ridge - 0.10, -4.8), (2.2, 0.26, 1.4), rx=0.28)
    wf.add_box("Crevice_Cyan", (2.05, 0.56, -3.2), (2.3, 0.24, 2.7), rx=0.52)
    wf.add_box("Melt_Teal", (2.25, y_water + 0.14, 0.0), (2.3, 0.24, 4.2))
    wf.add_ellipsoid("Crevice_Cyan", (2.30, y_water + 0.20, 2.35), (1.35, 0.42, 1.05), rings=8, segs=14)
    wf.end_outline("Outline_Navy", thickness=0.030)

    ripples = scene.part("water_ripples")
    for rr, thick in [(1.65, 0.06), (2.35, 0.05), (3.10, 0.04)]:
        ripples.add_torus("Crevice_Cyan", (2.30, y_water + 0.04, 2.35), rr, thick, major_segs=28, minor_segs=6)

    # Log footbridge across the river
    bridge = scene.part("log_bridge")
    bridge.begin_outline()
    for i in range(5):
        t = i / 4.0
        bx = 1.65 + t * 1.95
        by = y_left + 0.16 + 0.14 * math.sin(t * math.pi) + t * (y_right - y_left)
        bridge.add_box("Warm_Wood", (bx, by, 0.2), (0.38, 0.10, 1.25), rz=(0.10 - t * 0.20))
    for sx in (1.70, 3.55):
        by_b = y_left + (sx - 1.65) / 1.95 * (y_right - y_left)
        bridge.add_frustum("Wood_Dark", (sx, by_b + 0.48, -0.4), 0.06, 0.05, 0.96, segs=8)
        bridge.add_frustum("Wood_Dark", (sx, by_b + 0.48, 0.8), 0.06, 0.05, 0.96, segs=8)
    bridge.end_outline("Outline_Navy", thickness=0.025)

    # Colossal Kapok Mother Tree (~12.5m tall)
    tree = scene.part("canopy_crown", translation=(-4.6, y_ridge, -8.5))
    tree.begin_outline()
    tree.add_frustum("Warm_Wood", (0, 2.8, 0), 2.1, 1.15, 5.6, segs=14, jitter=0.06)
    for ang in (0.4, 2.2, 4.1):
        tree.add_box("Warm_Wood", (math.cos(ang) * 1.6, 0.9, math.sin(ang) * 1.6), (1.7, 1.5, 0.85), ry=-ang)
    tree.add_ellipsoid("Mint_Dark", (0, 6.8, 0), (4.8, 2.3, 4.4), rings=10, segs=16, jitter=0.09)
    tree.add_ellipsoid("Moss_Green", (-1.8, 8.4, 1.2), (3.8, 1.9, 3.4), rings=10, segs=14, jitter=0.08)
    tree.add_ellipsoid("Leaf_Bright", (1.5, 9.2, -0.8), (3.4, 1.7, 3.0), rings=10, segs=14, jitter=0.07)
    tree.add_ellipsoid("Bud_Yellow", (0.0, 10.4, 0.2), (2.0, 1.1, 2.0), rings=8, segs=12)
    tree.end_outline("Outline_Navy", thickness=0.075)

    vines = scene.part("vines_group", translation=(-4.6, y_ridge + 5.8, -8.5))
    vines.begin_outline()
    for vx, vz, h in [(-2.6, 2.2, 3.8), (2.2, 2.6, 3.4), (-1.2, -2.6, 3.1), (0.8, 3.2, 2.9)]:
        vines.add_frustum("Mint_Dark", (vx, -h * 0.5, vz), 0.16, 0.12, h, segs=6)
    vines.end_outline("Outline_Navy", thickness=0.030)

    # Stilt Ranger Treehouse (4.6m tall)
    hut = scene.part("treehouse", translation=(4.2, y_ridge, -8.2))
    hut.begin_outline()
    for sx in (-1.35, 1.35):
        for sz in (-1.15, 1.15):
            hut.add_frustum("Wood_Dark", (sx, 1.45, sz), 0.22, 0.20, 2.9, segs=8)
    hut.add_box("Warm_Wood", (0, 3.4, 0), (3.6, 2.1, 3.0), ry=-0.2)
    hut.add_box("Moss_Green", (-0.85, 4.85, 0), (2.5, 0.45, 3.6), rz=0.45, ry=-0.2)
    hut.add_box("Leaf_Bright", (0.85, 4.85, 0), (2.5, 0.45, 3.6), rz=-0.45, ry=-0.2)
    hut.end_outline("Outline_Navy", thickness=0.055)
    hut.add_box("Warm_Light", (0.45, 3.45, 1.54), (0.90, 0.80, 0.08), ry=-0.2)
    hut.add_box("Wood_Dark", (-0.75, 3.25, 1.48), (0.75, 1.35, 0.14), ry=-0.2)
    hut.add_ellipsoid("Warm_Light", (-1.85, 2.8, 1.55), (0.30, 0.38, 0.30), rings=6, segs=8)

    # Understory jungle trees & colorful flowers
    flora = scene.part("flora_group")
    flora.begin_outline()
    for fx, fy, fz, sc in [(-3.4, y_left, -2.8, 1.15), (7.6, y_right, -3.2, 1.2), (7.4, y_ridge, -6.4, 1.35)]:
        flora.add_frustum("Warm_Wood", (fx, fy + 1.2 * sc, fz), 0.32 * sc, 0.24 * sc, 2.4 * sc, segs=8)
        flora.add_ellipsoid("Moss_Green", (fx, fy + 2.6 * sc, fz), (1.6 * sc, 0.85 * sc, 1.6 * sc), rings=6, segs=10)
    flora.end_outline("Outline_Navy", thickness=0.040)
    for fx, fy, fz, col in [
        (-2.6, y_left, 1.2, "Coral_Pink"), (-0.8, y_left, -1.2, "Sub_Yellow"),
        (5.4, y_right, 1.4, "Coral_Pink"), (7.2, y_right, -0.8, "Bud_Yellow"),
    ]:
        add_flower_tuft(flora, (fx, fy, fz), col, 45.0)

    # Life-size Scarlet Macaw (~0.85m), Giant Lilypad + Tree Frog, Dugout Canoe
    build_macaw(scene.part("parrot_group"), (-1.45, y_left, -2.35), yaw=0.45, s=34.0)

    lily = scene.part("lilypad_frog", translation=(4.6, y_right + 0.05, -1.6))
    lily.begin_outline()
    lily.add_frustum("Leaf_Bright", (0, 0.08, 0), 1.05, 1.05, 0.16, segs=12)
    lily.end_outline("Outline_Navy", thickness=0.025)
    build_tree_frog(lily, (0.0, 0.16, 0.0), yaw=-0.5, s=36.0)

    canoe = scene.part("canoe_group", translation=(-5.4, y_water + 0.20, 3.2))
    canoe.begin_outline()
    canoe.add_ellipsoid("Warm_Wood", (0, 0, 0), (1.85, 0.42, 0.62), rings=10, segs=14, ry=0.35)
    canoe.add_box("Sub_Yellow", (0, 0.22, 0), (1.35, 0.18, 0.48), ry=0.35)
    canoe.end_outline("Outline_Navy", thickness=0.032)

    # Surrounding mossy jungle ridge ring (18m..26m)
    ring = scene.part("jungle_cliff_ring")
    for i in range(8):
        t = i / 7.0
        ang = -math.pi * (0.08 + 0.84 * t)
        rad = 22.5 + 3.0 * math.sin(i * 1.6)
        cx, cz = rad * math.cos(ang), rad * math.sin(ang)
        h = 11.0 + 4.5 * math.cos(i * 1.4)
        w = 7.2 + 1.5 * math.sin(i * 2.0)
        ring.begin_outline()
        ring.add_frustum("Wood_Dark", (cx, h * 0.35, cz), w, w * 0.72, h * 0.75, segs=7, ry=ang, jitter=0.22)
        ring.add_ellipsoid("Moss_Green" if i % 2 == 0 else "Leaf_Bright", (cx, h * 0.78, cz), (w * 0.88, h * 0.35, w * 0.82), rings=6, segs=10)
        ring.end_outline("Outline_Navy", thickness=0.085)

    add_sky_stars(scene, count=14, y_min=9.5, color_a="Warm_Light", color_b="Bud_Yellow")
    scene.animate("canopy_crown", "sway", amount=0.03, period=3.8)
    scene.animate("vines_group", "sway", amount=0.06, period=2.8)
    scene.animate("canoe_group", "bob", amount=0.10, period=2.4)
    scene.animate("sparkles_group", "bob", amount=0.24, period=2.8)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 3. AFRICAN SAVANNA FULL SPACE (1:1)
# ---------------------------------------------------------------------------
def generate_savanna_fullspace(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoSavannaFullSpace")
    define_eco_palette(scene)

    y_low = 0.0
    y_mesa = 1.45
    y_oasis = 0.08

    islands = scene.part("island_base")
    outer: List[Vec2] = [
        (-8.8, 3.2), (-6.5, 6.2), (-0.5, 6.8), (6.5, 5.4),
        (9.2, 1.8), (8.4, -5.2), (1.8, -8.5), (-6.2, -7.8),
        (-9.0, -2.5),
    ]
    mesa: List[Vec2] = [
        (-7.4, -3.8), (-6.2, -12.4), (-0.4, -14.2), (6.4, -11.8),
        (8.2, -5.4), (2.2, -4.0), (-4.2, -4.0),
    ]
    build_compact_island(
        islands,
        [
            (outer, y_low, -1.2, "Grass_Amber", "Rock_Terra", "Sub_Yellow"),
            (mesa, y_mesa, y_low - 0.15, "Warm_Amber", "Rock_Terra", "Warm_Light"),
        ],
        outline_thick=0.045,
    )

    oasis_poly: List[Vec2] = [
        (-2.2, -1.8), (2.2, -2.0), (2.9, -4.4), (0.2, -5.4), (-2.7, -3.6),
    ]
    islands.add_polygon_slab("Crevice_Cyan", "Melt_Teal", oasis_poly, y_oasis, y_low - 0.3, jitter=0.02)
    ripples = scene.part("oasis_pool")
    for rr, thick in [(1.1, 0.05), (1.75, 0.04)]:
        ripples.add_torus("Crevice_Cyan", (0.1, y_oasis + 0.04, -3.4), rr, thick, major_segs=26, minor_segs=6)

    # Flat-topped Acacia Tree (~7.5m tall)
    acacia = scene.part("acacia_canopy", translation=(-4.5, y_mesa, -8.2))
    acacia.begin_outline()
    acacia.add_frustum("Wood_Dark", (0, 2.2, 0), 0.45, 0.30, 4.4, segs=10, rz=0.08)
    acacia.add_frustum("Wood_Dark", (1.2, 3.8, 0.4), 0.24, 0.16, 2.1, segs=8, rz=-0.55)
    acacia.add_frustum("Moss_Green", (0, 4.8, 0), 4.2, 3.4, 1.0, segs=16, jitter=0.06)
    acacia.add_ellipsoid("Leaf_Bright", (-1.0, 5.7, 0.6), (2.8, 0.75, 2.4), rings=6, segs=12)
    acacia.end_outline("Outline_Navy", thickness=0.055)

    # Chunky Baobab Tree (~8m tall)
    baobab = scene.part("baobab", translation=(6.8, y_low, -2.8))
    baobab.begin_outline()
    baobab.add_frustum("Warm_Wood", (0, 2.4, 0), 1.85, 1.25, 4.8, segs=14, jitter=0.06)
    baobab.add_ellipsoid("Moss_Green", (0, 5.4, 0), (2.4, 1.6, 2.2), rings=8, segs=12, jitter=0.06)
    baobab.add_ellipsoid("Leaf_Bright", (0.9, 6.2, 0.5), (1.6, 1.2, 1.6), rings=8, segs=10)
    baobab.end_outline("Outline_Navy", thickness=0.060)

    # Wind-Pump Ranger Tower (~8.5m tall) + spinning Y-axis wind rotor
    mill = scene.part("windmill_tower", translation=(3.2, y_mesa, -8.8))
    mill.begin_outline()
    mill.add_frustum("Snow_Cream", (0, 2.8, 0), 1.15, 0.85, 5.6, segs=12)
    mill.add_box("Warm_Wood", (0, 1.2, 1.2), (2.4, 2.0, 1.8), ry=-0.2)
    mill.add_box("Coral_Red", (0, 2.4, 1.2), (2.7, 0.42, 2.0), ry=-0.2)
    mill.end_outline("Outline_Navy", thickness=0.050)
    mill.add_box("Warm_Light", (0.2, 1.25, 2.14), (0.80, 0.80, 0.08), ry=-0.2)

    blades = scene.part("windmill_blades", parent="windmill_tower", translation=(0, 5.85, 0))
    blades.begin_outline()
    blades.add_frustum("Coral_Red", (0, 0.2, 0), 0.38, 0.38, 0.55, segs=10)
    for i in range(4):
        ang = i * math.pi * 0.5
        bx, bz = math.cos(ang) * 1.75, math.sin(ang) * 1.75
        blades.add_box("Snow_Cream", (bx, 0.3, bz), (2.2, 0.24, 0.70), ry=-ang, rx=0.35)
        blades.add_ellipsoid("Warm_Amber", (bx * 1.35, 0.3, bz * 1.35), (0.42, 0.42, 0.42), rings=6, segs=8)
    blades.end_outline("Outline_Navy", thickness=0.035)

    # Life-size Young Giraffe (~3.5m) & Baby Elephant (~1.6m) neatly framed around the oasis
    build_giraffe(scene.part("giraffe_group"), (-2.6, y_low, -4.6), yaw=0.65, s=54.0)
    build_elephant(scene.part("elephant_group"), (2.8, y_low, -4.1), yaw=-0.75, s=58.0)

    flora = scene.part("savanna_flora")
    flora.begin_outline()
    flora.add_ellipsoid("Rock_Terra", (-5.2, y_low + 0.55, 1.8), (1.35, 0.72, 1.05), rings=6, segs=10)
    flora.add_ellipsoid("Rock_Terra", (5.2, y_low + 0.45, 2.2), (1.15, 0.62, 0.95), rings=6, segs=10)
    flora.end_outline("Outline_Navy", thickness=0.035)
    for fx, fy, fz in [(-2.4, y_low, 1.4), (2.6, y_low, 1.6), (-0.8, y_mesa, -6.2)]:
        add_flower_tuft(flora, (fx, fy, fz), "Warm_Amber", 45.0)

    # Surrounding terracotta canyon ring (20m..28m)
    canyon = scene.part("canyon_ring")
    for i in range(8):
        t = i / 7.0
        ang = -math.pi * (0.06 + 0.88 * t)
        rad = 23.0 + 3.5 * math.sin(i * 1.5)
        cx, cz = rad * math.cos(ang), rad * math.sin(ang)
        h = 10.5 + 5.0 * math.cos(i * 1.3)
        w = 7.4 + 1.6 * math.sin(i * 2.0)
        canyon.begin_outline()
        canyon.add_frustum("Rock_Terra", (cx, h * 0.42, cz), w, w * 0.76, h * 0.86, segs=7, ry=ang, jitter=0.24)
        canyon.add_frustum("Grass_Amber", (cx, h * 0.90, cz), w * 0.78, w * 0.74, h * 0.14, segs=7, ry=ang)
        canyon.end_outline("Outline_Navy", thickness=0.085)

    add_sky_stars(scene, count=14, y_min=11.0, color_a="Warm_Amber", color_b="Warm_Light")
    scene.animate("windmill_blades", "spin", amount=math.pi * 2, period=3.5)
    scene.animate("acacia_canopy", "sway", amount=0.03, period=3.5)
    scene.animate("sparkles_group", "bob", amount=0.22, period=2.6)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 4. ALPINE SNOW PEAKS FULL SPACE (1:1)
# ---------------------------------------------------------------------------
def generate_alpine_fullspace(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoAlpineFullSpace")
    define_eco_palette(scene)

    y_rock = 0.0
    y_pine = 1.35
    y_snow = 2.65
    y_pool = -0.35

    lagoon = scene.part("glacial_lake")
    lagoon.add_polygon_slab("Melt_Teal", "Melt_Deep", [(-19.0, 14.0), (19.0, 14.0), (20.0, -20.0), (-20.0, -20.0)], y_pool, y_pool - 0.45, jitter=0.04)

    terr = scene.part("island_base")
    rock_poly: List[Vec2] = [
        (-8.2, 2.8), (-6.8, 5.8), (-1.2, 6.2), (5.8, 5.2),
        (8.8, 1.4), (8.2, -5.6), (1.8, -9.2), (-6.4, -8.4),
        (-8.8, -2.4),
    ]
    mid_poly: List[Vec2] = [
        (-7.4, -2.5), (-6.4, -10.8), (0.8, -12.4), (7.6, -9.4),
        (6.4, -2.6), (-0.8, -2.0),
    ]
    peak_shelf: List[Vec2] = [
        (-5.2, -6.5), (-3.8, -13.2), (3.2, -13.2), (5.8, -7.4), (0.2, -5.8),
    ]
    build_compact_island(
        terr,
        [
            (rock_poly, y_rock, y_pool - 0.30, "Rock_Gray", "Rock_Dark", "Snow_Shade"),
            (mid_poly, y_pine, y_rock - 0.15, "Mint_Dark", "Rock_Gray", "Mint_Pine"),
            (peak_shelf, y_snow, y_pine - 0.15, "Snow_Cream", "Snow_Shade", "Accent_Pink"),
        ],
        outline_thick=0.045,
    )

    # Twin Towering Alpine Snow Peaks (~14m tall)
    peaks = scene.part("alpine_peaks")
    peaks.begin_outline()
    peaks.add_frustum("Rock_Gray", (0.8, y_snow + 3.2, -10.2), 4.6, 2.2, 6.4, segs=6, ry=0.3)
    peaks.add_frustum("Snow_Cream", (0.8, y_snow + 8.0, -10.2), 2.5, 0.15, 4.6, segs=6, ry=0.3)
    peaks.add_frustum("Rock_Gray", (-3.8, y_snow + 2.4, -9.6), 3.4, 1.5, 4.8, segs=6, ry=-0.4)
    peaks.add_frustum("Snow_Cream", (-3.8, y_snow + 6.0, -9.6), 1.8, 0.12, 3.4, segs=6, ry=-0.4)
    peaks.end_outline("Outline_Navy", thickness=0.070)

    # Glacial meltwater chute + bridge + foreground plunge pool
    stream = scene.part("melt_stream")
    stream.begin_outline()
    stream.add_box("Crevice_Cyan", (3.2, y_snow - 0.25, -5.8), (1.8, 0.24, 1.5), rx=0.35)
    stream.add_box("Melt_Teal", (3.4, y_pine - 0.12, -3.2), (1.9, 0.24, 2.6), rx=0.45)
    stream.add_box("Crevice_Cyan", (3.6, y_rock + 0.08, 1.5), (2.0, 0.16, 6.8))
    stream.add_box("Warm_Wood", (3.6, y_rock + 0.36, 0.8), (3.4, 0.16, 1.35), ry=0.1)
    for sx in (2.1, 5.1):
        stream.add_frustum("Wood_Dark", (sx, y_rock + 0.72, 0.8), 0.08, 0.07, 1.0, segs=6)
    stream.end_outline("Outline_Navy", thickness=0.028)
    ripples = scene.part("water_ripples")
    for rr, thick in [(1.5, 0.05), (2.2, 0.04)]:
        ripples.add_torus("Crevice_Cyan", (3.6, y_pool + 0.05, 5.8), rr, thick, major_segs=26, minor_segs=6)

    # Alpine Weather Observatory Cabin + Spinning 3-cup Anemometer
    station = scene.part("weather_station", translation=(-4.2, y_pine, -5.8))
    station.begin_outline()
    station.add_box("Warm_Wood", (0, 1.3, 0), (3.6, 2.5, 3.0), ry=0.25)
    station.add_box("Snow_Cream", (-0.85, 2.85, 0), (2.5, 0.45, 3.5), rz=0.48, ry=0.25)
    station.add_box("Snow_Cream", (0.85, 2.85, 0), (2.5, 0.45, 3.5), rz=-0.48, ry=0.25)
    station.add_frustum("Rock_Gray", (-1.1, 4.1, -0.5), 0.22, 0.18, 2.4, segs=8)
    station.end_outline("Outline_Navy", thickness=0.055)
    station.add_box("Warm_Light", (0.35, 1.35, 1.54), (0.95, 0.85, 0.08), ry=0.25)
    station.add_box("Crevice_Cyan", (1.05, 3.12, 0.45), (1.45, 0.24, 1.85), rz=-0.48, ry=0.25)

    rotor = scene.part("weather_rotor", parent="weather_station", translation=(-1.1, 5.4, -0.5))
    rotor.begin_outline()
    for ang in (0.0, math.pi * 2 / 3, math.pi * 4 / 3):
        rotor.add_box("Outline_Navy", (math.cos(ang) * 0.95, 0, math.sin(ang) * 0.95), (1.75, 0.16, 0.24), ry=-ang)
        rotor.add_ellipsoid("Coral_Red", (math.cos(ang) * 1.75, 0, math.sin(ang) * 1.75), (0.32, 0.32, 0.32), rings=5, segs=8)
    rotor.end_outline("Outline_Navy", thickness=0.032)

    pines = scene.part("pines_group")
    for px, py, pz, sc in [
        (-0.8, y_pine, -5.2, 82.0), (5.8, y_pine, -4.6, 88.0),
        (-5.2, y_rock, -1.6, 75.0), (-4.2, y_rock, 2.2, 66.0), (6.5, y_rock, -1.2, 72.0),
    ]:
        build_pine(pines, (px, py, pz), sc)

    build_snow_hare(scene.part("snow_hare"), (-1.4, y_rock, -2.2), yaw=0.4, s=36.0)
    build_snow_hare(scene.part("snow_hare_2"), (-2.6, y_rock, -1.4), yaw=0.8, s=28.0)

    ring = scene.part("alpine_ring")
    for i in range(8):
        t = i / 7.0
        ang = -math.pi * (0.07 + 0.86 * t)
        rad = 24.0 + 3.5 * math.sin(i * 1.7)
        cx, cz = rad * math.cos(ang), rad * math.sin(ang)
        h = 15.0 + 7.0 * math.cos(i * 1.3)
        w = 7.6 + 1.8 * math.sin(i * 2.1)
        ring.begin_outline()
        ring.add_frustum("Rock_Gray", (cx, h * 0.38, cz), w, w * 0.48, h * 0.76, segs=6, ry=ang, jitter=0.28)
        ring.add_frustum("Snow_Cream", (cx, h * 0.84, cz), w * 0.50, 0.3, h * 0.32, segs=6, ry=ang)
        ring.end_outline("Outline_Navy", thickness=0.090)

    add_sky_stars(scene, count=14, y_min=14.0, color_a="Sparkle_White", color_b="Moon_Blue")
    scene.animate("weather_rotor", "spin", amount=math.pi * 2, period=2.6)
    scene.animate("pines_group", "sway", amount=0.03, period=3.8)
    scene.animate("sparkles_group", "bob", amount=0.25, period=3.0)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 5. GREEN VALLEY FULL SPACE (1:1)
# ---------------------------------------------------------------------------
def generate_valley_fullspace(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoValleyFullSpace")
    define_eco_palette(scene)

    y_floor = 0.0
    y_hill_l = 1.25
    y_hill_r = 1.45
    y_pool = -0.35

    lagoon = scene.part("valley_basin")
    lagoon.add_polygon_slab("Melt_Teal", "Melt_Deep", [(-18.0, 14.0), (18.0, 14.0), (19.0, -19.0), (-19.0, -19.0)], y_pool, y_pool - 0.45, jitter=0.04)

    islands = scene.part("island_base")
    base_poly: List[Vec2] = [
        (-8.6, 2.8), (-6.8, 5.6), (-1.2, 6.0), (5.8, 5.2),
        (8.8, 1.6), (8.2, -5.2), (1.8, -9.2), (-6.4, -8.8),
        (-8.8, -2.6),
    ]
    left_terrace: List[Vec2] = [
        (-8.4, 2.2), (-7.8, -7.8), (-3.8, -9.4), (-1.6, -7.6),
        (-2.2, -1.2), (-3.2, 2.8),
    ]
    right_terrace: List[Vec2] = [
        (2.8, 2.6), (7.6, 2.2), (8.4, -5.2), (5.2, -8.8),
        (1.6, -8.2), (2.2, -1.6),
    ]
    build_compact_island(
        islands,
        [
            (base_poly, y_floor, y_pool - 0.30, "Valley_Green", "Mint_Dark", "Terrace_Lime"),
            (left_terrace, y_hill_l, y_floor - 0.15, "Terrace_Lime", "Valley_Green", "Bud_Yellow"),
            (right_terrace, y_hill_r, y_floor - 0.15, "Terrace_Lime", "Valley_Green", "Bud_Yellow"),
        ],
        outline_thick=0.045,
    )

    creek = scene.part("creek_mesh")
    creek_poly: List[Vec2] = [
        (-1.4, -8.8), (1.4, -8.8), (1.2, -1.6), (2.2, 5.4),
        (-0.8, 5.4), (-1.6, -0.4),
    ]
    creek.add_polygon_slab("Crevice_Cyan", "Melt_Teal", creek_poly, y_floor + 0.06, y_pool + 0.04, jitter=0.02)
    creek.begin_outline()
    for bx in (-1.8, -0.5, 0.8, 2.1):
        arch_y = y_floor + 0.55 + 0.32 * (1.0 - (bx / 2.4) ** 2)
        creek.add_box("Warm_Wood", (bx, arch_y, -3.4), (1.25, 0.16, 1.55), rz=-bx * 0.12)
    for sx in (-2.0, 2.3):
        creek.add_frustum("Wood_Dark", (sx, y_floor + 0.72, -4.1), 0.08, 0.07, 1.25, segs=6)
        creek.add_frustum("Wood_Dark", (sx, y_floor + 0.72, -2.7), 0.08, 0.07, 1.25, segs=6)
    creek.end_outline("Outline_Navy", thickness=0.026)

    ripples = scene.part("water_ripples")
    for rr, thick in [(1.5, 0.05), (2.2, 0.04)]:
        ripples.add_torus("Crevice_Cyan", (0.7, y_pool + 0.05, 6.2), rr, thick, major_segs=26, minor_segs=6)

    # Valley Watermill Cottage + spinning water turbine
    mill = scene.part("mill_house", translation=(-4.8, y_hill_l, -6.2))
    mill.begin_outline()
    mill.add_box("Warm_Wood", (0, 1.35, 0), (3.8, 2.6, 3.2), ry=0.25)
    mill.add_box("Coral_Red", (-0.85, 2.95, 0), (2.6, 0.45, 3.8), rz=0.50, ry=0.25)
    mill.add_box("Coral_Red", (0.85, 2.95, 0), (2.6, 0.45, 3.8), rz=-0.50, ry=0.25)
    mill.add_box("Wood_Dark", (2.3, 1.2, 0.3), (0.95, 1.65, 1.65), ry=0.25)
    mill.end_outline("Outline_Navy", thickness=0.055)
    mill.add_box("Warm_Light", (0.28, 1.35, 1.64), (0.90, 0.85, 0.08), ry=0.25)
    mill.add_ellipsoid("Warm_Light", (2.2, 2.3, 1.4), (0.28, 0.36, 0.28), rings=6, segs=8)

    turbine = scene.part("water_turbine", translation=(-0.1, y_floor + 0.14, -6.4))
    turbine.begin_outline()
    turbine.add_torus("Warm_Wood", (0, 0.2, 0), 1.05, 0.16, major_segs=14, minor_segs=6)
    for ang in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
        turbine.add_box("Wood_Dark", (math.cos(ang) * 0.55, 0.2, math.sin(ang) * 0.55), (1.05, 0.28, 0.20), ry=-ang)
    turbine.end_outline("Outline_Navy", thickness=0.028)

    trees = scene.part("valley_trees")
    for tx, ty, tz, sc in [
        (-5.8, y_hill_l, -8.2, 76.0), (5.8, y_hill_r, -6.8, 84.0),
        (6.8, y_hill_r, -1.2, 72.0), (-6.2, y_floor, 1.6, 65.0),
    ]:
        build_pine(trees, (tx, ty, tz), sc)

    for fx, fy, fz, col in [
        (3.8, y_hill_r, -2.5, "Coral_Pink"), (5.2, y_hill_r, 0.6, "Bud_Yellow"),
        (-3.6, y_floor, 2.2, "Coral_Pink"), (-2.2, y_floor, 2.8, "Warm_Light"),
    ]:
        add_flower_tuft(trees, (fx, fy, fz), col, 45.0)

    # Life-size Deer & Otter
    build_deer(scene.part("deer_group"), (4.2, y_hill_r, -3.5), yaw=-0.55, s=42.0)

    otter = scene.part("otter_group", translation=(-2.1, y_floor, -2.1))
    otter.begin_outline()
    otter.add_ellipsoid("Wood_Dark", (0, 0.26, 0), (0.34, 0.26, 0.52), rings=8, segs=10, ry=0.4)
    otter.add_ellipsoid("Wood_Dark", (0.16, 0.52, 0.38), (0.24, 0.22, 0.24), rings=6, segs=8)
    otter.end_outline("Outline_Navy", thickness=0.024)
    otter.add_ellipsoid("Outline_Navy", (0.24, 0.56, 0.55), (0.04, 0.04, 0.04), rings=4, segs=6)

    ring = scene.part("valley_hills")
    for i in range(8):
        t = i / 7.0
        ang = -math.pi * (0.07 + 0.86 * t)
        rad = 22.0 + 3.0 * math.sin(i * 1.5)
        cx, cz = rad * math.cos(ang), rad * math.sin(ang)
        h = 9.0 + 4.0 * math.cos(i * 1.4)
        w = 7.4 + 1.5 * math.sin(i * 2.0)
        ring.begin_outline()
        ring.add_frustum("Valley_Green", (cx, h * 0.45, cz), w, w * 0.62, h, segs=8, ry=ang, jitter=0.22)
        ring.add_ellipsoid("Terrace_Lime", (cx, h * 0.86, cz), (w * 0.68, h * 0.28, w * 0.65), rings=6, segs=10)
        ring.end_outline("Outline_Navy", thickness=0.080)

    add_sky_stars(scene, count=14, y_min=11.0, color_a="Warm_Light", color_b="Bud_Yellow")
    scene.animate("water_turbine", "spin", amount=math.pi * 2, period=3.2)
    scene.animate("valley_trees", "sway", amount=0.03, period=3.6)
    scene.animate("sparkles_group", "bob", amount=0.22, period=2.6)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 6. CORAL BEACH FULL SPACE (1:1)
# ---------------------------------------------------------------------------
def generate_beach_fullspace(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoBeachFullSpace")
    define_eco_palette(scene)

    lagoon_png = build_sea_lagoon_png(512)
    scene.define_material("Sea_Textured", "#3AD4DA", alpha=0.84, double_sided=True, png_bytes=lagoon_png)

    y_sea = -0.32
    y_sand = 0.0
    y_dune = 0.85

    sea = scene.part("lagoon_base")
    sea_poly: List[Vec2] = [
        (-19.0, 14.0), (19.0, 14.0), (21.0, -4.0), (18.0, -21.0),
        (-18.0, -21.0), (-21.0, -4.0),
    ]
    sea.add_polygon_slab("Sea_Textured", "Sea_Deep", sea_poly, y_sea, y_sea - 0.45, jitter=0.04)

    ripples = scene.part("water_ripples")
    for rr, thick in [(1.5, 0.05), (2.25, 0.04)]:
        ripples.add_torus("Crevice_Cyan", (2.6, y_sea + 0.04, -3.4), rr, thick, major_segs=26, minor_segs=6)

    # Crescent beach: foreground sandy spit at (0,0,0), open lagoon bay in center-front (-5..0),
    # upper dune shelf on the far side (-7..-12) so reef/turtle/sailboat sit cleanly in open water!
    shore = scene.part("island_base")
    beach_spit: List[Vec2] = [
        (-5.2, 2.2), (-2.2, 3.4), (2.4, 3.0), (4.6, 0.4),
        (1.6, -1.1), (-2.2, -0.9), (-4.8, 0.2),
    ]
    far_beach: List[Vec2] = [
        (-8.6, -5.2), (-7.8, -10.8), (-1.2, -12.8), (6.4, -11.4),
        (8.8, -6.2), (6.2, -4.2), (0.8, -5.8), (-4.8, -4.4),
    ]
    dune_top: List[Vec2] = [
        (-7.4, -6.2), (-5.8, -10.2), (0.6, -11.4), (6.0, -9.2),
        (5.2, -5.6), (-1.8, -5.8),
    ]
    build_compact_island(
        shore,
        [
            (beach_spit, y_sand, y_sea - 0.25, "Sand_Gold", "Sand_Side", "Warm_Amber"),
            (far_beach, y_sand, y_sea - 0.25, "Sand_Gold", "Sand_Side", "Warm_Amber"),
            (dune_top, y_dune, y_sand - 0.15, "Sand_Gold", "Sand_Side", "Snow_Cream"),
        ],
        outline_thick=0.045,
    )

    # Vibrant Giant Coral Reef Cluster in open shallow lagoon
    reef = scene.part("coral_reef", translation=(-3.2, y_sea, -2.6))
    reef.begin_outline()
    for ox, oz, h, r, mat in [
        (0.0, 0.0, 1.45, 0.42, "Coral_Pink"),
        (1.1, 0.7, 1.15, 0.34, "Mint_Pine"),
        (-0.9, 0.9, 1.05, 0.32, "Warm_Amber"),
        (0.5, -0.8, 0.92, 0.28, "Coral_Red"),
    ]:
        reef.add_frustum(mat, (ox, h * 0.5, oz), r, r * 0.55, h, segs=8, jitter=0.04)
        reef.add_ellipsoid(mat, (ox, h, oz), (r * 0.85, r * 0.7, r * 0.85), rings=5, segs=8)
    reef.end_outline("Outline_Navy", thickness=0.032)
    reef.add_sparkle_star("Coral_Red", (-1.8, y_sand - y_sea + 0.06, 2.2), 0.38, ry=0.4)

    # Stilt Coastal Watch Hut (4.6m tall) on far dune + Life Buoy
    stilt = scene.part("watch_hut", translation=(-4.2, y_dune, -8.2))
    stilt.begin_outline()
    for sx in (-1.25, 1.25):
        for sz in (-1.05, 1.05):
            stilt.add_frustum("Wood_Dark", (sx, 1.35, sz), 0.22, 0.20, 2.7, segs=8)
    stilt.add_box("Warm_Wood", (0, 3.4, 0), (3.4, 2.1, 2.7), ry=0.18)
    stilt.add_box("Coral_Red", (-0.85, 4.78, 0), (2.0, 0.42, 3.3), rz=0.42, ry=0.18)
    stilt.add_box("Snow_Cream", (0.85, 4.82, 0), (2.0, 0.42, 3.3), rz=-0.42, ry=0.18)
    stilt.end_outline("Outline_Navy", thickness=0.055)
    stilt.add_box("Warm_Light", (0.35, 3.42, 1.38), (0.90, 0.80, 0.08), ry=0.18)
    stilt.add_torus("Coral_Red", (-1.82, 3.25, 0.2), 0.46, 0.14, major_segs=12, minor_segs=6, rz=1.57)

    # Curved Coconut Palm Tree (~5.5m tall) on far dune
    palm = scene.part("palm_tree", translation=(4.2, y_dune, -7.8))
    palm.begin_outline()
    palm.add_frustum("Warm_Wood", (0, 1.4, 0), 0.52, 0.42, 2.8, segs=10, rz=-0.12)
    palm.add_frustum("Warm_Wood", (0.35, 3.6, 0), 0.42, 0.30, 2.4, segs=10, rz=-0.22)
    for cx, cz in [(0.42, 0.35), (0.82, -0.25)]:
        palm.add_ellipsoid("Wood_Dark", (cx, 4.4, cz), (0.32, 0.32, 0.32), rings=5, segs=8)
    palm.end_outline("Outline_Navy", thickness=0.045)

    fronds = scene.part("palm_fronds", parent="palm_tree", translation=(0.62, 4.7, 0))
    fronds.begin_outline()
    for i in range(5):
        ang = i * math.pi * 2 / 5
        fronds.add_box("Leaf_Bright", (math.cos(ang) * 1.65, 0.15, math.sin(ang) * 1.65), (2.6, 0.20, 0.78), ry=-ang, rz=-0.38)
    fronds.end_outline("Outline_Navy", thickness=0.036)

    # Life-size Red-and-White Sailboat (4.2m long) floating cleanly in open lagoon
    sail = scene.part("sailboat_group", translation=(2.6, y_sea + 0.25, -3.4))
    sail.begin_outline()
    sail.add_ellipsoid("Coral_Red", (0, 0, 0), (2.1, 0.65, 0.95), rings=10, segs=14, ry=0.25)
    sail.add_box("Snow_Cream", (0, 0.36, 0), (2.2, 0.26, 0.85), ry=0.25)
    sail.add_frustum("Wood_Dark", (0, 2.1, 0), 0.14, 0.10, 3.5, segs=6)
    sail.add_box("Warm_Amber", (0.45, 3.65, 0), (0.75, 0.26, 0.12), ry=0.25)
    sail.end_outline("Outline_Navy", thickness=0.036)
    # Double-sided triangular sail added outside outline group to avoid backface z-fighting
    p_bot_f = rot_y((-1.35, 1.15, 0.0), 0.25)
    p_bot_b = rot_y((0.95, 1.15, 0.0), 0.25)
    p_top = (0.0, 3.85, 0.0)
    sail.add_tri("Snow_Cream", p_bot_f, p_bot_b, p_top)
    sail.add_tri("Snow_Cream", p_bot_b, p_bot_f, p_top)

    build_sea_turtle(scene.part("turtle_group"), (-0.9, y_sea + 0.16, -2.5), yaw=0.55, s=42.0)

    atolls = scene.part("atoll_ring")
    for i in range(7):
        t = i / 6.0
        ang = -math.pi * (0.08 + 0.84 * t)
        rad = 23.0 + 3.0 * math.sin(i * 1.5)
        cx, cz = rad * math.cos(ang), rad * math.sin(ang)
        h = 6.5 + 3.5 * math.cos(i * 1.3)
        w = 6.4 + 1.4 * math.sin(i * 2.0)
        atolls.begin_outline()
        atolls.add_frustum("Rock_Terra", (cx, h * 0.42, cz), w, w * 0.65, h * 0.84, segs=7, ry=ang, jitter=0.20)
        atolls.add_frustum("Sand_Gold", (cx, h * 0.88, cz), w * 0.72, w * 0.62, h * 0.18, segs=7, ry=ang)
        atolls.end_outline("Outline_Navy", thickness=0.080)

    add_sky_stars(scene, count=14, y_min=11.0, color_a="Warm_Light", color_b="Sparkle_White")
    scene.animate("palm_fronds", "sway", amount=0.05, period=3.2)
    scene.animate("sailboat_group", "bob", amount=0.14, period=2.2)
    scene.animate("turtle_group", "bob", amount=0.08, period=2.6)
    scene.animate("sparkles_group", "bob", amount=0.22, period=2.4)
    return scene.export_glb(out_path)


FULLSPACE_BIOMES: List[Tuple[str, Callable[[str], dict]]] = [
    ("toon_eco_polar_fullspace", generate_polar_fullspace),
    ("toon_eco_amazon_fullspace", generate_amazon_fullspace),
    ("toon_eco_savanna_fullspace", generate_savanna_fullspace),
    ("toon_eco_alpine_fullspace", generate_alpine_fullspace),
    ("toon_eco_valley_fullspace", generate_valley_fullspace),
    ("toon_eco_beach_fullspace", generate_beach_fullspace),
]


def main() -> None:
    os.makedirs(OUT_MODELS, exist_ok=True)
    for slug, builder in FULLSPACE_BIOMES:
        out_path = os.path.join(OUT_MODELS, f"{slug}.glb")
        info = builder(out_path)
        with open(out_path, "rb") as f:
            magic, _version, _length = struct.unpack("<III", f.read(12))
            assert magic == 0x46546C67
            js_len, = struct.unpack("<I", f.read(4))
            js_type, = struct.unpack("<I", f.read(4))
            assert js_type == 0x4E4F534A
            gltf = json.loads(f.read(js_len))
        anims = [a.get("name") for a in gltf.get("animations", [])]
        if "Idle" not in anims:
            raise AssertionError(f"{slug}: missing Idle animation, got {anims}")
        if info["sizeKB"] > MAX_FULLSPACE_KB:
            raise AssertionError(f"{slug}: {info['sizeKB']} KB exceeds {MAX_FULLSPACE_KB} KB")
        print(
            f"OK {slug}: triangles={info['triangles']}, "
            f"sizeMeters={info['sizeMeters']}, sizeKB={info['sizeKB']}, animations={anims}"
        )


if __name__ == "__main__":
    main()
