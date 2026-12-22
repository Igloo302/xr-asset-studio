#!/usr/bin/env python3
"""
Storybook Diorama Kit-grade Procedural 3D Builder (V4) for `habitat_moon.glb` (栖息地 · 月球前哨).

Built to the exact geometric density (~52k+ tris), crisp 3-band discrete cel-gouache color
grammar, real 3D architectural thickness, and expressive calligraphic brush-stroke standard
of `habitat_glacier.glb` (V4.1) and `habitat_savanna.glb`:
  - Exactly 3 KHR_materials_unlit materials:
      0. "Baked storybook colours" (OPAQUE, doubleSided=True, 1024x1024 watercolor paper grain PNG + per-vertex VEC4 COLOR_0)
      1. "Aurora and lantern halo" (BLEND, doubleSided=True, per-vertex VEC4 RGBA COLOR_0)
      2. "Ink silhouette shell"    (OPAQUE, doubleSided=False, per-vertex VEC4 COLOR_0 calligraphic silhouette)
  - All 16 modular nodes preserve exact world-space pivots matching HabitatAmbientMotionBehavior.kt.
"""

from __future__ import annotations

import json
import math
import os
import struct
import zlib
from collections import defaultdict
from typing import Callable, Dict, List, Optional, Tuple

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
OUT_GLB = os.path.join(REPO_ROOT, "app", "src", "main", "assets", "models", "habitat_moon.glb")
REF_GLB = os.path.join(REPO_ROOT, "app", "src", "main", "assets", "models", "habitat_glacier.glb")

Vec2 = Tuple[float, float]
Vec3 = Tuple[float, float, float]
RGBA = Tuple[float, float, float, float]


# ---------------------------------------------------------------------------
# Vector & Color Math
# ---------------------------------------------------------------------------
def v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_mul(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def v_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v_norm(a: Vec3) -> Vec3:
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    return (0.0, 1.0, 0.0) if l < 1e-12 else (a[0] / l, a[1] / l, a[2] / l)


def rot_x(v: Vec3, rad: float) -> Vec3:
    c, s = math.cos(rad), math.sin(rad)
    return (v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c)


def rot_y(v: Vec3, rad: float) -> Vec3:
    c, s = math.cos(rad), math.sin(rad)
    return (v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c)


def rot_z(v: Vec3, rad: float) -> Vec3:
    c, s = math.cos(rad), math.sin(rad)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2])


def clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp01((x - e0) / (e1 - e0 + 1e-12))
    return t * t * (3.0 - 2.0 * t)


def srgb_to_linear(c: float) -> float:
    c = clamp01(c)
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_srgb(h: str) -> Vec3:
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def lerp3(a: Vec3, b: Vec3, t: float) -> Vec3:
    t = clamp01(t)
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def fbm3(x: float, y: float, z: float) -> float:
    return (
        0.52 * math.sin(x * 2.1 + y * 1.7 + z * 2.3)
        + 0.28 * math.cos(x * 4.7 - y * 3.9 + z * 3.1 + 1.2)
        + 0.14 * math.sin(x * 9.3 + y * 8.1 - z * 7.7 - 0.7)
        + 0.06 * math.cos(x * 16.5 - z * 14.2 + y * 11.3)
    )


# Storybook Sun & Crisp 3-Band Cel Palette (matching Glacier V4.1 / Savanna clarity)
SUN_DIR = v_norm((-0.45, 0.78, 0.44))
WARM_HI = hex_srgb("#FFF7E4")
COOL_SH = hex_srgb("#4A558A")

INK_INDIGO = hex_srgb("#1E2846")      # Deep rich storybook indigo (matches Glacier's (0.01, 0.03, 0.07))
INK_PLUM = hex_srgb("#3C3456")        # Soft twilight-plum ink for terrain contours
INK_UMBER = hex_srgb("#593D4C")       # Warm rose-umber ink for bowl strata
INK_TEAL = hex_srgb("#184E68")        # Deep teal ink for crystal crater ripples


def shade_cel_gouache(
    base_srgb: Vec3,
    normal: Vec3,
    pos: Vec3,
    unlit_boost: float = 0.0,
    alpha: float = 1.0,
) -> RGBA:
    """Crisp 3-band discrete storybook cel shading (Highlight / Midtone / Cool Indigo Shadow)."""
    ndotl = v_dot(normal, SUN_DIR)
    # Discrete 3-step cel bands with razor-narrow soft edge (like flat gouache illustration!)
    if ndotl > 0.30:
        col = lerp3(base_srgb, WARM_HI, 0.14)
    elif ndotl > -0.16:
        col = base_srgb
    else:
        # Cool saturated twilight shadow (never muddy grey!)
        col = (
            base_srgb[0] * 0.72 + COOL_SH[0] * 0.08,
            base_srgb[1] * 0.72 + COOL_SH[1] * 0.10,
            base_srgb[2] * 0.80 + COOL_SH[2] * 0.14,
        )
    if unlit_boost > 0.0:
        col = lerp3(col, base_srgb, unlit_boost)
    return (
        srgb_to_linear(clamp01(col[0])),
        srgb_to_linear(clamp01(col[1])),
        srgb_to_linear(clamp01(col[2])),
        alpha,
    )


def extract_or_build_paper_png() -> bytes:
    if os.path.exists(REF_GLB):
        try:
            with open(REF_GLB, "rb") as f:
                f.read(12)
                jlen, _ = struct.unpack("<2I", f.read(8))
                g = json.loads(f.read(jlen).decode("utf-8"))
                blen, _ = struct.unpack("<2I", f.read(8))
                bin_data = f.read(blen)
            bv = g["bufferViews"][g["images"][0]["bufferView"]]
            png = bin_data[bv["byteOffset"] : bv["byteOffset"] + bv["byteLength"]]
            if png[:8] == b"\x89PNG\r\n\x1a\n":
                return png
        except Exception:
            pass
    w = h = 256
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            v = max(230, min(255, int(246 + 7 * math.sin(x * 0.35 + y * 0.23))))
            raw.extend((v, v - 1, v - 2, 255))
    comp = zlib.compress(bytes(raw), level=6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", comp) + chunk(b"IEND", b"")


# ---------------------------------------------------------------------------
# High-Detail PaintedPart & StorybookDioramaScene
# ---------------------------------------------------------------------------
class PaintedPart:
    def __init__(self, name: str) -> None:
        self.name = name
        self.opaque: Tuple[List[Vec3], List[RGBA], List[Vec2], List[int]] = ([], [], [], [])
        self.blend: Tuple[List[Vec3], List[RGBA], List[Vec2], List[int]] = ([], [], [], [])
        self.ink: Tuple[List[Vec3], List[RGBA], List[Vec2], List[int]] = ([], [], [], [])
        self._outline_tris: List[Tuple[Vec3, Vec3, Vec3]] = []
        self._recording_outline = False

    def begin_outline(self) -> None:
        self._outline_tris = []
        self._recording_outline = True

    def end_outline(self, thickness: float = 0.015, ink_srgb: Vec3 = INK_INDIGO) -> None:
        """Sun-modulated calligraphic inverted-hull silhouette shell."""
        self._recording_outline = False
        if not self._outline_tris:
            return
        norm_acc: Dict[Tuple[int, int, int], Vec3] = defaultdict(lambda: (0.0, 0.0, 0.0))

        def qk(p: Vec3) -> Tuple[int, int, int]:
            return (round(p[0] * 2500), round(p[1] * 2500), round(p[2] * 2500))

        for a, b, c in self._outline_tris:
            fn = v_cross(v_sub(b, a), v_sub(c, a))
            for p in (a, b, c):
                k = qk(p)
                norm_acc[k] = v_add(norm_acc[k], fn)
        smooth_n = {k: v_norm(v) for k, v in norm_acc.items()}

        pos, col, uv, idx = self.ink
        ink_rgba = (srgb_to_linear(ink_srgb[0]), srgb_to_linear(ink_srgb[1]), srgb_to_linear(ink_srgb[2]), 1.0)

        def off_pt(p: Vec3) -> Vec3:
            n = smooth_n[qk(p)]
            sun_w = 0.52 + 0.70 * smoothstep(0.55, -0.55, v_dot(n, SUN_DIR))
            wob = 1.0 + 0.25 * fbm3(p[0] * 4.0, p[1] * 4.0, p[2] * 4.0)
            return v_add(p, v_mul(n, thickness * sun_w * wob))

        for a, b, c in self._outline_tris:
            oa, ob, oc = off_pt(a), off_pt(b), off_pt(c)
            base = len(pos)
            pos.extend([oa, oc, ob])
            col.extend([ink_rgba, ink_rgba, ink_rgba])
            uv.extend([(0.0, 0.0), (0.0, 0.0), (0.0, 0.0)])
            idx.extend([base, base + 1, base + 2])
        self._outline_tris = []

    @staticmethod
    def _uv(p: Vec3, n: Vec3) -> Vec2:
        ax, ay, az = abs(n[0]), abs(n[1]), abs(n[2])
        sc = 0.36
        if ay >= ax and ay >= az:
            return (p[0] * sc + 0.5, p[2] * sc + 0.5)
        if ax >= az:
            return (p[2] * sc + 0.5, p[1] * sc + 0.5)
        return (p[0] * sc + 0.5, p[1] * sc + 0.5)

    def add_tri_colored(
        self, a: Vec3, b: Vec3, c: Vec3, ca: RGBA, cb: RGBA, cc: RGBA, stream: str = "opaque", record_outline: bool = True
    ) -> None:
        pos, col, uv, idx = self.opaque if stream == "opaque" else self.blend
        n = v_norm(v_cross(v_sub(b, a), v_sub(c, a)))
        base = len(pos)
        pos.extend([a, b, c])
        col.extend([ca, cb, cc])
        uv.extend([self._uv(a, n), self._uv(b, n), self._uv(c, n)])
        idx.extend([base, base + 1, base + 2])
        if self._recording_outline and record_outline and stream == "opaque":
            self._outline_tris.append((a, b, c))

    def add_tri(
        self,
        a: Vec3, b: Vec3, c: Vec3,
        color_srgb: Vec3,
        unlit_boost: float = 0.0,
        alpha: float = 1.0,
        stream: str = "opaque",
        color_fn: Optional[Callable[[Vec3, Vec3], RGBA]] = None,
        record_outline: bool = True,
    ) -> None:
        n = v_norm(v_cross(v_sub(b, a), v_sub(c, a)))
        if color_fn is not None:
            ca, cb, cc = color_fn(a, n), color_fn(b, n), color_fn(c, n)
        else:
            ca = shade_cel_gouache(color_srgb, n, a, unlit_boost=unlit_boost, alpha=alpha)
            cb = shade_cel_gouache(color_srgb, n, b, unlit_boost=unlit_boost, alpha=alpha)
            cc = shade_cel_gouache(color_srgb, n, c, unlit_boost=unlit_boost, alpha=alpha)
        self.add_tri_colored(a, b, c, ca, cb, cc, stream=stream, record_outline=record_outline)

    def add_quad(
        self,
        a: Vec3, b: Vec3, c: Vec3, d: Vec3,
        color_srgb: Vec3,
        unlit_boost: float = 0.0,
        alpha: float = 1.0,
        stream: str = "opaque",
        color_fn: Optional[Callable[[Vec3, Vec3], RGBA]] = None,
        record_outline: bool = True,
    ) -> None:
        self.add_tri(a, b, c, color_srgb, unlit_boost=unlit_boost, alpha=alpha, stream=stream, color_fn=color_fn, record_outline=record_outline)
        self.add_tri(a, c, d, color_srgb, unlit_boost=unlit_boost, alpha=alpha, stream=stream, color_fn=color_fn, record_outline=record_outline)

    def add_box(
        self, center: Vec3, size: Vec3, color_srgb: Vec3,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
        unlit_boost: float = 0.0, record_outline: bool = True,
    ) -> None:
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        corners = [
            (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
            (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
        ]
        pts = [v_add(center, rot_z(rot_x(rot_y(p, ry), rx), rz)) for p in corners]
        for i0, i1, i2, i3 in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (3, 7, 6, 2), (0, 4, 7, 3), (1, 2, 6, 5)]:
            self.add_quad(pts[i0], pts[i1], pts[i2], pts[i3], color_srgb, unlit_boost=unlit_boost, record_outline=record_outline)

    def add_strut(self, p0: Vec3, p1: Vec3, radius: float, color_srgb: Vec3, sides: int = 6, record_outline: bool = False) -> None:
        """3D beam/bar connecting two exact points p0 -> p1."""
        d = v_sub(p1, p0)
        l = math.sqrt(v_dot(d, d))
        if l < 1e-6:
            return
        fwd = v_mul(d, 1.0 / l)
        ref = (0.0, 1.0, 0.0) if abs(fwd[1]) < 0.9 else (1.0, 0.0, 0.0)
        right = v_norm(v_cross(fwd, ref))
        up = v_norm(v_cross(right, fwd))
        r0, r1 = [], []
        for s in range(sides):
            a = 2.0 * math.pi * s / sides
            off = v_add(v_mul(right, math.cos(a) * radius), v_mul(up, math.sin(a) * radius))
            r0.append(v_add(p0, off))
            r1.append(v_add(p1, off))
        for s in range(sides):
            ns = (s + 1) % sides
            self.add_quad(r0[s], r1[s], r1[ns], r0[ns], color_srgb, record_outline=record_outline)

    def add_lathe(
        self, center: Vec3, profile: List[Tuple[float, float, Vec3]],
        segs: int = 28, cap_bottom: bool = True, cap_top: bool = True,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
        unlit_boost: float = 0.0, alpha: float = 1.0, stream: str = "opaque",
        record_outline: bool = True,
    ) -> None:
        rings_pts: List[List[Vec3]] = []
        rings_col: List[Vec3] = []
        for y_off, rad, col_srgb in profile:
            row = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                p = v_add(center, rot_z(rot_x(rot_y((rad * math.cos(a), y_off, rad * math.sin(a)), ry), rx), rz))
                row.append(p)
            rings_pts.append(row)
            rings_col.append(col_srgb)

        for r in range(len(profile) - 1):
            c0, c1 = rings_col[r], rings_col[r + 1]
            r0, r1 = profile[r][1], profile[r + 1][1]
            for s in range(segs):
                ns = (s + 1) % segs
                p00, p01 = rings_pts[r][s], rings_pts[r][ns]
                p10, p11 = rings_pts[r + 1][s], rings_pts[r + 1][ns]
                n = v_norm(v_cross(v_sub(p10, p00), v_sub(p01, p00)))
                if r0 < 1e-5 and r1 < 1e-5:
                    continue
                q00 = shade_cel_gouache(c0, n, p00, unlit_boost=unlit_boost, alpha=alpha)
                q01 = shade_cel_gouache(c0, n, p01, unlit_boost=unlit_boost, alpha=alpha)
                q10 = shade_cel_gouache(c1, n, p10, unlit_boost=unlit_boost, alpha=alpha)
                q11 = shade_cel_gouache(c1, n, p11, unlit_boost=unlit_boost, alpha=alpha)
                if r0 < 1e-5:
                    self.add_tri_colored(p00, p10, p11, q00, q10, q11, stream=stream, record_outline=record_outline)
                elif r1 < 1e-5:
                    self.add_tri_colored(p00, p10, p01, q00, q10, q01, stream=stream, record_outline=record_outline)
                else:
                    self.add_tri_colored(p00, p10, p11, q00, q10, q11, stream=stream, record_outline=record_outline)
                    self.add_tri_colored(p00, p11, p01, q00, q11, q01, stream=stream, record_outline=record_outline)

        if cap_bottom and profile[0][1] > 1e-5:
            bc = v_add(center, rot_z(rot_x(rot_y((0.0, profile[0][0], 0.0), ry), rx), rz))
            for s in range(segs):
                ns = (s + 1) % segs
                self.add_tri(bc, rings_pts[0][s], rings_pts[0][ns], rings_col[0], alpha=alpha, stream=stream, record_outline=record_outline)
        if cap_top and profile[-1][1] > 1e-5:
            tc = v_add(center, rot_z(rot_x(rot_y((0.0, profile[-1][0], 0.0), ry), rx), rz))
            for s in range(segs):
                ns = (s + 1) % segs
                self.add_tri(tc, rings_pts[-1][ns], rings_pts[-1][s], rings_col[-1], alpha=alpha, stream=stream, record_outline=record_outline)

    def add_ellipsoid(
        self, center: Vec3, radii: Vec3, color_srgb: Vec3,
        rings: int = 14, segs: int = 22,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
        jitter: float = 0.0, unlit_boost: float = 0.0,
        alpha: float = 1.0, stream: str = "opaque",
        color_fn: Optional[Callable[[Vec3, Vec3], RGBA]] = None,
        record_outline: bool = True,
    ) -> None:
        grid = []
        for r in range(rings + 1):
            phi = math.pi * r / rings
            sp, cp = math.sin(phi), math.cos(phi)
            row = []
            for s in range(segs):
                th = 2.0 * math.pi * s / segs
                p = (radii[0] * sp * math.cos(th), radii[1] * cp, radii[2] * sp * math.sin(th))
                if jitter > 0.0:
                    j = 1.0 + jitter * fbm3(p[0] * 4.5, p[1] * 4.5, p[2] * 4.5)
                    p = (p[0] * j, p[1] * j, p[2] * j)
                row.append(v_add(center, rot_z(rot_x(rot_y(p, ry), rx), rz)))
            grid.append(row)
        for r in range(rings):
            for s in range(segs):
                ns = (s + 1) % segs
                a, b, c, d = grid[r][s], grid[r][ns], grid[r + 1][ns], grid[r + 1][s]
                if r == 0:
                    self.add_tri(a, c, d, color_srgb, unlit_boost=unlit_boost, alpha=alpha, stream=stream, color_fn=color_fn, record_outline=record_outline)
                elif r == rings - 1:
                    self.add_tri(a, b, c, color_srgb, unlit_boost=unlit_boost, alpha=alpha, stream=stream, color_fn=color_fn, record_outline=record_outline)
                else:
                    self.add_quad(a, b, c, d, color_srgb, unlit_boost=unlit_boost, alpha=alpha, stream=stream, color_fn=color_fn, record_outline=record_outline)

    def add_torus(
        self, center: Vec3, major_r: float, minor_r: float, color_srgb: Vec3,
        major_segs: int = 28, minor_segs: int = 10,
        rx: float = 0.0, ry: float = 0.0, rz: float = 0.0,
        unlit_boost: float = 0.0, alpha: float = 1.0, stream: str = "opaque",
        record_outline: bool = False,
    ) -> None:
        grid = []
        for i in range(major_segs):
            u = 2.0 * math.pi * i / major_segs
            cu, su = math.cos(u), math.sin(u)
            ring = []
            for j in range(minor_segs):
                v = 2.0 * math.pi * j / minor_segs
                r = major_r + minor_r * math.cos(v)
                p = rot_z(rot_x(rot_y((r * cu, minor_r * math.sin(v), r * su), ry), rx), rz)
                ring.append(v_add(center, p))
            grid.append(ring)
        for i in range(major_segs):
            ni = (i + 1) % major_segs
            for j in range(minor_segs):
                nj = (j + 1) % minor_segs
                self.add_quad(
                    grid[i][j], grid[i][nj], grid[ni][nj], grid[ni][j],
                    color_srgb, unlit_boost=unlit_boost, alpha=alpha, stream=stream, record_outline=record_outline,
                )

    def add_ink_stroke(
        self, pts: List[Vec3], max_radius: float = 0.016, ink_srgb: Vec3 = INK_INDIGO,
        taper_start: bool = True, taper_end: bool = True, wobble_amp: float = 0.012, sides: int = 5,
    ) -> None:
        """Calligraphic 3D brush stroke with tapered pointed tips, pressure swells, and organic bend."""
        n_pts = len(pts)
        if n_pts < 2:
            return
        curved = []
        for i, p in enumerate(pts):
            t = i / (n_pts - 1)
            pin = math.sin(t * math.pi)
            if wobble_amp > 0.0:
                wx = wobble_amp * pin * math.sin(t * 7.2 + p[0] * 2.4 + p[2] * 1.9)
                wy = wobble_amp * 0.65 * pin * math.cos(t * 6.4 + p[1] * 3.1)
                wz = wobble_amp * pin * math.cos(t * 7.8 - p[0] * 2.1)
                curved.append((p[0] + wx, p[1] + wy, p[2] + wz))
            else:
                curved.append(p)
        rings = []
        ink_lin = (srgb_to_linear(ink_srgb[0]), srgb_to_linear(ink_srgb[1]), srgb_to_linear(ink_srgb[2]), 1.0)
        for i, p in enumerate(curved):
            t = i / (n_pts - 1)
            fwd = v_norm(v_sub(curved[min(n_pts - 1, i + 1)], curved[max(0, i - 1)]))
            ref = (0.0, 1.0, 0.0) if abs(fwd[1]) < 0.9 else (1.0, 0.0, 0.0)
            right = v_norm(v_cross(fwd, ref))
            up = v_norm(v_cross(right, fwd))
            ws = smoothstep(0.0, 0.24, t) if taper_start else 1.0
            we = smoothstep(0.0, 0.28, 1.0 - t) if taper_end else 1.0
            swell = 0.72 + 0.40 * math.sin(t * math.pi * 1.65 + 0.4)
            rad = max(0.0016, max_radius * ws * we * swell)
            rings.append([v_add(p, v_add(v_mul(right, math.cos(2 * math.pi * s / sides) * rad), v_mul(up, math.sin(2 * math.pi * s / sides) * rad))) for s in range(sides)])
        for i in range(n_pts - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(sides):
                ns = (s + 1) % sides
                self.add_tri_colored(r0[s], r1[s], r1[ns], ink_lin, ink_lin, ink_lin, stream="opaque", record_outline=False)
                self.add_tri_colored(r0[s], r1[ns], r0[ns], ink_lin, ink_lin, ink_lin, stream="opaque", record_outline=False)
        for s in range(sides):
            ns = (s + 1) % sides
            self.add_tri_colored(curved[0], rings[0][ns], rings[0][s], ink_lin, ink_lin, ink_lin, stream="opaque", record_outline=False)
            self.add_tri_colored(curved[-1], rings[-1][s], rings[-1][ns], ink_lin, ink_lin, ink_lin, stream="opaque", record_outline=False)

    def add_sparkle_star(self, center: Vec3, size: float, color_srgb: Vec3, ry: float = 0.0) -> None:
        s, t = size, size * 0.22
        pts = [(0.0, s, 0.0), (t, t, 0.0), (s, 0.0, 0.0), (t, -t, 0.0), (0.0, -s, 0.0), (-t, -t, 0.0), (-s, 0.0, 0.0), (-t, t, 0.0)]
        cf = v_add(center, rot_y((0.0, 0.0, t * 0.45), ry))
        cb = v_add(center, rot_y((0.0, 0.0, -t * 0.45), ry))
        ring = [v_add(center, rot_y(p, ry)) for p in pts]
        for i in range(8):
            j = (i + 1) % 8
            self.add_tri(cf, ring[j], ring[i], color_srgb, unlit_boost=0.92, record_outline=False)
            self.add_tri(cb, ring[i], ring[j], color_srgb, unlit_boost=0.92, record_outline=False)


class StorybookDioramaScene:
    def __init__(self, paper_png: bytes) -> None:
        self.paper_png = paper_png
        self.parts: Dict[str, PaintedPart] = {}
        self.order: List[str] = []

    def part(self, name: str) -> PaintedPart:
        if name not in self.parts:
            self.parts[name] = PaintedPart(name)
            self.order.append(name)
        return self.parts[name]

    def export_glb(self, out_path: str) -> dict:
        bin_chunks, buffer_views, accessors, meshes, nodes = [], [], [], [], []
        byte_offset, total_tris = 0, 0
        g_min, g_max = [1e9, 1e9, 1e9], [-1e9, -1e9, -1e9]

        def append_stream(pos, col, uv, idx, mat_idx: int, include_uv: bool):
            nonlocal byte_offset, total_tris
            if not idx:
                return None
            total_tris += len(idx) // 3
            # Exact-attribute vertex deduplication to keep GLB compact (~3.5MB like Savanna)
            vmap: Dict[tuple, int] = {}
            d_pos, d_col, d_uv, d_idx = [], [], [], []
            for vi in idx:
                p, c, t = pos[vi], col[vi], uv[vi]
                if include_uv:
                    key = (
                        round(p[0], 5), round(p[1], 5), round(p[2], 5),
                        round(c[0], 4), round(c[1], 4), round(c[2], 4), round(c[3], 4),
                        round(t[0], 4), round(t[1], 4),
                    )
                else:
                    key = (
                        round(p[0], 5), round(p[1], 5), round(p[2], 5),
                        round(c[0], 4), round(c[1], 4), round(c[2], 4), round(c[3], 4),
                    )
                ni = vmap.get(key)
                if ni is None:
                    ni = len(d_pos)
                    vmap[key] = ni
                    d_pos.append(p)
                    d_col.append(c)
                    d_uv.append(t)
                d_idx.append(ni)
            pos, col, uv, idx = d_pos, d_col, d_uv, d_idx

            xs, ys, zs = [p[0] for p in pos], [p[1] for p in pos], [p[2] for p in pos]
            pmin, pmax = [min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]
            for k in range(3):
                g_min[k] = min(g_min[k], pmin[k])
                g_max[k] = max(g_max[k], pmax[k])

            pos_b = struct.pack(f"<{len(pos)*3}f", *[c for p in pos for c in p])
            bv_pos = len(buffer_views)
            buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(pos_b), "target": 34962})
            bin_chunks.append(pos_b)
            byte_offset += len(pos_b)
            acc_pos = len(accessors)
            accessors.append({"bufferView": bv_pos, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": pmin, "max": pmax})

            col_b = struct.pack(f"<{len(col)*4}f", *[c for rgba in col for c in rgba])
            bv_col = len(buffer_views)
            buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(col_b), "target": 34962})
            bin_chunks.append(col_b)
            byte_offset += len(col_b)
            acc_col = len(accessors)
            accessors.append({"bufferView": bv_col, "componentType": 5126, "count": len(col), "type": "VEC4"})

            attrs = {"POSITION": acc_pos, "COLOR_0": acc_col}
            if include_uv:
                uv_b = struct.pack(f"<{len(uv)*2}f", *[c for t in uv for c in t])
                bv_uv = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(uv_b), "target": 34962})
                bin_chunks.append(uv_b)
                byte_offset += len(uv_b)
                acc_uv = len(accessors)
                accessors.append({"bufferView": bv_uv, "componentType": 5126, "count": len(uv), "type": "VEC2"})
                attrs["TEXCOORD_0"] = acc_uv

            idx_b = struct.pack(f"<{len(idx)}I", *idx)
            bv_idx = len(buffer_views)
            buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(idx_b), "target": 34963})
            bin_chunks.append(idx_b)
            byte_offset += len(idx_b)
            acc_idx = len(accessors)
            accessors.append({"bufferView": bv_idx, "componentType": 5125, "count": len(idx), "type": "SCALAR"})
            return {"attributes": attrs, "indices": acc_idx, "material": mat_idx, "mode": 4}

        for pname in self.order:
            p = self.parts[pname]
            prims = [x for x in (
                append_stream(*p.opaque, mat_idx=0, include_uv=True),
                append_stream(*p.blend, mat_idx=1, include_uv=False),
                append_stream(*p.ink, mat_idx=2, include_uv=False),
            ) if x]
            if prims:
                m_idx = len(meshes)
                meshes.append({"name": pname, "primitives": prims})
                nodes.append({"name": pname, "mesh": m_idx})

        bv_img = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(self.paper_png)})
        bin_chunks.append(self.paper_png)
        byte_offset += len(self.paper_png)
        pad = (4 - (byte_offset % 4)) % 4
        if pad:
            bin_chunks.append(b"\x00" * pad)
            byte_offset += pad

        bin_blob = b"".join(bin_chunks)
        bin_blob += b"\x00" * ((4 - (len(bin_blob) % 4)) % 4)
        gltf = {
            "asset": {"version": "2.0", "generator": "Storybook Diorama Kit"},
            "extensionsUsed": ["KHR_materials_unlit"],
            "scene": 0,
            "scenes": [{"nodes": list(range(len(nodes)))}],
            "nodes": nodes,
            "meshes": meshes,
            "materials": [
                {
                    "name": "Baked storybook colours",
                    "doubleSided": True,
                    "alphaMode": "OPAQUE",
                    "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1, "baseColorTexture": {"index": 0}},
                    "extensions": {"KHR_materials_unlit": {}},
                },
                {
                    "name": "Aurora and lantern halo",
                    "doubleSided": True,
                    "alphaMode": "BLEND",
                    "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1},
                    "extensions": {"KHR_materials_unlit": {}},
                },
                {
                    "name": "Ink silhouette shell",
                    "doubleSided": False,
                    "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1},
                    "extensions": {"KHR_materials_unlit": {}},
                },
            ],
            "textures": [{"source": 0}],
            "images": [{"bufferView": bv_img, "mimeType": "image/png"}],
            "accessors": accessors,
            "bufferViews": buffer_views,
            "buffers": [{"byteLength": len(bin_blob)}],
        }
        json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        json_bytes += b" " * ((4 - (len(json_bytes) % 4)) % 4)
        total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "wb") as f:
            f.write(struct.pack("<3I", 0x46546C67, 2, total_length))
            f.write(struct.pack("<2I", len(json_bytes), 0x4E4F534A))
            f.write(json_bytes)
            f.write(struct.pack("<2I", len(bin_blob), 0x004E4942))
            f.write(bin_blob)
        return {
            "file": out_path,
            "triangles": total_tris,
            "materials": 3,
            "nodes": [n["name"] for n in nodes],
            "boundsMin": [round(v, 3) for v in g_min],
            "boundsMax": [round(v, 3) for v in g_max],
            "sizeMeters": [round(g_max[i] - g_min[i], 3) for i in range(3)],
            "sizeKB": round(total_length / 1024.0, 1),
        }


# ---------------------------------------------------------------------------
# Terrain & Craters
# ---------------------------------------------------------------------------
def island_radius(theta: float) -> Tuple[float, float]:
    w = 1.0 + 0.055 * math.sin(theta * 3.0 + 0.5) + 0.032 * math.cos(theta * 5.0 - 0.7) + 0.018 * math.sin(theta * 7.0 + 1.1)
    return (2.68 * w, 2.08 * w)


CRATER_DEFS = [
    (-0.04, 0.14, 0.64, 0.26, 0.12),   # central crystal crater
    (-1.78, 0.88, 0.42, 0.13, 0.06),   # front-left crater
    (1.70, 0.84, 0.44, 0.14, 0.06),    # front-right crater
    (0.08, -1.16, 0.36, 0.09, 0.05),   # rear crater
]


def terrain_height(x: float, z: float) -> Tuple[float, float]:
    y = 0.36 + 0.04 * math.cos(x * 0.6) * math.cos(z * 0.7)
    dl = math.hypot((x + 1.24) / 1.14, (z + 0.68) / 0.94)
    y += 0.25 * (1.0 - smoothstep(0.68, 1.05, dl))
    dr = math.hypot((x - 1.42) / 1.04, (z + 0.58) / 0.88)
    y += 0.20 * (1.0 - smoothstep(0.66, 1.04, dr))
    dm = math.hypot((x + 0.10) / 0.68, (z + 1.25) / 0.55)
    y += 0.24 * (1.0 - smoothstep(0.45, 1.04, dm))
    crystal_glow = 0.0
    for idx, (cx, cz, rad, depth, rim_h) in enumerate(CRATER_DEFS):
        d = math.hypot(x - cx, z - cz) / rad
        if d < 1.65:
            bowl = math.exp(-d * d * 2.4)
            rim = math.exp(-((d - 0.96) ** 2) * 14.0)
            y = y - depth * bowl + rim_h * rim
            if idx == 0:
                crystal_glow = max(crystal_glow, math.exp(-d * d * 2.1))
    y += 0.014 * fbm3(x * 1.4, 0.0, z * 1.4)
    return (y, crystal_glow)


def build_habitat_moon_v4() -> dict:
    # Vibrant Storybook Gouache Palette (Warm Parchment + Rose-Ochre Strata + Coral + Mint + Glowing Teal)
    C_PARCHMENT = hex_srgb("#F7F0E0")
    C_SAND_WARM = hex_srgb("#EBDAC1")
    C_LILAC_DUST = hex_srgb("#CDC7DC")
    C_STRATA_OCHRE = hex_srgb("#E6C59E")
    C_STRATA_ROSE = hex_srgb("#D6919A")
    C_STRATA_PLUM = hex_srgb("#8C83B4")
    C_STRATA_DEEP = hex_srgb("#545C8E")
    C_CRATER_SHADE = hex_srgb("#8E95BE")
    C_CRYSTAL_DEEP = hex_srgb("#22A8BC")
    C_CRYSTAL_MID = hex_srgb("#60EBF0")
    C_CRYSTAL_TIP = hex_srgb("#E6FFFF")
    C_CREAM = hex_srgb("#FBF4E4")
    C_CORAL = hex_srgb("#E65A4F")
    C_CORAL_DARK = hex_srgb("#B73B38")
    C_GOLD = hex_srgb("#F5BE49")
    C_WARM_LAMP = hex_srgb("#FFE885")
    C_MINT = hex_srgb("#64C68E")
    C_MINT_LIGHT = hex_srgb("#94DE9B")
    C_MINT_DARK = hex_srgb("#3C8D67")
    C_WOOD = hex_srgb("#9C633F")
    C_WOOD_DARK = hex_srgb("#6E4126")
    C_SOLAR_BLUE = hex_srgb("#2B5C92")
    C_SOLAR_CYAN = hex_srgb("#5AC2E6")
    C_BUGGY_YELLOW = hex_srgb("#F5C342")
    C_BUGGY_ORANGE = hex_srgb("#DF8532")
    C_TIRE = hex_srgb("#3A405E")
    C_VISOR = hex_srgb("#22325C")
    C_BLUSH = hex_srgb("#F292AA")
    C_WHITE = hex_srgb("#FFFDF8")
    C_OCEAN_TEAL = hex_srgb("#34B9CA")
    C_OCEAN_DEEP = hex_srgb("#227FA2")
    C_STEEL = hex_srgb("#8D96B4")

    scene = StorybookDioramaScene(paper_png=extract_or_build_paper_png())

    # ------------------------------------------------------------------
    # 01 · Lunar foundation (72x24 high-res bowl + 5 crisp strata + calligraphic ink)
    # ------------------------------------------------------------------
    p_base = scene.part("01 · Lunar foundation")
    SEGS, TOP_RINGS, BOWL_RINGS = 72, 24, 16
    top_grid = []
    for r in range(TOP_RINGS + 1):
        frac = r / TOP_RINGS
        row = []
        for s in range(SEGS):
            th = 2.0 * math.pi * s / SEGS
            rx, rz = island_radius(th)
            x, z = math.cos(th) * rx * frac, math.sin(th) * rz * frac
            y, glow = terrain_height(x, z)
            if frac > 0.93:
                y -= 0.055 * smoothstep(0.93, 1.0, frac)
            row.append(((x, y, z), glow))
        top_grid.append(row)

    def paint_top(p: Vec3, n: Vec3, glow: float) -> RGBA:
        # Crisp discrete storybook terrain bands (warm parchment -> lilac dust on slopes -> teal glow in center)
        if glow > 0.42:
            base = C_CRYSTAL_MID
        elif glow > 0.14:
            base = lerp3(C_PARCHMENT, C_CRYSTAL_MID, 0.48)
        elif p[1] < 0.30:
            base = C_CRATER_SHADE
        elif n[1] < 0.78:
            base = C_LILAC_DUST
        elif fbm3(p[0] * 1.5, 0.0, p[2] * 1.5) > 0.18:
            base = C_SAND_WARM
        else:
            base = C_PARCHMENT
        return shade_cel_gouache(base, n, p, unlit_boost=0.55 if glow > 0.35 else 0.0)

    for r in range(TOP_RINGS):
        for s in range(SEGS):
            ns = (s + 1) % SEGS
            (a, ga), (b, gb) = top_grid[r][s], top_grid[r][ns]
            (c, gc), (d, gd) = top_grid[r + 1][ns], top_grid[r + 1][s]
            n = v_norm(v_cross(v_sub(c, a), v_sub(b, a)))
            if r == 0:
                p_base.add_tri_colored(a, c, d, paint_top(a, n, ga), paint_top(c, n, gc), paint_top(d, n, gd), record_outline=False)
            else:
                p_base.add_tri_colored(a, c, b, paint_top(a, n, ga), paint_top(c, n, gc), paint_top(b, n, gb), record_outline=False)
                p_base.add_tri_colored(a, d, c, paint_top(a, n, ga), paint_top(d, n, gd), paint_top(c, n, gc), record_outline=False)

    # Curved 5-band stratified bowl underside (warm ochre -> rose -> lavender -> twilight indigo)
    bowl_grid = []
    for r in range(BOWL_RINGS + 1):
        t = r / BOWL_RINGS
        rad_sc = math.cos(t * math.pi * 0.5) ** 0.70
        row = []
        for s in range(SEGS):
            th = 2.0 * math.pi * s / SEGS
            rim_p = top_grid[TOP_RINGS][s][0]
            rx, rz = island_radius(th)
            bump = 1.0 + 0.026 * math.sin(th * 9.0 + t * 4.5) * math.sin(t * math.pi)
            x, z = math.cos(th) * rx * rad_sc * bump, math.sin(th) * rz * rad_sc * bump
            y = rim_p[1] + (-0.70 - rim_p[1]) * (math.sin(t * math.pi * 0.5) ** 1.15)
            row.append((x, y, z))
        bowl_grid.append(row)

    def paint_bowl(p: Vec3, n: Vec3) -> RGBA:
        wy = p[1] + 0.04 * math.sin(p[0] * 1.6 + p[2] * 1.2)
        if wy > 0.17:
            base = C_STRATA_OCHRE
        elif wy > -0.05:
            base = C_STRATA_ROSE
        elif wy > -0.32:
            base = C_STRATA_PLUM
        else:
            base = C_STRATA_DEEP
        return shade_cel_gouache(base, n, p)

    for r in range(BOWL_RINGS):
        for s in range(SEGS):
            ns = (s + 1) % SEGS
            a, b, c, d = bowl_grid[r][s], bowl_grid[r][ns], bowl_grid[r + 1][ns], bowl_grid[r + 1][s]
            n = v_norm(v_cross(v_sub(b, a), v_sub(d, a)))
            if r == BOWL_RINGS - 1:
                p_base.add_tri_colored(a, b, d, paint_bowl(a, n), paint_bowl(b, n), paint_bowl(d, n), record_outline=False)
            else:
                p_base.add_tri_colored(a, b, c, paint_bowl(a, n), paint_bowl(b, n), paint_bowl(c, n), record_outline=False)
                p_base.add_tri_colored(a, c, d, paint_bowl(a, n), paint_bowl(c, n), paint_bowl(d, n), record_outline=False)

    # Expressive broken calligraphic rim & strata strokes
    for s0, s1 in [(0, 11), (12, 23), (24, 35), (36, 47), (48, 59), (60, 71)]:
        pts = [(top_grid[TOP_RINGS][s % SEGS][0][0] * 1.007, top_grid[TOP_RINGS][s % SEGS][0][1] + 0.012, top_grid[TOP_RINGS][s % SEGS][0][2] * 1.007) for s in range(s0, s1 + 1)]
        p_base.add_ink_stroke(pts, max_radius=0.022, ink_srgb=INK_INDIGO, wobble_amp=0.012)
    for r_row, ink_c, rad_s, segs_r in [
        (3, INK_UMBER, 0.013, [(2, 16), (20, 34), (38, 54), (58, 70)]),
        (7, INK_PLUM, 0.014, [(6, 22), (28, 44), (50, 66)]),
        (11, INK_INDIGO, 0.012, [(0, 16), (24, 42), (48, 66)]),
    ]:
        for s0, s1 in segs_r:
            pts = [(bowl_grid[r_row][s % SEGS][0] * 1.012, bowl_grid[r_row][s % SEGS][1], bowl_grid[r_row][s % SEGS][2] * 1.012) for s in range(s0, s1 + 1)]
            p_base.add_ink_stroke(pts, max_radius=rad_s, ink_srgb=ink_c, wobble_amp=0.012)
    # Soft painted ground-contact shadows under hero characters & rover (like Glacier's snow shadows)
    for sh_x, sh_z, sh_rx, sh_rz in [(-1.10, 1.04, 0.42, 0.30), (-0.46, 1.16, 0.24, 0.20), (0.86, 1.20, 0.21, 0.19), (1.05, 0.48, 0.14, 0.12)]:
        sh_y, _ = terrain_height(sh_x, sh_z)
        p_base.add_ellipsoid((sh_x, sh_y + 0.008, sh_z), (sh_rx, 0.012, sh_rz), C_CRATER_SHADE, rings=4, segs=16, unlit_boost=0.3, record_outline=False)
    # Crater rim crescents + swirling turquoise ripples around central crystals + rover tire tracks
    for idx_c, (cx, cz, crad, _, _) in enumerate(CRATER_DEFS):
        for a0, a1, rm, ri in [(18, 152, 0.96, 0.013 if idx_c == 0 else 0.010), (195, 325, 0.94, 0.011 if idx_c == 0 else 0.009)]:
            c_pts = []
            for k in range(12):
                a = math.radians(a0 + (a1 - a0) * k / 11.0)
                px, pz = cx + math.cos(a) * crad * rm, cz + math.sin(a) * crad * rm
                py, _ = terrain_height(px, pz)
                c_pts.append((px, py + 0.012, pz))
            p_base.add_ink_stroke(c_pts, max_radius=ri, ink_srgb=INK_TEAL if idx_c == 0 else INK_PLUM, wobble_amp=0.009)
    for a0, a1, rad_r, col_r in [(-35, 115, 0.35, C_CRYSTAL_TIP), (135, 280, 0.43, C_CRYSTAL_MID), (35, 190, 0.53, INK_TEAL), (210, 345, 0.27, C_CRYSTAL_TIP)]:
        r_pts = []
        for k in range(12):
            t = k / 11.0
            a = math.radians(a0 + (a1 - a0) * t)
            sp = rad_r * (0.93 + 0.15 * t)
            px, pz = -0.04 + math.cos(a) * sp, 0.14 + math.sin(a) * sp
            py, _ = terrain_height(px, pz)
            r_pts.append((px, py + 0.015, pz))
        p_base.add_ink_stroke(r_pts, max_radius=0.0095, ink_srgb=col_r, wobble_amp=0.008)
    for tr_off in (-0.17, 0.17):
        tr_pts = []
        for k in range(10):
            t = k / 9.0
            px, pz = -1.34 - t * 0.68 + math.sin(t * 2.2) * 0.08, 0.86 - t * 0.42 + tr_off
            py, _ = terrain_height(px, pz)
            tr_pts.append((px, py + 0.010, pz))
        p_base.add_ink_stroke(tr_pts, max_radius=0.0085, ink_srgb=INK_PLUM, wobble_amp=0.005)

    # ------------------------------------------------------------------
    # 02 · Crater highlands (stepped rock ledges, twin staircases & faceted boulders)
    # ------------------------------------------------------------------
    p_rocks = scene.part("02 · Crater highlands")
    # Carved stone stairs up to Observatory (5 steps + low stone side-kerbs!)
    for i in range(5):
        sx, sz, sy = -0.72 + i * 0.105, -0.24 + i * 0.095, 0.60 - i * 0.052
        p_rocks.add_box((sx, sy, sz), (0.36, 0.055, 0.13), C_SAND_WARM, ry=-0.68)
        p_rocks.add_box((sx, sy + 0.028, sz), (0.37, 0.012, 0.016), INK_PLUM, ry=-0.68)
    # Carved stone stairs up to Rocket launch pad (5 steps)
    for i in range(5):
        sx, sz, sy = 0.86 - i * 0.09, -0.10 + i * 0.09, 0.56 - i * 0.046
        p_rocks.add_box((sx, sy, sz), (0.34, 0.052, 0.12), C_SAND_WARM, ry=0.72)
        p_rocks.add_box((sx, sy + 0.026, sz), (0.35, 0.012, 0.015), INK_PLUM, ry=0.72)
    # Clustered sculpted boulders + pebbles
    boulders = [
        (-2.14, 0.45, 0.28, 0.23, 0.16, 0.19, C_LILAC_DUST),
        (-1.88, 0.43, 0.50, 0.14, 0.10, 0.13, C_SAND_WARM),
        (-1.68, 0.41, 0.38, 0.09, 0.07, 0.09, C_STRATA_PLUM),
        (2.10, 0.44, 0.24, 0.21, 0.15, 0.18, C_LILAC_DUST),
        (1.92, 0.42, 0.46, 0.12, 0.09, 0.11, C_SAND_WARM),
        (0.56, 0.44, -0.34, 0.17, 0.12, 0.15, C_SAND_WARM),
        (0.72, 0.42, -0.22, 0.10, 0.08, 0.10, C_LILAC_DUST),
        (-0.78, 0.41, 1.48, 0.15, 0.10, 0.13, C_LILAC_DUST),
        (-0.58, 0.40, 1.56, 0.09, 0.06, 0.08, C_SAND_WARM),
        (1.48, 0.42, 1.18, 0.16, 0.11, 0.14, C_LILAC_DUST),
        (1.70, 0.41, 1.06, 0.10, 0.07, 0.09, C_SAND_WARM),
    ]
    p_rocks.begin_outline()
    for bx, by, bz, sx, sy, sz, col in boulders:
        p_rocks.add_ellipsoid((bx, by, bz), (sx, sy, sz), col, rings=9, segs=14, jitter=0.14)
    p_rocks.end_outline(thickness=0.012, ink_srgb=INK_PLUM)

    # ------------------------------------------------------------------
    # 03 · Crater glow pools (11 glowing crystal spires + lagoon)
    # ------------------------------------------------------------------
    p_crystals = scene.part("03 · Crater glow pools")
    crystal_specs = [
        (-0.04, 0.49, 0.14, 0.15, 0.64, 0.04, -0.05),
        (-0.23, 0.42, 0.20, 0.11, 0.46, 0.18, 0.28),
        (0.16, 0.41, 0.22, 0.105, 0.44, 0.22, -0.26),
        (-0.15, 0.37, -0.03, 0.095, 0.38, -0.24, 0.18),
        (0.15, 0.36, -0.01, 0.085, 0.36, -0.20, -0.24),
        (-0.02, 0.33, 0.33, 0.08, 0.28, 0.34, 0.04),
        (0.27, 0.32, 0.10, 0.075, 0.26, 0.05, -0.38),
        (-0.29, 0.31, 0.06, 0.068, 0.23, -0.08, 0.42),
        (0.05, 0.30, -0.14, 0.065, 0.22, -0.36, -0.06),
        (-0.12, 0.29, 0.30, 0.06, 0.19, 0.30, 0.25),
        (0.21, 0.29, 0.28, 0.06, 0.18, 0.32, -0.30),
    ]
    p_crystals.begin_outline()
    for cx, cy, cz, rad, h, rx, rz in crystal_specs:
        prof = [(-h * 0.5, rad * 0.88, C_CRYSTAL_DEEP), (h * 0.24, rad * 0.96, C_CRYSTAL_MID), (h * 0.5, 0.001, C_CRYSTAL_TIP)]
        p_crystals.add_lathe((cx, cy, cz), prof, segs=6, rx=rx, rz=rz, unlit_boost=0.62)
    p_crystals.end_outline(thickness=0.010, ink_srgb=INK_TEAL)
    p_crystals.add_ellipsoid((-0.04, 0.26, 0.14), (0.50, 0.06, 0.50), C_CRYSTAL_MID, rings=8, segs=22, unlit_boost=0.88, alpha=0.38, stream="blend")

    # ------------------------------------------------------------------
    # 04 · Lunar observatory dome (high-detail greenhouse + mullions + lush tree)
    # ------------------------------------------------------------------
    p_dome = scene.part("04 · Lunar observatory dome")
    dx, dy, dz = -1.24, 0.59, -0.68
    p_dome.begin_outline()
    hab_prof = [
        (0.00, 0.80, C_CORAL_DARK), (0.07, 0.79, C_CORAL), (0.10, 0.74, C_CREAM),
        (0.32, 0.735, C_CREAM), (0.35, 0.75, C_SAND_WARM), (0.58, 0.73, C_CREAM),
        (0.61, 0.79, C_CORAL), (0.70, 0.79, C_CORAL), (0.73, 0.72, C_CREAM),
    ]
    p_dome.add_lathe((dx, dy, dz), hab_prof, segs=32)
    # Vertical architectural wall pilasters (12 around habitat)
    for k in range(12):
        a = 2.0 * math.pi * k / 12.0
        p_dome.add_box((dx + math.cos(a) * 0.74, dy + 0.35, dz + math.sin(a) * 0.74), (0.04, 0.50, 0.04), C_SAND_WARM, ry=-a, record_outline=False)
    # Arched airlock vestibule + recessed door + handle + porch lamp
    ax_e, az_e = dx + 0.54, dz + 0.40
    p_dome.add_box((ax_e, dy + 0.27, az_e), (0.40, 0.50, 0.38), C_CREAM, ry=-0.62)
    p_dome.add_box((ax_e, dy + 0.53, az_e), (0.44, 0.08, 0.42), C_CORAL, ry=-0.62)
    p_dome.add_box((ax_e + 0.14, dy + 0.25, az_e + 0.11), (0.07, 0.38, 0.26), INK_INDIGO, ry=-0.62, record_outline=False)
    p_dome.add_box((ax_e + 0.155, dy + 0.25, az_e + 0.12), (0.06, 0.34, 0.22), C_LILAC_DUST, ry=-0.62, record_outline=False)
    p_dome.add_ellipsoid((ax_e + 0.185, dy + 0.32, az_e + 0.14), (0.035, 0.065, 0.055), C_WARM_LAMP, rings=6, segs=12, unlit_boost=0.88, record_outline=False)
    p_dome.add_ellipsoid((ax_e + 0.19, dy + 0.47, az_e + 0.14), (0.04, 0.03, 0.04), C_WARM_LAMP, rings=6, segs=10, unlit_boost=0.9, record_outline=False)

    # 4 recessed brass-rimmed porthole windows with indigo cross-mullions
    for ang_deg in (18, 92, 152, 225):
        ang = math.radians(ang_deg)
        wx, wz = dx + math.cos(ang) * 0.73, dz + math.sin(ang) * 0.73
        ry_w = -ang + math.pi * 0.5
        p_dome.add_torus((wx, dy + 0.35, wz), 0.13, 0.032, C_GOLD, major_segs=18, minor_segs=6, rx=math.pi * 0.5, ry=ry_w)
        p_dome.add_torus((wx, dy + 0.35, wz), 0.155, 0.012, INK_INDIGO, major_segs=18, minor_segs=6, rx=math.pi * 0.5, ry=ry_w)
        p_dome.add_ellipsoid((wx, dy + 0.35, wz), (0.105, 0.105, 0.04), C_WARM_LAMP, rings=6, segs=14, ry=ry_w, unlit_boost=0.90, record_outline=False)
        # Cross window muntins (real 3D ink bars!)
        p_dome.add_box((wx + math.cos(ang) * 0.02, dy + 0.35, wz + math.sin(ang) * 0.02), (0.20, 0.018, 0.018), INK_INDIGO, ry=ry_w, record_outline=False)
        p_dome.add_box((wx + math.cos(ang) * 0.02, dy + 0.35, wz + math.sin(ang) * 0.02), (0.018, 0.20, 0.018), INK_INDIGO, ry=ry_w, record_outline=False)

    # Rich interior botanical greenhouse: wooden planter beds, gnarled tree trunk, 12 foliage puffs & coral berries!
    p_dome.add_lathe((dx, dy + 0.70, dz), [(0.0, 0.62, C_WOOD_DARK), (0.09, 0.62, C_MINT_DARK)], segs=24, record_outline=False)
    for px_o, pz_o in [(-0.28, 0.22), (0.26, 0.22), (0.24, -0.24)]:
        p_dome.add_box((dx + px_o, dy + 0.80, dz + pz_o), (0.22, 0.10, 0.18), C_WOOD, record_outline=False)
        p_dome.add_ellipsoid((dx + px_o, dy + 0.87, dz + pz_o), (0.10, 0.06, 0.09), C_MINT_LIGHT, rings=6, segs=10, record_outline=False)
    # Sculpted tree trunk + 3 limbs
    p_dome.add_lathe((dx - 0.04, dy + 0.77, dz), [(0.0, 0.085, C_WOOD_DARK), (0.20, 0.058, C_WOOD), (0.38, 0.042, C_WOOD)], segs=12, record_outline=False)
    p_dome.add_strut((dx - 0.04, dy + 0.98, dz), (dx - 0.24, dy + 1.12, dz + 0.10), 0.028, C_WOOD)
    p_dome.add_strut((dx - 0.04, dy + 1.00, dz), (dx + 0.20, dy + 1.14, dz - 0.08), 0.028, C_WOOD)
    for tx_o, ty_o, tz_o, rx_c, ry_c, rz_c, col_c in [
        (-0.04, 1.22, 0.00, 0.26, 0.19, 0.24, C_MINT_LIGHT),
        (-0.24, 1.12, 0.12, 0.20, 0.15, 0.19, C_MINT),
        (0.20, 1.13, -0.08, 0.21, 0.16, 0.20, C_MINT),
        (0.08, 1.02, 0.24, 0.17, 0.13, 0.16, C_MINT_DARK),
        (-0.22, 0.98, -0.18, 0.16, 0.12, 0.16, C_MINT_DARK),
        (0.02, 1.16, -0.22, 0.16, 0.13, 0.16, C_MINT),
        (-0.08, 1.05, 0.20, 0.15, 0.12, 0.15, C_MINT_LIGHT),
    ]:
        p_dome.add_ellipsoid((dx + tx_o, dy + ty_o, dz + tz_o), (rx_c, ry_c, rz_c), col_c, rings=8, segs=12, jitter=0.12, record_outline=False)
    for fx_b, fy_b, fz_b in [(-0.18, 1.16, 0.22), (0.16, 1.18, 0.08), (-0.02, 1.28, 0.16), (0.12, 1.04, 0.30)]:
        p_dome.add_ellipsoid((dx + fx_b, dy + fy_b, dz + fz_b), (0.032, 0.032, 0.032), C_CORAL, rings=5, segs=8, unlit_boost=0.3, record_outline=False)

    # Lantern cupola finial
    p_dome.add_lathe((dx, dy + 1.38, dz), [(0.0, 0.16, C_CORAL), (0.08, 0.11, C_GOLD), (0.20, 0.08, C_WARM_LAMP), (0.25, 0.12, C_CORAL), (0.34, 0.01, C_CORAL_DARK)], segs=16)
    p_dome.end_outline(thickness=0.014, ink_srgb=INK_INDIGO)

    # Geodesic glass dome (BLEND) + 8 meridian ribs + 2 latitude rings (crisp indigo architecture!)
    dome_prof = [(0.70 + 0.69 * math.sin(math.pi * 0.5 * k / 12.0), 0.70 * math.cos(math.pi * 0.5 * k / 12.0), C_CRYSTAL_TIP) for k in range(13)]
    p_dome.add_lathe((dx, dy, dz), dome_prof, segs=30, cap_bottom=False, cap_top=False, unlit_boost=0.38, alpha=0.30, stream="blend", record_outline=False)
    for k in range(4):
        p_dome.add_torus((dx, dy + 0.70, dz), 0.708, 0.013, INK_INDIGO, major_segs=32, minor_segs=6, rx=math.pi * 0.5, ry=k * math.pi * 0.25)
    for lat_deg in (28, 56):
        lr = math.radians(lat_deg)
        p_dome.add_torus((dx, dy + 0.70 + 0.69 * math.sin(lr), dz), 0.708 * math.cos(lr), 0.011, INK_INDIGO, major_segs=30, minor_segs=6)

    # ------------------------------------------------------------------
    # 05 · Retro moon rocket (high-res ogive rocket + catwalk launch pad + lattice gantry)
    # ------------------------------------------------------------------
    p_rocket = scene.part("05 · Retro moon rocket")
    rx, ry, rz = 1.42, 0.54, -0.58
    # Launch deck + 16 handrail posts + double handrails + 4-post cross-braced lattice gantry!
    pad_prof = [(0.00, 0.68, C_STRATA_PLUM), (0.11, 0.68, C_SAND_WARM), (0.14, 0.70, C_CORAL), (0.17, 0.67, C_CREAM)]
    p_rocket.add_lathe((rx, ry, rz), pad_prof, segs=32, record_outline=False)
    p_rocket.add_torus((rx, ry + 0.36, rz), 0.65, 0.014, INK_INDIGO, major_segs=32, minor_segs=6)
    p_rocket.add_torus((rx, ry + 0.26, rz), 0.65, 0.010, C_STEEL, major_segs=32, minor_segs=6)
    for k in range(16):
        a = 2.0 * math.pi * k / 16.0
        px_p, pz_p = rx + math.cos(a) * 0.65, rz + math.sin(a) * 0.65
        p_rocket.add_strut((px_p, ry + 0.16, pz_p), (px_p, ry + 0.36, pz_p), 0.013, INK_INDIGO)
    # Detailed 4-post lattice gantry tower with X-bracing & boarding bridge
    gx, gz = rx + 0.50, rz - 0.14
    g_corners = [(gx - 0.09, gz - 0.09), (gx + 0.09, gz - 0.09), (gx + 0.09, gz + 0.09), (gx - 0.09, gz + 0.09)]
    for cx_g, cz_g in g_corners:
        p_rocket.add_strut((cx_g, ry + 0.15, cz_g), (cx_g, ry + 1.24, cz_g), 0.016, C_CORAL_DARK)
    levels = [0.20, 0.46, 0.72, 0.98, 1.22]
    for li in range(len(levels) - 1):
        y0_g, y1_g = ry + levels[li], ry + levels[li + 1]
        for ci in range(4):
            c0, c1 = g_corners[ci], g_corners[(ci + 1) % 4]
            p_rocket.add_strut((c0[0], y0_g, c0[1]), (c1[0], y0_g, c1[1]), 0.012, C_CORAL)
            p_rocket.add_strut((c0[0], y0_g, c0[1]), (c1[0], y1_g, c1[1]), 0.009, INK_INDIGO)
    p_rocket.add_box((gx, ry + 1.23, gz), (0.24, 0.035, 0.24), C_CORAL, record_outline=False)
    p_rocket.add_box((gx - 0.16, ry + 1.06, gz + 0.04), (0.28, 0.04, 0.14), C_GOLD, record_outline=False)
    p_rocket.add_ellipsoid((gx, ry + 1.30, gz), (0.04, 0.04, 0.04), C_WARM_LAMP, rings=6, segs=10, unlit_boost=0.9, record_outline=False)

    # High-res 18-ring smooth ogive retro rocket fuselage (outlined cleanly!)
    p_rocket.begin_outline()
    rocket_prof = [
        (0.18, 0.15, C_TIRE), (0.26, 0.13, C_TIRE), (0.33, 0.11, C_STEEL),
        (0.37, 0.25, C_CORAL), (0.48, 0.32, C_CREAM), (0.64, 0.37, C_CREAM),
        (0.80, 0.39, C_CREAM), (0.83, 0.395, C_GOLD), (0.86, 0.39, C_CORAL),
        (1.06, 0.37, C_CORAL), (1.09, 0.375, C_GOLD), (1.12, 0.36, C_CREAM),
        (1.36, 0.31, C_CREAM), (1.40, 0.30, C_CORAL), (1.56, 0.23, C_CORAL),
        (1.72, 0.13, C_CORAL), (1.84, 0.04, C_CORAL_DARK), (1.88, 0.022, C_GOLD), (2.10, 0.012, C_GOLD),
    ]
    p_rocket.add_lathe((rx, ry, rz), rocket_prof, segs=36)
    p_rocket.add_ellipsoid((rx, ry + 2.13, rz), (0.052, 0.052, 0.052), C_CORAL, rings=8, segs=12)
    # Recessed brass porthole + rivets + crescent glass reflection
    p_rocket.add_torus((rx - 0.08, ry + 1.22, rz + 0.33), 0.13, 0.032, C_GOLD, major_segs=20, minor_segs=8, rx=math.pi * 0.5, ry=0.25)
    p_rocket.add_torus((rx - 0.08, ry + 1.22, rz + 0.33), 0.155, 0.012, INK_INDIGO, major_segs=20, minor_segs=6, rx=math.pi * 0.5, ry=0.25)
    p_rocket.add_ellipsoid((rx - 0.08, ry + 1.22, rz + 0.315), (0.105, 0.105, 0.045), C_VISOR, rings=8, segs=14, ry=0.25)
    p_rocket.add_ellipsoid((rx - 0.04, ry + 1.26, rz + 0.355), (0.040, 0.022, 0.015), C_CRYSTAL_TIP, rings=5, segs=8, ry=0.25, unlit_boost=0.9, record_outline=False)
    # 3 sculpted swept stabilizer fins + shock pods
    for i in range(3):
        ang = math.radians(32 + i * 120)
        ca, sa = math.cos(ang), math.sin(ang)
        p_rocket.add_box((rx + ca * 0.36, ry + 0.56, rz + sa * 0.36), (0.25, 0.36, 0.062), C_CORAL, ry=-ang, rz=0.34)
        p_rocket.add_box((rx + ca * 0.46, ry + 0.33, rz + sa * 0.46), (0.17, 0.29, 0.062), C_CORAL_DARK, ry=-ang, rz=0.05)
        p_rocket.add_ellipsoid((rx + ca * 0.49, ry + 0.22, rz + sa * 0.49), (0.068, 0.095, 0.068), C_CREAM, rings=8, segs=12)
    p_rocket.end_outline(thickness=0.014, ink_srgb=INK_INDIGO)

    # ------------------------------------------------------------------
    # 06a · Radar mast & 06 · Rotating radar dish (clean cream dish + tripod + signal arcs)
    # ------------------------------------------------------------------
    p_radar_base = scene.part("06a · Radar mast")
    p_radar_base.add_lathe((-0.10, 0.58, -1.25), [(0.0, 0.24, C_STRATA_PLUM), (0.16, 0.18, C_SAND_WARM), (0.24, 0.15, C_CORAL)], segs=18)
    p_radar_base.add_lathe((-0.10, 0.80, -1.25), [(0.0, 0.08, C_STEEL), (0.35, 0.055, C_CREAM)], segs=14)

    p_radar = scene.part("06 · Rotating radar dish")
    rc = (-0.10, 1.18, -1.25)
    p_radar.add_ellipsoid(rc, (0.095, 0.095, 0.095), C_CORAL, rings=8, segs=14)
    dish_prof = [(0.15 * (k / 9.0) ** 2, 0.43 * (k / 9.0), C_CREAM if k > 2 else C_LILAC_DUST) for k in range(10)]
    p_radar.add_lathe(v_add(rc, (0.0, 0.08, 0.04)), dish_prof, segs=28, cap_bottom=False, cap_top=False, rx=1.08, ry=0.18)
    p_radar.add_torus(v_add(rc, (0.03, 0.18, 0.15)), 0.43, 0.022, C_CORAL, major_segs=30, minor_segs=8, rx=1.08, ry=0.18)
    p_radar.add_torus(v_add(rc, (0.03, 0.18, 0.15)), 0.45, 0.013, INK_INDIGO, major_segs=30, minor_segs=6, rx=1.08, ry=0.18)
    # 3-strut feed tripod + glowing receiver orb
    tip_r = v_add(rc, (0.09, 0.36, 0.43))
    for k in range(3):
        a = 2.0 * math.pi * k / 3.0
        base_r = v_add(rc, rot_y(rot_x((0.32 * math.cos(a), 0.10, 0.32 * math.sin(a)), 1.08), 0.18))
        p_radar.add_strut(v_add(base_r, (0.02, 0.12, 0.08)), tip_r, 0.011, INK_INDIGO)
    p_radar.add_ellipsoid(tip_r, (0.056, 0.056, 0.056), C_WARM_LAMP, rings=8, segs=12, unlit_boost=0.85)
    for w_i, (r_w, d_w) in enumerate([(0.14, 0.56), (0.23, 0.69)]):
        w_pts = [v_add(rc, rot_y((r_w * math.sin(math.radians(-52 + 104 * k / 10.0)), r_w * math.cos(math.radians(-52 + 104 * k / 10.0)) * 0.72 + 0.34 + w_i * 0.12, d_w), 0.18)) for k in range(11)]
        p_radar.add_ink_stroke(w_pts, max_radius=0.011, ink_srgb=C_WARM_LAMP, wobble_amp=0.004)

    # ------------------------------------------------------------------
    # 07 · Solar wings (framed cobalt arrays with individual cell tiles & grid mullions)
    # ------------------------------------------------------------------
    p_solar = scene.part("07 · Solar wings")
    for sx, sz, syaw in [(-2.06, -0.14, 0.42), (-0.42, -0.82, -0.38)]:
        gy, _ = terrain_height(sx, sz)
        p_solar.add_lathe((sx, gy, sz), [(0.0, 0.07, C_STEEL), (0.08, 0.055, C_CORAL), (0.36, 0.04, C_STEEL)], segs=10)
        p_solar.add_box((sx, gy + 0.39, sz), (0.60, 0.042, 0.39), INK_INDIGO, rx=0.52, ry=syaw)
        p_solar.add_box((sx, gy + 0.40, sz), (0.56, 0.036, 0.35), C_CREAM, rx=0.52, ry=syaw)
        for ix in (-0.18, 0.0, 0.18):
            for iz in (-0.08, 0.08):
                ox, oy, oz = rot_y(rot_x((ix, 0.022, iz), 0.52), syaw)
                p_solar.add_box((sx + ox, gy + 0.40 + oy, sz + oz), (0.15, 0.015, 0.13), C_SOLAR_CYAN if (ix == 0.0) else C_SOLAR_BLUE, rx=0.52, ry=syaw, unlit_boost=0.22)

    # ------------------------------------------------------------------
    # 08 · Lunar rover (detailed yellow moon buggy with cockpit, fenders & treaded tires!)
    # ------------------------------------------------------------------
    p_rover = scene.part("08 · Lunar rover")
    vx, vz = -1.10, 1.04
    vy, _ = terrain_height(vx, vz)
    vyaw = 0.46
    p_rover.begin_outline()
    # Lower chassis, fender arches & orange hood
    p_rover.add_box((vx, vy + 0.19, vz), (0.62, 0.15, 0.38), C_BUGGY_YELLOW, ry=vyaw)
    p_rover.add_box(v_add((vx, vy + 0.27, vz), rot_y((0.15, 0.0, 0.0), vyaw)), (0.28, 0.08, 0.34), C_BUGGY_ORANGE, ry=vyaw)
    # Open cockpit seats + steering wheel + framed angled windshield
    p_rover.add_box(v_add((vx, vy + 0.29, vz), rot_y((-0.08, 0.0, 0.0), vyaw)), (0.14, 0.15, 0.30), C_WOOD, ry=vyaw)
    p_rover.add_box(v_add((vx, vy + 0.37, vz), rot_y((0.08, 0.0, 0.0), vyaw)), (0.04, 0.17, 0.32), INK_INDIGO, rz=-0.34, ry=vyaw)
    p_rover.add_box(v_add((vx, vy + 0.37, vz), rot_y((0.085, 0.0, 0.0), vyaw)), (0.025, 0.13, 0.27), C_CRYSTAL_TIP, rz=-0.34, ry=vyaw, unlit_boost=0.6)
    # Rear cargo box + whip antenna + twin glowing headlights
    p_rover.add_box(v_add((vx, vy + 0.30, vz), rot_y((-0.24, 0.0, 0.0), vyaw)), (0.15, 0.14, 0.28), C_CORAL, ry=vyaw)
    for hz in (-0.12, 0.12):
        hp = v_add((vx, vy + 0.21, vz), rot_y((0.32, 0.0, hz), vyaw))
        p_rover.add_ellipsoid(hp, (0.036, 0.040, 0.040), C_WARM_LAMP, rings=6, segs=10, unlit_boost=0.9)
    ap = v_add((vx, vy + 0.38, vz), rot_y((-0.26, 0.0, -0.10), vyaw))
    p_rover.add_strut(ap, v_add(ap, (0.0, 0.28, 0.0)), 0.011, INK_INDIGO)
    p_rover.add_ellipsoid(v_add(ap, (0.0, 0.29, 0.0)), (0.034, 0.034, 0.034), C_CORAL, rings=6, segs=10)
    # 4 chunky treaded wheels with real 3D lugs & gold hubcaps!
    for wx_l in (-0.23, 0.23):
        for wz_l in (-0.22, 0.22):
            wp = v_add((vx, vy + 0.12, vz), rot_y((wx_l, 0.0, wz_l), vyaw))
            p_rover.add_lathe(wp, [(-0.055, 0.125, C_TIRE), (0.055, 0.125, C_TIRE)], segs=18, rx=math.pi * 0.5, ry=vyaw)
            p_rover.add_lathe(wp, [(-0.062, 0.058, C_GOLD), (0.062, 0.058, C_GOLD)], segs=12, rx=math.pi * 0.5, ry=vyaw)
            for lug_i in range(8):
                la = 2.0 * math.pi * lug_i / 8.0
                lp = v_add(wp, rot_y((0.125 * math.cos(la), 0.125 * math.sin(la), 0.0), vyaw))
                p_rover.add_box(lp, (0.025, 0.025, 0.10), INK_INDIGO, rz=la, ry=vyaw, record_outline=False)
    p_rover.end_outline(thickness=0.013, ink_srgb=INK_INDIGO)

    # ------------------------------------------------------------------
    # 09 · Observatory halo
    # ------------------------------------------------------------------
    p_halo = scene.part("09 · Observatory halo")
    p_halo.add_ellipsoid((dx, dy + 1.56, dz), (0.31, 0.31, 0.31), C_WARM_LAMP, rings=10, segs=18, unlit_boost=0.95, alpha=0.25, stream="blend")

    # ------------------------------------------------------------------
    # 10 · Little astronaut (high-res sculpted hero character!)
    # ------------------------------------------------------------------
    p_astro = scene.part("10 · Little astronaut")
    ax, az = -0.46, 1.16
    ay, _ = terrain_height(ax, az)
    p_astro.begin_outline()
    for sx_a in (-0.088, 0.088):
        p_astro.add_ellipsoid((ax + sx_a, ay + 0.06, az + 0.02), (0.076, 0.062, 0.10), C_CORAL, rings=10, segs=16)
        p_astro.add_torus((ax + sx_a, ay + 0.03, az + 0.02), 0.068, 0.016, INK_INDIGO, major_segs=14, minor_segs=6)
        p_astro.add_lathe((ax + sx_a, ay + 0.08, az), [(0.0, 0.064, C_CREAM), (0.10, 0.066, C_CORAL), (0.19, 0.060, C_CREAM)], segs=16)
    p_astro.add_ellipsoid((ax, ay + 0.39, az), (0.18, 0.19, 0.155), C_CREAM, rings=14, segs=22)
    p_astro.add_torus((ax, ay + 0.30, az), 0.16, 0.030, C_CORAL, major_segs=20, minor_segs=8)
    # Chest control pack with colorful indicator buttons
    p_astro.add_box((ax, ay + 0.43, az + 0.14), (0.13, 0.095, 0.05), C_SAND_WARM)
    for bx_i, col_b in [(-0.035, C_CORAL), (0.0, C_MINT), (0.035, C_GOLD)]:
        p_astro.add_ellipsoid((ax + bx_i, ay + 0.435, az + 0.168), (0.014, 0.014, 0.010), col_b, rings=5, segs=8, unlit_boost=0.5, record_outline=False)
    # Twin-tank life-support backpack
    p_astro.add_box((ax, ay + 0.41, az - 0.15), (0.22, 0.24, 0.11), C_LILAC_DUST)
    for tx_b in (-0.065, 0.065):
        p_astro.add_lathe((ax + tx_b, ay + 0.31, az - 0.20), [(0.0, 0.045, C_GOLD), (0.20, 0.045, C_CREAM), (0.23, 0.02, C_CORAL)], segs=12)
    # Arms (right waving!)
    p_astro.add_lathe((ax - 0.185, ay + 0.42, az + 0.01), [(0.0, 0.058, C_CREAM), (-0.18, 0.048, C_CREAM)], segs=14, rz=-0.38)
    p_astro.add_ellipsoid((ax - 0.255, ay + 0.27, az + 0.01), (0.054, 0.054, 0.054), C_CORAL, rings=8, segs=12)
    p_astro.add_lathe((ax + 0.175, ay + 0.44, az + 0.02), [(0.0, 0.058, C_CREAM), (0.20, 0.048, C_CREAM)], segs=14, rz=-0.52)
    p_astro.add_ellipsoid((ax + 0.275, ay + 0.62, az + 0.03), (0.056, 0.056, 0.056), C_CORAL, rings=8, segs=12)
    # Oversized round helmet + gold neck collar + deep visor + curved highlight
    p_astro.add_torus((ax, ay + 0.54, az), 0.14, 0.026, C_GOLD, major_segs=18, minor_segs=6)
    p_astro.add_ellipsoid((ax, ay + 0.70, az), (0.225, 0.215, 0.215), C_CREAM, rings=16, segs=24)
    p_astro.add_ellipsoid((ax, ay + 0.70, az + 0.12), (0.162, 0.130, 0.110), C_VISOR, rings=12, segs=18)
    p_astro.add_ellipsoid((ax + 0.058, ay + 0.75, az + 0.218), (0.044, 0.024, 0.018), C_CRYSTAL_TIP, rings=6, segs=10, unlit_boost=0.92, record_outline=False)
    p_astro.add_ellipsoid((ax + 0.012, ay + 0.71, az + 0.225), (0.016, 0.016, 0.012), C_WHITE, rings=5, segs=8, unlit_boost=0.95, record_outline=False)
    p_astro.end_outline(thickness=0.013, ink_srgb=INK_INDIGO)

    # ------------------------------------------------------------------
    # 11 · Moon rabbit (high-res adorable bunny with knitted scarf & expressive face!)
    # ------------------------------------------------------------------
    p_rabbit = scene.part("11 · Moon rabbit")
    bx, bz = 0.86, 1.20
    by, _ = terrain_height(bx, bz)
    p_rabbit.begin_outline()
    p_rabbit.add_ellipsoid((bx, by + 0.155, bz), (0.15, 0.155, 0.165), C_WHITE, rings=14, segs=20)
    # Tiny paws & fluffy multi-puff tail
    for px_p in (-0.07, 0.07):
        p_rabbit.add_ellipsoid((bx + px_p, by + 0.04, bz + 0.08), (0.045, 0.032, 0.062), C_WHITE, rings=7, segs=10)
        p_rabbit.add_ellipsoid((bx + px_p * 1.15, by + 0.17, bz + 0.12), (0.038, 0.035, 0.042), C_WHITE, rings=7, segs=10)
    p_rabbit.add_ellipsoid((bx + 0.03, by + 0.11, bz - 0.16), (0.068, 0.068, 0.068), C_WHITE, rings=8, segs=12)
    # Knitted mint scarf + 2 curved flowing scarf tails
    p_rabbit.add_torus((bx, by + 0.265, bz + 0.02), 0.115, 0.038, C_MINT, major_segs=20, minor_segs=8)
    p_rabbit.add_box((bx + 0.15, by + 0.245, bz - 0.02), (0.16, 0.056, 0.038), C_MINT, rz=-0.30, ry=0.25)
    p_rabbit.add_box((bx + 0.13, by + 0.215, bz + 0.03), (0.12, 0.046, 0.032), C_MINT_LIGHT, rz=-0.52, ry=0.10)
    # Expressive round head + rosy blush + glossy eyes with white catchlights + cute nose
    p_rabbit.add_ellipsoid((bx, by + 0.37, bz + 0.03), (0.142, 0.132, 0.132), C_WHITE, rings=14, segs=20)
    for ex_o in (-0.052, 0.052):
        p_rabbit.add_ellipsoid((bx + ex_o, by + 0.39, bz + 0.148), (0.020, 0.025, 0.015), INK_INDIGO, rings=6, segs=10, record_outline=False)
        p_rabbit.add_ellipsoid((bx + ex_o + 0.006, by + 0.398, bz + 0.160), (0.007, 0.008, 0.006), C_WHITE, rings=5, segs=8, unlit_boost=0.95, record_outline=False)
    for cx_b in (-0.082, 0.082):
        p_rabbit.add_ellipsoid((bx + cx_b, by + 0.34, bz + 0.136), (0.034, 0.022, 0.018), C_BLUSH, rings=6, segs=10, unlit_boost=0.35, record_outline=False)
    p_rabbit.add_ellipsoid((bx, by + 0.365, bz + 0.158), (0.016, 0.012, 0.012), C_BLUSH, rings=5, segs=8, record_outline=False)
    # Long expressive bunny ears
    p_rabbit.add_ellipsoid((bx - 0.068, by + 0.58, bz + 0.01), (0.044, 0.155, 0.034), C_WHITE, rings=10, segs=14, rz=0.17)
    p_rabbit.add_ellipsoid((bx + 0.068, by + 0.57, bz + 0.01), (0.044, 0.155, 0.034), C_WHITE, rings=10, segs=14, rz=-0.24)
    p_rabbit.add_ellipsoid((bx - 0.068, by + 0.57, bz + 0.038), (0.021, 0.10, 0.012), C_BLUSH, rings=6, segs=10, rz=0.17, unlit_boost=0.25, record_outline=False)
    p_rabbit.add_ellipsoid((bx + 0.068, by + 0.56, bz + 0.038), (0.021, 0.10, 0.012), C_BLUSH, rings=6, segs=10, rz=-0.24, unlit_boost=0.25, record_outline=False)
    p_rabbit.end_outline(thickness=0.012, ink_srgb=INK_INDIGO)

    # ------------------------------------------------------------------
    # 12 · Expedition flag
    # ------------------------------------------------------------------
    p_flag = scene.part("12 · Expedition flag")
    fx, fz = 1.05, 0.48
    fy, _ = terrain_height(fx, fz)
    p_flag.add_lathe((fx, fy, fz), [(0.0, 0.06, C_STEEL), (0.05, 0.03, C_CORAL), (0.94, 0.018, C_CREAM)], segs=10)
    p_flag.add_ellipsoid((fx, fy + 0.96, fz), (0.046, 0.046, 0.046), C_GOLD, rings=8, segs=12)
    flag_y = fy + 0.79
    top_f, bot_f = [], []
    for i in range(10):
        t0, t1 = i / 10.0, (i + 1) / 10.0
        x0, x1 = fx + t0 * 0.48, fx + t1 * 0.48
        z0, z1 = fz + math.sin(t0 * math.pi * 1.8) * 0.058, fz + math.sin(t1 * math.pi * 1.8) * 0.058
        h0, h1 = 0.25 * (1.0 - t0 * 0.16), 0.25 * (1.0 - t1 * 0.16)
        col_f = C_CORAL if i < 7 else C_BUGGY_ORANGE
        p_flag.add_quad((x0, flag_y - h0 * 0.5, z0), (x1, flag_y - h1 * 0.5, z1), (x1, flag_y + h1 * 0.5, z1), (x0, flag_y + h0 * 0.5, z0), col_f)
        top_f.append((x0, flag_y + h0 * 0.5, z0))
        bot_f.append((x0, flag_y - h0 * 0.5, z0))
    p_flag.add_ink_stroke(top_f, max_radius=0.009, ink_srgb=INK_INDIGO, wobble_amp=0.004)
    p_flag.add_ink_stroke(bot_f, max_radius=0.009, ink_srgb=INK_INDIGO, wobble_amp=0.004)

    # ------------------------------------------------------------------
    # 13 · Floating mini Earth (crisp cel-painted continents + golden ring & orbit beads!)
    # ------------------------------------------------------------------
    p_earth = scene.part("13 · Floating mini Earth")
    ex, ey, ez = 0.12, 2.52, -1.25

    def paint_earth(p: Vec3, n: Vec3) -> RGBA:
        ux, uy, uz = (p[0] - ex) / 0.48, (p[1] - ey) / 0.48, (p[2] - ez) / 0.48
        cont = fbm3(ux * 1.8 + 0.5, uy * 1.9 - 0.3, uz * 1.8 + 0.8)
        cloud = fbm3(ux * 2.9 - 1.1, uy * 4.5 + 0.4, uz * 2.9)
        if abs(uy) > 0.80 or cloud > 0.40:
            base = C_WHITE
        elif cont > 0.14:
            base = C_MINT_LIGHT if cont > 0.36 else C_MINT
        else:
            base = C_OCEAN_TEAL if uy > -0.15 else C_OCEAN_DEEP
        return shade_cel_gouache(base, n, p, unlit_boost=0.25)

    p_earth.begin_outline()
    p_earth.add_ellipsoid((ex, ey, ez), (0.48, 0.48, 0.48), C_OCEAN_TEAL, rings=24, segs=36, color_fn=paint_earth)
    p_earth.end_outline(thickness=0.014, ink_srgb=INK_TEAL)
    p_earth.add_ellipsoid((ex, ey, ez), (0.56, 0.56, 0.56), C_CRYSTAL_MID, rings=12, segs=22, unlit_boost=0.92, alpha=0.16, stream="blend")
    p_earth.add_torus((ex, ey, ez), 0.75, 0.020, C_WARM_LAMP, major_segs=40, minor_segs=8, rx=0.38, rz=-0.26, unlit_boost=0.80, alpha=0.84, stream="blend")
    for k in range(3):
        a = math.radians(25 + k * 120)
        bp = v_add((ex, ey, ez), rot_z(rot_x((0.75 * math.cos(a), 0.0, 0.75 * math.sin(a)), 0.38), -0.26))
        p_earth.add_ellipsoid(bp, (0.042, 0.042, 0.042), C_WARM_LAMP, rings=6, segs=10, unlit_boost=0.92, record_outline=False)

    # ------------------------------------------------------------------
    # 14 · Orbiting mini satellite & 15 · Starlight glints
    # ------------------------------------------------------------------
    p_sat = scene.part("14 · Orbiting mini satellite")
    tx, ty, tz = 1.72, 2.42, -0.95
    p_sat.begin_outline()
    p_sat.add_box((tx, ty, tz), (0.19, 0.19, 0.19), C_GOLD, rx=0.22, ry=0.4, rz=0.18)
    for sx_s in (-0.26, 0.26):
        p_sat.add_box((tx + sx_s, ty + (0.04 if sx_s < 0 else -0.04), tz + (0.05 if sx_s < 0 else -0.05)), (0.26, 0.026, 0.15), C_SOLAR_CYAN, rx=0.22, ry=0.4, rz=0.18)
    p_sat.add_lathe((tx, ty + 0.095, tz), [(0.0, 0.014, C_CREAM), (0.16, 0.01, C_CREAM)], segs=8)
    p_sat.end_outline(thickness=0.011, ink_srgb=INK_INDIGO)

    p_glints = scene.part("15 · Starlight glints")
    for sx, sy, sz, size, col, ry_ang in [
        (-1.85, 2.38, -0.80, 0.15, C_WARM_LAMP, 0.3), (-1.12, 2.78, -1.10, 0.11, C_WHITE, 0.8),
        (-0.52, 2.22, -0.45, 0.09, C_BLUSH, 0.2), (0.84, 2.86, -1.15, 0.14, C_WARM_LAMP, 0.5),
        (1.96, 2.70, -0.55, 0.12, C_WHITE, 1.1), (2.14, 1.88, 0.15, 0.10, C_CRYSTAL_TIP, 0.6),
        (-2.08, 1.68, 0.35, 0.11, C_BLUSH, 0.4), (0.46, 1.98, 0.40, 0.085, C_WHITE, 0.9),
        (-0.82, 1.84, 0.65, 0.09, C_WARM_LAMP, 0.1),
    ]:
        p_glints.add_sparkle_star((sx, sy, sz), size, col, ry=ry_ang)

    return scene.export_glb(OUT_GLB)


if __name__ == "__main__":
    stats = build_habitat_moon_v4()
    print(json.dumps(stats, indent=2, ensure_ascii=False))
