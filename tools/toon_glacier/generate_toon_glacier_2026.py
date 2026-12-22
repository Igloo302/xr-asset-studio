#!/usr/bin/env python3
"""
Generator for Asset 1: 2026 Melting Threshold Diorama (toon_glacier_2026_melt.glb)
Matching IMG_9533.jpeg & Prompt 1 specifications.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from toon_glb_core import ToonGlbScene, Vec2, Vec3, rot_y


def build_polar_bear(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    def bp(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Bear_Fur", bp(0, 0.012, 0), (0.012 * s, 0.013 * s, 0.011 * s), rings=12, segs=18, ry=yaw)
    part.add_ellipsoid("Snow_Shade", bp(0, 0.006, -0.010), (0.004 * s, 0.004 * s, 0.004 * s), rings=6, segs=10)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Bear_Fur", bp(sx * 0.008, 0.004, 0.009), (0.005 * s, 0.004 * s, 0.007 * s), rings=8, segs=12, ry=yaw)
        part.add_ellipsoid("Bear_Fur", bp(sx * 0.010, 0.014, 0.005), (0.004 * s, 0.007 * s, 0.004 * s), rings=8, segs=12, rz=sx * 0.35, ry=yaw)
    part.add_torus("Coral_Red", bp(0, 0.023, 0), 0.009 * s, 0.0028 * s, major_segs=18, minor_segs=8, ry=yaw)
    part.add_box("Warm_Amber", bp(0.006, 0.019, 0.009), (0.004 * s, 0.010 * s, 0.003 * s), rx=-0.25, ry=yaw)
    part.add_ellipsoid("Bear_Fur", bp(0, 0.032, 0.002), (0.011 * s, 0.010 * s, 0.010 * s), rings=12, segs=18, ry=yaw)
    part.add_ellipsoid("Bear_Fur", bp(0, 0.030, 0.011), (0.005 * s, 0.004 * s, 0.0045 * s), rings=8, segs=12, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Bear_Fur", bp(sx * 0.0075, 0.040, 0.001), (0.0034 * s, 0.0034 * s, 0.0026 * s), rings=6, segs=10, ry=yaw)
    part.end_outline("Outline_Navy", thickness=0.0013 * s)

    part.add_ellipsoid("Outline_Navy", bp(0, 0.0315, 0.015), (0.0018 * s, 0.0014 * s, 0.0014 * s), rings=5, segs=8)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Outline_Navy", bp(sx * 0.0045, 0.034, 0.0115), (0.0014 * s, 0.0016 * s, 0.0014 * s), rings=5, segs=8)
        part.add_ellipsoid("Bear_Blush", bp(sx * 0.0072, 0.030, 0.0095), (0.0022 * s, 0.0014 * s, 0.0012 * s), rings=4, segs=8)


def build_penguin(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    def pp(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Penguin_Slate", pp(0, 0.010, 0), (0.007 * s, 0.0095 * s, 0.0065 * s), rings=10, segs=14, ry=yaw)
    part.add_ellipsoid("Penguin_Slate", pp(0, 0.020, 0.001), (0.0058 * s, 0.0055 * s, 0.0055 * s), rings=10, segs=14, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Penguin_Slate", pp(sx * 0.0072, 0.011, 0), (0.002 * s, 0.0055 * s, 0.003 * s), rings=6, segs=10, rz=sx * 0.35, ry=yaw)
    part.end_outline("Outline_Navy", thickness=0.0010 * s)

    part.add_ellipsoid("Penguin_Belly", pp(0, 0.0095, 0.0042), (0.0048 * s, 0.0068 * s, 0.003 * s), rings=8, segs=12, ry=yaw)
    part.add_ellipsoid("Warm_Amber", pp(0, 0.0195, 0.0068), (0.0022 * s, 0.0014 * s, 0.0026 * s), rings=5, segs=8, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Outline_Navy", pp(sx * 0.0024, 0.0215, 0.0055), (0.0010 * s, 0.0011 * s, 0.0010 * s), rings=4, segs=8)
        part.add_ellipsoid("Warm_Amber", pp(sx * 0.0032, 0.0015, 0.0035), (0.0022 * s, 0.0012 * s, 0.0032 * s), rings=4, segs=8, ry=yaw)


def build_pine(part, pos: Vec3, sc: float) -> None:
    part.begin_outline()
    part.add_frustum("Warm_Wood", (pos[0], pos[1] + 0.007 * sc, pos[2]), 0.003 * sc, 0.0024 * sc, 0.014 * sc, segs=10)
    part.add_frustum("Mint_Dark", (pos[0], pos[1] + 0.018 * sc, pos[2]), 0.015 * sc, 0.003 * sc, 0.020 * sc, segs=16, jitter=0.0005 * sc)
    part.add_frustum("Mint_Pine", (pos[0], pos[1] + 0.030 * sc, pos[2]), 0.012 * sc, 0.0025 * sc, 0.018 * sc, segs=16, jitter=0.0005 * sc)
    part.add_frustum("Snow_Cream", (pos[0], pos[1] + 0.039 * sc, pos[2]), 0.0065 * sc, 0.001 * sc, 0.011 * sc, segs=14, jitter=0.0003 * sc)
    part.end_outline("Outline_Navy", thickness=0.0012)


def generate(out_path: str) -> dict:
    scene = ToonGlbScene("ToonGlacier2026Melt")
    scene.define_default_palette()

    # Base y=0, overall radius ~0.135m (diameter ~0.27-0.28m)
    y_bot = 0.0
    y_left_top = 0.048
    y_right_top = 0.056
    y_upper_top = 0.072

    # -------------------------------------------------------------------------
    # 1. SPLIT MULTI-TIER CREAM-WHITE ICE ISLAND + GLOWING CYAN CREVICE
    # -------------------------------------------------------------------------
    island = scene.part("island_base")

    left_poly: List[Vec2] = [
        (-0.118, 0.020), (-0.112, 0.068), (-0.068, 0.105), (-0.016, 0.098),
        (-0.006, 0.045), (-0.014, -0.005), (-0.038, -0.052), (-0.088, -0.042),
    ]
    right_poly: List[Vec2] = [
        (0.006, 0.095), (0.058, 0.092), (0.105, 0.052), (0.115, -0.010),
        (0.085, -0.068), (0.022, -0.088), (-0.022, -0.072), (0.004, -0.012),
        (0.012, 0.038),
    ]
    upper_poly: List[Vec2] = [
        (-0.078, -0.038), (-0.068, -0.095), (-0.012, -0.118), (0.058, -0.102),
        (0.088, -0.058), (0.055, -0.018), (0.005, -0.022), (-0.035, -0.018),
    ]

    island.begin_outline()
    island.add_polygon_slab("Snow_Cream", "Snow_Shade", left_poly, y_left_top, 0.014, mat_rim="Accent_Pink", rim_h=0.0035, jitter=0.0008)
    island.add_polygon_slab("Snow_Cream", "Snow_Shade", right_poly, y_right_top, 0.012, mat_rim="Accent_Pink", rim_h=0.0035, jitter=0.0008)
    island.add_polygon_slab("Snow_Cream", "Snow_Shade", upper_poly, y_upper_top, y_right_top - 0.004, mat_rim="Accent_Pink", rim_h=0.0030, jitter=0.0007)
    island.end_outline("Outline_Navy", thickness=0.0022)

    # Glowing cyan crevice slab between left and right island halves
    crevice_poly: List[Vec2] = [
        (-0.016, 0.098), (0.006, 0.095), (0.012, 0.038), (0.004, -0.012),
        (-0.022, -0.072), (-0.038, -0.052), (-0.014, -0.005), (-0.006, 0.045),
    ]
    island.add_polygon_slab("Crevice_Cyan", "Melt_Teal", crevice_poly, y_left_top - 0.006, 0.015, jitter=0.0004)

    # 6 hanging icicles under front-right cliff
    icicle_pts = [(0.025, 0.088), (0.055, 0.080), (0.082, 0.058), (0.102, 0.025), (-0.045, 0.092), (-0.085, 0.075)]
    island.begin_outline()
    for ix, iz in icicle_pts:
        h = 0.022 + 0.008 * math.sin(ix * 40.0)
        island.add_frustum("Crevice_Cyan", (ix, 0.014 - h * 0.4, iz), 0.0006, 0.0055, h, segs=8)
    island.end_outline("Outline_Navy", thickness=0.0010)

    # 5 broken floating ice chunks in front
    chunks = [(-0.028, 0.118, 0.012), (0.002, 0.125, 0.015), (0.032, 0.114, 0.011), (-0.055, 0.108, 0.010), (0.018, 0.134, 0.009)]
    for cx, cz, cr in chunks:
        island.begin_outline()
        island.add_frustum("Snow_Cream", (cx, 0.010, cz), cr * 0.9, cr, 0.014, segs=6, ry=cx * 15.0, jitter=0.0008)
        island.add_frustum("Crevice_Cyan", (cx, 0.004, cz), cr * 0.7, cr * 0.9, 0.006, segs=6, ry=cx * 15.0)
        island.end_outline("Outline_Navy", thickness=0.0012)

    # -------------------------------------------------------------------------
    # 2. MELTWATER STREAM, WATERFALL & CONCENTRIC RIPPLES
    # -------------------------------------------------------------------------
    wf = scene.part("waterfall_mesh")
    stream_spine = [
        (0.025, y_upper_top + 0.001, -0.035),
        (0.038, y_upper_top + 0.001, -0.012),
        (0.058, y_right_top + 0.002, 0.012),
        (0.082, y_right_top + 0.002, 0.038),
        (0.098, y_right_top - 0.004, 0.048),
        (0.104, 0.030, 0.052),
        (0.106, 0.004, 0.054),
    ]
    stream_w = [0.016, 0.018, 0.022, 0.024, 0.022, 0.020, 0.024]
    wf.add_ribbon("Melt_Teal", stream_spine, stream_w)
    # Splash foam mound at base of waterfall
    wf.begin_outline()
    wf.add_ellipsoid("Crevice_Cyan", (0.106, 0.006, 0.054), (0.018, 0.007, 0.015), rings=8, segs=14)
    wf.end_outline("Outline_Navy", thickness=0.0010)

    ripples = scene.part("water_ripples")
    for rr, r_thick in [(0.026, 0.0015), (0.038, 0.0012), (0.050, 0.0010)]:
        ripples.add_torus("Crevice_Cyan", (0.106, 0.002, 0.054), rr, r_thick, major_segs=32, minor_segs=6)

    # -------------------------------------------------------------------------
    # 3. TILTED RED-WHITE LIGHTHOUSE + BEACON PIVOT
    # -------------------------------------------------------------------------
    lh = scene.part("lighthouse_body", translation=(-0.045, y_upper_top, -0.068))
    lh.begin_outline()
    lh.add_frustum("Outline_Navy", (0, 0.006, 0), 0.026, 0.024, 0.012, segs=24)
    bands = [("Coral_Red", 0.022, 0.020, 0.016), ("Snow_Cream", 0.020, 0.018, 0.015),
             ("Coral_Red", 0.018, 0.0165, 0.015), ("Snow_Cream", 0.0165, 0.015, 0.014)]
    cy = 0.012
    for mat, r0, r1, h in bands:
        lh.add_frustum(mat, (0, cy + h * 0.5, 0), r0, r1, h, segs=24, rz=0.04)
        cy += h
    lh.add_frustum("Outline_Navy", (0, cy + 0.003, 0), 0.019, 0.020, 0.004, segs=24, rz=0.04)
    lh.add_torus("Outline_Navy", (-0.002, cy + 0.009, 0), 0.018, 0.0012, major_segs=20, minor_segs=6, rz=0.04)
    lh.add_frustum("Warm_Light", (-0.002, cy + 0.014, 0), 0.012, 0.012, 0.014, segs=20, rz=0.04)
    lh.add_frustum("Coral_Red", (-0.003, cy + 0.026, 0), 0.017, 0.002, 0.014, segs=20, rz=0.04)
    lh.add_ellipsoid("Warm_Amber", (-0.003, cy + 0.034, 0), (0.003, 0.004, 0.003), rings=6, segs=10)
    lh.end_outline("Outline_Navy", thickness=0.0018)

    # Door & porthole windows
    lh.add_box("Warm_Wood", (0.008, 0.020, 0.019), (0.008, 0.012, 0.004), ry=0.4)
    for wy in (0.046, 0.064):
        lh.add_ellipsoid("Outline_Navy", (0.006, wy, 0.017), (0.0042, 0.0042, 0.003), rings=6, segs=10)
        lh.add_ellipsoid("Warm_Light", (0.0065, wy, 0.018), (0.0028, 0.0028, 0.002), rings=6, segs=10)

    beacon = scene.part("beacon_pivot", parent="lighthouse_body", translation=(-0.002, cy + 0.014, 0))
    beacon.add_ellipsoid("Beacon_Halo", (0, 0, 0), (0.032, 0.026, 0.032), rings=10, segs=16)

    # -------------------------------------------------------------------------
    # 4. CABIN GROUP + WEATHERVANE + SMOKE RINGS
    # -------------------------------------------------------------------------
    cabin = scene.part("cabin_group", translation=(0.038, y_upper_top, -0.055))
    cabin.begin_outline()
    cabin.add_box("Warm_Wood", (0, 0.015, 0), (0.042, 0.028, 0.034), ry=-0.25)
    # Pitched snowy roof
    cabin.add_box("Snow_Cream", (-0.010, 0.033, 0), (0.028, 0.006, 0.040), rz=0.52, ry=-0.25)
    cabin.add_box("Snow_Cream", (0.010, 0.033, 0), (0.028, 0.006, 0.040), rz=-0.52, ry=-0.25)
    # Chimney
    cabin.add_box("Coral_Dark", (0.012, 0.042, -0.008), (0.008, 0.016, 0.008), ry=-0.25)
    cabin.end_outline("Outline_Navy", thickness=0.0016)
    # Warm windows & door
    cabin.add_box("Warm_Light", (0.002, 0.015, 0.0175), (0.010, 0.010, 0.002), ry=-0.25)
    cabin.add_box("Warm_Light", (0.021, 0.016, -0.002), (0.002, 0.010, 0.012), ry=-0.25)
    cabin.add_box("Wood_Dark", (-0.010, 0.012, 0.016), (0.009, 0.016, 0.003), ry=-0.25)
    # Weathervane
    cabin.add_frustum("Outline_Navy", (-0.012, 0.048, 0.005), 0.001, 0.001, 0.014, segs=6)
    cabin.add_box("Outline_Navy", (-0.012, 0.054, 0.005), (0.010, 0.002, 0.002))

    smoke = scene.part("smoke_rings", parent="cabin_group", translation=(0.012, 0.056, -0.008))
    for i, (sy, sr) in enumerate([(0.0, 0.006), (0.014, 0.009), (0.030, 0.012)]):
        smoke.begin_outline()
        smoke.add_torus("Snow_Cream", (i * 0.003, sy, -i * 0.002), sr, 0.0032, major_segs=18, minor_segs=8)
        smoke.end_outline("Outline_Navy", thickness=0.0009)

    # -------------------------------------------------------------------------
    # 5. MINT-TEAL SNOWY PINES
    # -------------------------------------------------------------------------
    pines = scene.part("pines_group")
    for px, py, pz, psc in [
        (-0.010, y_upper_top, -0.088, 1.05),
        (-0.072, y_upper_top, -0.038, 0.85),
        (0.078, y_upper_top, -0.058, 0.95),
        (0.082, y_right_top, -0.010, 0.88),
        (0.008, y_upper_top, -0.098, 0.78),
    ]:
        build_pine(pines, (px, py, pz), psc)

    # -------------------------------------------------------------------------
    # 6. DOCK, LANTERN POST, ROWBOAT & SUPPLY CRATES
    # -------------------------------------------------------------------------
    dock = scene.part("dock_group")
    dock_ang = 0.55
    dock.begin_outline()
    for i in range(5):
        d = 0.012 * i
        px = -0.072 - d * math.sin(dock_ang)
        pz = 0.056 + d * math.cos(dock_ang)
        dock.add_box("Warm_Wood", (px, y_left_top - 0.012, pz), (0.026, 0.004, 0.009), ry=-dock_ang)
    for sx in (-0.011, 0.011):
        px = -0.072 - 0.048 * math.sin(dock_ang) + sx * math.cos(dock_ang)
        pz = 0.056 + 0.048 * math.cos(dock_ang) + sx * math.sin(dock_ang)
        dock.add_frustum("Wood_Dark", (px, y_left_top - 0.020, pz), 0.0026, 0.0026, 0.024, segs=10)
    # Lantern post
    lx, lz = -0.088, 0.046
    dock.add_frustum("Wood_Dark", (lx, y_left_top + 0.016, lz), 0.0022, 0.0018, 0.032, segs=10)
    dock.add_box("Wood_Dark", (lx + 0.006, y_left_top + 0.031, lz), (0.014, 0.0025, 0.0025))
    dock.add_ellipsoid("Warm_Light", (lx + 0.011, y_left_top + 0.026, lz), (0.0045, 0.0055, 0.0045), rings=8, segs=12)
    dock.end_outline("Outline_Navy", thickness=0.0011)

    boat = scene.part("boat_group", translation=(-0.105, 0.012, 0.102))
    boat.begin_outline()
    boat.add_ellipsoid("Coral_Red", (0, 0, 0), (0.022, 0.008, 0.012), rings=10, segs=18, ry=0.4)
    boat.add_box("Warm_Light", (0, 0.004, 0), (0.024, 0.003, 0.012), ry=0.4)
    boat.add_box("Warm_Wood", (0.005, 0.006, 0.012), (0.022, 0.002, 0.0025), ry=0.8)
    boat.end_outline("Outline_Navy", thickness=0.0011)

    # Supply crates on small side floe
    crates = scene.part("supply_crates", translation=(-0.118, 0.014, 0.042))
    crates.begin_outline()
    crates.add_frustum("Snow_Cream", (0, -0.004, 0), 0.022, 0.020, 0.008, segs=10)
    crates.add_box("Warm_Wood", (-0.006, 0.006, 0), (0.011, 0.011, 0.011), ry=0.2)
    crates.add_box("Mint_Pine", (0.007, 0.005, 0.003), (0.010, 0.009, 0.010), ry=-0.1)
    crates.add_box("Warm_Wood", (0.0, 0.016, 0.001), (0.010, 0.010, 0.010), ry=0.4)
    crates.end_outline("Outline_Navy", thickness=0.0010)

    # -------------------------------------------------------------------------
    # 7. POLAR BEAR CUB, PENGUIN PAIR & SPARKLES
    # -------------------------------------------------------------------------
    bear = scene.part("polar_bear_cub")
    build_polar_bear(bear, (-0.068, y_left_top, 0.032), yaw=0.55, s=1.0)

    penguins = scene.part("penguin_pair")
    build_penguin(penguins, (0.022, y_right_top, 0.035), yaw=-0.35, s=0.85)
    build_penguin(penguins, (0.036, y_right_top, 0.042), yaw=-0.65, s=0.72)

    sparkles = scene.part("sparkles_group")
    for sx, sy, sz, ss, smat in [
        (-0.088, 0.125, -0.040, 0.008, "Warm_Light"),
        (-0.075, 0.102, 0.010, 0.006, "Sparkle_White"),
        (0.010, 0.148, -0.065, 0.007, "Warm_Light"),
        (0.095, 0.118, -0.025, 0.008, "Warm_Light"),
        (0.102, 0.092, 0.015, 0.006, "Sparkle_White"),
        (-0.025, 0.098, 0.065, 0.005, "Sparkle_White"),
    ]:
        sparkles.add_sparkle_star(smat, (sx, sy, sz), ss, ry=sx * 5.0)

    return scene.export_glb(out_path)


if __name__ == "__main__":
    info = generate("preview/assets/toon_glacier/toon_glacier_2026_melt.glb")
    print("2026 Melt GLB:", info)
