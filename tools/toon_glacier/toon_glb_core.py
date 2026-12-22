#!/usr/bin/env python3
"""
Shared pure-Python glTF 2.0 (.glb) builder for the 'Three-to-Two Storybook Toon'
(KHR_materials_unlit + Inverted-Hull Colored Outline + Hierarchical Nodes + PNG Textures) pipeline.
Zero external dependencies (stdlib only).
"""

from __future__ import annotations

import json
import math
import os
import struct
import zlib
from collections import defaultdict
from typing import Callable, Dict, List, Optional, Tuple

Vec2 = Tuple[float, float]
Vec3 = Tuple[float, float, float]

# Unified Storybook Palette from Spec
PALETTE = {
    "Snow_Cream": "#FAF7EE",
    "Snow_Shade": "#DDEAF6",
    "Crevice_Cyan": "#5CE6F0",
    "Melt_Teal": "#38D4D8",
    "Melt_Deep": "#1CA5B8",
    "Outline_Navy": "#1C254A",
    "Accent_Pink": "#F062A8",
    "Coral_Red": "#EF5B5B",
    "Coral_Dark": "#C93E43",
    "Mint_Pine": "#58C4A8",
    "Mint_Dark": "#399A82",
    "Warm_Wood": "#A66844",
    "Wood_Dark": "#754428",
    "Warm_Light": "#FFD966",
    "Warm_Amber": "#FFB338",
    "Bear_Fur": "#FAF7EE",
    "Bear_Blush": "#F79BB5",
    "Penguin_Slate": "#586888",
    "Penguin_Belly": "#FAF7EE",
    "Sub_Yellow": "#FFD23F",
    "Aurora_Pink": "#F7B2D9",
    "Aurora_Mint": "#A8F0D8",
    "Moon_Blue": "#C8ECFF",
    "Sparkle_White": "#FFFFFF",
}


def srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(hex_str: str, alpha: float = 1.0) -> List[float]:
    h = hex_str.lstrip("#")
    r = srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_to_linear(int(h[4:6], 16) / 255.0)
    return [r, g, b, alpha]


def hex_rgb_u8(hex_str: str) -> Tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_mul(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v_norm(a: Vec3) -> Vec3:
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if l < 1e-12:
        return (0.0, 1.0, 0.0)
    return (a[0] / l, a[1] / l, a[2] / l)


def rot_y(v: Vec3, rad: float) -> Vec3:
    c, s = math.cos(rad), math.sin(rad)
    return (v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c)


def rot_x(v: Vec3, rad: float) -> Vec3:
    c, s = math.cos(rad), math.sin(rad)
    return (v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c)


def rot_z(v: Vec3, rad: float) -> Vec3:
    c, s = math.cos(rad), math.sin(rad)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2])


def q_key(p: Vec3) -> Tuple[int, int, int]:
    return (round(p[0] * 100000), round(p[1] * 100000), round(p[2] * 100000))


def hand_jitter(p: Vec3, amp: float = 0.0012, freq: float = 35.0) -> Vec3:
    """Deterministic low-frequency hand-drawn micro-jitter to avoid sterile CAD straight lines."""
    if amp <= 0.0:
        return p
    dx = math.sin(p[1] * freq + p[2] * freq * 1.3) * amp
    dy = math.cos(p[0] * freq * 1.1 + p[2] * freq * 0.9) * amp * 0.6
    dz = math.sin(p[0] * freq * 0.8 - p[1] * freq * 1.2) * amp
    return (p[0] + dx, p[1] + dy, p[2] + dz)


def encode_rgba_png(width: int, height: int, pixels_rgba: bytearray) -> bytes:
    """Pure-Python RGBA PNG encoder using zlib."""
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # filter type 0
        start = y * stride
        raw.extend(pixels_rgba[start:start + stride])
    compressed = zlib.compress(bytes(raw), level=6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")


class MeshPart:
    """Geometry container for a single named glTF node."""

    def __init__(self, name: str, parent: Optional[str] = None, translation: Vec3 = (0.0, 0.0, 0.0)) -> None:
        self.name = name
        self.parent = parent
        self.translation = translation
        self.buckets: Dict[str, Tuple[List[Vec3], List[Vec3], List[Vec2], List[int]]] = {}
        # Flat interleaved floats from voxel_diorama_lib.bake_and_mesh_opaque (POSITION/NORMAL/COLOR_0).
        self.voxel_baked: Optional[Tuple[List[float], List[float], List[float], List[int]]] = None
        self._group_tris: List[Tuple[Vec3, Vec3, Vec3]] = []
        self._recording_outline = False

    def _bucket(self, mat: str) -> Tuple[List[Vec3], List[Vec3], List[Vec2], List[int]]:
        if mat not in self.buckets:
            self.buckets[mat] = ([], [], [], [])
        return self.buckets[mat]

    def begin_outline(self) -> None:
        self._group_tris = []
        self._recording_outline = True

    def end_outline(self, outline_mat: str, thickness: float = 0.0020) -> None:
        self._recording_outline = False
        if not self._group_tris:
            return
        norm_acc: Dict[Tuple[int, int, int], Vec3] = defaultdict(lambda: (0.0, 0.0, 0.0))
        for a, b, c in self._group_tris:
            fn = v_cross(v_sub(b, a), v_sub(c, a))
            for p in (a, b, c):
                k = q_key(p)
                norm_acc[k] = v_add(norm_acc[k], fn)
        smooth_n = {k: v_norm(v) for k, v in norm_acc.items()}
        pos, nrm, uvs, idx = self._bucket(outline_mat)
        for a, b, c in self._group_tris:
            oa = v_add(a, v_mul(smooth_n[q_key(a)], thickness))
            ob = v_add(b, v_mul(smooth_n[q_key(b)], thickness))
            oc = v_add(c, v_mul(smooth_n[q_key(c)], thickness))
            on = v_norm(v_cross(v_sub(oc, oa), v_sub(ob, oa)))
            base = len(pos)
            pos.extend([oa, oc, ob])
            nrm.extend([on, on, on])
            uvs.extend([(0.0, 0.0), (0.0, 0.0), (0.0, 0.0)])
            idx.extend([base, base + 1, base + 2])
        self._group_tris = []

    def add_tri(
        self,
        mat: str,
        a: Vec3,
        b: Vec3,
        c: Vec3,
        uva: Vec2 = (0.0, 0.0),
        uvb: Vec2 = (1.0, 0.0),
        uvc: Vec2 = (0.0, 1.0),
    ) -> None:
        pos, nrm, uvs, idx = self._bucket(mat)
        n = v_norm(v_cross(v_sub(b, a), v_sub(c, a)))
        base = len(pos)
        pos.extend([a, b, c])
        nrm.extend([n, n, n])
        uvs.extend([uva, uvb, uvc])
        idx.extend([base, base + 1, base + 2])
        if self._recording_outline:
            self._group_tris.append((a, b, c))

    def add_quad(
        self,
        mat: str,
        a: Vec3,
        b: Vec3,
        c: Vec3,
        d: Vec3,
        uva: Vec2 = (0.0, 0.0),
        uvb: Vec2 = (1.0, 0.0),
        uvc: Vec2 = (1.0, 1.0),
        uvd: Vec2 = (0.0, 1.0),
    ) -> None:
        self.add_tri(mat, a, b, c, uva, uvb, uvc)
        self.add_tri(mat, a, c, d, uva, uvc, uvd)

    def add_box(
        self,
        mat: str,
        center: Vec3,
        size: Vec3,
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
        jitter: float = 0.0,
    ) -> None:
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        corners = [
            (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
            (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
        ]
        pts = [hand_jitter(v_add(center, rot_z(rot_x(rot_y(p, ry), rx), rz)), jitter) for p in corners]
        faces = [
            (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
            (3, 7, 6, 2), (0, 4, 7, 3), (1, 2, 6, 5),
        ]
        for i0, i1, i2, i3 in faces:
            self.add_quad(mat, pts[i0], pts[i1], pts[i2], pts[i3])

    def add_frustum(
        self,
        mat: str,
        center: Vec3,
        r_bottom: float,
        r_top: float,
        height: float,
        segs: int = 24,
        cap_top: bool = True,
        cap_bottom: bool = True,
        ry: float = 0.0,
        rx: float = 0.0,
        rz: float = 0.0,
        jitter: float = 0.0,
    ) -> None:
        y0, y1 = -height * 0.5, height * 0.5
        bot: List[Vec3] = []
        top: List[Vec3] = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            pb = rot_z(rot_x(rot_y((r_bottom * ca, y0, r_bottom * sa), ry), rx), rz)
            pt = rot_z(rot_x(rot_y((r_top * ca, y1, r_top * sa), ry), rx), rz)
            bot.append(hand_jitter(v_add(center, pb), jitter))
            top.append(hand_jitter(v_add(center, pt), jitter))
        for i in range(segs):
            j = (i + 1) % segs
            self.add_quad(mat, bot[i], top[i], top[j], bot[j])
        if cap_top and r_top > 1e-6:
            tc = v_add(center, rot_z(rot_x(rot_y((0.0, y1, 0.0), ry), rx), rz))
            for i in range(segs):
                j = (i + 1) % segs
                self.add_tri(mat, tc, top[j], top[i])
        if cap_bottom and r_bottom > 1e-6:
            bc = v_add(center, rot_z(rot_x(rot_y((0.0, y0, 0.0), ry), rx), rz))
            for i in range(segs):
                j = (i + 1) % segs
                self.add_tri(mat, bc, bot[i], bot[j])

    def add_torus(
        self,
        mat: str,
        center: Vec3,
        major_r: float,
        minor_r: float,
        major_segs: int = 28,
        minor_segs: int = 10,
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
    ) -> None:
        grid: List[List[Vec3]] = []
        for i in range(major_segs):
            u = 2.0 * math.pi * i / major_segs
            cu, su = math.cos(u), math.sin(u)
            ring: List[Vec3] = []
            for j in range(minor_segs):
                v = 2.0 * math.pi * j / minor_segs
                cv, sv = math.cos(v), math.sin(v)
                r = major_r + minor_r * cv
                p = rot_z(rot_x(rot_y((r * cu, minor_r * sv, r * su), ry), rx), rz)
                ring.append(v_add(center, p))
            grid.append(ring)
        for i in range(major_segs):
            ni = (i + 1) % major_segs
            for j in range(minor_segs):
                nj = (j + 1) % minor_segs
                self.add_quad(mat, grid[i][j], grid[i][nj], grid[ni][nj], grid[ni][j])

    def add_ellipsoid(
        self,
        mat: str,
        center: Vec3,
        radii: Vec3,
        rings: int = 12,
        segs: int = 20,
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
        jitter: float = 0.0,
    ) -> None:
        grid: List[List[Vec3]] = []
        for r in range(rings + 1):
            phi = math.pi * r / rings
            sp, cp = math.sin(phi), math.cos(phi)
            row: List[Vec3] = []
            for s in range(segs):
                theta = 2.0 * math.pi * s / segs
                st, ct = math.sin(theta), math.cos(theta)
                p = rot_z(rot_x(rot_y((radii[0] * sp * ct, radii[1] * cp, radii[2] * sp * st), ry), rx), rz)
                row.append(hand_jitter(v_add(center, p), jitter))
            grid.append(row)
        for r in range(rings):
            for s in range(segs):
                ns = (s + 1) % segs
                a, b, c, d = grid[r][s], grid[r][ns], grid[r + 1][ns], grid[r + 1][s]
                if r == 0:
                    self.add_tri(mat, a, c, d)
                elif r == rings - 1:
                    self.add_tri(mat, a, b, c)
                else:
                    self.add_quad(mat, a, b, c, d)

    def add_polygon_slab(
        self,
        mat_top: str,
        mat_side: str,
        poly_xz: List[Vec2],
        y_top: float,
        y_bot: float,
        mat_rim: Optional[str] = None,
        rim_h: float = 0.0025,
        jitter: float = 0.0006,
    ) -> None:
        """Extrudes a 2D polygon into a watertight slab with optional pink/accent top rim."""
        n = len(poly_xz)
        # Ensure consistent winding (signed area > 0 in XZ) so side faces always point outward
        area2 = sum(
            poly_xz[i][0] * poly_xz[(i + 1) % n][1] - poly_xz[(i + 1) % n][0] * poly_xz[i][1]
            for i in range(n)
        )
        if area2 < 0:
            poly_xz = list(reversed(poly_xz))
        cx = sum(p[0] for p in poly_xz) / n
        cz = sum(p[1] for p in poly_xz) / n
        top_pts = [hand_jitter((p[0], y_top, p[1]), jitter) for p in poly_xz]
        bot_pts = [hand_jitter((p[0], y_bot, p[1]), jitter) for p in poly_xz]
        tc = (cx, y_top, cz)
        bc = (cx, y_bot, cz)
        for i in range(n):
            j = (i + 1) % n
            self.add_tri(mat_top, tc, top_pts[j], top_pts[i])
            self.add_tri(mat_side, bc, bot_pts[i], bot_pts[j])
            if mat_rim and y_top - y_bot > rim_h * 1.5:
                r0 = (top_pts[i][0], y_top - rim_h, top_pts[i][2])
                r1 = (top_pts[j][0], y_top - rim_h, top_pts[j][2])
                self.add_quad(mat_rim, r0, top_pts[i], top_pts[j], r1)
                self.add_quad(mat_side, bot_pts[i], r0, r1, bot_pts[j])
            else:
                self.add_quad(mat_side, bot_pts[i], top_pts[i], top_pts[j], bot_pts[j])

    def add_sparkle_star(self, mat: str, center: Vec3, size: float, ry: float = 0.0) -> None:
        s = size
        t = size * 0.22
        pts_front = [
            (0.0, s, 0.0), (t, t, 0.0), (s, 0.0, 0.0), (t, -t, 0.0),
            (0.0, -s, 0.0), (-t, -t, 0.0), (-s, 0.0, 0.0), (-t, t, 0.0),
        ]
        c_f = v_add(center, rot_y((0.0, 0.0, t * 0.5), ry))
        c_b = v_add(center, rot_y((0.0, 0.0, -t * 0.5), ry))
        ring = [v_add(center, rot_y(p, ry)) for p in pts_front]
        for i in range(8):
            j = (i + 1) % 8
            self.add_tri(mat, c_f, ring[j], ring[i])
            self.add_tri(mat, c_b, ring[i], ring[j])

    def add_ribbon(
        self,
        mat: str,
        spine: List[Vec3],
        widths: List[float],
        thickness: float = 0.001,
    ) -> None:
        """Creates a smooth undulating 3D ribbon (aurora, waterfall, stream)."""
        left_t, right_t = [], []
        for i, p in enumerate(spine):
            if i < len(spine) - 1:
                fwd = v_sub(spine[i + 1], p)
            else:
                fwd = v_sub(p, spine[i - 1])
            side = v_norm(v_cross(fwd, (0.0, 1.0, 0.0)))
            if abs(side[0]) + abs(side[1]) + abs(side[2]) < 0.01:
                side = (1.0, 0.0, 0.0)
            hw = widths[i] * 0.5
            left_t.append(v_add(p, v_mul(side, hw)))
            right_t.append(v_sub(p, v_mul(side, hw)))
        for i in range(len(spine) - 1):
            u0 = i / max(1, len(spine) - 1)
            u1 = (i + 1) / max(1, len(spine) - 1)
            self.add_quad(mat, left_t[i], right_t[i], right_t[i + 1], left_t[i + 1],
                          (0.0, u0), (1.0, u0), (1.0, u1), (0.0, u1))


class ToonGlbScene:
    """Multi-node glTF 2.0 (.glb) scene builder with KHR_materials_unlit and PNG textures."""

    def __init__(self, root_name: str = "ToonGlacierScene") -> None:
        self.root_name = root_name
        self.materials: Dict[str, dict] = {}
        self.images: List[bytes] = []
        self.parts: Dict[str, MeshPart] = {}
        self.part_order: List[str] = []
        # (node, kind, amount, period) kind in spin|bob|sway
        self.motions: List[Tuple[str, str, float, float]] = []

    def animate(self, node: str, kind: str, amount: float = 0.012, period: float = 2.0) -> None:
        self.motions.append((node, kind, amount, period))

    def define_material(
        self,
        name: str,
        hex_color: str,
        alpha: float = 1.0,
        double_sided: bool = False,
        png_bytes: Optional[bytes] = None,
    ) -> None:
        pbr: dict = {
            "metallicFactor": 0.0,
            "roughnessFactor": 0.9,
        }
        if png_bytes is not None:
            tex_idx = len(self.images)
            self.images.append(png_bytes)
            pbr["baseColorTexture"] = {"index": tex_idx}
        else:
            pbr["baseColorFactor"] = hex_rgba(hex_color, alpha)

        mat: dict = {
            "name": name,
            "pbrMetallicRoughness": pbr,
            "extensions": {"KHR_materials_unlit": {}},
        }
        if alpha < 0.999:
            mat["alphaMode"] = "BLEND"
        if double_sided:
            mat["doubleSided"] = True
        self.materials[name] = mat

    def define_default_palette(self) -> None:
        for k, h in PALETTE.items():
            self.define_material(k, h)
        self.define_material("Outline_Navy", PALETTE["Outline_Navy"])
        self.define_material("Outline_Pink", PALETTE["Accent_Pink"])
        self.define_material("Beacon_Halo", PALETTE["Warm_Light"], alpha=0.22, double_sided=True)
        self.define_material("Aurora_Pink_Soft", PALETTE["Aurora_Pink"], alpha=0.68, double_sided=True)
        self.define_material("Aurora_Mint_Soft", PALETTE["Aurora_Mint"], alpha=0.68, double_sided=True)

    def part(self, name: str, parent: Optional[str] = None, translation: Vec3 = (0.0, 0.0, 0.0)) -> MeshPart:
        if name not in self.parts:
            self.parts[name] = MeshPart(name, parent=parent, translation=translation)
            self.part_order.append(name)
        return self.parts[name]

    def export_glb(self, out_path: str) -> dict:
        bin_chunks: List[bytes] = []
        buffer_views: List[dict] = []
        accessors: List[dict] = []
        meshes: List[dict] = []
        nodes: List[dict] = [{"name": self.root_name, "children": []}]
        node_idx_by_name: Dict[str, int] = {self.root_name: 0}

        used_mat_names = []
        voxel_mat = "VoxelUnlitBakedAO"
        has_voxel = any(p.voxel_baked and p.voxel_baked[3] for p in self.parts.values())
        for pname in self.part_order:
            for mname in self.parts[pname].buckets:
                if len(self.parts[pname].buckets[mname][3]) > 0 and mname not in used_mat_names:
                    used_mat_names.append(mname)
        if has_voxel and voxel_mat not in used_mat_names:
            used_mat_names.append(voxel_mat)
        mat_idx_map = {m: i for i, m in enumerate(used_mat_names)}
        materials = [self.materials[m] for m in used_mat_names]

        byte_offset = 0
        total_tris = 0
        g_min = [1e9, 1e9, 1e9]
        g_max = [-1e9, -1e9, -1e9]

        # Embed PNG images first
        gltf_images = []
        gltf_textures = []
        for idx_img, png_data in enumerate(self.images):
            bv = len(buffer_views)
            buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(png_data)})
            bin_chunks.append(png_data)
            byte_offset += len(png_data)
            pad = (4 - (byte_offset % 4)) % 4
            if pad:
                bin_chunks.append(b"\x00" * pad)
                byte_offset += pad
            gltf_images.append({"bufferView": bv, "mimeType": "image/png"})
            gltf_textures.append({"source": idx_img})

        # Create nodes and meshes
        for pname in self.part_order:
            p = self.parts[pname]
            primitives = []
            for mname, (pos, nrm, uvs, idx) in p.buckets.items():
                if not idx:
                    continue
                total_tris += len(idx) // 3
                xs = [pt[0] for pt in pos]
                ys = [pt[1] for pt in pos]
                zs = [pt[2] for pt in pos]
                p_min = [min(xs), min(ys), min(zs)]
                p_max = [max(xs), max(ys), max(zs)]
                tx, ty, tz = p.translation
                for k in range(3):
                    off = (tx, ty, tz)[k]
                    g_min[k] = min(g_min[k], p_min[k] + off)
                    g_max[k] = max(g_max[k], p_max[k] + off)

                pos_b = struct.pack(f"<{len(pos) * 3}f", *[c for pt in pos for c in pt])
                bv_pos = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(pos_b), "target": 34962})
                bin_chunks.append(pos_b)
                byte_offset += len(pos_b)
                acc_pos = len(accessors)
                accessors.append({"bufferView": bv_pos, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": p_min, "max": p_max})

                nrm_b = struct.pack(f"<{len(nrm) * 3}f", *[c for pt in nrm for c in pt])
                bv_nrm = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(nrm_b), "target": 34962})
                bin_chunks.append(nrm_b)
                byte_offset += len(nrm_b)
                acc_nrm = len(accessors)
                accessors.append({"bufferView": bv_nrm, "componentType": 5126, "count": len(nrm), "type": "VEC3"})

                uv_b = struct.pack(f"<{len(uvs) * 2}f", *[c for pt in uvs for c in pt])
                bv_uv = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(uv_b), "target": 34962})
                bin_chunks.append(uv_b)
                byte_offset += len(uv_b)
                acc_uv = len(accessors)
                accessors.append({"bufferView": bv_uv, "componentType": 5126, "count": len(uvs), "type": "VEC2"})

                idx_b = struct.pack(f"<{len(idx)}I", *idx)
                bv_idx = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(idx_b), "target": 34963})
                bin_chunks.append(idx_b)
                byte_offset += len(idx_b)
                acc_idx = len(accessors)
                accessors.append({"bufferView": bv_idx, "componentType": 5125, "count": len(idx), "type": "SCALAR"})

                primitives.append({
                    "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm, "TEXCOORD_0": acc_uv},
                    "indices": acc_idx,
                    "material": mat_idx_map[mname],
                    "mode": 4,
                })

            if p.voxel_baked and p.voxel_baked[3]:
                v_pos, v_nrm, v_col, v_idx = p.voxel_baked
                v_count = len(v_pos) // 3
                total_tris += len(v_idx) // 3
                xs, ys, zs = v_pos[0::3], v_pos[1::3], v_pos[2::3]
                p_min = [min(xs), min(ys), min(zs)]
                p_max = [max(xs), max(ys), max(zs)]
                tx, ty, tz = p.translation
                for k in range(3):
                    off = (tx, ty, tz)[k]
                    g_min[k] = min(g_min[k], p_min[k] + off)
                    g_max[k] = max(g_max[k], p_max[k] + off)

                pos_b = struct.pack(f"<{len(v_pos)}f", *v_pos)
                bv_pos = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(pos_b), "target": 34962})
                bin_chunks.append(pos_b)
                byte_offset += len(pos_b)
                acc_pos = len(accessors)
                accessors.append({"bufferView": bv_pos, "componentType": 5126, "count": v_count, "type": "VEC3", "min": p_min, "max": p_max})

                nrm_b = struct.pack(f"<{len(v_nrm)}f", *v_nrm)
                bv_nrm = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(nrm_b), "target": 34962})
                bin_chunks.append(nrm_b)
                byte_offset += len(nrm_b)
                acc_nrm = len(accessors)
                accessors.append({"bufferView": bv_nrm, "componentType": 5126, "count": v_count, "type": "VEC3"})

                col_b = struct.pack(f"<{len(v_col)}f", *v_col)
                bv_col = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(col_b), "target": 34962})
                bin_chunks.append(col_b)
                byte_offset += len(col_b)
                acc_col = len(accessors)
                accessors.append({"bufferView": bv_col, "componentType": 5126, "count": v_count, "type": "VEC3"})

                idx_b = struct.pack(f"<{len(v_idx)}I", *v_idx)
                bv_idx = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(idx_b), "target": 34963})
                bin_chunks.append(idx_b)
                byte_offset += len(idx_b)
                acc_idx = len(accessors)
                accessors.append({"bufferView": bv_idx, "componentType": 5125, "count": len(v_idx), "type": "SCALAR"})

                primitives.append({
                    "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm, "COLOR_0": acc_col},
                    "indices": acc_idx,
                    "material": mat_idx_map[voxel_mat],
                    "mode": 4,
                })

            node_dict: dict = {"name": pname}
            if p.translation != (0.0, 0.0, 0.0):
                node_dict["translation"] = list(p.translation)
            if primitives:
                mesh_idx = len(meshes)
                meshes.append({"name": f"{pname}_mesh", "primitives": primitives})
                node_dict["mesh"] = mesh_idx
            n_idx = len(nodes)
            nodes.append(node_dict)
            node_idx_by_name[pname] = n_idx

        # Wire parent-child hierarchy (None parent always attaches to root node 0)
        for pname in self.part_order:
            p = self.parts[pname]
            parent_idx = node_idx_by_name.get(p.parent, 0) if p.parent else 0
            nodes[parent_idx].setdefault("children", []).append(node_idx_by_name[pname])

        animations: List[dict] = []
        if self.motions:
            steps = 16
            channels: List[dict] = []
            samplers: List[dict] = []
            for node_name, kind, amount, period in self.motions:
                node_i = node_idx_by_name.get(node_name)
                if node_i is None:
                    continue
                duration = float(period)
                times = [duration * i / steps for i in range(steps + 1)]
                time_bytes = struct.pack(f"<{len(times)}f", *times)
                bv_time = len(buffer_views)
                buffer_views.append({
                    "buffer": 0, "byteOffset": byte_offset, "byteLength": len(time_bytes),
                })
                bin_chunks.append(time_bytes)
                byte_offset += len(time_bytes)
                acc_time = len(accessors)
                accessors.append({
                    "bufferView": bv_time, "componentType": 5126, "count": len(times),
                    "type": "SCALAR", "min": [times[0]], "max": [times[-1]],
                })
                if kind == "spin":
                    quats: List[float] = []
                    for t in times:
                        half = math.pi * (t / period)
                        quats.extend((0.0, math.sin(half), 0.0, math.cos(half)))
                    raw = struct.pack(f"<{len(quats)}f", *quats)
                    acc_type, path = "VEC4", "rotation"
                    count = len(times)
                elif kind == "sway":
                    quats = []
                    for t in times:
                        ang = amount * math.sin(2.0 * math.pi * t / period)
                        half = ang * 0.5
                        quats.extend((math.sin(half), 0.0, 0.0, math.cos(half)))
                    raw = struct.pack(f"<{len(quats)}f", *quats)
                    acc_type, path = "VEC4", "rotation"
                    count = len(times)
                else:
                    base = self.parts[node_name].translation if node_name in self.parts else (0.0, 0.0, 0.0)
                    vals: List[float] = []
                    for t in times:
                        dy = amount * math.sin(2.0 * math.pi * t / period)
                        vals.extend((base[0], base[1] + dy, base[2]))
                    raw = struct.pack(f"<{len(vals)}f", *vals)
                    acc_type, path = "VEC3", "translation"
                    count = len(times)
                bv = len(buffer_views)
                buffer_views.append({
                    "buffer": 0, "byteOffset": byte_offset, "byteLength": len(raw), "target": 34962,
                })
                bin_chunks.append(raw)
                byte_offset += len(raw)
                acc_out = len(accessors)
                accessors.append({
                    "bufferView": bv, "componentType": 5126, "count": count, "type": acc_type,
                })
                sampler_i = len(samplers)
                samplers.append({"input": acc_time, "output": acc_out, "interpolation": "LINEAR"})
                channels.append({"sampler": sampler_i, "target": {"node": node_i, "path": path}})
            if channels:
                animations.append({"name": "Idle", "samplers": samplers, "channels": channels})

        bin_blob = b"".join(bin_chunks)
        bin_pad = (4 - (len(bin_blob) % 4)) % 4
        bin_blob += b"\x00" * bin_pad

        gltf: dict = {
            "asset": {"version": "2.0", "generator": "ObjectionXR ToonGlbScene Builder"},
            "extensionsUsed": ["KHR_materials_unlit"],
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": nodes,
            "meshes": meshes,
            "materials": materials,
            "accessors": accessors,
            "bufferViews": buffer_views,
            "buffers": [{"byteLength": len(bin_blob)}],
        }
        if gltf_images:
            gltf["images"] = gltf_images
            gltf["textures"] = gltf_textures
        if animations:
            gltf["animations"] = animations

        json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        json_pad = (4 - (len(json_bytes) % 4)) % 4
        json_bytes += b" " * json_pad

        total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "wb") as f:
            f.write(struct.pack("<3I", 0x46546C67, 2, total_length))
            f.write(struct.pack("<2I", len(json_bytes), 0x4E4F534A))
            f.write(json_bytes)
            f.write(struct.pack("<2I", len(bin_blob), 0x004E4942))
            f.write(bin_blob)

        size_vec = [round(g_max[i] - g_min[i], 4) for i in range(3)]
        return {
            "file": out_path,
            "triangles": total_tris,
            "materials": len(materials),
            "nodes": [n["name"] for n in nodes],
            "boundsMin": [round(v, 4) for v in g_min],
            "boundsMax": [round(v, 4) for v in g_max],
            "sizeMeters": size_vec,
            "sizeKB": round(total_length / 1024.0, 1),
        }
