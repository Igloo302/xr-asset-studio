#!/usr/bin/env python3
"""
Generator for Asset 2: 2080 Deep Melt Archipelago (toon_glacier_2080_archipelago.glb)
Matching IMG_9532.jpeg & Prompt 2 specifications.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from generate_toon_glacier_2026 import build_penguin, build_polar_bear
from toon_glb_core import ToonGlbScene, Vec2, encode_rgba_png, hex_rgb_u8


def build_lagoon_png(size: int = 1024) -> bytes:
    """Generates a 1024x1024 hand-drawn dashed waterlines + concentric ripples Unlit texture."""
    bg_r, bg_g, bg_b = hex_rgb_u8("#38D4D8")
    ln_r, ln_g, ln_b = hex_rgb_u8("#98F4FA")
    dk_r, dk_g, dk_b = hex_rgb_u8("#24B4C2")

    buf = bytearray(size * size * 4)
    # Fill base
    for i in range(0, len(buf), 4):
        buf[i] = bg_r
        buf[i + 1] = bg_g
        buf[i + 2] = bg_b
        buf[i + 3] = 255

    def set_px(px: int, py: int, r: int, g: int, b: int) -> None:
        if 0 <= px < size and 0 <= py < size:
            idx = (py * size + px) * 4
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b

    def draw_thick_arc(cx: float, cy: float, radius: float, a0: float, a1: float, thick: int, col) -> None:
        steps = max(24, int(radius * abs(a1 - a0) * 1.5))
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / steps
            x = int(cx + radius * math.cos(a))
            y = int(cy + radius * math.sin(a))
            for dx in range(-thick, thick + 1):
                for dy in range(-thick, thick + 1):
                    if dx * dx + dy * dy <= thick * thick:
                        set_px(x + dx, y + dy, *col)

    # Hand-drawn dashed ripples around center, buoy, sailboat, sub
    centers = [
        (size * 0.50, size * 0.50, [95, 130, 170]),
        (size * 0.25, size * 0.65, [48, 72]),
        (size * 0.64, size * 0.70, [52, 78, 104]),
        (size * 0.74, size * 0.56, [44, 68]),
        (size * 0.28, size * 0.34, [60, 88]),
    ]
    for cx, cy, radii in centers:
        for idx_r, rad in enumerate(radii):
            for seg in range(5):
                a_start = seg * 1.25 + idx_r * 0.4
                draw_thick_arc(cx, cy, rad, a_start, a_start + 0.72, 3, (ln_r, ln_g, ln_b))

    # Horizontal wavy dashed water strokes
    for row in range(12):
        y_base = int(size * (0.08 + row * 0.075))
        for seg in range(7):
            x0 = int(size * (0.06 + seg * 0.135 + (row % 2) * 0.05))
            length = 42 + ((row * 17 + seg * 23) % 35)
            col = (ln_r, ln_g, ln_b) if (row + seg) % 3 != 0 else (dk_r, dk_g, dk_b)
            for dx in range(length):
                yy = y_base + int(3.0 * math.sin((x0 + dx) * 0.04))
                for dy in (-2, -1, 0, 1, 2):
                    set_px(x0 + dx, yy + dy, *col)

    return encode_rgba_png(size, size, buf)


def generate(out_path: str) -> dict:
    scene = ToonGlbScene("ToonGlacier2080Archipelago")
    scene.define_default_palette()
    lagoon_png = build_lagoon_png(1024)
    scene.define_material("Lagoon_Textured", "#38D4D8", png_bytes=lagoon_png)

    # -------------------------------------------------------------------------
    # 1. CHAMFERED SQUARE LAGOON WATER BASE (diameter ~0.28m, y=0)
    # -------------------------------------------------------------------------
    base = scene.part("lagoon_base")
    hs = 0.122
    ch = 0.020
    sq_poly: list[Vec2] = [
        (-hs + ch, -hs), (hs - ch, -hs), (hs, -hs + ch), (hs, hs - ch),
        (hs - ch, hs), (-hs + ch, hs), (-hs, hs - ch), (-hs, -hs + ch),
    ]
    y_water = 0.016
    base.begin_outline()
    base.add_polygon_slab("Melt_Deep", "Melt_Deep", sq_poly, y_water - 0.001, 0.0, jitter=0.0)
    base.end_outline("Outline_Navy", thickness=0.0020)
    # Top textured lagoon quad
    base.add_quad(
        "Lagoon_Textured",
        (-hs + ch * 0.4, y_water, hs - ch * 0.4),
        (hs - ch * 0.4, y_water, hs - ch * 0.4),
        (hs - ch * 0.4, y_water, -hs + ch * 0.4),
        (-hs + ch * 0.4, y_water, -hs + ch * 0.4),
        (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0),
    )

    # -------------------------------------------------------------------------
    # 2. LEFT MELTING ICE ARCH + 2 WATERFALLS + ICICLES + 3 ICE CUBES
    # -------------------------------------------------------------------------
    arch = scene.part("ice_arch")
    arch_base: list[Vec2] = [(-0.118, 0.028), (-0.118, -0.095), (-0.045, -0.095), (-0.038, -0.010), (-0.068, 0.028)]
    arch.begin_outline()
    arch.add_polygon_slab("Snow_Cream", "Snow_Shade", arch_base, 0.024, y_water, mat_rim="Accent_Pink", rim_h=0.003)
    # Arch pillars & curved bridge
    arch.add_frustum("Snow_Cream", (-0.105, 0.052, -0.015), 0.016, 0.013, 0.056, segs=12, rz=-0.12, jitter=0.001)
    arch.add_frustum("Snow_Cream", (-0.058, 0.050, -0.062), 0.016, 0.013, 0.054, segs=12, rz=0.14, jitter=0.001)
    arch.add_ellipsoid("Snow_Cream", (-0.082, 0.078, -0.038), (0.034, 0.016, 0.022), rings=10, segs=16, ry=0.75, jitter=0.001)
    # Icicles hanging inside arch
    for ix, iz in [(-0.082, -0.038), (-0.092, -0.026), (-0.072, -0.048)]:
        arch.add_frustum("Crevice_Cyan", (ix, 0.058, iz), 0.0005, 0.0038, 0.022, segs=8)
    arch.end_outline("Outline_Navy", thickness=0.0016)

    # 2 Waterfalls spilling from arch
    arch.add_ribbon("Crevice_Cyan", [(-0.078, 0.078, -0.028), (-0.072, 0.052, -0.020), (-0.068, y_water, -0.015)], [0.010, 0.012, 0.015])
    arch.add_ribbon("Crevice_Cyan", [(-0.105, 0.025, 0.028), (-0.108, 0.010, 0.042), (-0.108, -0.008, 0.045)], [0.012, 0.010, 0.008])

    # 3 small floating ice cubes under arch
    for cx, cz, cs in [(-0.085, -0.012, 0.010), (-0.068, -0.004, 0.009), (-0.092, 0.014, 0.008)]:
        arch.begin_outline()
        arch.add_box("Snow_Cream", (cx, y_water + cs * 0.4, cz), (cs, cs * 0.8, cs), ry=cx * 10.0)
        arch.end_outline("Outline_Navy", thickness=0.0010)

    # -------------------------------------------------------------------------
    # 3. SHRUNKEN PEAKS, 6 DRIFTING FLOES (drifting_floe_0..5) & ROPE BRIDGE
    # -------------------------------------------------------------------------
    peaks = scene.part("remnant_peaks")
    peaks.begin_outline()
    peaks.add_polygon_slab("Snow_Cream", "Snow_Shade", [(-0.038, -0.112), (0.042, -0.112), (0.048, -0.068), (-0.035, -0.068)], 0.024, y_water, mat_rim="Accent_Pink", rim_h=0.0025)
    peaks.add_frustum("Snow_Cream", (0.005, 0.056, -0.092), 0.036, 0.003, 0.068, segs=7, jitter=0.0012)
    peaks.add_polygon_slab("Snow_Cream", "Snow_Shade", [(0.062, -0.048), (0.115, -0.048), (0.115, 0.028), (0.068, 0.022)], 0.025, y_water, mat_rim="Accent_Pink", rim_h=0.0025)
    peaks.add_frustum("Snow_Shade", (0.092, 0.048, -0.018), 0.024, 0.004, 0.048, segs=6, jitter=0.0010)
    peaks.end_outline("Outline_Navy", thickness=0.0016)

    floe_specs = [
        ((-0.035, 0.002), 0.032, 0.024),   # center hero floe
        ((-0.042, -0.048), 0.018, 0.022),  # drifting_floe_1
        ((0.028, -0.046), 0.020, 0.022),   # drifting_floe_2
        ((-0.028, 0.045), 0.012, 0.021),   # drifting_floe_3
        ((0.005, 0.088), 0.024, 0.023),    # drifting_floe_4
        ((0.072, -0.058), 0.012, 0.021),   # drifting_floe_5
    ]
    for idx, ((fx, fz), fr, fy) in enumerate(floe_specs):
        fl = scene.part(f"drifting_floe_{idx}")
        poly: list[Vec2] = []
        for s in range(7):
            a = 2.0 * math.pi * s / 7 + idx * 0.5
            r = fr * (1.0 + 0.18 * math.sin(s * 2.1 + idx))
            poly.append((fx + r * math.cos(a), fz + r * math.sin(a)))
        fl.begin_outline()
        fl.add_polygon_slab("Snow_Cream", "Snow_Shade", poly, fy, y_water, mat_rim="Accent_Pink", rim_h=0.0024)
        fl.end_outline("Outline_Navy", thickness=0.0013)

    # Sagging rope bridge between center floe and right shelf
    bridge = scene.part("rope_bridge")
    bridge.begin_outline()
    for px, pz in [(0.008, -0.008), (0.008, 0.008), (0.068, -0.012), (0.068, 0.004)]:
        bridge.add_frustum("Wood_Dark", (px, 0.028, pz), 0.002, 0.002, 0.018, segs=8)
    for k in range(7):
        t = (k + 0.5) / 7.0
        bx = 0.008 + t * 0.060
        sag = -0.006 * math.sin(t * math.pi)
        bridge.add_box("Warm_Wood", (bx, 0.026 + sag, -0.002), (0.006, 0.002, 0.016))
    bridge.end_outline("Outline_Navy", thickness=0.0008)

    # -------------------------------------------------------------------------
    # 4. SEA LEVEL GAUGE, MINI SUBMARINE, WEATHER BUOY, SAILBOAT
    # -------------------------------------------------------------------------
    gauge = scene.part("sea_level_gauge", translation=(-0.095, y_water, 0.068))
    gauge.begin_outline()
    gauge.add_box("Snow_Cream", (0, 0.016, 0), (0.005, 0.032, 0.004))
    gauge.end_outline("Outline_Navy", thickness=0.0008)
    for ty in (0.008, 0.015, 0.022, 0.028):
        gauge.add_box("Accent_Pink", (0.001, ty, 0.0022), (0.005, 0.0015, 0.001))

    sub = scene.part("mini_submarine", translation=(-0.058, y_water + 0.004, 0.042))
    sub.begin_outline()
    sub.add_ellipsoid("Sub_Yellow", (0, 0, 0), (0.014, 0.007, 0.007), rings=10, segs=16, ry=0.35)
    sub.add_frustum("Sub_Yellow", (0, 0.008, 0), 0.004, 0.003, 0.008, segs=10)
    sub.add_frustum("Crevice_Cyan", (0.009, 0.001, -0.003), 0.0035, 0.0035, 0.002, segs=10)
    sub.end_outline("Outline_Navy", thickness=0.0010)

    buoy = scene.part("weather_buoy", translation=(0.074, y_water + 0.006, 0.035))
    buoy.begin_outline()
    buoy.add_frustum("Coral_Red", (0, 0, 0), 0.011, 0.009, 0.010, segs=14, rz=0.15)
    buoy.add_frustum("Snow_Cream", (-0.0015, 0.008, 0), 0.009, 0.004, 0.012, segs=14, rz=0.15)
    buoy.add_frustum("Coral_Red", (-0.003, 0.018, 0), 0.004, 0.0015, 0.010, segs=10, rz=0.15)
    buoy.end_outline("Outline_Navy", thickness=0.0010)

    sail = scene.part("sailboat_group", translation=(0.036, y_water + 0.004, 0.052))
    sail.begin_outline()
    sail.add_ellipsoid("Warm_Wood", (0, 0, 0), (0.018, 0.006, 0.009), rings=8, segs=14, ry=-0.45)
    sail.add_frustum("Wood_Dark", (0, 0.018, 0), 0.0015, 0.0012, 0.032, segs=8)
    sail.add_tri("Snow_Cream", (0, 0.008, 0), (0, 0.033, 0), (0.014, 0.008, -0.006))
    sail.add_tri("Snow_Cream", (0, 0.008, 0), (0.014, 0.008, -0.006), (0, 0.033, 0))
    sail.end_outline("Outline_Navy", thickness=0.0010)
    sail.add_box("Warm_Light", (0.005, 0.015, -0.002), (0.004, 0.004, 0.002), ry=-0.45)

    # -------------------------------------------------------------------------
    # 5. CENTER HERO CHARACTERS + LANTERN + SUITCASE + AURORA + SPARKLES
    # -------------------------------------------------------------------------
    bear = scene.part("polar_bear_cub")
    build_polar_bear(bear, (-0.044, 0.024, 0.002), yaw=0.45, s=0.82)

    peng = scene.part("baby_penguin")
    build_penguin(peng, (-0.024, 0.024, 0.004), yaw=-0.35, s=0.82)

    props = scene.part("center_props")
    props.begin_outline()
    props.add_box("Warm_Wood", (-0.026, 0.028, 0.016), (0.010, 0.007, 0.007), ry=0.3)
    props.add_frustum("Warm_Light", (-0.016, 0.029, -0.004), 0.004, 0.004, 0.009, segs=10)
    props.end_outline("Outline_Navy", thickness=0.0008)

    aurora = scene.part("aurora_ribbons")
    sp1 = [(-0.095, 0.115, -0.055), (-0.065, 0.132, -0.035), (-0.025, 0.125, -0.055), (-0.005, 0.140, -0.040)]
    sp2 = [(0.015, 0.135, -0.045), (0.055, 0.122, -0.035), (0.085, 0.134, -0.055), (0.105, 0.112, -0.040)]
    aurora.add_ribbon("Aurora_Pink_Soft", sp1, [0.014, 0.018, 0.016, 0.010])
    aurora.add_ribbon("Aurora_Mint_Soft", sp2, [0.012, 0.018, 0.015, 0.010])

    sparkles = scene.part("sparkles_group")
    for sx, sy, sz in [(-0.082, 0.138, -0.03), (-0.045, 0.118, -0.02), (0.042, 0.142, -0.03),
                       (0.088, 0.124, -0.02), (-0.012, 0.075, 0.01), (0.065, 0.088, 0.01)]:
        sparkles.add_sparkle_star("Sparkle_White", (sx, sy, sz), 0.005, ry=sx * 8.0)

    return scene.export_glb(out_path)


if __name__ == "__main__":
    info = generate("preview/assets/toon_glacier/toon_glacier_2080_archipelago.glb")
    print("2080 Archipelago GLB:", info)
