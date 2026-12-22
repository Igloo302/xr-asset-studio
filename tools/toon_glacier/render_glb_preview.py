#!/usr/bin/env python3
"""
Pure-Python stdlib Z-buffer software rasterizer for quick visual QA of Storybook Diorama GLBs.
Renders side-by-side multi-angle PNG previews with zero external dependencies.
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys
import zlib
from typing import List, Tuple


def load_glb_triangles(path: str) -> List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float], Tuple[int, int, int], bool, bool]]:
    with open(path, "rb") as f:
        f.read(12)
        jlen, _ = struct.unpack("<2I", f.read(8))
        g = json.loads(f.read(jlen).decode("utf-8"))
        blen, _ = struct.unpack("<2I", f.read(8))
        bin_data = f.read(blen)

    def read_acc(idx: int):
        a = g["accessors"][idx]
        bv = g["bufferViews"][a["bufferView"]]
        off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        cnt = a["count"]
        comp = {"VEC3": 3, "VEC4": 4, "VEC2": 2, "SCALAR": 1}[a["type"]]
        fmt = "<" + str(cnt * comp) + ("f" if a["componentType"] == 5126 else "I")
        raw = struct.unpack_from(fmt, bin_data, off)
        return list(raw) if comp == 1 else [raw[i : i + comp] for i in range(0, len(raw), comp)]

    def lin_to_srgb_u8(c: float) -> int:
        c = max(0.0, min(1.0, c))
        s = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055
        return max(0, min(255, int(s * 255.0 + 0.5)))

    tris = []
    mats = g.get("materials", [])
    for n in g["nodes"]:
        if "mesh" not in n:
            continue
        m = g["meshes"][n["mesh"]]
        for prim in m["primitives"]:
            mat = mats[prim["material"]] if "material" in prim else {}
            is_blend = mat.get("alphaMode") == "BLEND"
            double_sided = mat.get("doubleSided", False)
            pos = read_acc(prim["attributes"]["POSITION"])
            cols = read_acc(prim["attributes"]["COLOR_0"]) if "COLOR_0" in prim["attributes"] else None
            idx = read_acc(prim["indices"])
            for i in range(0, len(idx), 3):
                i0, i1, i2 = idx[i], idx[i + 1], idx[i + 2]
                if cols is not None:
                    c0, c1, c2 = cols[i0], cols[i1], cols[i2]
                    rgb = (
                        lin_to_srgb_u8((c0[0] + c1[0] + c2[0]) / 3.0),
                        lin_to_srgb_u8((c0[1] + c1[1] + c2[1]) / 3.0),
                        lin_to_srgb_u8((c0[2] + c1[2] + c2[2]) / 3.0),
                    )
                else:
                    rgb = (200, 200, 200)
                tris.append((pos[i0], pos[i1], pos[i2], rgb, is_blend, double_sided))
    return tris


def render_view(tris, width: int, height: int, yaw_deg: float, pitch_deg: float, zoom: float = 1.0) -> bytearray:
    bg = (42, 46, 66)
    buf = bytearray(width * height * 3)
    for p in range(0, len(buf), 3):
        buf[p] = bg[0]
        buf[p + 1] = bg[1]
        buf[p + 2] = bg[2]
    zbuf = [1e9] * (width * height)

    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    scale = min(width, height) * 0.145 * zoom
    cx_s = width * 0.5
    cy_s = height * 0.62

    def proj(p):
        x, y, z = p[0], p[1] - 0.85, p[2]
        x1 = x * cy + z * sy
        z1 = -x * sy + z * cy
        y2 = y * cp - z1 * sp
        z2 = y * sp + z1 * cp
        depth = 8.5 - z2
        inv = 8.5 / max(1.0, depth)
        return (cx_s + x1 * scale * inv, cy_s - y2 * scale * inv, depth)

    # Render opaque first, then blend
    for pass_blend in (False, True):
        for a, b, c, rgb, is_blend, double_sided in tris:
            if is_blend != pass_blend:
                continue
            p0 = proj(a)
            p1 = proj(b)
            p2 = proj(c)
            area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1])
            # Screen Y is downward, so front-facing CCW in 3D has negative 2D area
            if not double_sided and area >= 0.0:
                continue
            if abs(area) < 0.01:
                continue
            minx = max(0, int(min(p0[0], p1[0], p2[0])))
            maxx = min(width - 1, int(max(p0[0], p1[0], p2[0])))
            miny = max(0, int(min(p0[1], p1[1], p2[1])))
            maxy = min(height - 1, int(max(p0[1], p1[1], p2[1])))
            if minx > maxx or miny > maxy:
                continue
            inv_area = 1.0 / area
            x0, y0, z0 = p0
            x1, y1, z1 = p1
            x2, y2, z2 = p2
            r, g_c, b_c = rgb
            for py in range(miny, maxy + 1):
                sy_f = py + 0.5
                row_off = py * width
                for px in range(minx, maxx + 1):
                    sx_f = px + 0.5
                    w0 = ((x1 - sx_f) * (y2 - sy_f) - (x2 - sx_f) * (y1 - sy_f)) * inv_area
                    w1 = ((x2 - sx_f) * (y0 - sy_f) - (x0 - sx_f) * (y2 - sy_f)) * inv_area
                    w2 = 1.0 - w0 - w1
                    if w0 >= 0.0 and w1 >= 0.0 and w2 >= 0.0:
                        z = w0 * z0 + w1 * z1 + w2 * z2
                        idx = row_off + px
                        if z < zbuf[idx]:
                            off3 = idx * 3
                            if pass_blend:
                                buf[off3] = (buf[off3] * 2 + r) // 3
                                buf[off3 + 1] = (buf[off3 + 1] * 2 + g_c) // 3
                                buf[off3 + 2] = (buf[off3 + 2] * 2 + b_c) // 3
                            else:
                                zbuf[idx] = z
                                buf[off3] = r
                                buf[off3 + 1] = g_c
                                buf[off3 + 2] = b_c
    return buf


def save_rgb_png(path: str, w: int, h: int, rgb: bytearray) -> None:
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(rgb[y * stride : (y + 1) * stride])
    comp = zlib.compress(bytes(raw), level=6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


if __name__ == "__main__":
    glb_path = sys.argv[1]
    out_png = sys.argv[2]
    tris = load_glb_triangles(glb_path)
    w, h = 420, 340
    v1 = render_view(tris, w, h, yaw_deg=-18, pitch_deg=18, zoom=1.08)
    v2 = render_view(tris, w, h, yaw_deg=32, pitch_deg=22, zoom=1.08)
    # Stitch 2 angles side by side
    comb = bytearray(w * 2 * h * 3)
    for y in range(h):
        comb[y * w * 6 : y * w * 6 + w * 3] = v1[y * w * 3 : (y + 1) * w * 3]
        comb[y * w * 6 + w * 3 : (y + 1) * w * 6] = v2[y * w * 3 : (y + 1) * w * 3]
    save_rgb_png(out_png, w * 2, h, comb)
    print(f"Rendered {glb_path} ({len(tris)} tris) -> {out_png}")
