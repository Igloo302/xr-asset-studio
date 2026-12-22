#!/usr/bin/env python3
"""
Procedural GLB generator for the Glacier Bear Lighthouse diorama
matching the stylized KHR_materials_unlit + colored inverted-hull outline
illustration style of fruit_tv_room.glb.

Zero external dependencies (pure Python stdlib).
Outputs: app/src/main/assets/models/glacier_bear_lighthouse.glb
"""

from __future__ import annotations

import json
import math
import os
import struct
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

Vec3 = Tuple[float, float, float]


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


class MeshBuilder:
    """Accumulates triangles grouped by material, with optional smooth inverted-hull outlines."""

    def __init__(self) -> None:
        self.materials: Dict[str, dict] = {}
        self.buckets: Dict[str, Tuple[List[Vec3], List[Vec3], List[int]]] = {}
        self._group_tris: List[Tuple[Vec3, Vec3, Vec3]] = []
        self._recording_outline = False

    def define_material(self, name: str, hex_color: str, alpha: float = 1.0, double_sided: bool = False) -> None:
        mat: dict = {
            "name": name,
            "pbrMetallicRoughness": {
                "baseColorFactor": hex_rgba(hex_color, alpha),
                "metallicFactor": 0.0,
                "roughnessFactor": 0.9,
            },
            "extensions": {"KHR_materials_unlit": {}},
        }
        if alpha < 0.999:
            mat["alphaMode"] = "BLEND"
        if double_sided:
            mat["doubleSided"] = True
        self.materials[name] = mat
        if name not in self.buckets:
            self.buckets[name] = ([], [], [])

    def begin_outline_group(self) -> None:
        self._group_tris = []
        self._recording_outline = True

    def end_outline_group(self, outline_mat: str, thickness: float = 0.0018) -> None:
        self._recording_outline = False
        if not self._group_tris:
            return
        # Accumulate area-weighted smooth normals per quantized vertex position
        norm_acc: Dict[Tuple[int, int, int], Vec3] = defaultdict(lambda: (0.0, 0.0, 0.0))
        for a, b, c in self._group_tris:
            fn = v_cross(v_sub(b, a), v_sub(c, a))
            for p in (a, b, c):
                k = q_key(p)
                norm_acc[k] = v_add(norm_acc[k], fn)

        smooth_n = {k: v_norm(v) for k, v in norm_acc.items()}
        pos, nrm, idx = self.buckets[outline_mat]
        for a, b, c in self._group_tris:
            na = smooth_n[q_key(a)]
            nb = smooth_n[q_key(b)]
            nc = smooth_n[q_key(c)]
            oa = v_add(a, v_mul(na, thickness))
            ob = v_add(b, v_mul(nb, thickness))
            oc = v_add(c, v_mul(nc, thickness))
            # Inverted winding (oa, oc, ob) so backface culling renders only the outer silhouette!
            on = v_mul(v_norm(v_cross(v_sub(oc, oa), v_sub(ob, oa))), 1.0)
            base = len(pos)
            pos.extend([oa, oc, ob])
            nrm.extend([on, on, on])
            idx.extend([base, base + 1, base + 2])
        self._group_tris = []

    def add_tri(self, mat: str, a: Vec3, b: Vec3, c: Vec3) -> None:
        pos, nrm, idx = self.buckets[mat]
        n = v_norm(v_cross(v_sub(b, a), v_sub(c, a)))
        base = len(pos)
        pos.extend([a, b, c])
        nrm.extend([n, n, n])
        idx.extend([base, base + 1, base + 2])
        if self._recording_outline:
            self._group_tris.append((a, b, c))

    def add_quad(self, mat: str, a: Vec3, b: Vec3, c: Vec3, d: Vec3) -> None:
        self.add_tri(mat, a, b, c)
        self.add_tri(mat, a, c, d)

    def add_box(
        self,
        mat: str,
        center: Vec3,
        size: Vec3,
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
    ) -> None:
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        corners = [
            (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
            (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
        ]
        pts = [v_add(center, rot_z(rot_x(rot_y(p, ry), rx), rz)) for p in corners]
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
        segs: int = 32,
        cap_top: bool = True,
        cap_bottom: bool = True,
        ry: float = 0.0,
    ) -> None:
        y0 = center[1] - height * 0.5
        y1 = center[1] + height * 0.5
        bot: List[Vec3] = []
        top: List[Vec3] = []
        for i in range(segs):
            a = ry + 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            bot.append((center[0] + r_bottom * ca, y0, center[2] + r_bottom * sa))
            top.append((center[0] + r_top * ca, y1, center[2] + r_top * sa))
        for i in range(segs):
            j = (i + 1) % segs
            self.add_quad(mat, bot[i], top[i], top[j], bot[j])
        if cap_top and r_top > 1e-6:
            tc = (center[0], y1, center[2])
            for i in range(segs):
                j = (i + 1) % segs
                self.add_tri(mat, tc, top[j], top[i])
        if cap_bottom and r_bottom > 1e-6:
            bc = (center[0], y0, center[2])
            for i in range(segs):
                j = (i + 1) % segs
                self.add_tri(mat, bc, bot[i], bot[j])

    def add_torus(
        self,
        mat: str,
        center: Vec3,
        major_r: float,
        minor_r: float,
        major_segs: int = 36,
        minor_segs: int = 12,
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
                p = (r * cu, minor_r * sv, r * su)
                p = rot_z(rot_x(rot_y(p, ry), rx), rz)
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
        rings: int = 14,
        segs: int = 24,
        rx: float = 0.0,
        ry: float = 0.0,
        rz: float = 0.0,
    ) -> None:
        grid: List[List[Vec3]] = []
        for r in range(rings + 1):
            phi = math.pi * r / rings
            sp, cp = math.sin(phi), math.cos(phi)
            row: List[Vec3] = []
            for s in range(segs):
                theta = 2.0 * math.pi * s / segs
                st, ct = math.sin(theta), math.cos(theta)
                p = (radii[0] * sp * ct, radii[1] * cp, radii[2] * sp * st)
                p = rot_z(rot_x(rot_y(p, ry), rx), rz)
                row.append(v_add(center, p))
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

    def add_faceted_spire(
        self,
        mat_lit: str,
        mat_shadow: str,
        base_center: Vec3,
        radius: float,
        height: float,
        sides: int = 7,
        twist: float = 0.0,
        lean: Tuple[float, float] = (0.0, 0.0),
    ) -> None:
        ring: List[Vec3] = []
        for i in range(sides):
            a = twist + 2.0 * math.pi * i / sides
            wobble = 1.0 + 0.14 * math.sin(i * 2.3 + twist)
            ring.append((
                base_center[0] + radius * wobble * math.cos(a),
                base_center[1],
                base_center[2] + radius * wobble * math.sin(a),
            ))
        apex = (base_center[0] + lean[0], base_center[1] + height, base_center[2] + lean[1])
        bc = base_center
        for i in range(sides):
            j = (i + 1) % sides
            mid_x = 0.5 * (ring[i][0] + ring[j][0]) - base_center[0]
            mid_z = 0.5 * (ring[i][2] + ring[j][2]) - base_center[2]
            mat = mat_lit if (mid_x + mid_z) >= 0.0 else mat_shadow
            self.add_tri(mat, ring[j], ring[i], apex)
            self.add_tri(mat_shadow, bc, ring[i], ring[j])

    def add_sparkle_star(self, mat: str, center: Vec3, size: float, ry: float = 0.0) -> None:
        """Adds a crisp 4-point storybook sparkle star (like fruit_tv_room.glb)."""
        s = size
        t = size * 0.22
        pts_front = [
            (0.0, s, 0.0), (t, t, 0.0), (s, 0.0, 0.0), (t, -t, 0.0),
            (0.0, -s, 0.0), (-t, -t, 0.0), (-s, 0.0, 0.0), (-t, t, 0.0),
        ]
        c_f = v_add(center, rot_y((0.0, 0.0, t * 0.55), ry))
        c_b = v_add(center, rot_y((0.0, 0.0, -t * 0.55), ry))
        ring = [v_add(center, rot_y(p, ry)) for p in pts_front]
        for i in range(8):
            j = (i + 1) % 8
            self.add_tri(mat, c_f, ring[j], ring[i])
            self.add_tri(mat, c_b, ring[i], ring[j])

    def build_glb(self, out_path: str, root_name: str = "GlacierBearLighthouse") -> Tuple[int, int, int]:
        bin_chunks: List[bytes] = []
        buffer_views: List[dict] = []
        accessors: List[dict] = []
        primitives: List[dict] = []
        materials: List[dict] = []

        byte_offset = 0
        total_tris = 0
        mat_names = [m for m in self.materials if len(self.buckets[m][2]) > 0]

        for mat_idx, m_name in enumerate(mat_names):
            materials.append(self.materials[m_name])
            pos, nrm, idx = self.buckets[m_name]
            total_tris += len(idx) // 3

            xs = [p[0] for p in pos]
            ys = [p[1] for p in pos]
            zs = [p[2] for p in pos]
            p_min = [min(xs), min(ys), min(zs)]
            p_max = [max(xs), max(ys), max(zs)]

            pos_bytes = struct.pack(f"<{len(pos) * 3}f", *[c for p in pos for c in p])
            bv_pos = len(buffer_views)
            buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(pos_bytes), "target": 34962})
            bin_chunks.append(pos_bytes)
            byte_offset += len(pos_bytes)
            acc_pos = len(accessors)
            accessors.append({
                "bufferView": bv_pos, "componentType": 5126, "count": len(pos),
                "type": "VEC3", "min": p_min, "max": p_max,
            })

            nrm_bytes = struct.pack(f"<{len(nrm) * 3}f", *[c for n in nrm for c in n])
            bv_nrm = len(buffer_views)
            buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(nrm_bytes), "target": 34962})
            bin_chunks.append(nrm_bytes)
            byte_offset += len(nrm_bytes)
            acc_nrm = len(accessors)
            accessors.append({"bufferView": bv_nrm, "componentType": 5126, "count": len(nrm), "type": "VEC3"})

            idx_bytes = struct.pack(f"<{len(idx)}I", *idx)
            bv_idx = len(buffer_views)
            buffer_views.append({"buffer": 0, "byteOffset": byte_offset, "byteLength": len(idx_bytes), "target": 34963})
            bin_chunks.append(idx_bytes)
            byte_offset += len(idx_bytes)
            acc_idx = len(accessors)
            accessors.append({"bufferView": bv_idx, "componentType": 5125, "count": len(idx), "type": "SCALAR"})

            primitives.append({
                "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm},
                "indices": acc_idx,
                "material": mat_idx,
                "mode": 4,
            })

        bin_blob = b"".join(bin_chunks)
        bin_pad = (4 - (len(bin_blob) % 4)) % 4
        bin_blob += b"\x00" * bin_pad

        gltf = {
            "asset": {"version": "2.0", "generator": "ObjectionXR GlacierBearLighthouse Unlit+Outline Builder"},
            "extensionsUsed": ["KHR_materials_unlit"],
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"name": root_name, "mesh": 0}],
            "meshes": [{"name": "Mesh_0", "primitives": primitives}],
            "materials": materials,
            "accessors": accessors,
            "bufferViews": buffer_views,
            "buffers": [{"byteLength": len(bin_blob)}],
        }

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

        return len(mat_names), total_tris, total_length


def build_scene(out_path: str) -> None:
    mb = MeshBuilder()

    # --- Vibrant Storybook Unlit + Colored Ink Outline Palette ---
    mb.define_material("Outline_Cobalt", "#1a3378")     # Crisp cobalt ink outline
    mb.define_material("Outline_Magenta", "#e84599")    # Pop-art magenta rim outline (like fruit_tv rug)
    mb.define_material("Outline_Indigo", "#242c6e")     # Deep indigo outline for bear & lighthouse

    mb.define_material("Ice_Deep", "#0e4d7a")
    mb.define_material("Ice_Mid", "#1e88ba")
    mb.define_material("Ice_Bright", "#52d2f0")
    mb.define_material("Ice_Highlight", "#9cf4ff")

    mb.define_material("Snow_Top", "#fcf9f2")
    mb.define_material("Snow_Shadow", "#cbe3f5")
    mb.define_material("Snow_Fleck", "#d6ecff")         # Painterly brushstroke flecks on snow
    mb.define_material("Contact_Shadow", "#9bc4e6")     # Baked unlit contact shadow on snow

    mb.define_material("Pond_Water", "#1db8d6")
    mb.define_material("Pond_Shallow", "#5ee8f7")
    mb.define_material("Pond_Rim", "#b5f8ff")
    mb.define_material("Pond_Ripple", "#dcfcff")

    mb.define_material("Stone_Dark", "#3a5580")
    mb.define_material("Stone_Light", "#5d7da8")

    mb.define_material("Tower_Coral", "#ff4f5e")
    mb.define_material("Tower_Coral_Dark", "#d63344")
    mb.define_material("Tower_Cream", "#fff8ed")
    mb.define_material("Tower_DarkTrim", "#1e325c")
    mb.define_material("Wood_Warm", "#9c5c36")
    mb.define_material("Wood_Dark", "#69391e")

    mb.define_material("Beacon_Glow", "#ffea78")
    mb.define_material("Beacon_Core", "#ffb326")
    mb.define_material("Beacon_Beam", "#ffe87a", alpha=0.16, double_sided=True)
    mb.define_material("Sparkle_Gold", "#ffe875")

    mb.define_material("Bear_Fur", "#fffcf5")
    mb.define_material("Bear_Shadow", "#d9e9f7")
    mb.define_material("Bear_Blush", "#ff9eb5")
    mb.define_material("Bear_Dark", "#1b2442")
    mb.define_material("Bear_Scarf", "#ff6b4a")
    mb.define_material("Bear_Scarf_Stripe", "#ffd166")

    mb.define_material("Pine_Dark", "#197585")
    mb.define_material("Pine_Light", "#2caeb8")
    mb.define_material("Boat_Yellow", "#ffbe2e")

    # =========================================================================
    # 1. SMOOTH WAVY FLOATING GLACIER ISLAND (48-seg organic curve + ink outline)
    # =========================================================================
    segs = 48
    top_y = -0.020
    bevel_y = -0.026
    rim_y = -0.036
    mid_y = -0.062
    tip_y = -0.092

    def island_r(a: float) -> float:
        return 0.132 + 0.011 * math.sin(a * 3.0 + 0.4) + 0.007 * math.cos(a * 2.0 - 0.3)

    top_pts, bev_pts, rim_pts, mid_pts = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ro = island_r(a)
        ca, sa = math.cos(a), math.sin(a)
        top_pts.append((ro * 0.90 * ca, top_y + 0.0018 * math.sin(a * 2.0), ro * 0.90 * sa))
        bev_pts.append((ro * 0.98 * ca, bevel_y + 0.0015 * math.sin(a * 2.0), ro * 0.98 * sa))
        rim_pts.append((ro * 1.00 * ca, rim_y + 0.0025 * math.cos(a * 3.0), ro * 1.00 * sa))
        mid_pts.append((ro * 0.58 * ca, mid_y + 0.004 * math.sin(a * 3.0), ro * 0.58 * sa))

    mb.begin_outline_group()
    top_center = (0.0, top_y + 0.001, 0.0)
    tip_center = (0.004, tip_y, -0.004)
    for i in range(segs):
        j = (i + 1) % segs
        mb.add_tri("Snow_Top", top_center, top_pts[j], top_pts[i])
        mb.add_quad("Snow_Top", bev_pts[i], top_pts[i], top_pts[j], bev_pts[j])
        mb.add_quad("Snow_Shadow", rim_pts[i], bev_pts[i], bev_pts[j], rim_pts[j])
        ice_mat = "Ice_Bright" if (rim_pts[i][0] + rim_pts[i][2]) >= 0 else "Ice_Mid"
        mb.add_quad(ice_mat, mid_pts[i], rim_pts[i], rim_pts[j], mid_pts[j])
        keel_mat = "Ice_Mid" if (mid_pts[i][0] + mid_pts[i][2]) > 0.02 else "Ice_Deep"
        mb.add_tri(keel_mat, tip_center, mid_pts[i], mid_pts[j])
    mb.end_outline_group("Outline_Cobalt", thickness=0.0020)

    # Pop-art magenta-cyan accent rim following the exact wavy island contour
    for i in range(segs):
        j = (i + 1) % segs
        p0 = (bev_pts[i][0] * 1.006, bev_pts[i][1] - 0.0015, bev_pts[i][2] * 1.006)
        p1 = (bev_pts[j][0] * 1.006, bev_pts[j][1] - 0.0015, bev_pts[j][2] * 1.006)
        p0b = (bev_pts[i][0] * 1.006, bev_pts[i][1] - 0.0040, bev_pts[i][2] * 1.006)
        p1b = (bev_pts[j][0] * 1.006, bev_pts[j][1] - 0.0040, bev_pts[j][2] * 1.006)
        mb.add_quad("Outline_Magenta", p0b, p0, p1, p1b)

    # Painterly snow brushstroke flecks on the plateau (matching fruit_tv rug texture)
    fleck_coords = [
        (-0.075, -0.005, 0.2), (-0.088, 0.042, -0.4), (-0.055, 0.072, 0.6),
        (-0.010, 0.085, 0.1), (0.055, -0.068, -0.3), (0.088, -0.015, 0.5),
        (-0.015, -0.072, -0.2), (0.092, 0.025, 0.3),
    ]
    for fx, fz, fang in fleck_coords:
        mb.add_box("Snow_Fleck", (fx, top_y + 0.0018, fz), (0.011, 0.0012, 0.0028), ry=fang)

    # =========================================================================
    # 2. SMOOTH TRANQUIL ICE POND + RIPPLE RINGS + FLOATING FLOE
    # =========================================================================
    pond_c = (0.032, top_y + 0.0025, 0.034)
    mb.add_frustum("Pond_Rim", pond_c, 0.062, 0.060, 0.003, segs=36)
    mb.add_frustum("Pond_Shallow", (pond_c[0], pond_c[1] + 0.001, pond_c[2]), 0.055, 0.055, 0.003, segs=36)
    mb.add_frustum("Pond_Water", (pond_c[0], pond_c[1] + 0.0018, pond_c[2]), 0.044, 0.044, 0.003, segs=36)
    # Concentric ripple highlight ring
    mb.add_torus("Pond_Ripple", (pond_c[0], pond_c[1] + 0.0034, pond_c[2]), 0.034, 0.0009, major_segs=32, minor_segs=6)

    # Smooth outlined floating ice floe in pond
    mb.begin_outline_group()
    mb.add_frustum("Snow_Top", (0.056, top_y + 0.0062, 0.050), 0.015, 0.013, 0.004, segs=18, ry=0.4)
    mb.add_frustum("Ice_Highlight", (0.056, top_y + 0.0035, 0.050), 0.016, 0.015, 0.003, segs=18, ry=0.4)
    mb.end_outline_group("Outline_Cobalt", thickness=0.0012)

    # =========================================================================
    # 3. BACKGROUND GLACIER PEAKS WITH INK OUTLINES & SNOW DRIFTS
    # =========================================================================
    peaks = [
        ((-0.072, top_y, -0.062), 0.042, 0.115, 7, 0.3, (0.006, 0.004)),
        ((-0.095, top_y - 0.002, -0.022), 0.032, 0.076, 6, 1.1, (-0.004, 0.003)),
        ((-0.028, top_y, -0.088), 0.034, 0.082, 7, 0.8, (0.002, -0.004)),
    ]
    for pc, pr, ph, ps, ptw, pln in peaks:
        mb.begin_outline_group()
        mb.add_faceted_spire("Ice_Highlight", "Ice_Mid", pc, pr, ph, sides=ps, twist=ptw, lean=pln)
        mb.end_outline_group("Outline_Cobalt", thickness=0.0016)

    mb.begin_outline_group()
    mb.add_ellipsoid("Snow_Shadow", (-0.055, top_y + 0.006, -0.045), (0.048, 0.018, 0.042), rings=10, segs=24)
    mb.add_ellipsoid("Snow_Top", (-0.038, top_y + 0.012, -0.035), (0.038, 0.015, 0.034), rings=10, segs=24)
    mb.end_outline_group("Outline_Cobalt", thickness=0.0015)

    # =========================================================================
    # 4. HERO LANDMARK: HIGH-RES SMOOTH OUTLINED POLAR LIGHTHOUSE
    # =========================================================================
    lh_x, lh_z = -0.036, -0.034
    base_y = top_y + 0.012

    # Contact shadow under lighthouse
    mb.add_frustum("Contact_Shadow", (lh_x + 0.004, top_y + 0.002, lh_z + 0.004), 0.040, 0.040, 0.0015, segs=32)

    mb.begin_outline_group()
    # Stone plinth (32-seg smooth)
    mb.add_frustum("Stone_Dark", (lh_x, base_y + 0.006, lh_z), 0.034, 0.031, 0.014, segs=32)
    mb.add_frustum("Stone_Light", (lh_x, base_y + 0.015, lh_z), 0.030, 0.028, 0.008, segs=32)

    # Smooth 36-seg striped tower
    bands = [
        ("Tower_Coral", 0.026, 0.024, 0.020),
        ("Tower_Cream", 0.024, 0.022, 0.019),
        ("Tower_Coral", 0.022, 0.020, 0.019),
        ("Tower_Cream", 0.020, 0.0185, 0.018),
        ("Tower_Coral_Dark", 0.0185, 0.0175, 0.012),
    ]
    cur_y = base_y + 0.019
    for mat, r0, r1, h in bands:
        mb.add_frustum(mat, (lh_x, cur_y + h * 0.5, lh_z), r0, r1, h, segs=36)
        cur_y += h

    # Gallery deck
    gal_y = cur_y + 0.002
    mb.add_frustum("Tower_DarkTrim", (lh_x, gal_y, lh_z), 0.024, 0.025, 0.005, segs=36)
    mb.add_frustum("Snow_Top", (lh_x, gal_y + 0.003, lh_z), 0.024, 0.024, 0.002, segs=36)
    # Smooth gallery top handrail ring + posts
    mb.add_torus("Tower_DarkTrim", (lh_x, gal_y + 0.011, lh_z), 0.0225, 0.0013, major_segs=32, minor_segs=8)
    for i in range(12):
        a = 2.0 * math.pi * i / 12
        mb.add_frustum("Tower_DarkTrim", (lh_x + 0.0225 * math.cos(a), gal_y + 0.007, lh_z + 0.0225 * math.sin(a)), 0.0012, 0.0012, 0.009, segs=8)

    # Lantern room
    lan_y = gal_y + 0.012
    mb.add_frustum("Beacon_Glow", (lh_x, lan_y, lh_z), 0.0155, 0.0155, 0.018, segs=32)
    mb.add_ellipsoid("Beacon_Core", (lh_x, lan_y, lh_z), (0.010, 0.009, 0.010), rings=10, segs=20)
    for i in range(4):
        a = math.pi * 0.25 + math.pi * 0.5 * i
        mb.add_box("Tower_DarkTrim", (lh_x + 0.016 * math.cos(a), lan_y, lh_z + 0.016 * math.sin(a)), (0.0024, 0.019, 0.0024))

    # Conical roof + finial
    roof_y = lan_y + 0.016
    mb.add_frustum("Tower_Coral", (lh_x, roof_y, lh_z), 0.021, 0.002, 0.017, segs=32)
    mb.add_ellipsoid("Beacon_Core", (lh_x, roof_y + 0.010, lh_z), (0.0035, 0.005, 0.0035), rings=8, segs=16)
    mb.end_outline_group("Outline_Indigo", thickness=0.0016)

    # Door & glowing porthole windows (drawn on surface without burying them in outline)
    door_dir = v_norm((0.7, 0.0, 0.7))
    door_pos = (lh_x + door_dir[0] * 0.024, base_y + 0.026, lh_z + door_dir[2] * 0.024)
    mb.add_box("Tower_DarkTrim", door_pos, (0.012, 0.017, 0.006), ry=math.pi * 0.25)
    mb.add_box("Wood_Warm", (door_pos[0] + door_dir[0] * 0.001, door_pos[1], door_pos[2] + door_dir[2] * 0.001), (0.0085, 0.0135, 0.0055), ry=math.pi * 0.25)

    for win_y, ang in [(base_y + 0.052, 0.78), (base_y + 0.078, 0.78), (base_y + 0.065, -0.6)]:
        wx = lh_x + 0.021 * math.sin(ang)
        wz = lh_z + 0.021 * math.cos(ang)
        mb.add_ellipsoid("Tower_DarkTrim", (wx, win_y, wz), (0.0052, 0.0052, 0.0052), rings=8, segs=16)
        mb.add_ellipsoid("Beacon_Glow", (wx + 0.0016 * math.sin(ang), win_y, wz + 0.0016 * math.cos(ang)), (0.0036, 0.0036, 0.0036), rings=8, segs=16)

    # Soft translucent unlit light beams
    beam_len = 0.082
    for beam_ang in [0.65, 0.65 + math.pi]:
        b_segs = 24
        r_near, r_far = 0.0065, 0.023
        n_ring, f_ring = [], []
        perp = (math.cos(beam_ang), 0.0, -math.sin(beam_ang))
        fwd = (math.sin(beam_ang), 0.0, math.cos(beam_ang))
        c_near = (lh_x + fwd[0] * 0.016, lan_y, lh_z + fwd[2] * 0.016)
        c_far = (lh_x + fwd[0] * (0.016 + beam_len), lan_y - 0.003, lh_z + fwd[2] * (0.016 + beam_len))
        for i in range(b_segs):
            t = 2.0 * math.pi * i / b_segs
            ct, st = math.cos(t), math.sin(t)
            n_ring.append(v_add(c_near, (perp[0] * ct * r_near, st * r_near, perp[2] * ct * r_near)))
            f_ring.append(v_add(c_far, (perp[0] * ct * r_far, st * r_far, perp[2] * ct * r_far)))
        for i in range(b_segs):
            j = (i + 1) % b_segs
            mb.add_quad("Beacon_Beam", n_ring[i], f_ring[i], f_ring[j], n_ring[j])

    # =========================================================================
    # 5. HERO CHARACTER: SMOOTH OUTLINED POLAR BEAR CUB (冰川熊)
    # =========================================================================
    bx, by, bz = -0.028, top_y + 0.018, 0.046
    bear_yaw = 0.45

    # Contact shadow under bear
    mb.add_frustum("Contact_Shadow", (bx + 0.003, top_y + 0.0022, bz + 0.003), 0.022, 0.022, 0.0015, segs=24)

    def bear_pt(lx: float, ly: float, lz: float) -> Vec3:
        p = rot_y((lx, ly, lz), bear_yaw)
        return (bx + p[0], by + p[1], bz + p[2])

    mb.begin_outline_group()
    mb.add_ellipsoid("Bear_Fur", bear_pt(0.0, 0.0, 0.0), (0.016, 0.018, 0.015), rings=14, segs=24, ry=bear_yaw)
    mb.add_ellipsoid("Bear_Shadow", bear_pt(0.0, -0.008, -0.014), (0.005, 0.005, 0.005), rings=8, segs=14)
    for sx in (-1.0, 1.0):
        mb.add_ellipsoid("Bear_Fur", bear_pt(sx * 0.011, -0.012, 0.011), (0.0065, 0.005, 0.009), rings=10, segs=18, ry=bear_yaw)
        mb.add_ellipsoid("Bear_Fur", bear_pt(sx * 0.014, 0.001, 0.007), (0.0055, 0.009, 0.0055), rings=10, segs=18, rz=sx * 0.35, ry=bear_yaw)
    mb.add_torus("Bear_Scarf", bear_pt(0.0, 0.014, 0.0), 0.012, 0.0036, major_segs=24, minor_segs=10, ry=bear_yaw)
    mb.add_box("Bear_Scarf_Stripe", bear_pt(0.008, 0.009, 0.012), (0.0055, 0.013, 0.0035), rx=-0.25, ry=bear_yaw)
    mb.add_ellipsoid("Bear_Fur", bear_pt(0.0, 0.027, 0.003), (0.015, 0.0135, 0.014), rings=14, segs=24, ry=bear_yaw)
    mb.add_ellipsoid("Bear_Fur", bear_pt(0.0, 0.024, 0.015), (0.007, 0.0055, 0.006), rings=10, segs=18, ry=bear_yaw)
    for sx in (-1.0, 1.0):
        mb.add_ellipsoid("Bear_Fur", bear_pt(sx * 0.010, 0.038, 0.001), (0.0045, 0.0045, 0.0035), rings=8, segs=14, ry=bear_yaw)
    mb.end_outline_group("Outline_Indigo", thickness=0.0014)

    # Facial features & paw blush (on top of fur, un-outlined for crispness)
    mb.add_ellipsoid("Bear_Dark", bear_pt(0.0, 0.026, 0.0205), (0.0025, 0.0018, 0.002), rings=6, segs=12)
    for sx in (-1.0, 1.0):
        mb.add_ellipsoid("Bear_Dark", bear_pt(sx * 0.006, 0.029, 0.0155), (0.0019, 0.0021, 0.0018), rings=6, segs=12)
        mb.add_ellipsoid("Bear_Blush", bear_pt(sx * 0.0095, 0.0245, 0.013), (0.0028, 0.0018, 0.0015), rings=6, segs=10)
        mb.add_ellipsoid("Bear_Blush", bear_pt(sx * 0.010, 0.038, 0.0035), (0.0025, 0.0025, 0.0018), rings=6, segs=10, ry=bear_yaw)
        mb.add_ellipsoid("Bear_Blush", bear_pt(sx * 0.011, -0.012, 0.018), (0.0035, 0.003, 0.002), rings=6, segs=10, ry=bear_yaw)

    # =========================================================================
    # 6. SUPPORTING PROPS (DOCK, TOY BOAT, OUTLINED PINES, LANTERN, SPARKLES)
    # =========================================================================
    dock_ang = 0.72
    mb.begin_outline_group()
    for p_i in range(4):
        d = 0.010 + p_i * 0.0075
        px = 0.002 + d * math.sin(dock_ang)
        pz = 0.014 + d * math.cos(dock_ang)
        mb.add_box("Wood_Warm", (px, top_y + 0.0085, pz), (0.018, 0.0028, 0.0055), ry=dock_ang)
    for sx in (-0.008, 0.008):
        px = 0.002 + 0.034 * math.sin(dock_ang) + sx * math.cos(dock_ang)
        pz = 0.014 + 0.034 * math.cos(dock_ang) - sx * math.sin(dock_ang)
        mb.add_frustum("Wood_Dark", (px, top_y + 0.010, pz), 0.0022, 0.0020, 0.014, segs=12)
    mb.end_outline_group("Outline_Indigo", thickness=0.0010)

    # Outlined tiny yellow & coral toy boat in pond
    boat_c = (0.028, top_y + 0.0062, 0.042)
    mb.begin_outline_group()
    mb.add_ellipsoid("Boat_Yellow", boat_c, (0.012, 0.0045, 0.0065), rings=10, segs=18, ry=-0.4)
    mb.add_box("Tower_Coral", (boat_c[0], boat_c[1] + 0.0055, boat_c[2]), (0.008, 0.006, 0.006), ry=-0.4)
    mb.add_box("Tower_Cream", (boat_c[0], boat_c[1] + 0.009, boat_c[2]), (0.004, 0.004, 0.004), ry=-0.4)
    mb.end_outline_group("Outline_Indigo", thickness=0.0010)

    # Smooth outlined snow-dusted arctic pine trees + contact shadows
    for tx, tz, sc in [(0.048, -0.055, 1.0), (0.072, -0.032, 0.78), (-0.078, 0.024, 0.85)]:
        mb.add_frustum("Contact_Shadow", (tx + 0.002, top_y + 0.002, tz + 0.002), 0.016 * sc, 0.016 * sc, 0.0015, segs=20)
        mb.begin_outline_group()
        mb.add_frustum("Wood_Dark", (tx, top_y + 0.008 * sc, tz), 0.003 * sc, 0.0025 * sc, 0.016 * sc, segs=14)
        mb.add_frustum("Pine_Dark", (tx, top_y + 0.020 * sc, tz), 0.015 * sc, 0.003 * sc, 0.020 * sc, segs=24)
        mb.add_frustum("Pine_Light", (tx, top_y + 0.032 * sc, tz), 0.011 * sc, 0.002 * sc, 0.018 * sc, segs=24)
        mb.add_frustum("Snow_Top", (tx, top_y + 0.040 * sc, tz), 0.006 * sc, 0.001 * sc, 0.010 * sc, segs=24)
        mb.end_outline_group("Outline_Cobalt", thickness=0.0012)

    # Cozy warm lantern post
    lx, lz = 0.002, 0.002
    mb.begin_outline_group()
    mb.add_frustum("Tower_DarkTrim", (lx, top_y + 0.014, lz), 0.0022, 0.0016, 0.028, segs=14)
    mb.add_box("Tower_DarkTrim", (lx + 0.004, top_y + 0.027, lz), (0.010, 0.0022, 0.0022))
    mb.add_ellipsoid("Beacon_Glow", (lx + 0.008, top_y + 0.023, lz), (0.0038, 0.0045, 0.0038), rings=8, segs=14)
    mb.end_outline_group("Outline_Indigo", thickness=0.0009)

    # Peripheral floating icebergs with outlines
    for fx, fy, fz, fr in [(-0.115, -0.045, 0.072, 0.014), (0.118, -0.042, -0.068, 0.016), (0.095, -0.052, 0.095, 0.012)]:
        mb.begin_outline_group()
        mb.add_faceted_spire("Ice_Bright", "Ice_Deep", (fx, fy, fz), fr, fr * 1.1, sides=7, twist=fx * 20.0)
        mb.add_frustum("Snow_Top", (fx, fy + fr * 0.15, fz), fr * 0.9, fr * 0.85, fr * 0.25, segs=14)
        mb.end_outline_group("Outline_Cobalt", thickness=0.0011)

    # Floating 4-point sparkle stars around lighthouse & bear (just like fruit_tv_room.glb!)
    mb.add_sparkle_star("Sparkle_Gold", (lh_x + 0.032, lan_y + 0.014, lh_z + 0.024), 0.0075, ry=0.4)
    mb.add_sparkle_star("Sparkle_Gold", (lh_x - 0.028, lan_y - 0.004, lh_z + 0.028), 0.0055, ry=-0.3)
    mb.add_sparkle_star("Sparkle_Gold", (bx + 0.024, by + 0.036, bz + 0.012), 0.0050, ry=0.6)

    n_mats, n_tris, n_bytes = mb.build_glb(out_path)
    print(f"Generated {out_path}")
    print(f"  Materials (KHR_materials_unlit): {n_mats}")
    print(f"  Triangles: {n_tris}")
    print(f"  File size: {n_bytes / 1024:.1f} KB")


if __name__ == "__main__":
    build_scene("app/src/main/assets/models/glacier_bear_lighthouse.glb")
