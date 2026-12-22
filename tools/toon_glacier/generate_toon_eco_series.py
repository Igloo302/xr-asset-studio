#!/usr/bin/env python3
"""
Generate six redrawn & optimized Storybook Toon eco-themed desktop volume .glb assets
matching the Eco Series pipeline contract:
- Uniform max(W, D) = 0.280m (±0.002m), bottom y = 0.0, horizontally centered (0, 0), front +Z
- Pure KHR_materials_unlit + Outline_Navy (#1C254A) inverted hull
- Clean independent animated fx_* nodes in the Idle glTF clip:
  * polar:   fx_aurora, fx_lighthouse_halo, fx_sparkles
  * amazon:  fx_fireflies, fx_sparkles
  * savanna: fx_sparkles
  * alpine:  fx_sparkles
  * valley:  fx_fireflies, fx_sparkles
  * beach:   fx_sparkles
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys
from typing import Callable, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(__file__))
from generate_toon_glacier_2026 import (  # noqa: E402
    build_penguin,
    build_pine,
    build_polar_bear,
)
from toon_glb_core import (  # noqa: E402
    ToonGlbScene,
    Vec2,
    Vec3,
    encode_rgba_png,
    hex_rgb_u8,
    rot_y,
)

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_MODELS = os.path.join(REPO_ROOT, "app", "src", "main", "assets", "models")

TARGET_MAX_SPAN_M = 0.280
SPAN_TOL_M = 0.002
PIVOT_TOL_M = 0.002
MAX_Y = 0.24

REQUIRED_FX_NODES: Dict[str, List[str]] = {
    "toon_eco_polar": ["fx_aurora", "fx_lighthouse_halo", "fx_sparkles"],
    "toon_eco_amazon": ["fx_fireflies", "fx_sparkles"],
    "toon_eco_savanna": ["fx_sparkles"],
    "toon_eco_alpine": ["fx_sparkles"],
    "toon_eco_valley": ["fx_fireflies", "fx_sparkles"],
    "toon_eco_beach": ["fx_sparkles"],
}


def qs(n: int) -> int:
    """Balanced mesh subdivision for crisp silhouettes well under triangle & MB budgets."""
    return max(4, (n * 11) // 16)


def smooth_poly(pts: List[Vec2], passes: int = 2) -> List[Vec2]:
    """Chaikin corner-cutting to turn coarse polygons into organic storybook contours."""
    cur = list(pts)
    for _ in range(passes):
        nxt: List[Vec2] = []
        n = len(cur)
        for i in range(n):
            p0 = cur[i]
            p1 = cur[(i + 1) % n]
            nxt.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
            nxt.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
        cur = nxt
    return cur


def define_eco_palette(scene: ToonGlbScene) -> None:
    scene.define_default_palette()
    # Boosted vibrant storybook unlit hues (never grey or muddy)
    scene.define_material("Moss_Green", "#4EB86F")
    scene.define_material("Leaf_Bright", "#86E88D")
    scene.define_material("Canopy_Deep", "#2E915E")
    scene.define_material("Bud_Yellow", "#F2F46E")
    scene.define_material("Blossom_Pink", "#FFA3BF")
    scene.define_material("Rock_Terra", "#C97553")
    scene.define_material("Rock_Gray", "#88A2BA")
    scene.define_material("Rock_Dark", "#556E87")
    scene.define_material("Sand_Gold", "#F9E6B3")
    scene.define_material("Sand_Side", "#E0BD7E")
    scene.define_material("Foam_Cream", "#FFFDF6")
    scene.define_material("Grass_Amber", "#F4CE69")
    scene.define_material("Coral_Pink", "#FF8AAE")
    scene.define_material("Macaw_Blue", "#3AA6F2")
    scene.define_material("Sea_Teal", "#4BE2EA", alpha=0.80, double_sided=True)
    scene.define_material("Sea_Deep", "#29C2D4", alpha=0.72, double_sided=True)
    scene.define_material("Valley_Green", "#67D27B")
    scene.define_material("Terrace_Lime", "#A6EA74")
    scene.define_material("Firefly_Glow", "#FFF176", alpha=0.92, double_sided=True)
    scene.define_material("Firefly_Aura", "#D9FF7A", alpha=0.38, double_sided=True)
    scene.define_material("Halo_Beam", "#FFE98A", alpha=0.34, double_sided=True)
    scene.define_material("Halo_Ring", "#FFF6B8", alpha=0.72, double_sided=True)
    scene.define_material("Aurora_Cyan_Soft", "#62F2DF", alpha=0.40, double_sided=True)
    scene.define_material("Aurora_Pink_Bright", "#FF9AD0", alpha=0.36, double_sided=True)
    scene.define_material("Sail_Cream", "#FFFDF6", double_sided=True)
    scene.define_material("Rock_Mid_Blue", "#4F6899")
    scene.define_material("Rock_Deep_Indigo", "#334572")
    scene.define_material("Scarf_Orange", "#F79433")
    scene.define_material("Scarf_Shade", "#D9701C")
    scene.define_material("Cabin_Amber", "#D88A49")
    scene.define_material("Cabin_Log_Shade", "#B56830")
    scene.define_material("Porthole_Glass", "#4A658E")
    scene.define_material("Porthole_Highlight", "#9AD4F5")
    scene.define_material("Pine_Sage", "#56B48B")
    scene.define_material("Pine_Sage_Dark", "#3F9672")
    scene.define_material("Foam_Edge", "#EAFBFF")
    scene.define_material("Sparkle_Mint", "#8CEEC8")


def normalize_scene_bounds(scene: ToonGlbScene, target_max_xz: float = TARGET_MAX_SPAN_M) -> None:
    """
    Uniformly scale all parts & translations so max(W, D) == 0.280m,
    horizontal center == (0, 0), and bottom Y == 0.0.
    """
    abs_trans: Dict[str, Tuple[float, float, float]] = {}
    for pname in scene.part_order:
        p = scene.parts[pname]
        px, py, pz = p.translation
        if p.parent and p.parent in abs_trans:
            ox, oy, oz = abs_trans[p.parent]
            abs_trans[pname] = (ox + px, oy + py, oz + pz)
        else:
            abs_trans[pname] = (px, py, pz)

    g_min = [float("inf"), float("inf"), float("inf")]
    g_max = [float("-inf"), float("-inf"), float("-inf")]

    for pname in scene.part_order:
        p = scene.parts[pname]
        ox, oy, oz = abs_trans[pname]
        for pos_list, _nrm_list, _uv_list, _idx_list in p.buckets.values():
            for px, py, pz in pos_list:
                wx, wy, wz = px + ox, py + oy, pz + oz
                if wx < g_min[0]:
                    g_min[0] = wx
                if wy < g_min[1]:
                    g_min[1] = wy
                if wz < g_min[2]:
                    g_min[2] = wz
                if wx > g_max[0]:
                    g_max[0] = wx
                if wy > g_max[1]:
                    g_max[1] = wy
                if wz > g_max[2]:
                    g_max[2] = wz

    span_x = g_max[0] - g_min[0]
    span_z = g_max[2] - g_min[2]
    max_xz = max(span_x, span_z, 1e-6)
    scale = target_max_xz / max_xz

    cx = 0.5 * (g_min[0] + g_max[0]) * scale
    min_y = g_min[1] * scale
    cz = 0.5 * (g_min[2] + g_max[2]) * scale
    shift = (-cx, -min_y, -cz)

    for pname in scene.part_order:
        p = scene.parts[pname]
        tx, ty, tz = p.translation
        if p.parent is None:
            p.translation = (tx * scale + shift[0], ty * scale + shift[1], tz * scale + shift[2])
        else:
            p.translation = (tx * scale, ty * scale, tz * scale)
        for pos_list, _nrm_list, _uv_list, _idx_list in p.buckets.values():
            pos_list[:] = [(px * scale, py * scale, pz * scale) for px, py, pz in pos_list]

    scaled_motions = []
    for node_name, kind, amount, period in scene.motions:
        if kind == "bob":
            scaled_motions.append((node_name, kind, amount * scale, period))
        else:
            scaled_motions.append((node_name, kind, amount, period))
    scene.motions = scaled_motions


def add_sparkles_fx(
    scene: ToonGlbScene,
    points: List[Tuple[float, float, float, float, str]],
    name: str = "fx_sparkles",
    bob_amount: float = 0.006,
) -> None:
    part = scene.part(name)
    for sx, sy, sz, ss, smat in points:
        part.add_sparkle_star(smat, (sx, sy, sz), ss, ry=sx * 5.0)
    scene.animate(name, "bob", amount=bob_amount, period=2.1)


def add_fireflies_fx(
    scene: ToonGlbScene,
    points: List[Tuple[float, float, float, float]],
    name: str = "fx_fireflies",
) -> None:
    part = scene.part(name)
    for fx, fy, fz, rad in points:
        part.add_ellipsoid("Firefly_Glow", (fx, fy, fz), (rad, rad, rad), rings=5, segs=8)
        part.add_ellipsoid("Firefly_Aura", (fx, fy, fz), (rad * 2.0, rad * 2.0, rad * 2.0), rings=5, segs=8)
    scene.animate(name, "bob", amount=0.007, period=2.4)


def add_ripples(
    part,
    cx: float,
    cz: float,
    y: float = 0.002,
    radii: Tuple[float, ...] = (0.018, 0.027, 0.036),
) -> None:
    for rr in radii:
        part.add_torus("Crevice_Cyan", (cx, y, cz), rr, 0.0010, major_segs=qs(24), minor_segs=6)


def add_flower_tuft(part, pos: Vec3, mat: str, sc: float = 1.0) -> None:
    x, y, z = pos
    for ang in (0.0, 2.1, 4.2):
        lx = x + math.cos(ang) * 0.0032 * sc
        lz = z + math.sin(ang) * 0.0032 * sc
        part.add_ellipsoid("Leaf_Bright", (lx, y + 0.0016 * sc, lz), (0.0034 * sc, 0.0016 * sc, 0.0024 * sc), rings=4, segs=6, ry=-ang)
    part.add_ellipsoid(mat, (x, y + 0.0040 * sc, z), (0.0028 * sc, 0.0024 * sc, 0.0028 * sc), rings=5, segs=8)
    part.add_ellipsoid("Bud_Yellow", (x, y + 0.0056 * sc, z), (0.0012 * sc, 0.0010 * sc, 0.0012 * sc), rings=4, segs=6)


def add_boulder_cluster(part, pos: Vec3, base_r: float, mat_main: str = "Rock_Gray", mat_hi: str = "Snow_Cream") -> None:
    x, y, z = pos
    part.begin_outline()
    part.add_frustum(mat_main, (x, y + base_r * 0.35, z), base_r, base_r * 0.68, base_r * 0.72, segs=7, ry=0.4, jitter=0.0005)
    part.add_frustum(mat_main, (x + base_r * 0.72, y + base_r * 0.24, z + base_r * 0.25), base_r * 0.65, base_r * 0.42, base_r * 0.50, segs=6, ry=1.1, jitter=0.0004)
    part.add_frustum(mat_hi, (x, y + base_r * 0.74, z), base_r * 0.64, base_r * 0.32, base_r * 0.16, segs=7, ry=0.4)
    part.end_outline("Outline_Navy", thickness=0.0009)


def build_sea_lagoon_png(size: int = 512, base_hex: str = "#3BE0E6", hi_hex: str = "#B4FBFF", lo_hex: str = "#22B8C8") -> bytes:
    """Hand-drawn turquoise wave strokes & ripples matching the Storybook Toon style."""
    bg_r, bg_g, bg_b = hex_rgb_u8(base_hex)
    ln_r, ln_g, ln_b = hex_rgb_u8(hi_hex)
    dk_r, dk_g, dk_b = hex_rgb_u8(lo_hex)

    buf = bytearray(size * size * 4)
    for i in range(0, len(buf), 4):
        buf[i] = bg_r
        buf[i + 1] = bg_g
        buf[i + 2] = bg_b
        buf[i + 3] = 228

    def set_px(px: int, py: int, r: int, g: int, b: int) -> None:
        if 0 <= px < size and 0 <= py < size:
            idx = (py * size + px) * 4
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = 248

    for row in range(11):
        y_base = int(size * (0.07 + row * 0.084))
        for seg in range(7):
            x0 = int(size * (0.04 + seg * 0.138 + (row % 2) * 0.055))
            length = 24 + ((row * 13 + seg * 19) % 24)
            col = (ln_r, ln_g, ln_b) if (row + seg) % 3 != 0 else (dk_r, dk_g, dk_b)
            for dx in range(length):
                yy = y_base + int(2.6 * math.sin((x0 + dx) * 0.065))
                for dy in (-1, 0, 1):
                    set_px(x0 + dx, yy + dy, *col)
    return encode_rgba_png(size, size, buf)


def build_compact_island(
    island,
    polys: List[Tuple[List[Vec2], float, float, str, str, str]],
    outline_thick: float = 0.0019,
    smooth_passes: int = 1,
) -> None:
    island.begin_outline()
    for poly, y_top, y_bot, mat_top, mat_side, mat_rim in polys:
        sp = smooth_poly(poly, smooth_passes) if smooth_passes > 0 else poly
        island.add_polygon_slab(
            mat_top,
            mat_side,
            sp,
            y_top,
            y_bot,
            mat_rim=mat_rim,
            rim_h=0.0028,
            jitter=0.0005,
        )
    island.end_outline("Outline_Navy", thickness=outline_thick)


def build_lush_tree(part, origin: Vec3, sc: float = 1.0, style: str = "oak") -> None:
    """Summer storybook deciduous or blossom tree (no snow caps)."""
    x, y, z = origin
    crown_mats = {
        "oak": ("Canopy_Deep", "Moss_Green", "Leaf_Bright"),
        "lime": ("Moss_Green", "Leaf_Bright", "Terrace_Lime"),
        "blossom": ("Moss_Green", "Blossom_Pink", "Coral_Pink"),
    }[style]
    m0, m1, m2 = crown_mats
    part.begin_outline()
    part.add_frustum("Warm_Wood", (x, y + 0.011 * sc, z), 0.0048 * sc, 0.0032 * sc, 0.022 * sc, segs=qs(10))
    part.add_ellipsoid(m0, (x, y + 0.026 * sc, z), (0.017 * sc, 0.011 * sc, 0.016 * sc), rings=qs(8), segs=qs(12), jitter=0.0005)
    part.add_ellipsoid(m1, (x - 0.006 * sc, y + 0.032 * sc, z + 0.005 * sc), (0.013 * sc, 0.009 * sc, 0.013 * sc), rings=qs(7), segs=qs(10))
    part.add_ellipsoid(m2, (x + 0.005 * sc, y + 0.035 * sc, z - 0.004 * sc), (0.011 * sc, 0.008 * sc, 0.011 * sc), rings=qs(7), segs=qs(10))
    part.end_outline("Outline_Navy", thickness=0.0010)


# ---------------------------------------------------------------------------
# 1. POLAR GLACIER (Faithful 3D Volume Diorama matching IMG_9671 reference)
# ---------------------------------------------------------------------------
def _add_tapered_stratum(
    part,
    poly_xz: List[Vec2],
    y_bot: float,
    y_top: float,
    scale_bot: float,
    scale_top: float,
    mat_top: str,
    mat_side: str,
    mat_bot: str,
    mat_pink_rim: Optional[str] = None,
    rim_h: float = 0.0028,
) -> None:
    """Extrude a faceted polygon stratum tapering from scale_top at y_top down to scale_bot at y_bot."""
    n = len(poly_xz)
    area2 = sum(
        poly_xz[i][0] * poly_xz[(i + 1) % n][1] - poly_xz[(i + 1) % n][0] * poly_xz[i][1]
        for i in range(n)
    )
    if area2 < 0:
        poly_xz = list(reversed(poly_xz))
    top_pts = [(p[0] * scale_top, y_top, p[1] * scale_top) for p in poly_xz]
    bot_pts = [(p[0] * scale_bot, y_bot, p[1] * scale_bot) for p in poly_xz]
    tc = (0.0, y_top, 0.0)
    bc = (0.0, y_bot, 0.0)
    for i in range(n):
        j = (i + 1) % n
        part.add_tri(mat_top, tc, top_pts[j], top_pts[i])
        part.add_tri(mat_bot, bc, bot_pts[i], bot_pts[j])
        if mat_pink_rim and (y_top - y_bot) > rim_h * 1.6:
            t_frac = rim_h / (y_top - y_bot)
            r0 = (
                bot_pts[i][0] + (top_pts[i][0] - bot_pts[i][0]) * t_frac,
                y_bot + rim_h,
                bot_pts[i][2] + (top_pts[i][2] - bot_pts[i][2]) * t_frac,
            )
            r1 = (
                bot_pts[j][0] + (top_pts[j][0] - bot_pts[j][0]) * t_frac,
                y_bot + rim_h,
                bot_pts[j][2] + (top_pts[j][2] - bot_pts[j][2]) * t_frac,
            )
            part.add_quad(mat_pink_rim, bot_pts[i], r0, r1, bot_pts[j])
            part.add_quad(mat_side, r0, top_pts[i], top_pts[j], r1)
        else:
            part.add_quad(mat_side, bot_pts[i], top_pts[i], top_pts[j], bot_pts[j])


def _add_tube_segment(part, mat: str, p0: Vec3, p1: Vec3, radius: float, segs: int = 6) -> None:
    """Build an oriented polygonal tube directly between p0 and p1."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-6:
        return
    d = (dx / length, dy / length, dz / length)
    up = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
    cx = d[1] * up[2] - d[2] * up[1]
    cy = d[2] * up[0] - d[0] * up[2]
    cz = d[0] * up[1] - d[1] * up[0]
    cl = math.sqrt(cx * cx + cy * cy + cz * cz)
    u = (cx / cl, cy / cl, cz / cl)
    v = (
        d[1] * u[2] - d[2] * u[1],
        d[2] * u[0] - d[0] * u[2],
        d[0] * u[1] - d[1] * u[0],
    )
    r0: List[Vec3] = []
    r1: List[Vec3] = []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang) * radius, math.sin(ang) * radius
        off = (u[0] * ca + v[0] * sa, u[1] * ca + v[1] * sa, u[2] * ca + v[2] * sa)
        r0.append((p0[0] + off[0], p0[1] + off[1], p0[2] + off[2]))
        r1.append((p1[0] + off[0], p1[1] + off[1], p1[2] + off[2]))
    for i in range(segs):
        j = (i + 1) % segs
        part.add_quad(mat, r0[i], r1[i], r1[j], r0[j])


def _add_local_box(
    part,
    mat: str,
    local_center: Vec3,
    size: Vec3,
    local_rx: float = 0.0,
    local_rz: float = 0.0,
    world_yaw: float = 0.0,
    origin: Vec3 = (0.0, 0.0, 0.0),
) -> None:
    """Create a box tilted in local coordinates first, then rotated by world_yaw around +Y and offset by origin."""
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    corners = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
    ]
    cx, cy, cz = local_center
    ox, oy, oz = origin
    pts: List[Vec3] = []
    for px, py, pz in corners:
        crz, srz = math.cos(local_rz), math.sin(local_rz)
        x1, y1, z1 = px * crz - py * srz, px * srz + py * crz, pz
        crx, srx = math.cos(local_rx), math.sin(local_rx)
        x2, y2, z2 = x1, y1 * crx - z1 * srx, y1 * srx + z1 * crx
        rx_p = rot_y((x2 + cx, y2 + cy, z2 + cz), world_yaw)
        pts.append((rx_p[0] + ox, rx_p[1] + oy, rx_p[2] + oz))
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
        (3, 7, 6, 2), (0, 4, 7, 3), (1, 2, 6, 5),
    ]
    for i0, i1, i2, i3 in faces:
        part.add_quad(mat, pts[i0], pts[i1], pts[i2], pts[i3])


def _add_local_prism_gable(
    part,
    mat: str,
    y_base: float,
    y_peak: float,
    half_w: float,
    half_d: float,
    world_yaw: float = 0.0,
) -> None:
    """Triangular gable prism extending along local Z so pitched roof leaves zero gap."""
    fl = rot_y((-half_w, y_base, half_d), world_yaw)
    fr = rot_y((half_w, y_base, half_d), world_yaw)
    fp = rot_y((0.0, y_peak, half_d), world_yaw)
    bl = rot_y((-half_w, y_base, -half_d), world_yaw)
    br = rot_y((half_w, y_base, -half_d), world_yaw)
    bp = rot_y((0.0, y_peak, -half_d), world_yaw)
    part.add_tri(mat, fl, fr, fp)
    part.add_tri(mat, br, bl, bp)
    part.add_quad(mat, fl, fp, bp, bl)
    part.add_quad(mat, fr, br, bp, fp)
    part.add_quad(mat, fl, bl, br, fr)


def build_radial_glow_png(size: int = 128, hex_color: str = "#FFE678", peak_alpha: int = 215) -> bytes:
    """Smooth Gaussian radial alpha falloff PNG for soft lantern glow without hard circle edge."""
    r, g, b = hex_rgb_u8(hex_color)
    buf = bytearray(size * size * 4)
    half = (size - 1) * 0.5
    for py in range(size):
        dy = (py - half) / half
        for px in range(size):
            dx = (px - half) / half
            dist2 = dx * dx + dy * dy
            if dist2 >= 1.0:
                a = 0
            else:
                falloff = math.exp(-dist2 * 4.4) * (1.0 - dist2)
                a = max(0, min(255, int(peak_alpha * falloff)))
            idx = (py * size + px) * 4
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = a
    return encode_rgba_png(size, size, buf)


def build_aurora_ribbon_png(w: int = 128, h: int = 64, hex_color: str = "#7CE6C4", peak_alpha: int = 190) -> bytes:
    """Silky aurora curtain RGBA gradient fading softly at both horizontal tips and top edge."""
    r, g, b = hex_rgb_u8(hex_color)
    buf = bytearray(w * h * 4)
    for py in range(h):
        v = py / float(max(1, h - 1))  # 0 at top, 1 at bottom in PNG space
        # Brighter bottom curtain hem fading upward
        vert = math.sin(v * math.pi) ** 0.75 * (0.45 + 0.55 * v)
        for px in range(w):
            u = px / float(max(1, w - 1))
            horiz = math.sin(u * math.pi) ** 0.65
            a = max(0, min(255, int(peak_alpha * vert * horiz)))
            idx = (py * w + px) * 4
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = a
    return encode_rgba_png(w, h, buf)


def build_polar_river_png(size: int = 256) -> bytes:
    """Curved storybook river flow strokes with soft shore foam edges."""
    bg_r, bg_g, bg_b = hex_rgb_u8("#46DCE6")
    hi_r, hi_g, hi_b = hex_rgb_u8("#B8FCFF")
    md_r, md_g, md_b = hex_rgb_u8("#2ABAC9")
    buf = bytearray(size * size * 4)
    for i in range(0, len(buf), 4):
        buf[i], buf[i + 1], buf[i + 2], buf[i + 3] = bg_r, bg_g, bg_b, 255

    def set_px(px: int, py: int, r: int, g: int, b: int) -> None:
        if 0 <= px < size and 0 <= py < size:
            idx = (py * size + px) * 4
            buf[idx], buf[idx + 1], buf[idx + 2], buf[idx + 3] = r, g, b, 255

    # Gentle meandering S-flow strokes along V
    for s_idx in range(14):
        u_base = int(size * (0.08 + (s_idx % 7) * 0.13))
        v_start = int(size * (0.04 + (s_idx // 7) * 0.44 + (s_idx % 3) * 0.08))
        length = int(size * 0.24)
        col = (hi_r, hi_g, hi_b) if s_idx % 3 != 0 else (md_r, md_g, md_b)
        for dv in range(length):
            vv = (v_start + dv) % size
            uu = u_base + int(5.0 * math.sin((vv / float(size)) * math.pi * 3.0 + s_idx))
            for dx in (-1, 0):
                set_px(uu + dx, vv, *col)
    return encode_rgba_png(size, size, buf)


def build_reference_pine(part, pos: Vec3, sc: float) -> None:
    """Three-tier sage-mint pine tree with scalloped cream snow blankets on every tier (IMG_9671)."""
    x, y, z = pos
    part.begin_outline()
    part.add_frustum("Warm_Wood", (x, y + 0.0055 * sc, z), 0.0036 * sc, 0.0028 * sc, 0.011 * sc, segs=7, cap_bottom=False)
    tiers = [
        (0.0150 * sc, 0.0168 * sc, 0.0055 * sc, 0.0145 * sc, "Pine_Sage_Dark"),
        (0.0258 * sc, 0.0136 * sc, 0.0040 * sc, 0.0135 * sc, "Pine_Sage"),
        (0.0360 * sc, 0.0100 * sc, 0.0012 * sc, 0.0125 * sc, "Pine_Sage"),
    ]
    for cy, r0, r1, h, mat in tiers:
        part.add_frustum(mat, (x, y + cy, z), r0, r1, h, segs=9, cap_bottom=False, jitter=0.0004 * sc)
        # Snow blanket sits proudly over upper half of foliage tier with zero Z-fighting
        part.add_frustum(
            "Snow_Cream",
            (x, y + cy + h * 0.25, z),
            r0 * 0.78,
            r1 * 1.04,
            h * 0.56,
            segs=9,
            cap_bottom=False,
            jitter=0.0003 * sc,
        )
    part.end_outline("Outline_Navy", thickness=0.00105 * min(1.1, max(0.85, sc)))


def build_waving_polar_bear(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    """Plump standing polar bear wearing an orange scarf with fringe, paw pads & waving arm (IMG_9671)."""
    def bp(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Bear_Fur", bp(0, 0.0145, 0), (0.0128 * s, 0.0136 * s, 0.0115 * s), rings=9, segs=13, ry=yaw)
    part.add_ellipsoid("Snow_Shade", bp(0, 0.008, -0.0105), (0.0038 * s, 0.0038 * s, 0.0038 * s), rings=5, segs=8)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Bear_Fur", bp(sx * 0.0068, 0.0058, 0.0042), (0.0048 * s, 0.0046 * s, 0.0058 * s), rings=6, segs=9, ry=yaw)
    part.add_ellipsoid("Bear_Fur", bp(-0.0120, 0.0155, 0.0025), (0.0042 * s, 0.0072 * s, 0.0042 * s), rings=6, segs=9, rz=-0.28, ry=yaw)
    part.add_ellipsoid("Bear_Fur", bp(0.0138, 0.0246, 0.0032), (0.0042 * s, 0.0080 * s, 0.0042 * s), rings=6, segs=9, rz=-0.62, ry=yaw)
    # Orange knit scarf wrap + hanging fringed scarf tail
    part.add_torus("Scarf_Orange", bp(0, 0.0252, 0.0010), 0.0094 * s, 0.0031 * s, major_segs=14, minor_segs=6, ry=yaw)
    _add_local_box(
        part,
        "Scarf_Orange",
        (0.0048 * s, 0.0176 * s, 0.0114 * s),
        (0.0048 * s, 0.0114 * s, 0.0032 * s),
        local_rx=-0.12,
        local_rz=-0.06,
        world_yaw=yaw,
        origin=origin,
    )
    # 3 distinct fringed scarf tassels at tip
    for fx in (-0.0015, 0.0, 0.0015):
        _add_local_box(
            part,
            "Scarf_Shade",
            ((0.0052 + fx) * s, 0.0108 * s, 0.0122 * s),
            (0.0011 * s, 0.0024 * s, 0.0028 * s),
            local_rx=-0.12,
            local_rz=-0.06,
            world_yaw=yaw,
            origin=origin,
        )
    part.add_ellipsoid("Bear_Fur", bp(0, 0.0346, 0.0018), (0.0114 * s, 0.0102 * s, 0.0102 * s), rings=9, segs=13, ry=yaw)
    part.add_ellipsoid("Bear_Fur", bp(0, 0.0324, 0.0112), (0.0050 * s, 0.0038 * s, 0.0042 * s), rings=6, segs=9, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Bear_Fur", bp(sx * 0.0076, 0.0426, 0.0010), (0.0034 * s, 0.0034 * s, 0.0026 * s), rings=5, segs=8, ry=yaw)
    part.end_outline("Outline_Navy", thickness=0.00115 * s)

    # Facial details, ear blush, smiling mouth & raised paw pad beans
    part.add_ellipsoid("Outline_Navy", bp(0, 0.0340, 0.0152), (0.0018 * s, 0.0014 * s, 0.0014 * s), rings=5, segs=8)
    part.add_box("Outline_Navy", bp(0, 0.0314, 0.0148), (0.0028 * s, 0.0008 * s, 0.0008 * s), ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Outline_Navy", bp(sx * 0.0044, 0.0363, 0.0118), (0.0014 * s, 0.0015 * s, 0.0013 * s), rings=5, segs=8)
        part.add_ellipsoid("Bear_Blush", bp(sx * 0.0070, 0.0324, 0.0098), (0.0024 * s, 0.0015 * s, 0.0012 * s), rings=4, segs=8)
        part.add_ellipsoid("Bear_Blush", bp(sx * 0.0076, 0.0426, 0.0032), (0.0016 * s, 0.0016 * s, 0.0008 * s), rings=4, segs=6)
    # Pink paw pad on waving paw
    part.add_ellipsoid("Bear_Blush", bp(0.0165, 0.0272, 0.0064), (0.0018 * s, 0.0018 * s, 0.0010 * s), rings=4, segs=6)


def _add_vertical_curtain_ribbon(
    part,
    mat: str,
    spine_pts: List[Vec3],
    heights: List[float],
) -> None:
    """Create a vertical waving aurora curtain ribbon standing upright in 3D space."""
    for i in range(len(spine_pts) - 1):
        p0, p1 = spine_pts[i], spine_pts[i + 1]
        h0, h1 = heights[i], heights[i + 1]
        b0, t0 = (p0[0], p0[1], p0[2]), (p0[0], p0[1] + h0, p0[2])
        b1, t1 = (p1[0], p1[1], p1[2]), (p1[0], p1[1] + h1, p1[2])
        u0 = i / max(1, len(spine_pts) - 1)
        u1 = (i + 1) / max(1, len(spine_pts) - 1)
        part.add_quad(mat, b0, b1, t1, t0, (u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))


def generate_polar(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoPolar")
    define_eco_palette(scene)
    river_png = build_polar_river_png(256)
    glow_png = build_radial_glow_png(128, "#FFE678", peak_alpha=210)
    aurora_mint_png = build_aurora_ribbon_png(128, 64, "#7CE6C4", peak_alpha=185)
    aurora_pink_png = build_aurora_ribbon_png(128, 64, "#F29CC4", peak_alpha=185)
    scene.define_material("River_Surface", "#46DCE6", alpha=1.0, double_sided=True, png_bytes=river_png)
    scene.define_material("Halo_Glow_Soft", "#FFE678", alpha=0.95, double_sided=True, png_bytes=glow_png)
    scene.define_material("Aurora_Mint_Ribbon", "#7CE6C4", alpha=0.95, double_sided=True, png_bytes=aurora_mint_png)
    scene.define_material("Aurora_Pink_Ribbon", "#F29CC4", alpha=0.95, double_sided=True, png_bytes=aurora_pink_png)

    # -------------------------------------------------------------------------
    # 1. TAPERED FACETED FLOATING ISLAND BASE (Deep indigo strata + Pink rim)
    # -------------------------------------------------------------------------
    outer_ring: List[Vec2] = [
        (-0.126, -0.004),
        (-0.116, 0.056),
        (-0.074, 0.096),
        (-0.010, 0.114),
        (0.036, 0.106),
        (0.092, 0.076),
        (0.122, 0.022),
        (0.116, -0.042),
        (0.076, -0.092),
        (0.014, -0.112),
        (-0.056, -0.104),
        (-0.108, -0.062),
    ]

    base = scene.part("island_base")
    base.begin_outline()
    _add_tapered_stratum(
        base,
        outer_ring,
        y_bot=0.000,
        y_top=0.024,
        scale_bot=0.62,
        scale_top=0.84,
        mat_top="Rock_Deep_Indigo",
        mat_side="Rock_Deep_Indigo",
        mat_bot="Rock_Deep_Indigo",
        mat_pink_rim="Accent_Pink",
        rim_h=0.0038,
    )
    _add_tapered_stratum(
        base,
        outer_ring,
        y_bot=0.024,
        y_top=0.050,
        scale_bot=0.84,
        scale_top=1.00,
        mat_top="Snow_Shade",
        mat_side="Rock_Mid_Blue",
        mat_bot="Rock_Deep_Indigo",
        mat_pink_rim="Accent_Pink",
        rim_h=0.0024,
    )
    base.end_outline("Outline_Navy", thickness=0.0021)

    pink_ribs = scene.part("island_pink_facets")
    for idx in (1, 2, 3, 4, 5, 6, 7):
        px, pz = outer_ring[idx]
        p_bot = (px * 0.62, 0.001, pz * 0.62)
        p_mid = (px * 0.84, 0.024, pz * 0.84)
        p_top = (px * 1.00, 0.050, pz * 1.00)
        _add_tube_segment(pink_ribs, "Accent_Pink", p_bot, p_mid, 0.0012, segs=6)
        _add_tube_segment(pink_ribs, "Accent_Pink", p_mid, p_top, 0.0011, segs=6)

    # -------------------------------------------------------------------------
    # 2. SNOW PLATEAUS CARVED BY WINDING TURQUOISE RIVER
    # -------------------------------------------------------------------------
    y_floor = 0.050
    y_water = 0.059
    y_bank = 0.068
    y_lh_terr = 0.075
    y_cab_terr = 0.082

    river_poly: List[Vec2] = [
        (-0.018, -0.104),
        (0.016, -0.106),
        (0.012, -0.054),
        (-0.002, -0.018),
        (0.024, 0.018),
        (0.052, 0.042),
        (0.092, 0.076),
        (0.036, 0.106),
        (-0.010, 0.114),
        (-0.016, 0.074),
        (-0.022, 0.032),
        (-0.040, -0.006),
        (-0.032, -0.052),
    ]
    river = scene.part("river_channel")
    river.add_polygon_slab("River_Surface", "Melt_Teal", river_poly, y_water, y_floor, jitter=0.0002)

    left_bank: List[Vec2] = [
        (-0.126, -0.004),
        (-0.116, 0.056),
        (-0.074, 0.096),
        (-0.010, 0.114),
        (-0.012, 0.074),
        (-0.020, 0.034),
        (-0.038, -0.004),
        (-0.098, -0.014),
    ]
    lh_terrace: List[Vec2] = [
        (-0.118, -0.006),
        (-0.036, -0.010),
        (-0.024, -0.052),
        (-0.018, -0.102),
        (-0.056, -0.104),
        (-0.108, -0.062),
    ]
    right_bank: List[Vec2] = [
        (0.024, 0.016),
        (0.052, 0.042),
        (0.092, 0.076),
        (0.122, 0.022),
        (0.116, -0.036),
        (0.052, -0.022),
        (0.022, -0.004),
    ]
    cabin_terrace: List[Vec2] = [
        (-0.004, -0.020),
        (0.024, -0.002),
        (0.115, -0.032),
        (0.116, -0.042),
        (0.076, -0.092),
        (0.014, -0.112),
        (0.006, -0.056),
    ]

    snow_land = scene.part("snow_plateaus")
    build_compact_island(
        snow_land,
        [
            (left_bank, y_bank, y_floor, "Snow_Cream", "Snow_Shade", "Snow_Shade"),
            (lh_terrace, y_lh_terr, y_floor, "Snow_Cream", "Snow_Shade", "Snow_Shade"),
            (right_bank, y_bank, y_floor, "Snow_Cream", "Snow_Shade", "Snow_Shade"),
            (cabin_terrace, y_cab_terr, y_bank - 0.003, "Snow_Cream", "Snow_Shade", "Snow_Shade"),
        ],
        outline_thick=0.0019,
        smooth_passes=0,
    )

    # Vertical ice-block fracture lines on front snow cliffs + contact shadows (IMG_9671)
    cracks = scene.part("cliff_details")
    for cx, cz in [(-0.088, 0.082), (-0.042, 0.103), (0.104, 0.056), (0.119, -0.002)]:
        _add_tube_segment(cracks, "Outline_Navy", (cx, y_floor + 0.001, cz), (cx * 0.99, y_bank - 0.001, cz * 0.99), 0.00065, segs=4)
    # Soft cool contact shadow ovals under hero props
    cracks.add_frustum("Snow_Shade", (-0.062, y_bank + 0.0004, 0.052), 0.020, 0.020, 0.0006, segs=12)
    cracks.add_frustum("Snow_Shade", (-0.052, y_lh_terr + 0.0004, -0.052), 0.028, 0.028, 0.0006, segs=14)
    cracks.add_frustum("Snow_Shade", (0.048, y_cab_terr + 0.0004, -0.046), 0.030, 0.030, 0.0006, segs=12)

    floes = scene.part("river_ice_floes")
    floes.begin_outline()
    for fx, fz, fr, fy in [(-0.014, -0.010, 0.011, 0.005), (0.046, 0.074, 0.012, 0.005)]:
        floes.add_frustum("Snow_Cream", (fx, y_water + fy * 0.45, fz), fr * 0.92, fr * 0.85, fy, segs=6, ry=fx * 18.0, jitter=0.0004)
    floes.end_outline("Outline_Navy", thickness=0.0010)
    # Crisp shoreline foam rings around each stepping ice floe
    for fx, fz, fr in [(-0.014, -0.010, 0.0135), (0.046, 0.074, 0.0145)]:
        floes.add_torus("Foam_Edge", (fx, y_water + 0.0006, fz), fr, 0.0008, major_segs=16, minor_segs=4)

    # -------------------------------------------------------------------------
    # 3. ARCHED WOODEN SUSPENSION BRIDGE OVER THE RIVER
    # -------------------------------------------------------------------------
    bridge = scene.part("rope_bridge", translation=(0.006, y_bank, 0.032))
    bridge_yaw = 0.24
    half_span = 0.032
    half_w = 0.012
    post_h = 0.021
    bridge.begin_outline()
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            px, py, pz = rot_y((sx * half_span, post_h * 0.5, sz * half_w), bridge_yaw)
            bridge.add_box("Warm_Wood", (px, py, pz), (0.0044, post_h, 0.0044), ry=bridge_yaw)
            cx, cy_cap, cz = rot_y((sx * half_span, post_h + 0.0015, sz * half_w), bridge_yaw)
            bridge.add_box("Wood_Dark", (cx, cy_cap, cz), (0.0056, 0.0024, 0.0056), ry=bridge_yaw)
    num_planks = 8
    for i in range(num_planks):
        t = -1.0 + 2.0 * (i + 0.5) / num_planks
        lx = t * (half_span - 0.004)
        arch_y = 0.0065 * (1.0 - t * t) + 0.002
        tilt = -0.18 * t
        _add_local_box(
            bridge,
            "Cabin_Amber",
            (lx, arch_y, 0.0),
            (0.0056, 0.0026, half_w * 2.15),
            local_rz=tilt,
            world_yaw=bridge_yaw,
        )
    bridge.end_outline("Outline_Navy", thickness=0.0010)

    # Side longitudinal stringer beams + catenary ropes + vertical rope hangers
    for sz in (-1.0, 1.0):
        rope_pts: List[Vec3] = []
        deck_pts: List[Vec3] = []
        steps = 10
        for i in range(steps + 1):
            u = i / float(steps)
            t = -1.0 + 2.0 * u
            lx = t * half_span
            sag = 4.0 * u * (1.0 - u) * 0.0085
            ly = (post_h - 0.002) - sag
            dy = 0.0065 * (1.0 - t * t) + 0.0012
            rope_pts.append(rot_y((lx, ly, sz * half_w), bridge_yaw))
            deck_pts.append(rot_y((lx, dy, sz * half_w * 0.96), bridge_yaw))
        for i in range(steps):
            _add_tube_segment(bridge, "Outline_Navy", rope_pts[i], rope_pts[i + 1], 0.0009, segs=5)
            _add_tube_segment(bridge, "Wood_Dark", deck_pts[i], deck_pts[i + 1], 0.0011, segs=5)
        for i in (2, 4, 6, 8):
            _add_tube_segment(bridge, "Outline_Navy", deck_pts[i], rope_pts[i], 0.00055, segs=4)

    # -------------------------------------------------------------------------
    # 4. HERO STRIPED LIGHTHOUSE (Back-left terrace, portholes + railing + glow)
    # -------------------------------------------------------------------------
    lh = scene.part("lighthouse_body", translation=(-0.052, y_lh_terr, -0.052))
    lh.begin_outline()
    lh.add_frustum("Outline_Navy", (0, 0.0032, 0), 0.0255, 0.0242, 0.0064, segs=qs(20), cap_bottom=False)
    lh.add_frustum("Outline_Navy", (0, 0.0082, 0), 0.0230, 0.0218, 0.0044, segs=qs(20), cap_bottom=False)
    bands = [
        ("Coral_Red", 0.021, 0.0195, 0.012),
        ("Snow_Cream", 0.0195, 0.0180, 0.0115),
        ("Coral_Red", 0.0180, 0.0165, 0.0115),
        ("Snow_Cream", 0.0165, 0.0150, 0.0110),
        ("Coral_Red", 0.0150, 0.0138, 0.0105),
    ]
    cy = 0.0104
    for mat, r0, r1, h in bands:
        lh.add_frustum(mat, (0, cy + h * 0.5, 0), r0, r1, h, segs=qs(20), cap_bottom=False)
        cy += h
    lh.add_frustum("Outline_Navy", (0, cy + 0.0022, 0), 0.0182, 0.0195, 0.0044, segs=qs(20))
    lh.add_torus("Outline_Navy", (0, cy + 0.0095, 0), 0.0182, 0.0012, major_segs=qs(20), minor_segs=5)
    for k in range(12):
        ang = 2.0 * math.pi * k / 12.0
        lh.add_frustum("Outline_Navy", (math.cos(ang) * 0.0180, cy + 0.0065, math.sin(ang) * 0.0180), 0.00095, 0.00095, 0.0062, segs=5)
    lh.add_frustum("Warm_Light", (0, cy + 0.015, 0), 0.0114, 0.0114, 0.013, segs=qs(16))
    lh.add_frustum("Snow_Cream", (0, cy + 0.0215, 0), 0.0168, 0.0160, 0.0018, segs=qs(16))
    lh.add_frustum("Coral_Red", (0, cy + 0.0280, 0), 0.0168, 0.0020, 0.0125, segs=qs(16))
    lh.add_ellipsoid("Warm_Amber", (0, cy + 0.036, 0), (0.0028, 0.0032, 0.0028), rings=5, segs=8)
    lh.end_outline("Outline_Navy", thickness=0.00155)

    lh_yaw = 0.25
    for k in range(4):
        ang = lh_yaw + k * (math.pi * 0.5)
        lh.add_frustum("Outline_Navy", (math.cos(ang) * 0.0115, cy + 0.015, math.sin(ang) * 0.0115), 0.0009, 0.0009, 0.013, segs=5)
    # Framed wooden door + brass doorknob
    lh.add_box("Outline_Navy", rot_y((0.0, 0.0168, 0.0193), lh_yaw), (0.0092, 0.0134, 0.0026), ry=lh_yaw)
    lh.add_box("Cabin_Log_Shade", rot_y((0.0, 0.0166, 0.0199), lh_yaw), (0.0072, 0.0116, 0.0026), ry=lh_yaw)
    lh.add_ellipsoid("Warm_Amber", rot_y((0.0018, 0.0162, 0.0215), lh_yaw), (0.0009, 0.0009, 0.0009), rings=4, segs=6)
    # Circular portholes with dark bezel, slate glass, and bright sky-blue reflection
    for wy, wr in [(0.0345, 0.0172), (0.0515, 0.0152)]:
        lh.add_ellipsoid("Outline_Navy", rot_y((0.0, wy, wr), lh_yaw), (0.0044, 0.0044, 0.0022), rings=5, segs=10, ry=lh_yaw)
        lh.add_ellipsoid("Porthole_Glass", rot_y((0.0, wy, wr + 0.0010), lh_yaw), (0.0030, 0.0030, 0.0018), rings=5, segs=10, ry=lh_yaw)
        lh.add_ellipsoid("Porthole_Highlight", rot_y((-0.0009, wy + 0.0009, wr + 0.0021), lh_yaw), (0.0012, 0.0012, 0.0008), rings=4, segs=8, ry=lh_yaw)

    # Soft radial Gaussian glow planes (replaces hard-edged bubble spheres!)
    halo = scene.part("fx_lighthouse_halo", parent="lighthouse_body", translation=(0.0, cy + 0.018, 0.0))
    hr = 0.036
    for rot_a in (0.0, math.pi * 0.5):
        p0 = rot_y((-hr, -hr, 0.0), rot_a)
        p1 = rot_y((hr, -hr, 0.0), rot_a)
        p2 = rot_y((hr, hr, 0.0), rot_a)
        p3 = rot_y((-hr, hr, 0.0), rot_a)
        halo.add_quad("Halo_Glow_Soft", p0, p1, p2, p3, (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))

    # -------------------------------------------------------------------------
    # 5. DETAILED LOG CABIN + PROTRUDING LOG CORNERS + WINDOWS + SMOKE CURLS
    # -------------------------------------------------------------------------
    cab_yaw = -0.36
    cabin = scene.part("cabin_group", translation=(0.048, y_cab_terr, -0.046))
    cabin.begin_outline()
    cabin.add_box("Cabin_Amber", (0, 0.013, 0), (0.042, 0.024, 0.034), ry=cab_yaw)
    _add_local_prism_gable(cabin, "Cabin_Amber", y_base=0.025, y_peak=0.038, half_w=0.021, half_d=0.017, world_yaw=cab_yaw)
    # Horizontal timber log courses + protruding corner log ends (IMG_9671)
    for ly in (0.0045, 0.0105, 0.0165, 0.0220):
        cabin.add_box("Cabin_Log_Shade", (0, ly, 0), (0.0442, 0.0020, 0.0362), ry=cab_yaw)
        for sx in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                cabin.add_frustum("Cabin_Amber", rot_y((sx * 0.0228, ly, sz * 0.0160), cab_yaw), 0.0022, 0.0022, 0.0055, segs=6, rx=math.pi * 0.5, ry=cab_yaw)
                cabin.add_frustum("Cabin_Amber", rot_y((sx * 0.0195, ly, sz * 0.0185), cab_yaw), 0.0022, 0.0022, 0.0055, segs=6, rz=math.pi * 0.5, ry=cab_yaw)
    # Pitched thick snow roof + exposed dark wood fascia trim
    _add_local_box(cabin, "Wood_Dark", (-0.011, 0.0305, 0.0), (0.027, 0.0024, 0.040), local_rz=0.55, world_yaw=cab_yaw)
    _add_local_box(cabin, "Wood_Dark", (0.011, 0.0305, 0.0), (0.027, 0.0024, 0.040), local_rz=-0.55, world_yaw=cab_yaw)
    _add_local_box(cabin, "Snow_Cream", (-0.011, 0.0338, 0.0), (0.029, 0.0062, 0.0415), local_rz=0.55, world_yaw=cab_yaw)
    _add_local_box(cabin, "Snow_Cream", (0.011, 0.0338, 0.0), (0.029, 0.0062, 0.0415), local_rz=-0.55, world_yaw=cab_yaw)
    chim_off = rot_y((-0.005, 0.043, -0.008), cab_yaw)
    cabin.add_box("Rock_Gray", chim_off, (0.0085, 0.014, 0.0085), ry=cab_yaw)
    cabin.add_box("Snow_Cream", (chim_off[0], chim_off[1] + 0.0075, chim_off[2]), (0.0098, 0.0032, 0.0098), ry=cab_yaw)
    cabin.end_outline("Outline_Navy", thickness=0.00135)

    # Vertical gable timber boards + framed door + framed glowing 4-pane windows
    for gx in (-0.008, 0.0, 0.008):
        gh = 0.0095 - abs(gx) * 0.45
        cabin.add_box("Cabin_Log_Shade", rot_y((gx, 0.0255 + gh * 0.45, 0.0172), cab_yaw), (0.0014, gh, 0.0010), ry=cab_yaw)
    cabin.add_box("Wood_Dark", rot_y((-0.009, 0.0112, 0.0175), cab_yaw), (0.0108, 0.0174, 0.0022), ry=cab_yaw)
    cabin.add_box("Cabin_Log_Shade", rot_y((-0.009, 0.0108, 0.0181), cab_yaw), (0.0086, 0.0156, 0.0022), ry=cab_yaw)
    cabin.add_ellipsoid("Warm_Amber", rot_y((-0.0064, 0.0108, 0.0195), cab_yaw), (0.0009, 0.0009, 0.0009), rings=4, segs=6)

    # Front framed window
    cabin.add_box("Wood_Dark", rot_y((0.009, 0.014, 0.0178), cab_yaw), (0.0124, 0.0124, 0.0022), ry=cab_yaw)
    cabin.add_box("Warm_Light", rot_y((0.009, 0.014, 0.0184), cab_yaw), (0.0098, 0.0098, 0.0022), ry=cab_yaw)
    cabin.add_box("Outline_Navy", rot_y((0.009, 0.014, 0.0194), cab_yaw), (0.0104, 0.0012, 0.0012), ry=cab_yaw)
    cabin.add_box("Outline_Navy", rot_y((0.009, 0.014, 0.0194), cab_yaw), (0.0012, 0.0104, 0.0012), ry=cab_yaw)
    # Side framed window
    cabin.add_box("Wood_Dark", rot_y((0.0218, 0.014, 0.001), cab_yaw), (0.0022, 0.0118, 0.0126), ry=cab_yaw)
    cabin.add_box("Warm_Light", rot_y((0.0224, 0.014, 0.001), cab_yaw), (0.0022, 0.0094, 0.0102), ry=cab_yaw)
    cabin.add_box("Outline_Navy", rot_y((0.0233, 0.014, 0.001), cab_yaw), (0.0012, 0.0012, 0.0108), ry=cab_yaw)
    cabin.add_box("Outline_Navy", rot_y((0.0233, 0.014, 0.001), cab_yaw), (0.0012, 0.0100, 0.0012), ry=cab_yaw)

    smoke = scene.part("smoke_rings", parent="cabin_group", translation=(chim_off[0], chim_off[1] + 0.013, chim_off[2]))
    smoke.begin_outline()
    for sx, sy, sz, rx, ry, rz in [
        (0.001, 0.000, 0.000, 0.0034, 0.0028, 0.0028),
        (0.005, 0.005, -0.002, 0.0044, 0.0036, 0.0036),
        (0.002, 0.011, -0.003, 0.0038, 0.0032, 0.0032),
        (0.006, 0.016, -0.004, 0.0026, 0.0022, 0.0022),
    ]:
        smoke.add_ellipsoid("Snow_Cream", (sx, sy, sz), (rx, ry, rz), rings=5, segs=7)
    smoke.end_outline("Outline_Navy", thickness=0.00065)

    # -------------------------------------------------------------------------
    # 6. 7 LAYERED SNOWY PINE TREES FRAMING THE ISLAND (IMG_9671)
    # -------------------------------------------------------------------------
    pines = scene.part("pines_group")
    for px, py, pz, psc in [
        (-0.098, y_bank, 0.022, 1.06),
        (-0.084, y_bank, -0.006, 0.72),
        (-0.088, y_lh_terr, -0.050, 0.92),
        (0.004, y_cab_terr, -0.068, 0.88),
        (0.092, y_cab_terr, -0.044, 1.12),
        (0.098, y_bank, 0.016, 0.90),
        (0.078, y_bank, 0.036, 0.68),
    ]:
        build_reference_pine(pines, (px, py, pz), psc)

    # -------------------------------------------------------------------------
    # 7. WAVING POLAR BEAR WITH ORANGE SCARF (Front-left snow plateau)
    # -------------------------------------------------------------------------
    build_waving_polar_bear(scene.part("polar_bear_cub"), (-0.062, y_bank, 0.052), yaw=0.34, s=1.24)

    # -------------------------------------------------------------------------
    # 8. FLOWING VERTICAL AURORA CURTAINS & MULTI-COLOR SPARKLES
    # -------------------------------------------------------------------------
    aurora = scene.part("fx_aurora")
    mint_pts: List[Vec3] = []
    mint_hs: List[float] = []
    for i in range(17):
        t = i / 16.0
        ax = -0.124 + 0.218 * t
        ay = 0.140 + 0.026 * math.sin(t * math.pi * 1.15) + 0.008 * math.sin(t * math.pi * 2.5)
        az = -0.042 - 0.048 * math.sin(t * math.pi * 0.95)
        ah = 0.012 + 0.014 * math.sin(t * math.pi)
        mint_pts.append((ax, ay, az))
        mint_hs.append(ah)
    _add_vertical_curtain_ribbon(aurora, "Aurora_Mint_Ribbon", mint_pts, mint_hs)

    pink_pts: List[Vec3] = []
    pink_hs: List[float] = []
    for i in range(15):
        t = i / 14.0
        ax = -0.026 + 0.146 * t
        ay = 0.136 - 0.008 * math.sin(t * math.pi * 1.6) + 0.006 * math.cos(t * math.pi * 2.0)
        az = -0.076 + 0.032 * t
        ah = 0.010 + 0.011 * math.sin(t * math.pi)
        pink_pts.append((ax, ay, az))
        pink_hs.append(ah)
    _add_vertical_curtain_ribbon(aurora, "Aurora_Pink_Ribbon", pink_pts, pink_hs)

    add_sparkles_fx(scene, [
        (-0.098, 0.158, -0.035, 0.0055, "Bear_Blush"),
        (-0.024, 0.178, -0.052, 0.0075, "Warm_Light"),
        (-0.088, 0.168, -0.048, 0.0050, "Warm_Light"),
        (0.098, 0.168, -0.042, 0.0055, "Sparkle_Mint"),
        (0.095, 0.128, -0.018, 0.0068, "Warm_Light"),
        (0.112, 0.122, -0.012, 0.0046, "Sparkle_Mint"),
        (-0.098, 0.118, -0.012, 0.0062, "Bear_Blush"),
    ], name="fx_sparkles", bob_amount=0.006)

    scene.animate("fx_lighthouse_halo", "spin", amount=math.pi * 2, period=4.8)
    scene.animate("fx_aurora", "bob", amount=0.007, period=3.2)
    scene.animate("smoke_rings", "bob", amount=0.007, period=2.4)

    normalize_scene_bounds(scene)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 2. AMAZON RAINFOREST (Lagoon basin + Emergent Kapok + Treehouse + Macaw + Frog)
# ---------------------------------------------------------------------------
def build_macaw(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    def mp(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Coral_Red", mp(0, 0.011, 0), (0.0075 * s, 0.0105 * s, 0.0075 * s), rings=8, segs=12, ry=yaw)
    part.add_ellipsoid("Coral_Red", mp(0, 0.021, 0.002), (0.0056 * s, 0.0056 * s, 0.0056 * s), rings=8, segs=12, ry=yaw)
    part.add_ellipsoid("Macaw_Blue", mp(0.0066, 0.011, -0.001), (0.0025 * s, 0.0075 * s, 0.0042 * s), rings=6, segs=10, rz=-0.3, ry=yaw)
    part.add_ellipsoid("Macaw_Blue", mp(-0.0066, 0.011, -0.001), (0.0025 * s, 0.0075 * s, 0.0042 * s), rings=6, segs=10, rz=0.3, ry=yaw)
    part.add_frustum("Macaw_Blue", mp(0, 0.004, -0.011), 0.0026 * s, 0.0010 * s, 0.015 * s, segs=6, rx=-0.9, ry=yaw)
    part.add_frustum("Bud_Yellow", mp(0, 0.020, 0.008), 0.003 * s, 0.0008 * s, 0.006 * s, segs=6, rx=1.4, ry=yaw)
    part.end_outline("Outline_Navy", thickness=0.0009 * s)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Outline_Navy", mp(sx * 0.0028, 0.022, 0.0068), (0.0011 * s, 0.0011 * s, 0.0011 * s), rings=4, segs=8)


def build_tree_frog(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    def fp(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Leaf_Bright", fp(0, 0.0055, 0), (0.007 * s, 0.005 * s, 0.008 * s), rings=8, segs=12, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Leaf_Bright", fp(sx * 0.005, 0.0095, 0.005), (0.0028 * s, 0.0028 * s, 0.0028 * s), rings=6, segs=8)
        part.add_ellipsoid("Mint_Pine", fp(sx * 0.0065, 0.003, -0.003), (0.003 * s, 0.003 * s, 0.0045 * s), rings=6, segs=8, ry=yaw)
    part.end_outline("Outline_Navy", thickness=0.0009 * s)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Warm_Amber", fp(sx * 0.005, 0.010, 0.007), (0.0015 * s, 0.0015 * s, 0.0015 * s), rings=4, segs=8)


def generate_amazon(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoAmazon")
    define_eco_palette(scene)
    river_png = build_sea_lagoon_png(256, "#35D6DC", "#A9FBFF", "#20AEBE")
    scene.define_material("River_Textured", "#35D6DC", alpha=0.84, double_sided=True, png_bytes=river_png)

    y_water = 0.010
    y_base = 0.036
    y_ridge = 0.058

    # Turquoise river mouth basin so foreground splash pool & dugout canoe float IN water
    basin = scene.part("river_basin")
    basin_poly = smooth_poly([
        (-0.125, 0.035), (-0.112, 0.095), (-0.048, 0.128), (0.048, 0.124),
        (0.114, 0.082), (0.120, -0.025), (0.085, -0.095), (-0.018, -0.115),
        (-0.105, -0.078), (-0.124, -0.015),
    ], passes=2)
    basin.add_polygon_slab("River_Textured", "Sea_Deep", basin_poly, y_water, 0.000, jitter=0.0003)

    island = scene.part("island_base")
    left_bank: List[Vec2] = [
        (-0.114, 0.016), (-0.106, 0.068), (-0.062, 0.094), (-0.012, 0.086),
        (-0.006, 0.036), (-0.022, -0.018), (-0.064, -0.064), (-0.104, -0.035),
    ]
    right_bank: List[Vec2] = [
        (0.018, 0.084), (0.070, 0.078), (0.110, 0.036), (0.108, -0.032),
        (0.075, -0.080), (0.018, -0.086), (-0.008, -0.042), (0.015, 0.024),
    ]
    upper_ridge: List[Vec2] = [
        (-0.088, -0.032), (-0.075, -0.096), (-0.012, -0.112), (0.060, -0.096),
        (0.088, -0.052), (0.045, -0.022), (-0.028, -0.022),
    ]
    build_compact_island(
        island,
        [
            (left_bank, y_base, y_water + 0.001, "Moss_Green", "Wood_Dark", "Leaf_Bright"),
            (right_bank, y_base + 0.004, y_water + 0.001, "Moss_Green", "Wood_Dark", "Leaf_Bright"),
            (upper_ridge, y_ridge, y_base - 0.002, "Leaf_Bright", "Moss_Green", "Bud_Yellow"),
        ],
        outline_thick=0.0019,
        smooth_passes=2,
    )

    river_channel = smooth_poly([
        (-0.016, 0.086), (0.020, 0.084), (0.016, 0.022), (0.004, -0.044),
        (-0.020, -0.035), (-0.010, 0.030),
    ], passes=1)
    island.add_polygon_slab("Crevice_Cyan", "Melt_Teal", river_channel, y_base - 0.006, y_water + 0.001, jitter=0.0003)

    wf = scene.part("waterfall_mesh")
    wf.add_ribbon(
        "Melt_Teal",
        [
            (-0.008, y_ridge + 0.001, -0.030),
            (0.002, y_base - 0.003, 0.022),
            (0.006, y_base - 0.004, 0.076),
            (0.008, y_water + 0.002, 0.102),
        ],
        [0.016, 0.021, 0.023, 0.022],
    )
    add_ripples(scene.part("water_ripples"), 0.008, 0.102, y=y_water + 0.0015, radii=(0.018, 0.027, 0.036))

    # Giant Kapok Mother Tree (buttress roots + forked boughs + 5-cluster layered crown)
    tree = scene.part("canopy_crown", translation=(-0.052, y_ridge, -0.052))
    tree.begin_outline()
    tree.add_frustum("Warm_Wood", (0, 0.026, 0), 0.020, 0.010, 0.052, segs=qs(14), jitter=0.0005)
    for ang in (0.3, 1.9, 3.5, 5.0):
        tree.add_box("Warm_Wood", (math.cos(ang) * 0.015, 0.007, math.sin(ang) * 0.015), (0.016, 0.014, 0.007), ry=-ang, rz=-0.3)
    tree.add_frustum("Warm_Wood", (-0.012, 0.046, 0.008), 0.005, 0.003, 0.022, segs=8, rz=0.5)
    tree.add_frustum("Warm_Wood", (0.012, 0.046, -0.005), 0.005, 0.003, 0.020, segs=8, rz=-0.5)
    tree.add_ellipsoid("Canopy_Deep", (0, 0.062, 0), (0.046, 0.020, 0.042), rings=qs(10), segs=qs(16), jitter=0.0008)
    tree.add_ellipsoid("Moss_Green", (-0.022, 0.076, 0.014), (0.032, 0.016, 0.028), rings=qs(10), segs=qs(14), jitter=0.0007)
    tree.add_ellipsoid("Leaf_Bright", (0.018, 0.082, -0.008), (0.030, 0.015, 0.026), rings=qs(10), segs=qs(14), jitter=0.0006)
    tree.add_ellipsoid("Terrace_Lime", (-0.004, 0.092, 0.012), (0.022, 0.011, 0.020), rings=qs(8), segs=qs(12))
    tree.add_ellipsoid("Bud_Yellow", (0.004, 0.098, -0.004), (0.014, 0.008, 0.014), rings=qs(8), segs=qs(12))
    tree.end_outline("Outline_Navy", thickness=0.0015)

    # Secondary understory palms/ferns + flowers
    flora = scene.part("flora_group")
    build_lush_tree(flora, (-0.088, y_base, 0.036), sc=0.82, style="lime")
    build_lush_tree(flora, (0.072, y_base + 0.004, 0.040), sc=0.78, style="oak")
    build_lush_tree(flora, (0.070, y_ridge, -0.056), sc=0.92, style="blossom")
    for fx, fy, fz, col in [
        (-0.075, y_base, 0.066, "Coral_Pink"),
        (-0.042, y_base, 0.070, "Sub_Yellow"),
        (0.055, y_base + 0.004, 0.062, "Coral_Pink"),
        (0.082, y_base + 0.004, -0.012, "Bud_Yellow"),
    ]:
        add_flower_tuft(flora, (fx, fy, fz), col, 1.1)

    # Ranger Treehouse (proud window box = zero Z-fighting!)
    hut = scene.part("treehouse", translation=(0.042, y_ridge, -0.050))
    hut.begin_outline()
    for sx in (-0.012, 0.012):
        for sz in (-0.010, 0.010):
            hut.add_frustum("Wood_Dark", (sx, 0.014, sz), 0.003, 0.0026, 0.028, segs=qs(8))
    hut.add_box("Warm_Wood", (0, 0.034, 0), (0.034, 0.020, 0.026), ry=-0.2)
    hut.add_box("Moss_Green", (-0.008, 0.047, 0), (0.024, 0.005, 0.034), rz=0.45, ry=-0.2)
    hut.add_box("Leaf_Bright", (0.008, 0.047, 0), (0.024, 0.005, 0.034), rz=-0.45, ry=-0.2)
    hut.end_outline("Outline_Navy", thickness=0.0013)
    win_off = rot_y((0.0, 0.035, 0.015), -0.2)
    hut.add_box("Warm_Light", win_off, (0.009, 0.008, 0.003), ry=-0.2)
    hut.add_ellipsoid("Warm_Light", (-0.018, 0.028, 0.015), (0.004, 0.005, 0.004), rings=qs(6), segs=qs(8))

    # Segmented curved Hanging Vines under canopy
    vines = scene.part("vines_group", translation=(-0.052, y_ridge + 0.054, -0.052))
    vines.begin_outline()
    for vx, vz, segs_cnt in [(-0.028, 0.022, 4), (0.022, 0.026, 3), (-0.012, -0.028, 3)]:
        for k in range(segs_cnt):
            sw = 0.0022 * math.sin(k * 1.1)
            vines.add_frustum("Canopy_Deep", (vx + sw, -0.0045 - k * 0.008, vz), 0.0018, 0.0014, 0.009, segs=6, rz=sw * 18.0)
    vines.end_outline("Outline_Navy", thickness=0.0007)

    # Lilypad + Tree Frog, Perch + Macaw, Dugout Canoe floating IN basin water
    lily = scene.part("lilypad_frog", translation=(0.046, y_base + 0.004, 0.026))
    lily.begin_outline()
    lily.add_frustum("Leaf_Bright", (0, 0.0015, 0), 0.014, 0.014, 0.003, segs=qs(12))
    lily.end_outline("Outline_Navy", thickness=0.0009)
    build_tree_frog(lily, (0.0, 0.003, 0.0), yaw=-0.4, s=0.95)

    parrot_part = scene.part("parrot_group")
    parrot_part.begin_outline()
    parrot_part.add_frustum("Warm_Wood", (-0.036, y_base + 0.007, 0.046), 0.004, 0.003, 0.014, segs=8)
    parrot_part.add_box("Warm_Wood", (-0.036, y_base + 0.014, 0.046), (0.018, 0.003, 0.004), ry=0.45)
    parrot_part.end_outline("Outline_Navy", thickness=0.0008)
    build_macaw(parrot_part, (-0.036, y_base + 0.0155, 0.046), yaw=0.45, s=1.0)

    canoe = scene.part("canoe_group", translation=(-0.056, y_water + 0.004, 0.098))
    canoe.begin_outline()
    canoe.add_ellipsoid("Warm_Wood", (0, 0, 0), (0.023, 0.006, 0.008), rings=qs(10), segs=qs(14), ry=0.35)
    canoe.add_box("Sub_Yellow", (0, 0.003, 0), (0.017, 0.003, 0.0055), ry=0.35)
    canoe.end_outline("Outline_Navy", thickness=0.0009)

    add_fireflies_fx(scene, [
        (-0.088, y_ridge + 0.072, 0.012, 0.0026),
        (-0.022, y_ridge + 0.104, -0.024, 0.0024),
        (0.076, y_ridge + 0.066, 0.018, 0.0026),
        (0.012, y_base + 0.058, 0.066, 0.0024),
        (-0.048, y_base + 0.048, 0.022, 0.0022),
    ], name="fx_fireflies")

    add_sparkles_fx(scene, [
        (-0.072, y_ridge + 0.095, -0.035, 0.0055, "Warm_Light"),
        (0.020, y_ridge + 0.092, -0.045, 0.0055, "Bud_Yellow"),
        (0.062, y_base + 0.052, 0.035, 0.0050, "Sparkle_White"),
        (-0.010, y_base + 0.045, 0.082, 0.0045, "Sparkle_White"),
    ], name="fx_sparkles", bob_amount=0.006)

    scene.animate("canopy_crown", "sway", amount=0.045, period=3.4)
    scene.animate("vines_group", "sway", amount=0.075, period=2.6)
    scene.animate("canoe_group", "bob", amount=0.005, period=2.0)

    normalize_scene_bounds(scene)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 3. AFRICAN SAVANNA (Terracotta mesa + Stone-rimmed oasis + Acacia + Baobab + Wind-Pump)
# ---------------------------------------------------------------------------
def build_giraffe(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    def gp(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Sub_Yellow", gp(0, 0.018, 0), (0.0075 * s, 0.007 * s, 0.012 * s), rings=8, segs=12, ry=yaw)
    for sx in (-0.0042, 0.0042):
        for sz in (-0.007, 0.007):
            part.add_frustum("Sub_Yellow", gp(sx, 0.008, sz), 0.0018 * s, 0.0022 * s, 0.016 * s, segs=6)
    part.add_frustum("Sub_Yellow", gp(0, 0.036, 0.009), 0.004 * s, 0.0028 * s, 0.028 * s, segs=8, rx=0.22, ry=yaw)
    part.add_ellipsoid("Sub_Yellow", gp(0, 0.051, 0.014), (0.0045 * s, 0.004 * s, 0.0065 * s), rings=8, segs=10, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_frustum("Rock_Terra", gp(sx * 0.002, 0.056, 0.012), 0.001 * s, 0.0008 * s, 0.005 * s, segs=6)
        part.add_ellipsoid("Sub_Yellow", gp(sx * 0.0048, 0.053, 0.011), (0.0022 * s, 0.0015 * s, 0.0012 * s), rings=4, segs=6, ry=yaw)
    part.end_outline("Outline_Navy", thickness=0.0009 * s)

    for sy, sz, sx in [(0.020, 0.003, 0.0068), (0.018, -0.005, -0.0068), (0.032, 0.011, 0.0032), (0.041, 0.013, -0.0028)]:
        part.add_ellipsoid("Rock_Terra", gp(sx, sy, sz), (0.0022 * s, 0.0024 * s, 0.0022 * s), rings=5, segs=6)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Outline_Navy", gp(sx * 0.0035, 0.052, 0.0175), (0.0010 * s, 0.0011 * s, 0.0010 * s), rings=4, segs=8)


def build_elephant(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    def ep(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Rock_Gray", ep(0, 0.013, 0), (0.010 * s, 0.009 * s, 0.012 * s), rings=10, segs=12, ry=yaw)
    for sx in (-0.0055, 0.0055):
        for sz in (-0.006, 0.006):
            part.add_frustum("Rock_Gray", ep(sx, 0.005, sz), 0.0028 * s, 0.0030 * s, 0.010 * s, segs=8)
    part.add_ellipsoid("Rock_Gray", ep(0, 0.017, 0.010), (0.008 * s, 0.0075 * s, 0.0075 * s), rings=8, segs=12, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Rock_Gray", ep(sx * 0.0095, 0.018, 0.007), (0.004 * s, 0.0065 * s, 0.0022 * s), rings=6, segs=10, ry=yaw + sx * 0.35)
        # Ivory tusks
        part.add_frustum("Snow_Cream", ep(sx * 0.0038, 0.013, 0.016), 0.0013 * s, 0.0004 * s, 0.0065 * s, segs=6, rx=1.1, ry=yaw)
    part.add_frustum("Rock_Gray", ep(0, 0.012, 0.018), 0.0028 * s, 0.0018 * s, 0.012 * s, segs=8, rx=0.65, ry=yaw)
    part.end_outline("Outline_Navy", thickness=0.0009 * s)

    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Outline_Navy", ep(sx * 0.0045, 0.019, 0.0165), (0.0011 * s, 0.0012 * s, 0.0010 * s), rings=4, segs=8)
        part.add_ellipsoid("Bear_Blush", ep(sx * 0.0065, 0.0155, 0.014), (0.0018 * s, 0.0012 * s, 0.0010 * s), rings=4, segs=6)


def generate_savanna(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoSavanna")
    define_eco_palette(scene)

    y_low = 0.032
    y_high = 0.056
    y_oasis = y_low + 0.0015

    base = scene.part("island_base")
    outer: List[Vec2] = [
        (-0.118, 0.034), (-0.106, 0.088), (-0.042, 0.112), (0.058, 0.098),
        (0.116, 0.038), (0.104, -0.062), (0.022, -0.105), (-0.074, -0.094),
        (-0.114, -0.028),
    ]
    mesa: List[Vec2] = [
        (-0.088, -0.022), (-0.072, -0.088), (-0.005, -0.102), (0.058, -0.075),
        (0.072, -0.020), (0.012, -0.008), (-0.048, -0.008),
    ]
    build_compact_island(
        base,
        [
            (outer, y_low, 0.004, "Grass_Amber", "Rock_Terra", "Sub_Yellow"),
            (mesa, y_high, y_low - 0.002, "Warm_Amber", "Rock_Terra", "Warm_Light"),
        ],
        outline_thick=0.0019,
        smooth_passes=2,
    )

    # Smooth rounded oasis watering hole + stepped stone rim + cattail reeds
    oasis_poly = smooth_poly([
        (-0.048, 0.066), (0.012, 0.064), (0.028, 0.024), (-0.010, 0.002), (-0.056, 0.028),
    ], passes=2)
    base.add_polygon_slab("Crevice_Cyan", "Melt_Teal", oasis_poly, y_oasis, y_low - 0.004, jitter=0.0003)
    oasis_part = scene.part("oasis_pool")
    add_ripples(oasis_part, -0.014, 0.034, y=y_oasis + 0.0012, radii=(0.014, 0.023))
    oasis_part.begin_outline()
    for sx, sz in [(-0.050, 0.048), (-0.046, 0.056), (0.024, 0.046)]:
        oasis_part.add_frustum("Moss_Green", (sx, y_low + 0.009, sz), 0.0014, 0.0008, 0.018, segs=6)
        oasis_part.add_ellipsoid("Rock_Terra", (sx, y_low + 0.016, sz), (0.0020, 0.0036, 0.0020), rings=4, segs=6)
    oasis_part.end_outline("Outline_Navy", thickness=0.0006)

    # Multi-tier Flat-topped Umbrella Acacia
    acacia = scene.part("acacia_canopy", translation=(-0.052, y_high, -0.058))
    acacia.begin_outline()
    acacia.add_frustum("Wood_Dark", (0, 0.020, 0), 0.006, 0.004, 0.040, segs=qs(10), rz=0.08)
    acacia.add_frustum("Wood_Dark", (0.012, 0.036, 0.004), 0.003, 0.002, 0.020, segs=qs(8), rz=-0.55)
    acacia.add_frustum("Wood_Dark", (-0.011, 0.035, -0.004), 0.003, 0.002, 0.018, segs=qs(8), rz=0.52)
    acacia.add_frustum("Canopy_Deep", (0, 0.045, 0), 0.044, 0.036, 0.009, segs=qs(16), jitter=0.0005)
    acacia.add_frustum("Moss_Green", (-0.010, 0.053, 0.006), 0.030, 0.024, 0.008, segs=qs(14), jitter=0.0004)
    acacia.add_frustum("Leaf_Bright", (0.012, 0.056, -0.006), 0.022, 0.016, 0.007, segs=qs(12), jitter=0.0004)
    acacia.end_outline("Outline_Navy", thickness=0.0013)

    # Grounded Bottle-trunk Baobab safely tucked inside eastern plateau
    baobab = scene.part("baobab", translation=(0.074, y_low, -0.018))
    baobab.begin_outline()
    baobab.add_frustum("Warm_Wood", (0, 0.024, 0), 0.019, 0.012, 0.048, segs=qs(14), jitter=0.0005)
    for ang in (0.4, 2.5, 4.6):
        baobab.add_frustum("Warm_Wood", (math.cos(ang) * 0.010, 0.048, math.sin(ang) * 0.010), 0.004, 0.0025, 0.014, segs=8, rz=-math.cos(ang) * 0.5)
    baobab.add_ellipsoid("Canopy_Deep", (0, 0.056, 0), (0.026, 0.015, 0.024), rings=qs(8), segs=qs(12), jitter=0.0005)
    baobab.add_ellipsoid("Leaf_Bright", (0.010, 0.064, 0.006), (0.016, 0.011, 0.016), rings=qs(8), segs=qs(10))
    baobab.end_outline("Outline_Navy", thickness=0.0013)

    # Eco Wind-Pump Station + Y-axis spinning wind rotor
    mill = scene.part("windmill_tower", translation=(0.028, y_high, -0.062))
    mill.begin_outline()
    mill.add_frustum("Snow_Cream", (0, 0.022, 0), 0.012, 0.009, 0.044, segs=qs(12))
    mill.add_box("Warm_Wood", (0, 0.008, 0.012), (0.022, 0.016, 0.016), ry=-0.2)
    mill.add_box("Coral_Red", (0, 0.018, 0.012), (0.025, 0.004, 0.018), ry=-0.2)
    mill.end_outline("Outline_Navy", thickness=0.0012)
    win_off = rot_y((0.0, 0.008, 0.010), -0.2)
    mill.add_box("Warm_Light", (win_off[0], win_off[1], 0.012 + win_off[2]), (0.007, 0.007, 0.003), ry=-0.2)

    blades = scene.part("windmill_blades", parent="windmill_tower", translation=(0, 0.047, 0))
    blades.begin_outline()
    blades.add_frustum("Coral_Red", (0, 0.002, 0), 0.004, 0.004, 0.006, segs=qs(10))
    for i in range(4):
        ang = i * math.pi * 0.5
        bx = math.cos(ang) * 0.016
        bz = math.sin(ang) * 0.016
        blades.add_box("Snow_Cream", (bx, 0.003, bz), (0.020, 0.0025, 0.007), ry=-ang, rx=0.35)
        blades.add_ellipsoid("Warm_Amber", (bx * 1.35, 0.003, bz * 1.35), (0.004, 0.004, 0.004), rings=5, segs=8)
    blades.end_outline("Outline_Navy", thickness=0.0009)

    build_giraffe(scene.part("giraffe_group"), (-0.072, y_low, 0.032), yaw=0.75, s=0.95)
    build_elephant(scene.part("elephant_group"), (0.052, y_low, 0.046), yaw=-0.85, s=1.05)

    flora = scene.part("savanna_flora")
    add_boulder_cluster(flora, (-0.088, y_low, 0.068), 0.014, mat_main="Rock_Terra", mat_hi="Warm_Amber")
    for fx, fy, fz in [(0.025, y_low, 0.078), (-0.035, y_low, 0.082), (-0.012, y_high, -0.045), (0.085, y_low, 0.025)]:
        add_flower_tuft(flora, (fx, fy, fz), "Warm_Amber", 1.15)

    add_sparkles_fx(scene, [
        (-0.085, y_high + 0.055, -0.028, 0.006, "Warm_Light"),
        (0.082, y_low + 0.078, -0.012, 0.005, "Sparkle_White"),
        (0.015, y_high + 0.065, -0.055, 0.005, "Warm_Amber"),
        (-0.014, y_low + 0.038, 0.034, 0.0045, "Sparkle_White"),
    ], name="fx_sparkles", bob_amount=0.007)

    scene.animate("windmill_blades", "spin", amount=math.pi * 2, period=3.2)
    scene.animate("acacia_canopy", "sway", amount=0.04, period=3.2)

    normalize_scene_bounds(scene)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 4. ALPINE SNOW PEAKS (Turquoise tarn + Triple mountain spire + Weather Lodge + Hares)
# ---------------------------------------------------------------------------
def build_snow_hare(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    def hp(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Snow_Cream", hp(0, 0.007, 0), (0.0065 * s, 0.0065 * s, 0.008 * s), rings=8, segs=10, ry=yaw)
    part.add_ellipsoid("Snow_Cream", hp(0, 0.014, 0.004), (0.005 * s, 0.0045 * s, 0.005 * s), rings=8, segs=10, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Snow_Cream", hp(sx * 0.0022, 0.021, 0.003), (0.0016 * s, 0.005 * s, 0.0014 * s), rings=6, segs=8, rz=sx * 0.2, ry=yaw)
    part.end_outline("Outline_Navy", thickness=0.0009 * s)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Outline_Navy", hp(sx * 0.0025, 0.0145, 0.008), (0.0010 * s, 0.0010 * s, 0.0010 * s), rings=4, segs=6)
        part.add_ellipsoid("Bear_Blush", hp(sx * 0.0038, 0.0125, 0.0065), (0.0014 * s, 0.0009 * s, 0.0008 * s), rings=4, segs=6)


def generate_alpine(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoAlpine")
    define_eco_palette(scene)
    tarn_png = build_sea_lagoon_png(256, "#40DCE4", "#BDFBFF", "#20B4C6")
    scene.define_material("Alpine_Tarn", "#40DCE4", alpha=0.84, double_sided=True, png_bytes=tarn_png)

    y_pool = 0.010
    y_rock = 0.032
    y_pine = 0.056
    y_snow = 0.078

    tarn_base = scene.part("tarn_basin")
    tarn_poly = smooth_poly([
        (-0.118, 0.030), (-0.104, 0.090), (-0.038, 0.118), (0.052, 0.122),
        (0.112, 0.068), (0.102, -0.055), (0.022, -0.108), (-0.082, -0.095),
        (-0.118, -0.028),
    ], passes=2)
    tarn_base.add_polygon_slab("Alpine_Tarn", "Sea_Deep", tarn_poly, y_pool, 0.000, jitter=0.0003)

    terr = scene.part("island_base")
    rock_poly: List[Vec2] = [
        (-0.112, 0.028), (-0.098, 0.082), (-0.038, 0.092), (0.035, 0.085),
        (0.104, 0.038), (0.092, -0.058), (0.018, -0.108), (-0.078, -0.095),
        (-0.114, -0.028),
    ]
    mid_poly: List[Vec2] = [
        (-0.082, -0.012), (-0.072, -0.072), (-0.020, -0.096), (0.035, -0.092),
        (0.078, -0.055), (0.064, 0.006), (-0.010, 0.016), (-0.066, 0.008),
    ]
    peak_shelf: List[Vec2] = [
        (-0.052, -0.035), (-0.038, -0.088), (0.028, -0.088), (0.055, -0.042), (0.002, -0.025),
    ]
    build_compact_island(
        terr,
        [
            (rock_poly, y_rock, y_pool + 0.001, "Rock_Gray", "Rock_Dark", "Snow_Shade"),
            (mid_poly, y_pine, y_rock - 0.002, "Moss_Green", "Rock_Gray", "Leaf_Bright"),
            (peak_shelf, y_snow, y_pine - 0.002, "Snow_Cream", "Snow_Shade", "Crevice_Cyan"),
        ],
        outline_thick=0.0019,
        smooth_passes=2,
    )

    # Sculpted triple alpine mountain ridge + flanking boulders
    peaks = scene.part("alpine_peaks")
    peaks.begin_outline()
    peaks.add_frustum("Rock_Gray", (0.006, y_snow + 0.024, -0.064), 0.038, 0.017, 0.048, segs=7, ry=0.3)
    peaks.add_frustum("Snow_Cream", (0.006, y_snow + 0.059, -0.064), 0.021, 0.001, 0.034, segs=7, ry=0.3)
    peaks.add_frustum("Rock_Gray", (-0.034, y_snow + 0.016, -0.058), 0.028, 0.012, 0.032, segs=7, ry=-0.4)
    peaks.add_frustum("Snow_Cream", (-0.034, y_snow + 0.040, -0.058), 0.015, 0.001, 0.022, segs=7, ry=-0.4)
    peaks.add_frustum("Rock_Gray", (0.042, y_pine + 0.022, -0.052), 0.022, 0.009, 0.028, segs=6, ry=0.6)
    peaks.add_frustum("Snow_Cream", (0.042, y_pine + 0.040, -0.052), 0.011, 0.001, 0.016, segs=6, ry=0.6)
    peaks.end_outline("Outline_Navy", thickness=0.0015)

    # Glacial meltwater stream + bridge + splash ripples in foreground tarn
    stream = scene.part("melt_stream")
    stream_upper: List[Vec2] = [(0.018, -0.022), (0.038, -0.024), (0.058, 0.008), (0.040, 0.012)]
    stream_lower: List[Vec2] = [(0.036, 0.002), (0.062, 0.000), (0.072, 0.088), (0.048, 0.088)]
    stream.add_polygon_slab("Crevice_Cyan", "Melt_Teal", stream_upper, y_pine + 0.002, y_rock - 0.002, jitter=0.0003)
    stream.add_polygon_slab("Crevice_Cyan", "Melt_Teal", stream_lower, y_rock + 0.002, y_pool + 0.001, jitter=0.0003)
    stream.begin_outline()
    stream.add_box("Warm_Wood", (0.056, y_rock + 0.009, 0.042), (0.034, 0.0035, 0.011), ry=0.15)
    for sx in (-0.013, 0.013):
        stream.add_frustum("Wood_Dark", (0.056 + sx, y_rock + 0.014, 0.042), 0.0018, 0.0015, 0.011, segs=6)
    stream.end_outline("Outline_Navy", thickness=0.0010)
    add_ripples(scene.part("water_ripples"), 0.062, 0.104, y=y_pool + 0.0015, radii=(0.018, 0.028))

    # Alpine Weather Station / Timber Chalet (clean proud window & solar roof, zero overlap glitch)
    station = scene.part("weather_station", translation=(-0.058, y_pine, -0.020))
    station.begin_outline()
    station.add_box("Warm_Wood", (0, 0.013, 0), (0.034, 0.024, 0.028), ry=0.25)
    station.add_box("Snow_Cream", (-0.008, 0.028, 0), (0.024, 0.005, 0.034), rz=0.48, ry=0.25)
    station.add_box("Snow_Cream", (0.008, 0.028, 0), (0.024, 0.005, 0.034), rz=-0.48, ry=0.25)
    station.add_frustum("Rock_Gray", (-0.012, 0.040, -0.006), 0.0025, 0.002, 0.022, segs=8)
    station.end_outline("Outline_Navy", thickness=0.0012)
    win_off = rot_y((0.0, 0.013, 0.015), 0.25)
    station.add_box("Warm_Light", win_off, (0.009, 0.008, 0.003), ry=0.25)
    # Recessed tidy roof solar cell flush with right roof slope
    station.add_box("Macaw_Blue", (0.0105, 0.0295, 0.001), (0.011, 0.002, 0.016), rz=-0.48, ry=0.25)

    rotor = scene.part("weather_rotor", parent="weather_station", translation=(-0.012, 0.053, -0.006))
    rotor.begin_outline()
    for ang in (0.0, math.pi * 2 / 3, math.pi * 4 / 3):
        rotor.add_box("Outline_Navy", (math.cos(ang) * 0.010, 0, math.sin(ang) * 0.010), (0.018, 0.002, 0.003), ry=-ang)
        rotor.add_ellipsoid("Coral_Red", (math.cos(ang) * 0.018, 0, math.sin(ang) * 0.018), (0.0035, 0.0035, 0.0035), rings=5, segs=8)
    rotor.end_outline("Outline_Navy", thickness=0.0008)

    pines = scene.part("pines_group")
    for px, py, pz, sc in [
        (0.062, y_pine, -0.024, 0.88),
        (-0.012, y_pine, 0.002, 0.78),
        (-0.082, y_rock, 0.026, 0.86),
        (-0.068, y_rock, 0.060, 0.72),
    ]:
        build_pine(pines, (px, py, pz), sc)
    add_boulder_cluster(pines, (0.080, y_rock, 0.022), 0.010, mat_main="Rock_Gray", mat_hi="Snow_Cream")

    build_snow_hare(scene.part("snow_hare"), (-0.012, y_rock, 0.048), yaw=0.4, s=1.05)
    build_snow_hare(scene.part("snow_hare_2"), (-0.032, y_rock, 0.062), yaw=0.8, s=0.85)

    add_sparkles_fx(scene, [
        (-0.068, y_snow + 0.048, -0.045, 0.006, "Sparkle_White"),
        (0.026, y_snow + 0.074, -0.058, 0.006, "Moon_Blue"),
        (0.075, y_pine + 0.052, -0.012, 0.005, "Sparkle_White"),
        (0.062, y_rock + 0.042, 0.068, 0.0045, "Moon_Blue"),
    ], name="fx_sparkles", bob_amount=0.007)

    scene.animate("weather_rotor", "spin", amount=math.pi * 2, period=2.6)
    scene.animate("pines_group", "sway", amount=0.045, period=3.4)

    normalize_scene_bounds(scene)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 5. GREEN VALLEY (Terraced summer hills + deciduous/blossom trees + mill + deer + fireflies)
# ---------------------------------------------------------------------------
def build_deer(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    def dp(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Warm_Wood", dp(0, 0.013, 0), (0.007 * s, 0.0065 * s, 0.011 * s), rings=8, segs=10, ry=yaw)
    for sx in (-0.004, 0.004):
        for sz in (-0.006, 0.006):
            part.add_frustum("Warm_Wood", dp(sx, 0.005, sz), 0.0016 * s, 0.0018 * s, 0.010 * s, segs=6)
    part.add_frustum("Warm_Wood", dp(0, 0.021, 0.008), 0.0035 * s, 0.0025 * s, 0.012 * s, segs=8, rx=0.25, ry=yaw)
    part.add_ellipsoid("Warm_Wood", dp(0, 0.028, 0.011), (0.0045 * s, 0.004 * s, 0.0055 * s), rings=6, segs=10, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Warm_Wood", dp(sx * 0.0045, 0.031, 0.009), (0.0025 * s, 0.0016 * s, 0.0012 * s), rings=4, segs=6, rz=sx * 0.4, ry=yaw)
        part.add_frustum("Snow_Cream", dp(sx * 0.0025, 0.034, 0.010), 0.0009 * s, 0.0006 * s, 0.006 * s, segs=6)
    part.end_outline("Outline_Navy", thickness=0.0009 * s)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Outline_Navy", dp(sx * 0.0032, 0.029, 0.0145), (0.0010 * s, 0.0010 * s, 0.0010 * s), rings=4, segs=6)
    part.add_ellipsoid("Snow_Cream", dp(0.005, 0.016, -0.002), (0.0018 * s, 0.0018 * s, 0.0018 * s), rings=4, segs=6)


def generate_valley(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoValley")
    define_eco_palette(scene)
    brook_png = build_sea_lagoon_png(256, "#42DFDD", "#BCFEFF", "#24B6C4")
    scene.define_material("Brook_Water", "#42DFDD", alpha=0.84, double_sided=True, png_bytes=brook_png)

    y_pool = 0.010
    y_floor = 0.036
    y_hill_l = 0.054
    y_hill_r = 0.058

    wetland = scene.part("wetland_basin")
    wetland_poly = smooth_poly([
        (-0.118, 0.045), (-0.092, 0.098), (-0.020, 0.120), (0.054, 0.114),
        (0.110, 0.055), (0.098, -0.055), (0.025, -0.108), (-0.068, -0.102),
        (-0.112, -0.032),
    ], passes=2)
    wetland.add_polygon_slab("Brook_Water", "Sea_Deep", wetland_poly, y_pool, 0.000, jitter=0.0003)

    island = scene.part("island_base")
    base_poly: List[Vec2] = [
        (-0.114, 0.048), (-0.088, 0.086), (-0.020, 0.090), (0.052, 0.082),
        (0.108, 0.042), (0.096, -0.052), (0.025, -0.106), (-0.065, -0.100),
        (-0.110, -0.032),
    ]
    left_terrace: List[Vec2] = [
        (-0.104, 0.042), (-0.095, -0.045), (-0.058, -0.088), (-0.018, -0.072),
        (-0.028, -0.005), (-0.042, 0.055),
    ]
    right_terrace: List[Vec2] = [
        (0.028, 0.052), (0.088, 0.045), (0.098, -0.038), (0.058, -0.085),
        (0.012, -0.078), (0.022, -0.012),
    ]
    build_compact_island(
        island,
        [
            (base_poly, y_floor, y_pool + 0.001, "Valley_Green", "Canopy_Deep", "Terrace_Lime"),
            (left_terrace, y_hill_l, y_floor - 0.002, "Terrace_Lime", "Valley_Green", "Bud_Yellow"),
            (right_terrace, y_hill_r, y_floor - 0.002, "Terrace_Lime", "Valley_Green", "Bud_Yellow"),
        ],
        outline_thick=0.0019,
        smooth_passes=2,
    )

    creek = scene.part("creek_mesh")
    creek_poly: List[Vec2] = [
        (-0.018, -0.090), (0.012, -0.090), (0.010, -0.018), (0.024, 0.090),
        (-0.004, 0.090), (-0.020, 0.002),
    ]
    creek.add_polygon_slab("Crevice_Cyan", "Melt_Teal", creek_poly, y_floor + 0.002, y_pool + 0.001, jitter=0.0003)
    creek.begin_outline()
    for bx in (-0.020, -0.006, 0.008, 0.022):
        arch_y = y_floor + 0.013 + 0.0045 * (1.0 - (bx / 0.026) ** 2)
        creek.add_box("Warm_Wood", (bx, arch_y, 0.018), (0.012, 0.0035, 0.016), rz=-bx * 4.0)
    for sx in (-0.022, 0.024):
        creek.add_frustum("Wood_Dark", (sx, y_floor + 0.016, 0.011), 0.002, 0.0018, 0.016, segs=6)
        creek.add_frustum("Wood_Dark", (sx, y_floor + 0.016, 0.025), 0.002, 0.0018, 0.016, segs=6)
    creek.end_outline("Outline_Navy", thickness=0.0010)
    add_ripples(scene.part("water_ripples"), 0.010, 0.104, y=y_pool + 0.0015, radii=(0.018, 0.028))

    # Watermill Cottage (proud front window + warm garden lantern)
    mill = scene.part("mill_house", translation=(-0.062, y_hill_l, -0.022))
    mill.begin_outline()
    mill.add_box("Warm_Wood", (0, 0.016, 0), (0.036, 0.028, 0.030), ry=0.25)
    mill.add_box("Coral_Red", (-0.008, 0.034, 0), (0.026, 0.005, 0.036), rz=0.50, ry=0.25)
    mill.add_box("Coral_Red", (0.008, 0.034, 0), (0.026, 0.005, 0.036), rz=-0.50, ry=0.25)
    mill.add_box("Wood_Dark", (0.022, 0.014, 0.004), (0.010, 0.018, 0.016), ry=0.25)
    mill.end_outline("Outline_Navy", thickness=0.0013)
    win_off = rot_y((0.0, 0.015, 0.016), 0.25)
    mill.add_box("Warm_Light", win_off, (0.009, 0.009, 0.003), ry=0.25)
    mill.add_ellipsoid("Warm_Light", (0.021, 0.026, 0.015), (0.004, 0.005, 0.004), rings=qs(6), segs=qs(10))

    turbine = scene.part("water_turbine", translation=(-0.004, y_floor + 0.006, -0.038))
    turbine.begin_outline()
    turbine.add_torus("Warm_Wood", (0, 0.004, 0), 0.014, 0.0025, major_segs=qs(14), minor_segs=6)
    for ang in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
        turbine.add_box("Wood_Dark", (math.cos(ang) * 0.008, 0.004, math.sin(ang) * 0.008), (0.014, 0.004, 0.003), ry=-ang)
    turbine.end_outline("Outline_Navy", thickness=0.0008)

    # Lush summer oak & pink blossom trees (fixes out-of-place snow pines!)
    trees = scene.part("valley_trees")
    build_lush_tree(trees, (-0.072, y_hill_l, -0.062), sc=0.95, style="blossom")
    build_lush_tree(trees, (0.068, y_hill_r, -0.052), sc=1.05, style="oak")
    build_lush_tree(trees, (0.082, y_hill_r, 0.018), sc=0.88, style="lime")
    build_lush_tree(trees, (-0.084, y_floor, 0.060), sc=0.82, style="blossom")
    add_boulder_cluster(trees, (-0.042, y_floor, 0.036), 0.008, mat_main="Rock_Gray", mat_hi="Moss_Green")

    for fx, fy, fz, col in [
        (0.045, y_hill_r, -0.022, "Coral_Pink"),
        (0.058, y_hill_r, 0.025, "Bud_Yellow"),
        (-0.058, y_floor, 0.068, "Coral_Pink"),
        (-0.038, y_floor, 0.075, "Warm_Light"),
    ]:
        add_flower_tuft(trees, (fx, fy, fz), col, 1.15)

    build_deer(scene.part("deer_group"), (0.048, y_hill_r, -0.015), yaw=-0.55, s=1.0)
    otter = scene.part("otter_group", translation=(-0.038, y_floor, 0.052))
    otter.begin_outline()
    otter.add_ellipsoid("Wood_Dark", (0, 0.006, 0), (0.008, 0.006, 0.012), rings=qs(8), segs=qs(10), ry=0.4)
    otter.add_ellipsoid("Wood_Dark", (0.004, 0.012, 0.009), (0.0055, 0.005, 0.0055), rings=qs(6), segs=qs(8))
    otter.end_outline("Outline_Navy", thickness=0.0009)
    otter.add_ellipsoid("Outline_Navy", (0.006, 0.013, 0.013), (0.001, 0.001, 0.001), rings=4, segs=6)

    add_fireflies_fx(scene, [
        (-0.058, y_hill_l + 0.055, 0.008, 0.0024),
        (0.005, y_floor + 0.042, -0.015, 0.0024),
        (0.068, y_hill_r + 0.048, 0.005, 0.0024),
        (-0.025, y_floor + 0.038, 0.062, 0.0022),
    ], name="fx_fireflies")

    add_sparkles_fx(scene, [
        (-0.058, y_hill_l + 0.068, -0.018, 0.0055, "Warm_Light"),
        (0.065, y_hill_r + 0.064, -0.035, 0.0055, "Sparkle_White"),
        (0.002, y_floor + 0.052, 0.048, 0.0045, "Bud_Yellow"),
        (0.045, y_floor + 0.038, 0.072, 0.0045, "Sparkle_White"),
    ], name="fx_sparkles", bob_amount=0.007)

    scene.animate("water_turbine", "spin", amount=math.pi * 2, period=3.0)
    scene.animate("valley_trees", "sway", amount=0.04, period=3.2)

    normalize_scene_bounds(scene)
    return scene.export_glb(out_path)


# ---------------------------------------------------------------------------
# 6. CORAL BAY (Turquoise lagoon + branch corals + arched palm fronds + crisp sailboat)
# ---------------------------------------------------------------------------
def build_sea_turtle(part, origin: Vec3, yaw: float, s: float = 1.0) -> None:
    def tp(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx * s, ly * s, lz * s), yaw)
        return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])

    part.begin_outline()
    part.add_ellipsoid("Canopy_Deep", tp(0, 0.005, 0), (0.009 * s, 0.005 * s, 0.011 * s), rings=8, segs=12, ry=yaw)
    part.add_ellipsoid("Leaf_Bright", tp(0, 0.005, 0.012), (0.004 * s, 0.0035 * s, 0.0045 * s), rings=6, segs=8, ry=yaw)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Leaf_Bright", tp(sx * 0.010, 0.003, 0.005), (0.0055 * s, 0.0018 * s, 0.003 * s), rings=5, segs=8, ry=yaw - sx * 0.4)
        part.add_ellipsoid("Leaf_Bright", tp(sx * 0.007, 0.0025, -0.008), (0.0035 * s, 0.0016 * s, 0.0025 * s), rings=5, segs=8, ry=yaw + sx * 0.4)
    part.end_outline("Outline_Navy", thickness=0.0009 * s)
    for sx in (-1.0, 1.0):
        part.add_ellipsoid("Outline_Navy", tp(sx * 0.0022, 0.0065, 0.015), (0.0009 * s, 0.0009 * s, 0.0009 * s), rings=4, segs=6)


def generate_beach(out_path: str) -> dict:
    scene = ToonGlbScene("ToonEcoBeach")
    define_eco_palette(scene)
    lagoon_png = build_sea_lagoon_png(256, "#3CE0E6", "#B7FDFF", "#20B6C8")
    scene.define_material("Sea_Textured", "#3CE0E6", alpha=0.84, double_sided=True, png_bytes=lagoon_png)

    y_sea = 0.018
    y_sand = 0.030
    y_dune = 0.044

    sea = scene.part("lagoon_base")
    sea_poly = smooth_poly([
        (-0.118, 0.032), (-0.105, 0.095), (-0.035, 0.116), (0.048, 0.112),
        (0.112, 0.068), (0.118, -0.025), (0.082, -0.092), (-0.015, -0.112),
        (-0.095, -0.082), (-0.118, -0.022),
    ], passes=2)
    sea.add_polygon_slab("Sea_Textured", "Sea_Deep", sea_poly, y_sea, 0.000, jitter=0.0004)
    add_ripples(scene.part("water_ripples"), 0.032, 0.068, y=y_sea + 0.0015, radii=(0.018, 0.028))

    shore = scene.part("island_base")
    beach_arc: List[Vec2] = [
        (-0.108, 0.018), (-0.102, -0.055), (-0.058, -0.098), (0.022, -0.104),
        (0.092, -0.072), (0.105, -0.008), (0.065, 0.018), (0.012, -0.018),
        (-0.048, 0.018),
    ]
    dune_top: List[Vec2] = [
        (-0.092, -0.028), (-0.068, -0.082), (0.005, -0.092), (0.068, -0.062),
        (0.052, -0.025), (-0.025, -0.022),
    ]
    build_compact_island(
        shore,
        [
            (beach_arc, y_sand, 0.002, "Sand_Gold", "Sand_Side", "Foam_Cream"),
            (dune_top, y_dune, y_sand - 0.002, "Sand_Gold", "Sand_Side", "Foam_Cream"),
        ],
        outline_thick=0.0019,
        smooth_passes=2,
    )

    # Branching Staghorn Coral + Ribbed Brain Coral Domes + Starfish (replaces bowling pins!)
    reef = scene.part("coral_reef", translation=(-0.058, y_sea, 0.048))
    reef.begin_outline()
    # Rock shelf under the reef
    reef.add_ellipsoid("Rock_Gray", (0.0, 0.001, 0.004), (0.026, 0.005, 0.022), rings=6, segs=12)
    # Pink branching staghorn coral
    reef.add_frustum("Coral_Pink", (-0.006, 0.009, 0.0), 0.0038, 0.0025, 0.014, segs=8)
    for b_ang, rz_v, len_h in [(-0.4, 0.45, 0.014), (0.4, -0.45, 0.012), (1.8, 0.35, 0.011)]:
        bx = -0.006 + math.cos(b_ang) * 0.005
        bz = math.sin(b_ang) * 0.005
        reef.add_frustum("Coral_Pink", (bx, 0.017, bz), 0.0024, 0.0016, len_h, segs=7, rz=rz_v, ry=b_ang)
        reef.add_ellipsoid("Coral_Pink", (bx * 1.1, 0.024, bz * 1.1), (0.0024, 0.0024, 0.0024), rings=5, segs=7)
    # Brain coral domes & orange sea sponge
    reef.add_ellipsoid("Warm_Amber", (0.015, 0.006, 0.008), (0.0085, 0.0065, 0.0080), rings=7, segs=12)
    reef.add_ellipsoid("Moss_Green", (-0.016, 0.005, 0.014), (0.0075, 0.0055, 0.0070), rings=6, segs=10)
    reef.add_frustum("Coral_Red", (0.008, 0.010, -0.008), 0.0032, 0.0042, 0.012, segs=8)
    reef.end_outline("Outline_Navy", thickness=0.0008)
    reef.add_sparkle_star("Coral_Red", (0.042, y_sand - y_sea + 0.002, -0.040), 0.007, ry=0.4)

    # Stilt Coastal Watch Hut (clean proud window & striped awning, zero Z-fighting)
    stilt = scene.part("watch_hut", translation=(-0.058, y_dune, -0.055))
    stilt.begin_outline()
    for sx in (-0.013, 0.013):
        for sz in (-0.011, 0.011):
            stilt.add_frustum("Wood_Dark", (sx, 0.014, sz), 0.0025, 0.0022, 0.028, segs=qs(8))
    stilt.add_box("Warm_Wood", (0, 0.036, 0), (0.036, 0.022, 0.028), ry=0.18)
    stilt.add_box("Coral_Red", (-0.009, 0.0505, 0), (0.021, 0.005, 0.034), rz=0.42, ry=0.18)
    stilt.add_box("Snow_Cream", (0.009, 0.0510, 0), (0.021, 0.005, 0.034), rz=-0.42, ry=0.18)
    stilt.end_outline("Outline_Navy", thickness=0.0013)
    win_off = rot_y((0.0, 0.036, 0.0155), 0.18)
    stilt.add_box("Warm_Light", win_off, (0.010, 0.009, 0.003), ry=0.18)
    stilt.add_torus("Coral_Red", (-0.019, 0.034, 0.002), 0.0055, 0.0018, major_segs=12, minor_segs=6, rz=1.57)

    # Curved Coconut Palm + Arched Segmented Fronds + Coconuts
    palm = scene.part("palm_tree", translation=(0.062, y_dune, -0.048))
    palm.begin_outline()
    palm.add_frustum("Warm_Wood", (0, 0.014, 0), 0.006, 0.005, 0.028, segs=qs(10), rz=-0.12)
    palm.add_frustum("Warm_Wood", (0.004, 0.036, 0), 0.005, 0.0035, 0.024, segs=qs(10), rz=-0.22)
    for cx, cz in [(0.005, 0.004), (0.010, -0.003), (0.003, -0.004)]:
        palm.add_ellipsoid("Wood_Dark", (cx, 0.044, cz), (0.0038, 0.0038, 0.0038), rings=5, segs=8)
    palm.end_outline("Outline_Navy", thickness=0.0010)
    fronds = scene.part("palm_fronds", parent="palm_tree", translation=(0.007, 0.047, 0))
    fronds.begin_outline()
    for i in range(6):
        ang = i * math.pi * 2 / 6
        fx1, fz1 = math.cos(ang) * 0.012, math.sin(ang) * 0.012
        fx2, fz2 = math.cos(ang) * 0.026, math.sin(ang) * 0.026
        fronds.add_ellipsoid("Leaf_Bright", (fx1, 0.004, fz1), (0.012, 0.0022, 0.0052), rings=5, segs=8, ry=-ang, rz=0.18)
        fronds.add_ellipsoid("Moss_Green", (fx2, -0.002, fz2), (0.010, 0.0018, 0.0040), rings=5, segs=8, ry=-ang, rz=-0.38)
    fronds.end_outline("Outline_Navy", thickness=0.0008)

    # Beach parasol umbrella + striped towel on golden sand
    umbrella = scene.part("beach_umbrella", translation=(0.020, y_sand, -0.036))
    umbrella.begin_outline()
    umbrella.add_box("Coral_Pink", (0.0, 0.001, 0.010), (0.020, 0.0016, 0.028), ry=0.2)
    umbrella.add_box("Snow_Cream", (0.0, 0.0014, 0.010), (0.012, 0.0016, 0.028), ry=0.2)
    umbrella.add_frustum("Snow_Cream", (0, 0.018, 0), 0.0014, 0.0012, 0.036, segs=6)
    umbrella.add_frustum("Coral_Pink", (0, 0.037, 0), 0.018, 0.001, 0.010, segs=10)
    umbrella.end_outline("Outline_Navy", thickness=0.0008)

    # Cream & Coral Sailboat (double-sided triangular canvas sail outside outline -> ZERO Z-fighting!)
    sail = scene.part("sailboat_group", translation=(0.032, y_sea + 0.005, 0.068))
    sail.begin_outline()
    sail.add_ellipsoid("Coral_Red", (0, 0, 0), (0.022, 0.007, 0.010), rings=qs(10), segs=qs(14), ry=0.25)
    sail.add_box("Snow_Cream", (0, 0.004, 0), (0.024, 0.003, 0.009), ry=0.25)
    sail.add_frustum("Wood_Dark", (0, 0.022, 0), 0.0016, 0.0012, 0.036, segs=6)
    sail.add_box("Warm_Amber", (0.005, 0.039, 0), (0.008, 0.003, 0.0018), ry=0.25)
    sail.end_outline("Outline_Navy", thickness=0.0008)
    p_bot_f = rot_y((-0.014, 0.011, 0.0), 0.25)
    p_bot_b = rot_y((0.011, 0.011, 0.0), 0.25)
    p_top = (0.0, 0.039, 0.0)
    sail.add_tri("Sail_Cream", p_bot_f, p_bot_b, p_top)

    build_sea_turtle(scene.part("turtle_group"), (-0.014, y_sea + 0.003, 0.022), yaw=0.65, s=1.0)

    add_sparkles_fx(scene, [
        (0.072, y_dune + 0.056, -0.028, 0.0055, "Warm_Light"),
        (-0.042, y_sea + 0.040, 0.085, 0.0055, "Sparkle_White"),
        (0.082, y_sea + 0.034, 0.035, 0.0045, "Sparkle_White"),
        (-0.058, y_sea + 0.032, 0.042, 0.0045, "Coral_Pink"),
    ], name="fx_sparkles", bob_amount=0.006)

    scene.animate("palm_fronds", "sway", amount=0.065, period=3.0)
    scene.animate("sailboat_group", "bob", amount=0.006, period=1.9)
    scene.animate("turtle_group", "bob", amount=0.005, period=2.4)

    normalize_scene_bounds(scene)
    return scene.export_glb(out_path)


BIOMES: List[Tuple[str, Callable[[str], dict]]] = [
    ("toon_eco_polar", generate_polar),
    ("toon_eco_amazon", generate_amazon),
    ("toon_eco_savanna", generate_savanna),
    ("toon_eco_alpine", generate_alpine),
    ("toon_eco_valley", generate_valley),
    ("toon_eco_beach", generate_beach),
]


def assert_budget(slug: str, info: dict, gltf: dict) -> None:
    sx, sy, sz = info["sizeMeters"]
    max_xz = max(sx, sz)
    if abs(max_xz - TARGET_MAX_SPAN_M) > SPAN_TOL_M:
        raise AssertionError(f"{slug}: max(W,D) {max_xz} != {TARGET_MAX_SPAN_M} ±{SPAN_TOL_M}")
    if sy > MAX_Y:
        raise AssertionError(f"{slug}: height {sy} exceeds {MAX_Y}")

    bmin, bmax = info["boundsMin"], info["boundsMax"]
    if abs(bmin[1]) > PIVOT_TOL_M:
        raise AssertionError(f"{slug}: bottom Y {bmin[1]} != 0.0 ±{PIVOT_TOL_M}")
    cx = 0.5 * (bmin[0] + bmax[0])
    cz = 0.5 * (bmin[2] + bmax[2])
    if abs(cx) > PIVOT_TOL_M or abs(cz) > PIVOT_TOL_M:
        raise AssertionError(f"{slug}: horizontal center ({cx:.4f}, {cz:.4f}) != (0, 0)")

    if "KHR_materials_unlit" not in gltf.get("extensionsUsed", []):
        raise AssertionError(f"{slug}: missing KHR_materials_unlit extension")

    nodes = set(info["nodes"])
    for fx_name in REQUIRED_FX_NODES[slug]:
        if fx_name not in nodes:
            raise AssertionError(f"{slug}: missing required fx node '{fx_name}' in {sorted(nodes)}")


def main() -> None:
    os.makedirs(OUT_MODELS, exist_ok=True)
    summaries: Dict[str, dict] = {}
    total_kb = 0.0

    for slug, builder in BIOMES:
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

        assert_budget(slug, info, gltf)
        summaries[slug] = {**info, "animations": anims}
        total_kb += info["sizeKB"]
        print(
            f"OK {slug}: tris={info['triangles']} size={info['sizeMeters']} "
            f"boundsMin={info['boundsMin']} KB={info['sizeKB']} fx={REQUIRED_FX_NODES[slug]}"
        )

    print("\n=== Eco series summary ===")
    for slug, info in summaries.items():
        print(
            f"  {slug}: triangles={info['triangles']}, "
            f"sizeMeters={info['sizeMeters']}, sizeKB={info['sizeKB']}, animations={info['animations']}"
        )
    print(f"  TOTAL_KB={round(total_kb, 1)}")


if __name__ == "__main__":
    main()
