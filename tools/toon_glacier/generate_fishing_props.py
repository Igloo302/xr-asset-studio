#!/usr/bin/env python3
"""
Generate 7 lightweight Storybook Toon (.glb) assets for the Spatial Fishing Minigame:
- fishing_rod_storybook.glb       (hierarchical 5-segment rod + spinning reel + brass guides)
- fishing_bobber_storybook.glb    (coral/cream cork bobber + dual watercolor ripple rings)
- fishing_shadow_storybook.glb    (translucent underwater fish shadow + wagging tail)
- fishing_fish_polar.glb          (ice-cyan & rose-pink polar fish + wagging tail)
- fishing_fish_coral.glb          (tangerine & snow-cream striped coral fish + wagging tail)
- fishing_fish_valley.glb         (pearl-cream & vermilion/gold brook koi + wagging tail)
- fishing_surprise_wonder.glb     (luminous aurora jellyfish eco-wonder charm + swaying tentacles)

All assets use pure KHR_materials_unlit + #1C254A inverted-hull ink outlines via toon_glb_core.py
so every prop blends seamlessly into the storybook Full Space & Desktop habitats.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from toon_glb_core import ToonGlbScene, Vec3, rot_y  # noqa: E402

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "app", "src", "main", "assets", "models", "fishing")


def define_fishing_palette(scene: ToonGlbScene) -> None:
    scene.define_default_palette()
    scene.define_material("Cork_Tan", "#DFAD7A")
    scene.define_material("Bamboo_Warm", "#C98C56")
    scene.define_material("Honey_Tip", "#E8B763")
    scene.define_material("Brass_Gold", "#ECC154")
    scene.define_material("Clown_Orange", "#FF784F")
    scene.define_material("Koi_Red", "#EF5B5B")
    scene.define_material("Koi_Gold", "#FFB338")
    scene.define_material("Ripple_Aqua", "#7DF5FA", alpha=0.72, double_sided=True)
    scene.define_material("Ripple_Soft", "#B8FBFF", alpha=0.46, double_sided=True)
    scene.define_material("Foam_Soft", "#FFFFFF", alpha=0.62, double_sided=True)
    scene.define_material("Shadow_Ink", "#0D3A4B", alpha=0.56, double_sided=True)
    scene.define_material("Shadow_Fin", "#134D63", alpha=0.46, double_sided=True)
    scene.define_material("Wonder_Mint", "#9FF5DA", alpha=0.82, double_sided=True)
    scene.define_material("Wonder_Pink", "#FFB3D9", alpha=0.78, double_sided=True)
    scene.define_material("Wonder_Core", "#FFE87A", alpha=0.95, double_sided=True)


def add_z_guide_ring(part, center: Vec3, major_r: float = 0.010, minor_r: float = 0.0022) -> None:
    """Adds a small brass line guide ring with its bore aligned along the rod's -Z axis."""
    part.begin_outline()
    part.add_torus("Brass_Gold", center, major_r, minor_r, major_segs=10, minor_segs=4, rx=math.pi * 0.5)
    part.end_outline("Outline_Navy", thickness=0.0010)


def generate_fishing_rod(out_path: str) -> dict:
    scene = ToonGlbScene("FishingRodStorybook")
    define_fishing_palette(scene)

    # Segment lengths along -Z: 0.45 + 0.35 + 0.32 + 0.28 + 0.25 = 1.65m total.
    seg0 = scene.part("rod_seg_0", parent=None, translation=(0.0, 0.0, 0.0))
    seg0.begin_outline()
    seg0.add_ellipsoid("Brass_Gold", (0.0, 0.0, 0.032), (0.020, 0.020, 0.015), rings=5, segs=8)
    seg0.add_frustum("Cork_Tan", (0.0, 0.0, -0.095), 0.0185, 0.0185, 0.24, segs=10, rx=-math.pi * 0.5)
    seg0.add_frustum("Snow_Cream", (0.0, 0.0, -0.222), 0.0175, 0.0170, 0.018, segs=10, rx=-math.pi * 0.5)
    seg0.add_frustum("Warm_Wood", (0.0, 0.0, -0.340), 0.0155, 0.0120, 0.220, segs=10, rx=-math.pi * 0.5)
    seg0.add_frustum("Brass_Gold", (0.0, 0.0, -0.445), 0.0138, 0.0132, 0.024, segs=10, rx=-math.pi * 0.5)
    seg0.end_outline("Outline_Navy", thickness=0.0018)

    # Spinning reel mounted beneath the cork grip, centered on its X-axis spool pivot.
    reel = scene.part("rod_reel", parent="rod_seg_0", translation=(0.0, -0.042, -0.18))
    reel.begin_outline()
    reel.add_box("Wood_Dark", (0.0, 0.024, 0.0), (0.014, 0.028, 0.018))
    reel.add_frustum("Warm_Wood", (0.0, 0.0, 0.0), 0.025, 0.025, 0.036, segs=12, rz=math.pi * 0.5)
    reel.add_frustum("Brass_Gold", (-0.019, 0.0, 0.0), 0.030, 0.030, 0.005, segs=12, rz=math.pi * 0.5)
    reel.add_frustum("Brass_Gold", (0.019, 0.0, 0.0), 0.030, 0.030, 0.005, segs=12, rz=math.pi * 0.5)
    reel.add_box("Brass_Gold", (0.026, -0.012, 0.0), (0.005, 0.030, 0.008))
    reel.add_ellipsoid("Wood_Dark", (0.033, -0.025, 0.0), (0.009, 0.007, 0.007), rings=4, segs=6)
    reel.end_outline("Outline_Navy", thickness=0.0014)

    seg1 = scene.part("rod_seg_1", parent="rod_seg_0", translation=(0.0, 0.0, -0.45))
    seg1.begin_outline()
    seg1.add_frustum("Warm_Wood", (0.0, 0.0, -0.175), 0.0120, 0.0096, 0.35, segs=8, rx=-math.pi * 0.5)
    seg1.add_frustum("Brass_Gold", (0.0, 0.0, -0.345), 0.0112, 0.0108, 0.020, segs=8, rx=-math.pi * 0.5)
    seg1.end_outline("Outline_Navy", thickness=0.0016)
    add_z_guide_ring(seg1, (0.0, -0.017, -0.335), major_r=0.0105, minor_r=0.0022)

    seg2 = scene.part("rod_seg_2", parent="rod_seg_1", translation=(0.0, 0.0, -0.35))
    seg2.begin_outline()
    seg2.add_frustum("Bamboo_Warm", (0.0, 0.0, -0.160), 0.0096, 0.0076, 0.32, segs=8, rx=-math.pi * 0.5)
    seg2.add_frustum("Snow_Cream", (0.0, 0.0, -0.305), 0.0088, 0.0086, 0.022, segs=8, rx=-math.pi * 0.5)
    seg2.end_outline("Outline_Navy", thickness=0.0015)
    add_z_guide_ring(seg2, (0.0, -0.015, -0.305), major_r=0.0090, minor_r=0.0020)

    seg3 = scene.part("rod_seg_3", parent="rod_seg_2", translation=(0.0, 0.0, -0.32))
    seg3.begin_outline()
    seg3.add_frustum("Bamboo_Warm", (0.0, 0.0, -0.140), 0.0076, 0.0058, 0.28, segs=8, rx=-math.pi * 0.5)
    seg3.add_frustum("Coral_Red", (0.0, 0.0, -0.268), 0.0068, 0.0066, 0.020, segs=8, rx=-math.pi * 0.5)
    seg3.end_outline("Outline_Navy", thickness=0.0013)
    add_z_guide_ring(seg3, (0.0, -0.013, -0.268), major_r=0.0075, minor_r=0.0018)

    seg4 = scene.part("rod_seg_4", parent="rod_seg_3", translation=(0.0, 0.0, -0.28))
    seg4.begin_outline()
    seg4.add_frustum("Honey_Tip", (0.0, 0.0, -0.125), 0.0058, 0.0038, 0.25, segs=8, rx=-math.pi * 0.5)
    seg4.add_frustum("Coral_Red", (0.0, 0.0, -0.236), 0.0050, 0.0046, 0.020, segs=8, rx=-math.pi * 0.5)
    seg4.end_outline("Outline_Navy", thickness=0.0012)

    tip = scene.part("rod_tip_guide", parent="rod_seg_4", translation=(0.0, 0.0, -0.25))
    tip.begin_outline()
    tip.add_ellipsoid("Warm_Light", (0.0, 0.0, 0.0), (0.0065, 0.0065, 0.0075), rings=5, segs=8)
    tip.end_outline("Outline_Navy", thickness=0.0012)
    add_z_guide_ring(tip, (0.0, -0.009, -0.002), major_r=0.0060, minor_r=0.0016)

    return scene.export_glb(out_path)


def generate_bobber(out_path: str) -> dict:
    scene = ToonGlbScene("FishingBobberStorybook")
    define_fishing_palette(scene)

    body = scene.part("bobber_body")
    body.begin_outline()
    body.add_ellipsoid("Coral_Red", (0.0, 0.008, 0.0), (0.048, 0.044, 0.048), rings=7, segs=12)
    body.add_ellipsoid("Snow_Cream", (0.0, -0.013, 0.0), (0.046, 0.036, 0.046), rings=6, segs=12)
    body.add_torus("Brass_Gold", (0.0, 0.001, 0.0), 0.047, 0.0045, major_segs=14, minor_segs=4)
    body.add_frustum("Snow_Cream", (0.0, 0.092, 0.0), 0.0060, 0.0042, 0.100, segs=8)
    body.add_frustum("Coral_Red", (0.0, 0.118, 0.0), 0.0056, 0.0052, 0.022, segs=8)
    body.add_ellipsoid("Warm_Light", (0.0, 0.146, 0.0), (0.0115, 0.0115, 0.0115), rings=5, segs=8)
    body.add_ellipsoid("Brass_Gold", (0.0, -0.052, 0.0), (0.008, 0.008, 0.008), rings=4, segs=8)
    body.end_outline("Outline_Navy", thickness=0.0022)

    ripple_in = scene.part("bobber_ripple_inner", parent=None, translation=(0.0, 0.008, 0.0))
    ripple_in.add_torus("Ripple_Aqua", (0.0, 0.0, 0.0), 0.105, 0.0065, major_segs=18, minor_segs=4)
    ripple_in.add_torus("Foam_Soft", (0.0, 0.001, 0.0), 0.125, 0.0032, major_segs=18, minor_segs=4)

    ripple_out = scene.part("bobber_ripple_outer", parent=None, translation=(0.0, 0.006, 0.0))
    ripple_out.add_torus("Ripple_Soft", (0.0, 0.0, 0.0), 0.178, 0.0052, major_segs=20, minor_segs=4)

    return scene.export_glb(out_path)


def generate_shadow(out_path: str) -> dict:
    scene = ToonGlbScene("FishingShadowStorybook")
    define_fishing_palette(scene)

    body = scene.part("shadow_body")
    body.add_ellipsoid("Shadow_Ink", (0.0, 0.0, -0.02), (0.056, 0.044, 0.150), rings=7, segs=12)
    for sx in (-1.0, 1.0):
        body.add_ellipsoid(
            "Shadow_Fin",
            (sx * 0.058, -0.008, -0.03),
            (0.036, 0.008, 0.024),
            rings=4,
            segs=8,
            ry=-sx * 0.45,
        )
    body.add_ellipsoid("Shadow_Fin", (0.0, 0.042, 0.01), (0.009, 0.026, 0.055), rings=5, segs=8, rx=0.25)

    tail = scene.part("shadow_tail", parent="shadow_body", translation=(0.0, 0.0, 0.12))
    tail.add_ellipsoid("Shadow_Ink", (0.0, 0.0, 0.032), (0.022, 0.026, 0.045), rings=5, segs=8)
    tail.add_ellipsoid("Shadow_Fin", (0.0, 0.026, 0.075), (0.010, 0.036, 0.048), rings=5, segs=8, rx=-0.38)
    tail.add_ellipsoid("Shadow_Fin", (0.0, -0.024, 0.072), (0.010, 0.032, 0.044), rings=5, segs=8, rx=0.38)

    return scene.export_glb(out_path)


def add_fish_eyes(body, eye_x: float, eye_y: float, eye_z: float, eye_r: float = 0.0145) -> None:
    for sx in (-1.0, 1.0):
        ex = sx * eye_x
        body.add_ellipsoid("Snow_Cream", (ex, eye_y, eye_z), (eye_r * 1.15, eye_r * 1.15, eye_r * 1.15), rings=5, segs=8)
        body.add_ellipsoid("Outline_Navy", (ex + sx * eye_r * 0.48, eye_y, eye_z - eye_r * 0.25), (eye_r * 0.78, eye_r * 0.78, eye_r * 0.78), rings=5, segs=8)
        body.add_ellipsoid("Sparkle_White", (ex + sx * eye_r * 0.92, eye_y + eye_r * 0.28, eye_z - eye_r * 0.55), (eye_r * 0.30, eye_r * 0.30, eye_r * 0.30), rings=3, segs=6)


def generate_polar_fish(out_path: str) -> dict:
    scene = ToonGlbScene("FishingFishPolar")
    define_fishing_palette(scene)

    body = scene.part("fish_body")
    body.begin_outline()
    body.add_ellipsoid("Crevice_Cyan", (0.0, 0.008, -0.01), (0.064, 0.070, 0.155), rings=8, segs=12)
    body.add_ellipsoid("Snow_Cream", (0.0, -0.020, -0.012), (0.056, 0.050, 0.138), rings=7, segs=12)
    body.add_ellipsoid("Crevice_Cyan", (0.0, 0.002, -0.145), (0.034, 0.034, 0.036), rings=6, segs=8)
    body.add_ellipsoid("Bear_Blush", (0.0, 0.076, 0.015), (0.012, 0.038, 0.066), rings=5, segs=8, rx=0.28)
    body.add_ellipsoid("Bear_Blush", (0.0, -0.058, 0.045), (0.010, 0.022, 0.035), rings=4, segs=8, rx=-0.35)
    for sx in (-1.0, 1.0):
        body.add_ellipsoid("Bear_Blush", (sx * 0.066, -0.016, -0.028), (0.042, 0.010, 0.028), rings=4, segs=8, ry=-sx * 0.48, rz=sx * 0.18)
        body.add_ellipsoid("Bear_Blush", (sx * 0.050, -0.008, -0.105), (0.014, 0.011, 0.014), rings=4, segs=6)
    body.end_outline("Outline_Navy", thickness=0.0022)
    add_fish_eyes(body, eye_x=0.044, eye_y=0.020, eye_z=-0.108, eye_r=0.0145)

    tail = scene.part("fish_tail", parent="fish_body", translation=(0.0, 0.0, 0.132))
    tail.begin_outline()
    tail.add_ellipsoid("Crevice_Cyan", (0.0, 0.0, 0.020), (0.024, 0.032, 0.038), rings=5, segs=8)
    tail.add_ellipsoid("Bear_Blush", (0.0, 0.036, 0.066), (0.012, 0.046, 0.054), rings=5, segs=8, rx=-0.42)
    tail.add_ellipsoid("Bear_Blush", (0.0, -0.034, 0.064), (0.012, 0.042, 0.050), rings=5, segs=8, rx=0.42)
    tail.end_outline("Outline_Navy", thickness=0.0020)

    return scene.export_glb(out_path)


def generate_coral_fish(out_path: str) -> dict:
    scene = ToonGlbScene("FishingFishCoral")
    define_fishing_palette(scene)

    body = scene.part("fish_body")
    body.begin_outline()
    body.add_ellipsoid("Clown_Orange", (0.0, 0.0, -0.01), (0.070, 0.082, 0.145), rings=8, segs=12)
    body.add_ellipsoid("Snow_Cream", (0.0, 0.0, -0.062), (0.068, 0.079, 0.022), rings=6, segs=12)
    body.add_ellipsoid("Snow_Cream", (0.0, 0.0, 0.028), (0.068, 0.078, 0.022), rings=6, segs=12)
    body.add_ellipsoid("Warm_Light", (0.0, 0.084, -0.015), (0.012, 0.034, 0.058), rings=5, segs=8, rx=0.22)
    body.add_ellipsoid("Warm_Light", (0.0, 0.068, 0.052), (0.011, 0.028, 0.038), rings=4, segs=8, rx=0.28)
    body.add_ellipsoid("Warm_Light", (0.0, -0.070, 0.040), (0.010, 0.024, 0.034), rings=4, segs=8, rx=-0.30)
    for sx in (-1.0, 1.0):
        body.add_ellipsoid("Warm_Light", (sx * 0.072, -0.014, -0.026), (0.044, 0.011, 0.032), rings=4, segs=8, ry=-sx * 0.45, rz=sx * 0.15)
        body.add_ellipsoid("Accent_Pink", (sx * 0.052, -0.012, -0.102), (0.014, 0.011, 0.013), rings=4, segs=6)
    body.end_outline("Outline_Navy", thickness=0.0022)
    add_fish_eyes(body, eye_x=0.048, eye_y=0.022, eye_z=-0.104, eye_r=0.0155)

    tail = scene.part("fish_tail", parent="fish_body", translation=(0.0, 0.0, 0.125))
    tail.begin_outline()
    tail.add_ellipsoid("Snow_Cream", (0.0, 0.0, 0.015), (0.024, 0.036, 0.032), rings=5, segs=8)
    tail.add_ellipsoid("Clown_Orange", (0.0, 0.026, 0.060), (0.012, 0.046, 0.048), rings=5, segs=8, rx=-0.30)
    tail.add_ellipsoid("Warm_Light", (0.0, -0.024, 0.058), (0.012, 0.042, 0.046), rings=5, segs=8, rx=0.30)
    tail.end_outline("Outline_Navy", thickness=0.0020)

    return scene.export_glb(out_path)


def generate_valley_fish(out_path: str) -> dict:
    scene = ToonGlbScene("FishingFishValley")
    define_fishing_palette(scene)

    body = scene.part("fish_body")
    body.begin_outline()
    body.add_ellipsoid("Snow_Cream", (0.0, 0.0, -0.01), (0.066, 0.072, 0.155), rings=8, segs=12)
    body.add_ellipsoid("Koi_Red", (0.0, 0.036, -0.095), (0.046, 0.038, 0.042), rings=5, segs=10)
    body.add_ellipsoid("Koi_Gold", (0.014, 0.034, 0.008), (0.052, 0.042, 0.056), rings=6, segs=10)
    body.add_ellipsoid("Koi_Red", (-0.016, 0.024, 0.075), (0.040, 0.034, 0.038), rings=5, segs=8)
    body.add_ellipsoid("Mint_Pine", (0.0, 0.076, 0.010), (0.011, 0.036, 0.064), rings=5, segs=8, rx=0.25)
    body.add_ellipsoid("Mint_Pine", (0.0, -0.058, 0.045), (0.010, 0.022, 0.036), rings=4, segs=8, rx=-0.30)
    for sx in (-1.0, 1.0):
        body.add_ellipsoid("Mint_Pine", (sx * 0.068, -0.016, -0.030), (0.046, 0.010, 0.032), rings=4, segs=8, ry=-sx * 0.45, rz=sx * 0.15)
        body.add_ellipsoid("Bear_Blush", (sx * 0.050, -0.010, -0.106), (0.013, 0.010, 0.013), rings=4, segs=6)
    body.end_outline("Outline_Navy", thickness=0.0022)
    add_fish_eyes(body, eye_x=0.044, eye_y=0.020, eye_z=-0.110, eye_r=0.0145)

    tail = scene.part("fish_tail", parent="fish_body", translation=(0.0, 0.0, 0.132))
    tail.begin_outline()
    tail.add_ellipsoid("Snow_Cream", (0.0, 0.0, 0.018), (0.022, 0.032, 0.036), rings=5, segs=8)
    tail.add_ellipsoid("Koi_Gold", (0.0, 0.032, 0.066), (0.011, 0.048, 0.056), rings=5, segs=8, rx=-0.38)
    tail.add_ellipsoid("Mint_Pine", (0.0, -0.030, 0.064), (0.011, 0.044, 0.052), rings=5, segs=8, rx=0.38)
    tail.end_outline("Outline_Navy", thickness=0.0020)

    return scene.export_glb(out_path)


def generate_surprise_wonder(out_path: str) -> dict:
    scene = ToonGlbScene("FishingSurpriseWonder")
    define_fishing_palette(scene)

    body = scene.part("fish_body")
    body.begin_outline()
    body.add_ellipsoid("Wonder_Mint", (0.0, 0.052, 0.0), (0.088, 0.078, 0.088), rings=7, segs=12)
    body.add_ellipsoid("Wonder_Pink", (0.0, 0.024, 0.0), (0.092, 0.042, 0.092), rings=6, segs=12)
    body.add_torus("Warm_Light", (0.0, 0.004, 0.0), 0.086, 0.009, major_segs=16, minor_segs=5)
    body.end_outline("Outline_Navy", thickness=0.0020)

    body.add_ellipsoid("Wonder_Core", (0.0, 0.048, 0.0), (0.044, 0.044, 0.044), rings=5, segs=10)
    for sx in (-1.0, 1.0):
        body.add_ellipsoid("Outline_Navy", (sx * 0.028, 0.042, -0.082), (0.0085, 0.010, 0.006), rings=4, segs=6)
        body.add_ellipsoid("Sparkle_White", (sx * 0.031, 0.046, -0.086), (0.0032, 0.0032, 0.0032), rings=3, segs=6)
        body.add_ellipsoid("Bear_Blush", (sx * 0.046, 0.030, -0.074), (0.011, 0.007, 0.006), rings=4, segs=6)
    for i in range(3):
        ang = i * (2.0 * math.pi / 3.0) + 0.4
        sx, _, sz = rot_y((0.125, 0.0, 0.0), ang)
        body.add_sparkle_star("Warm_Light" if i % 2 == 0 else "Sparkle_White", (sx, 0.06 + i * 0.022, sz), 0.020, ry=ang)

    tail = scene.part("fish_tail", parent="fish_body", translation=(0.0, -0.004, 0.0))
    tail.begin_outline()
    for i in range(4):
        ang = i * (math.pi * 0.5) + 0.35
        tx, _, tz = rot_y((0.042, 0.0, 0.0), ang)
        mat = "Wonder_Mint" if i % 2 == 0 else "Wonder_Pink"
        tail.add_frustum(mat, (tx, -0.056, tz), 0.007, 0.013, 0.115, segs=6, rz=0.10 * math.cos(ang), rx=0.10 * math.sin(ang))
        tail.add_ellipsoid("Warm_Light", (tx * 1.15, -0.120, tz * 1.15), (0.012, 0.012, 0.012), rings=4, segs=6)
    tail.add_ellipsoid("Brass_Gold", (0.0, -0.145, 0.0), (0.018, 0.020, 0.018), rings=5, segs=8)
    tail.end_outline("Outline_Navy", thickness=0.0016)

    return scene.export_glb(out_path)


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    targets = [
        ("fishing_rod_storybook.glb", generate_fishing_rod),
        ("fishing_bobber_storybook.glb", generate_bobber),
        ("fishing_shadow_storybook.glb", generate_shadow),
        ("fishing_fish_polar.glb", generate_polar_fish),
        ("fishing_fish_coral.glb", generate_coral_fish),
        ("fishing_fish_valley.glb", generate_valley_fish),
        ("fishing_surprise_wonder.glb", generate_surprise_wonder),
    ]
    total_kb = 0.0
    for filename, builder in targets:
        path = os.path.join(OUT_DIR, filename)
        info = builder(path)
        total_kb += info["sizeKB"]
        print(
            f"[OK] {filename}: {info['sizeKB']} KB | {info['triangles']} tris | "
            f"nodes={info['nodes']} | size={info['sizeMeters']}"
        )
    print(f"Total fishing GLB bundle: {total_kb:.1f} KB")


if __name__ == "__main__":
    main()
