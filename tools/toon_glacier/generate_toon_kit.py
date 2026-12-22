#!/usr/bin/env python3
"""
Modular Asset Kit Generator for 'Three-to-Two Storybook Toon' Glacier Bay Scenes.
Splits all terrain, architecture, props, characters, nature, and FX into individual,
pivot-aligned, 1:1 XR metric-scale .glb files for scene assembly.

Outputs: preview/assets/toon_glacier_kit/<category>/<name>.glb + kit_manifest.json
"""

from __future__ import annotations

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from generate_toon_glacier_2026 import build_penguin, build_pine, build_polar_bear
from toon_glb_core import ToonGlbScene, Vec2


def make_scene(name: str) -> ToonGlbScene:
    s = ToonGlbScene(name)
    s.define_default_palette()
    return s


def export_asset(
    manifest_list: list,
    out_root: str,
    category: str,
    name: str,
    pivot: str,
    builder_fn,
) -> None:
    scene = make_scene(name)
    builder_fn(scene)
    rel_path = f"{category}/{name}.glb"
    full_path = os.path.join(out_root, rel_path)
    info = scene.export_glb(full_path)
    manifest_list.append({
        "id": name,
        "category": category,
        "path": rel_path,
        "pivot": pivot,
        "triangles": info["triangles"],
        "sizeMeters": info["sizeMeters"],
        "sizeKB": info["sizeKB"],
        "nodes": info["nodes"],
    })


def generate_kit(out_root: str = "preview/assets/toon_glacier_kit") -> dict:
    os.makedirs(out_root, exist_ok=True)
    items: list = []

    # =========================================================================
    # 1. TERRAIN & ICE (1:1 meter scale)
    # =========================================================================
    def _floe_hero(s: ToonGlbScene) -> None:
        p = s.part("floe_hero_platform")
        poly: list[Vec2] = []
        for i in range(32):
            a = 2.0 * math.pi * i / 32
            r = 3.75 * (1.0 + 0.12 * math.sin(a * 3.0 + 0.5) + 0.06 * math.cos(a * 5.0))
            poly.append((r * math.cos(a), r * math.sin(a)))
        p.begin_outline()
        p.add_polygon_slab("Snow_Cream", "Snow_Shade", poly, 0.0, -0.55, mat_rim="Accent_Pink", rim_h=0.09, jitter=0.02)
        p.end_outline("Outline_Navy", thickness=0.020)

    def _floe_med(seed: float, rad: float):
        def _fn(s: ToonGlbScene) -> None:
            p = s.part("floe")
            poly: list[Vec2] = []
            for i in range(10):
                a = 2.0 * math.pi * i / 10 + seed
                r = rad * (1.0 + 0.22 * math.sin(i * 2.3 + seed))
                poly.append((r * math.cos(a), r * math.sin(a)))
            p.begin_outline()
            p.add_polygon_slab("Snow_Cream", "Snow_Shade", poly, 0.0, -0.42, mat_rim="Accent_Pink", rim_h=0.075, jitter=0.015)
            p.end_outline("Outline_Navy", thickness=0.018)
        return _fn

    def _ice_cube(s: ToonGlbScene) -> None:
        p = s.part("floe_ice_cube")
        p.begin_outline()
        p.add_box("Snow_Cream", (0, 0.42, 0), (0.90, 0.84, 0.90), ry=0.25, jitter=0.02)
        p.add_box("Crevice_Cyan", (0, 0.14, 0), (0.92, 0.28, 0.92), ry=0.25)
        p.end_outline("Outline_Navy", thickness=0.018)

    def _cliff_tall(s: ToonGlbScene) -> None:
        p = s.part("glacier_cliff_tall")
        p.begin_outline()
        p.add_frustum("Crevice_Cyan", (0, 11.0, 0), 5.2, 3.2, 22.0, segs=7, jitter=0.35)
        p.add_frustum("Snow_Cream", (0, 22.6, 0), 3.3, 2.2, 2.4, segs=7, jitter=0.20)
        p.end_outline("Outline_Navy", thickness=0.09)

    def _cliff_wide(s: ToonGlbScene) -> None:
        p = s.part("glacier_cliff_wide")
        p.begin_outline()
        p.add_frustum("Snow_Shade", (0, 7.5, 0), 7.2, 4.8, 15.0, segs=8, jitter=0.35)
        p.add_frustum("Snow_Cream", (0, 15.4, 0), 5.0, 3.8, 1.8, segs=8, jitter=0.20)
        p.end_outline("Outline_Navy", thickness=0.09)

    def _ice_arch(s: ToonGlbScene) -> None:
        p = s.part("glacier_ice_arch")
        p.begin_outline()
        p.add_frustum("Snow_Cream", (-2.2, 2.2, 0), 1.4, 1.1, 4.4, segs=12, rz=-0.12, jitter=0.08)
        p.add_frustum("Snow_Cream", (2.2, 2.2, 0), 1.4, 1.1, 4.4, segs=12, rz=0.12, jitter=0.08)
        p.add_ellipsoid("Snow_Cream", (0, 4.4, 0), (3.1, 1.3, 1.6), rings=10, segs=16, jitter=0.08)
        for ix in (-0.8, 0.0, 0.8):
            p.add_frustum("Crevice_Cyan", (ix, 2.8, 0), 0.04, 0.28, 1.6, segs=8)
        p.end_outline("Outline_Navy", thickness=0.04)

    def _icicle_cluster(s: ToonGlbScene) -> None:
        p = s.part("icicle_cluster")
        p.begin_outline()
        for ix, iz, h in [(-0.45, 0.05, 1.5), (0.0, -0.05, 1.85), (0.42, 0.08, 1.25), (-0.18, 0.18, 1.1)]:
            p.add_frustum("Crevice_Cyan", (ix, -h * 0.5, iz), 0.02, 0.22, h, segs=8)
        p.end_outline("Outline_Navy", thickness=0.025)

    export_asset(items, out_root, "terrain", "floe_hero_platform", "top_center", _floe_hero)
    export_asset(items, out_root, "terrain", "floe_medium_a", "top_center", _floe_med(0.4, 1.9))
    export_asset(items, out_root, "terrain", "floe_medium_b", "top_center", _floe_med(1.7, 1.6))
    export_asset(items, out_root, "terrain", "floe_ice_cube", "bottom_center", _ice_cube)
    export_asset(items, out_root, "terrain", "glacier_cliff_tall", "bottom_center", _cliff_tall)
    export_asset(items, out_root, "terrain", "glacier_cliff_wide", "bottom_center", _cliff_wide)
    export_asset(items, out_root, "terrain", "glacier_ice_arch", "bottom_center", _ice_arch)
    export_asset(items, out_root, "terrain", "icicle_cluster", "top_center", _icicle_cluster)

    # =========================================================================
    # 2. ARCHITECTURE & STRUCTURES (1:1 meter scale, bottom_center y=0)
    # =========================================================================
    def _lighthouse(s: ToonGlbScene) -> None:
        lh = s.part("lighthouse_body")
        lh.begin_outline()
        lh.add_frustum("Outline_Navy", (0, 0.5, 0), 1.9, 1.75, 1.0, segs=24)
        bands = [("Coral_Red", 1.6, 1.45, 1.4), ("Snow_Cream", 1.45, 1.32, 1.3),
                 ("Coral_Red", 1.32, 1.20, 1.3), ("Snow_Cream", 1.20, 1.10, 1.2)]
        cy = 1.0
        for mat, r0, r1, h in bands:
            lh.add_frustum(mat, (0, cy + h * 0.5, 0), r0, r1, h, segs=24)
            cy += h
        lh.add_frustum("Outline_Navy", (0, cy + 0.22, 0), 1.42, 1.48, 0.35, segs=24)
        lh.add_torus("Outline_Navy", (0, cy + 0.72, 0), 1.32, 0.09, major_segs=20, minor_segs=6)
        lh.add_frustum("Warm_Light", (0, cy + 1.10, 0), 0.90, 0.90, 1.15, segs=20)
        lh.add_frustum("Coral_Red", (0, cy + 2.05, 0), 1.28, 0.14, 1.15, segs=20)
        lh.add_ellipsoid("Warm_Amber", (0, cy + 2.75, 0), (0.22, 0.30, 0.22), rings=6, segs=10)
        lh.end_outline("Outline_Navy", thickness=0.05)

        lh.add_box("Warm_Wood", (0, 1.75, 1.48), (0.62, 1.0, 0.25))
        for wy in (3.6, 5.1):
            lh.add_ellipsoid("Outline_Navy", (0, wy, 1.28), (0.32, 0.32, 0.20), rings=6, segs=10)
            lh.add_ellipsoid("Warm_Light", (0, wy, 1.34), (0.22, 0.22, 0.16), rings=6, segs=10)

        beacon = s.part("beacon_pivot", parent="lighthouse_body", translation=(0, cy + 1.10, 0))
        beacon.add_ellipsoid("Beacon_Halo", (0, 0, 0), (2.4, 2.0, 2.4), rings=10, segs=16)

    def _cabin(s: ToonGlbScene) -> None:
        c = s.part("wooden_cabin")
        c.begin_outline()
        c.add_box("Warm_Wood", (0, 1.2, 0), (3.4, 2.4, 2.8))
        c.add_box("Snow_Cream", (-0.85, 2.75, 0), (2.3, 0.45, 3.2), rz=0.52)
        c.add_box("Snow_Cream", (0.85, 2.75, 0), (2.3, 0.45, 3.2), rz=-0.52)
        c.add_box("Coral_Dark", (0.95, 3.55, -0.65), (0.65, 1.3, 0.65))
        c.end_outline("Outline_Navy", thickness=0.05)
        c.add_box("Warm_Light", (0.55, 1.25, 1.42), (0.75, 0.75, 0.12))
        c.add_box("Warm_Light", (1.72, 1.30, 0.0), (0.12, 0.75, 0.90))
        c.add_box("Wood_Dark", (-0.65, 0.95, 1.40), (0.72, 1.3, 0.18))
        c.add_frustum("Outline_Navy", (-0.95, 4.0, 0.4), 0.06, 0.06, 1.1, segs=6)
        c.add_box("Outline_Navy", (-0.95, 4.5, 0.4), (0.75, 0.14, 0.14))

    def _dock(s: ToonGlbScene) -> None:
        d = s.part("wooden_dock")
        d.begin_outline()
        for i in range(6):
            pz = -2.0 + i * 0.80
            d.add_box("Warm_Wood", (0, 0.75, pz), (2.2, 0.20, 0.65))
        for sx in (-0.95, 0.95):
            for sz in (-1.8, 1.8):
                d.add_frustum("Wood_Dark", (sx, 0.55, sz), 0.14, 0.14, 1.1, segs=10)
        d.end_outline("Outline_Navy", thickness=0.03)

    def _bridge(s: ToonGlbScene) -> None:
        b = s.part("rope_bridge")
        b.begin_outline()
        for px in (-2.8, 2.8):
            for pz in (-0.65, 0.65):
                b.add_frustum("Wood_Dark", (px, 0.75, pz), 0.12, 0.12, 1.5, segs=8)
        for k in range(9):
            t = (k + 0.5) / 9.0
            bx = -2.8 + t * 5.6
            sag = -0.45 * math.sin(t * math.pi)
            b.add_box("Warm_Wood", (bx, 0.65 + sag, 0), (0.48, 0.12, 1.35))
        b.end_outline("Outline_Navy", thickness=0.025)

    export_asset(items, out_root, "architecture", "lighthouse_striped", "bottom_center", _lighthouse)
    export_asset(items, out_root, "architecture", "wooden_cabin", "bottom_center", _cabin)
    export_asset(items, out_root, "architecture", "wooden_dock", "bottom_center", _dock)
    export_asset(items, out_root, "architecture", "rope_bridge", "bottom_center", _bridge)

    # =========================================================================
    # 3. VEHICLES & NARRATIVE PROPS (1:1 meter scale, bottom_center y=0)
    # =========================================================================
    def _rowboat(s: ToonGlbScene) -> None:
        b = s.part("rowboat_red")
        b.begin_outline()
        b.add_ellipsoid("Coral_Red", (0, 0.35, 0), (1.20, 0.42, 0.65), rings=10, segs=18)
        b.add_box("Warm_Light", (0, 0.58, 0), (1.30, 0.14, 0.64))
        b.add_box("Warm_Wood", (0.2, 0.66, 0.62), (1.20, 0.10, 0.12), ry=0.35)
        b.end_outline("Outline_Navy", thickness=0.025)

    def _sailboat(s: ToonGlbScene) -> None:
        b = s.part("sailboat_cream")
        b.begin_outline()
        b.add_ellipsoid("Warm_Wood", (0, 0.38, 0), (1.55, 0.48, 0.78), rings=10, segs=16)
        b.add_frustum("Wood_Dark", (0, 1.95, 0), 0.10, 0.08, 3.2, segs=8)
        b.add_tri("Snow_Cream", (0, 0.85, 0), (0, 3.4, 0), (1.35, 0.85, -0.3))
        b.add_tri("Snow_Cream", (0, 0.85, 0), (1.35, 0.85, -0.3), (0, 3.4, 0))
        b.end_outline("Outline_Navy", thickness=0.03)
        b.add_box("Warm_Light", (0.45, 1.55, -0.10), (0.35, 0.35, 0.12))

    def _submarine(s: ToonGlbScene) -> None:
        sub = s.part("mini_submarine")
        sub.begin_outline()
        sub.add_ellipsoid("Sub_Yellow", (0, 0.55, 0), (1.35, 0.65, 0.65), rings=10, segs=16)
        sub.add_frustum("Sub_Yellow", (0, 1.25, 0), 0.36, 0.28, 0.72, segs=12)
        sub.add_frustum("Crevice_Cyan", (0.88, 0.62, 0), 0.32, 0.32, 0.18, segs=12, rz=1.57)
        sub.end_outline("Outline_Navy", thickness=0.025)

    def _buoy(s: ToonGlbScene) -> None:
        buoy = s.part("weather_buoy")
        buoy.begin_outline()
        buoy.add_frustum("Coral_Red", (0, 0.35, 0), 0.58, 0.48, 0.70, segs=14, rz=0.12)
        buoy.add_frustum("Snow_Cream", (-0.08, 0.95, 0), 0.48, 0.24, 0.65, segs=14, rz=0.12)
        buoy.add_frustum("Coral_Red", (-0.16, 1.50, 0), 0.24, 0.08, 0.55, segs=10, rz=0.12)
        buoy.end_outline("Outline_Navy", thickness=0.025)

    def _gauge(s: ToonGlbScene) -> None:
        g = s.part("sea_level_gauge")
        g.begin_outline()
        g.add_box("Snow_Cream", (0, 1.6, 0), (0.38, 3.2, 0.30))
        g.end_outline("Outline_Navy", thickness=0.02)
        for ty in (0.6, 1.3, 2.0, 2.7):
            g.add_box("Accent_Pink", (0.05, ty, 0.17), (0.36, 0.10, 0.06))

    def _lantern(s: ToonGlbScene) -> None:
        lp = s.part("lantern_post")
        lp.begin_outline()
        lp.add_frustum("Wood_Dark", (0, 0.75, 0), 0.07, 0.055, 1.50, segs=10)
        lp.add_box("Wood_Dark", (0.20, 1.45, 0), (0.48, 0.08, 0.08))
        lp.add_ellipsoid("Warm_Light", (0.38, 1.25, 0), (0.14, 0.18, 0.14), rings=8, segs=12)
        lp.end_outline("Outline_Navy", thickness=0.018)
        lp.add_ellipsoid("Beacon_Halo", (0.38, 1.25, 0), (0.42, 0.42, 0.42), rings=8, segs=12)

    def _crates(s: ToonGlbScene) -> None:
        cr = s.part("supply_crate_stack")
        cr.begin_outline()
        for cx, cy, cz, sz, ry in [(-0.32, 0.28, 0, 0.56, 0.2), (0.30, 0.25, 0.12, 0.50, -0.25), (0.0, 0.80, 0.04, 0.46, 0.4)]:
            cr.add_box("Warm_Wood", (cx, cy, cz), (sz, sz, sz), ry=ry)
            cr.add_box("Snow_Cream", (cx, cy + sz * 0.52, cz), (sz * 1.02, 0.08, sz * 1.02), ry=ry)
        cr.end_outline("Outline_Navy", thickness=0.02)

    export_asset(items, out_root, "props", "rowboat_red", "bottom_center", _rowboat)
    export_asset(items, out_root, "props", "sailboat_cream", "bottom_center", _sailboat)
    export_asset(items, out_root, "props", "mini_submarine", "bottom_center", _submarine)
    export_asset(items, out_root, "props", "weather_buoy", "bottom_center", _buoy)
    export_asset(items, out_root, "props", "sea_level_gauge", "bottom_center", _gauge)
    export_asset(items, out_root, "props", "lantern_post", "bottom_center", _lantern)
    export_asset(items, out_root, "props", "supply_crate_stack", "bottom_center", _crates)

    # =========================================================================
    # 4. CHARACTERS & NATURE (1:1 meter scale, bottom_center y=0)
    # =========================================================================
    def _bear(s: ToonGlbScene) -> None:
        p = s.part("polar_bear_cub")
        build_polar_bear(p, (0, 0, 0), yaw=0.0, s=22.0)

    def _penguin(s: ToonGlbScene) -> None:
        p = s.part("baby_penguin")
        build_penguin(p, (0, 0, 0), yaw=0.0, s=26.0)

    def _pine(s: ToonGlbScene) -> None:
        p = s.part("arctic_pine_snowy")
        build_pine(p, (0, 0, 0), sc=80.0)

    export_asset(items, out_root, "characters_nature", "polar_bear_cub", "bottom_center", _bear)
    export_asset(items, out_root, "characters_nature", "baby_penguin", "bottom_center", _penguin)
    export_asset(items, out_root, "characters_nature", "arctic_pine_snowy", "bottom_center", _pine)

    # =========================================================================
    # 5. WATER, SKY & FX (1:1 meter scale)
    # =========================================================================
    def _waterfall(s: ToonGlbScene) -> None:
        w = s.part("waterfall_stream")
        w.add_ribbon("Melt_Teal", [(0, 12.0, -1.2), (0, 6.0, -0.3), (0, 0.2, 0.2)], [2.0, 2.4, 3.0])
        w.begin_outline()
        w.add_ellipsoid("Snow_Cream", (0, 0.55, 0.3), (2.2, 0.9, 1.8), rings=6, segs=12)
        w.end_outline("Outline_Navy", thickness=0.05)

    def _ripples(s: ToonGlbScene) -> None:
        r = s.part("water_ripples_ring")
        for rr, th in [(0.75, 0.045), (1.15, 0.035), (1.55, 0.030)]:
            r.add_torus("Crevice_Cyan", (0, 0.03, 0), rr, th, major_segs=32, minor_segs=6)

    def _aurora(s: ToonGlbScene) -> None:
        a = s.part("aurora_ribbon")
        spine = [(-12.0 + i * 2.4, 1.5 * math.sin(i * 0.6), 3.0 * math.cos(i * 0.5)) for i in range(11)]
        widths = [2.2 + 1.4 * math.sin(i * 0.31) for i in range(11)]
        a.add_ribbon("Aurora_Mint_Soft", spine, widths)

    def _sparkle(s: ToonGlbScene) -> None:
        sp = s.part("sparkle_star")
        sp.add_sparkle_star("Warm_Light", (0, 0, 0), 0.45)

    export_asset(items, out_root, "fx", "waterfall_stream", "bottom_center", _waterfall)
    export_asset(items, out_root, "fx", "water_ripples_ring", "bottom_center", _ripples)
    export_asset(items, out_root, "fx", "aurora_ribbon", "center", _aurora)
    export_asset(items, out_root, "fx", "sparkle_star", "center", _sparkle)

    manifest = {
        "name": "Storybook Toon Glacier Modular Kit",
        "scale": "1.0 = 1 meter (XR 1:1 physical scale)",
        "style": "KHR_materials_unlit + Inverted-Hull Colored Outline",
        "totalAssets": len(items),
        "items": items,
    }
    manifest_path = os.path.join(out_root, "kit_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    return manifest


if __name__ == "__main__":
    m = generate_kit()
    print(f"Generated {m['totalAssets']} modular GLB assets -> preview/assets/toon_glacier_kit/kit_manifest.json")
    for it in m["items"]:
        print(f"  [{it['category']}] {it['id']}: {it['triangles']} tris, {it['sizeKB']} KB, pivot={it['pivot']}, size={it['sizeMeters']}")
