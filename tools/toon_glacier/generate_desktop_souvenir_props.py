#!/usr/bin/env python3
"""
Generator for the 6 lightweight desktop Volume souvenir `.glb` props:
1. souvenir_glacier_aurora.glb
2. souvenir_watermill_warmth.glb
3. souvenir_alpine_lift.glb
4. souvenir_savanna_oasis.glb
5. souvenir_rainforest_parrots.glb
6. souvenir_mini_fish.glb

Uses the same pure-Python `toon_glb_core` storybook pipeline (`KHR_materials_unlit`,
inverted-hull `Outline_Navy` ink outlines, unified storybook palette, compact PNG glows)
with vertex deduplication, uint16 indices, and glTF mesh instancing (`mesh_ref`)
so total asset size stays well under 80 KB.
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys
from typing import Dict, List, Tuple

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from toon_glb_core import (  # noqa: E402
    MeshPart,
    PALETTE,
    ToonGlbScene,
    Vec3,
    encode_rgba_png,
    hex_rgb_u8,
)

MODELS_DIR = os.path.join(REPO_ROOT, "app", "src", "main", "assets", "models")


def export_compact_glb(
    scene: ToonGlbScene,
    out_path: str,
    mesh_aliases: Dict[str, str] | None = None,
) -> dict:
    """Exports a `ToonGlbScene` to glTF 2.0 `.glb` with vertex dedup, uint16 indices & mesh instancing."""
    aliases = mesh_aliases or {}
    bin_chunks: List[bytes] = []
    buffer_views: List[dict] = []
    accessors: List[dict] = []
    meshes: List[dict] = []
    nodes: List[dict] = [{"name": scene.root_name, "children": []}]
    node_idx_by_name: Dict[str, int] = {scene.root_name: 0}
    mesh_idx_by_part: Dict[str, int] = {}

    used_mat_names: List[str] = []
    for pname in scene.part_order:
        for mname, (_, _, _, idx) in scene.parts[pname].buckets.items():
            if idx and mname not in used_mat_names:
                used_mat_names.append(mname)
    mat_idx_map = {m: i for i, m in enumerate(used_mat_names)}
    materials = [scene.materials[m] for m in used_mat_names]

    byte_offset = 0
    total_tris = 0
    g_min = [1e9, 1e9, 1e9]
    g_max = [-1e9, -1e9, -1e9]

    def append_chunk(raw: bytes, target: int | None = None) -> int:
        nonlocal byte_offset
        bv = len(buffer_views)
        entry: dict = {"buffer": 0, "byteOffset": byte_offset, "byteLength": len(raw)}
        if target is not None:
            entry["target"] = target
        buffer_views.append(entry)
        bin_chunks.append(raw)
        byte_offset += len(raw)
        pad = (4 - (byte_offset % 4)) % 4
        if pad:
            bin_chunks.append(b"\x00" * pad)
            byte_offset += pad
        return bv

    gltf_images = []
    gltf_textures = []
    for idx_img, png_data in enumerate(scene.images):
        bv = append_chunk(png_data)
        gltf_images.append({"bufferView": bv, "mimeType": "image/png"})
        gltf_textures.append({"source": idx_img})

    for pname in scene.part_order:
        p = scene.parts[pname]
        alias_target = aliases.get(pname)
        node_dict: dict = {"name": pname}
        if p.translation != (0.0, 0.0, 0.0):
            node_dict["translation"] = list(p.translation)

        if alias_target and alias_target in mesh_idx_by_part:
            node_dict["mesh"] = mesh_idx_by_part[alias_target]
        else:
            primitives = []
            for mname, (pos, nrm, uvs, idx) in p.buckets.items():
                if not idx:
                    continue
                total_tris += len(idx) // 3
                dedup_pos: List[Tuple[float, float, float]] = []
                dedup_nrm: List[Tuple[float, float, float]] = []
                dedup_uv: List[Tuple[float, float]] = []
                dedup_idx: List[int] = []
                vert_map: Dict[Tuple[float, ...], int] = {}
                for old_i in idx:
                    pt = pos[old_i]
                    nm = nrm[old_i]
                    uv = uvs[old_i]
                    key = (
                        round(pt[0], 5), round(pt[1], 5), round(pt[2], 5),
                        round(nm[0], 4), round(nm[1], 4), round(nm[2], 4),
                        round(uv[0], 4), round(uv[1], 4),
                    )
                    vi = vert_map.get(key)
                    if vi is None:
                        vi = len(dedup_pos)
                        vert_map[key] = vi
                        dedup_pos.append(pt)
                        dedup_nrm.append(nm)
                        dedup_uv.append(uv)
                    dedup_idx.append(vi)

                xs = [pt[0] for pt in dedup_pos]
                ys = [pt[1] for pt in dedup_pos]
                zs = [pt[2] for pt in dedup_pos]
                p_min = [min(xs), min(ys), min(zs)]
                p_max = [max(xs), max(ys), max(zs)]
                tx, ty, tz = p.translation
                for k in range(3):
                    off = (tx, ty, tz)[k]
                    g_min[k] = min(g_min[k], p_min[k] + off)
                    g_max[k] = max(g_max[k], p_max[k] + off)

                bv_pos = append_chunk(struct.pack(f"<{len(dedup_pos) * 3}f", *[c for pt in dedup_pos for c in pt]), 34962)
                acc_pos = len(accessors)
                accessors.append({"bufferView": bv_pos, "componentType": 5126, "count": len(dedup_pos), "type": "VEC3", "min": p_min, "max": p_max})

                bv_nrm = append_chunk(struct.pack(f"<{len(dedup_nrm) * 3}f", *[c for pt in dedup_nrm for c in pt]), 34962)
                acc_nrm = len(accessors)
                accessors.append({"bufferView": bv_nrm, "componentType": 5126, "count": len(dedup_nrm), "type": "VEC3"})

                bv_uv = append_chunk(struct.pack(f"<{len(dedup_uv) * 2}f", *[c for pt in dedup_uv for c in pt]), 34962)
                acc_uv = len(accessors)
                accessors.append({"bufferView": bv_uv, "componentType": 5126, "count": len(dedup_uv), "type": "VEC2"})

                bv_idx = append_chunk(struct.pack(f"<{len(dedup_idx)}H", *dedup_idx), 34963)
                acc_idx = len(accessors)
                accessors.append({"bufferView": bv_idx, "componentType": 5123, "count": len(dedup_idx), "type": "SCALAR"})

                primitives.append({
                    "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm, "TEXCOORD_0": acc_uv},
                    "indices": acc_idx,
                    "material": mat_idx_map[mname],
                    "mode": 4,
                })

            if primitives:
                mesh_idx = len(meshes)
                meshes.append({"name": f"{pname}_mesh", "primitives": primitives})
                node_dict["mesh"] = mesh_idx
                mesh_idx_by_part[pname] = mesh_idx

        n_idx = len(nodes)
        nodes.append(node_dict)
        node_idx_by_name[pname] = n_idx

    for pname in scene.part_order:
        p = scene.parts[pname]
        parent_idx = node_idx_by_name.get(p.parent, 0) if p.parent else 0
        nodes[parent_idx].setdefault("children", []).append(node_idx_by_name[pname])

    bin_blob = b"".join(bin_chunks)
    bin_pad = (4 - (len(bin_blob) % 4)) % 4
    bin_blob += b"\x00" * bin_pad

    gltf: dict = {
        "asset": {"version": "2.0", "generator": "ObjectionXR ToonGlbScene Compact"},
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

    return {
        "file": out_path,
        "triangles": total_tris,
        "materials": len(materials),
        "nodes": [n["name"] for n in nodes],
        "boundsMin": [round(v, 4) for v in g_min],
        "boundsMax": [round(v, 4) for v in g_max],
        "sizeKB": round(total_length / 1024.0, 1),
    }


def build_aurora_ribbon_png(w: int = 16, h: int = 8, hex_color: str = "#7CE6C4", peak_alpha: int = 215) -> bytes:
    r, g, b = hex_rgb_u8(hex_color)
    buf = bytearray(w * h * 4)
    for py in range(h):
        v = py / float(max(1, h - 1))
        vert = (math.sin(v * math.pi) ** 0.85) * (0.65 + 0.35 * (1.0 - v))
        for px in range(w):
            u = px / float(max(1, w - 1))
            horiz = math.sin(u * math.pi) ** 0.75
            a = max(0, min(255, int(peak_alpha * vert * horiz)))
            idx = (py * w + px) * 4
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = a
    return encode_rgba_png(w, h, buf)


def build_radial_glow_png(size: int = 20, hex_color: str = "#FFE678", peak_alpha: int = 215) -> bytes:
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
                falloff = math.exp(-dist2 * 4.2) * (1.0 - dist2)
                a = max(0, min(255, int(peak_alpha * falloff)))
            idx = (py * size + px) * 4
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = a
    return encode_rgba_png(size, size, buf)


def add_cross_glow(part: MeshPart, mat: str, center: Vec3, radius: float) -> None:
    cx, cy, cz = center
    part.add_quad(
        mat,
        (cx - radius, cy - radius, cz),
        (cx + radius, cy - radius, cz),
        (cx + radius, cy + radius, cz),
        (cx - radius, cy + radius, cz),
    )
    part.add_quad(
        mat,
        (cx, cy - radius, cz - radius),
        (cx, cy - radius, cz + radius),
        (cx, cy + radius, cz + radius),
        (cx, cy + radius, cz - radius),
    )


def add_octahedron(part: MeshPart, mat: str, center: Vec3, radii: Vec3) -> None:
    cx, cy, cz = center
    rx, ry, rz = radii
    top = (cx, cy + ry, cz)
    bot = (cx, cy - ry, cz)
    ring = [
        (cx + rx, cy, cz),
        (cx, cy, cz + rz),
        (cx - rx, cy, cz),
        (cx, cy, cz - rz),
    ]
    for i in range(4):
        n = (i + 1) % 4
        part.add_tri(mat, top, ring[n], ring[i])
        part.add_tri(mat, bot, ring[i], ring[n])


def add_double_sided_blade(part: MeshPart, mat: str, a: Vec3, b: Vec3, c: Vec3) -> None:
    part.add_tri(mat, a, b, c)
    part.add_tri(mat, a, c, b)


def add_vertical_curtain(part: MeshPart, mat: str, spine: List[Vec3], heights: List[float]) -> None:
    n = len(spine)
    for i in range(n - 1):
        p0, p1 = spine[i], spine[i + 1]
        h0, h1 = heights[i], heights[i + 1]
        b0 = (p0[0], p0[1], p0[2])
        t0 = (p0[0], p0[1] + h0, p0[2])
        b1 = (p1[0], p1[1], p1[2])
        t1 = (p1[0], p1[1] + h1, p1[2])
        u0 = i / max(1, n - 1)
        u1 = (i + 1) / max(1, n - 1)
        part.add_quad(mat, b0, b1, t1, t0, (u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))


def add_flat_annulus(part: MeshPart, mat: str, r_inner: float, r_outer: float, segs: int = 8) -> None:
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        part.add_quad(
            mat,
            (r_inner * c0, 0.0, r_inner * s0),
            (r_outer * c0, 0.0, r_outer * s0),
            (r_outer * c1, 0.0, r_outer * s1),
            (r_inner * c1, 0.0, r_inner * s1),
        )


def generate_glacier_aurora(out_path: str) -> dict:
    scene = ToonGlbScene("SouvenirGlacierAurora")
    variants = [
        ("aurora_emerald", "#4BF2B8", "#4EE3F5"),
        ("aurora_violet", "#C388FF", "#FF8AE2"),
        ("aurora_golden_dawn", "#FFE07D", "#FF926B"),
    ]
    for idx, (part_name, pri_hex, acc_hex) in enumerate(variants):
        pri_mat = f"{part_name}_pri"
        acc_mat = f"{part_name}_acc"
        scene.define_material(
            pri_mat, pri_hex, alpha=0.95, double_sided=True,
            png_bytes=build_aurora_ribbon_png(16, 8, pri_hex, peak_alpha=215),
        )
        scene.define_material(
            acc_mat, acc_hex, alpha=0.95, double_sided=True,
            png_bytes=build_aurora_ribbon_png(16, 8, acc_hex, peak_alpha=195),
        )
        part = scene.part(part_name)
        phase = idx * 0.45
        pri_spine: List[Vec3] = []
        pri_h: List[float] = []
        for i in range(6):
            t = i / 5.0
            x = -1.92 + 3.84 * t
            y = 2.18 + 0.24 * math.sin(t * math.pi + phase * 0.3) + 0.07 * math.sin(t * math.pi * 2.5)
            z = -1.24 - 0.24 * math.sin(t * math.pi * 1.15)
            h = 0.24 + 0.26 * math.sin(t * math.pi)
            pri_spine.append((x, y, z))
            pri_h.append(h)
        add_vertical_curtain(part, pri_mat, pri_spine, pri_h)

        acc_spine: List[Vec3] = []
        acc_h: List[float] = []
        for i in range(5):
            t = i / 4.0
            x = -1.38 + 2.86 * t
            y = 2.26 + 0.18 * math.cos(t * math.pi * 1.3 + phase) + 0.06 * math.sin(t * math.pi * 2.1)
            z = -0.96 - 0.28 * math.sin(t * math.pi * 0.9)
            h = 0.20 + 0.22 * math.sin(t * math.pi)
            acc_spine.append((x, y, z))
            acc_h.append(h)
        add_vertical_curtain(part, acc_mat, acc_spine, acc_h)

    return export_compact_glb(scene, out_path)


def generate_watermill_warmth(out_path: str) -> dict:
    scene = ToonGlbScene("SouvenirWatermillWarmth")
    scene.define_material("Warm_Light", PALETTE["Warm_Light"])
    warm_glow = build_radial_glow_png(20, "#FFD966", peak_alpha=215)
    amber_glow = build_radial_glow_png(20, "#FFB338", peak_alpha=205)
    scene.define_material("Warm_Halo", "#FFD966", alpha=0.95, double_sided=True, png_bytes=warm_glow)
    scene.define_material("Amber_Halo", "#FFB338", alpha=0.95, double_sided=True, png_bytes=amber_glow)

    halos = scene.part("warm_lantern_halos")
    for pos, rad in [
        ((-0.32, 1.16, -0.20), 0.28),
        ((0.22, 1.16, -0.20), 0.26),
        ((-0.06, 1.56, -0.32), 0.24),
        ((-1.15, 0.94, 0.86), 0.24),
        ((0.55, 0.94, 0.86), 0.24),
    ]:
        add_cross_glow(halos, "Amber_Halo", pos, rad)

    orb0 = scene.part("firefly_orb_0")
    add_octahedron(orb0, "Warm_Light", (0.0, 0.0, 0.0), (0.045, 0.045, 0.045))
    add_cross_glow(orb0, "Warm_Halo", (0.0, 0.0, 0.0), 0.20)
    for idx in range(1, 4):
        scene.part(f"firefly_orb_{idx}")

    aliases = {f"firefly_orb_{idx}": "firefly_orb_0" for idx in range(1, 4)}
    return export_compact_glb(scene, out_path, mesh_aliases=aliases)


def generate_alpine_lift(out_path: str) -> dict:
    scene = ToonGlbScene("SouvenirAlpineLift")
    scene.define_material("Outline_Navy", PALETTE["Outline_Navy"])
    scene.define_material("Warm_Wood", PALETTE["Warm_Wood"])
    scene.define_material("Coral_Red", PALETTE["Coral_Red"])
    scene.define_material("Snow_Cream", PALETTE["Snow_Cream"])
    scene.define_material("Warm_Light", PALETTE["Warm_Light"])
    amber_glow = build_radial_glow_png(20, "#FFB338", peak_alpha=205)
    scene.define_material("Chalet_Halo", "#FFB338", alpha=0.95, double_sided=True, png_bytes=amber_glow)

    towers = scene.part("lift_cable_towers")
    towers.begin_outline()
    for tx, y_bot, y_top, tz in [
        (-1.45, 1.18, 1.80, -0.45),
        (1.30, 1.40, 2.02, -0.58),
    ]:
        h = y_top - y_bot
        yc = (y_bot + y_top) * 0.5
        towers.add_frustum("Warm_Wood", (tx, yc, tz), 0.045, 0.032, h, segs=3, cap_top=True, cap_bottom=False)
    towers.end_outline("Outline_Navy", thickness=0.012)
    dx = 1.30 - (-1.45)
    dy = 2.00 - 1.78
    dz = -0.58 - (-0.45)
    cable_len = math.sqrt(dx * dx + dy * dy + dz * dz)
    cx, cy, cz = (-1.45 + 1.30) * 0.5, (1.78 + 2.00) * 0.5, (-0.45 - 0.58) * 0.5
    yaw = math.atan2(-dz, dx)
    pitch_z = math.atan2(dy, math.sqrt(dx * dx + dz * dz))
    towers.add_box("Outline_Navy", (cx, cy, cz), (cable_len, 0.018, 0.018), ry=yaw, rz=pitch_z)

    gondola = scene.part("lift_gondola")
    gondola.begin_outline()
    gondola.add_box("Coral_Red", (0.0, -0.10, 0.0), (0.22, 0.17, 0.16))
    gondola.end_outline("Outline_Navy", thickness=0.012)
    gondola.add_box("Outline_Navy", (0.0, 0.04, 0.0), (0.025, 0.11, 0.025))
    gondola.add_box("Warm_Light", (0.0, -0.09, 0.0), (0.14, 0.08, 0.172))

    glow = scene.part("chalet_hearth_glow")
    add_cross_glow(glow, "Chalet_Halo", (0.95, 1.02, 0.95), 0.25)
    add_cross_glow(glow, "Chalet_Halo", (1.35, 1.02, 0.95), 0.25)

    smoke0 = scene.part("chalet_smoke_0")
    smoke0.begin_outline()
    add_octahedron(smoke0, "Snow_Cream", (0.0, 0.0, 0.0), (0.095, 0.082, 0.095))
    smoke0.end_outline("Outline_Navy", thickness=0.010)
    scene.part("chalet_smoke_1")
    scene.part("chalet_smoke_2")

    aliases = {"chalet_smoke_1": "chalet_smoke_0", "chalet_smoke_2": "chalet_smoke_0"}
    return export_compact_glb(scene, out_path, mesh_aliases=aliases)


def generate_savanna_oasis(out_path: str) -> dict:
    scene = ToonGlbScene("SouvenirSavannaOasis")
    scene.define_material("Outline_Navy", PALETTE["Outline_Navy"])
    scene.define_material("Snow_Cream", PALETTE["Snow_Cream"])
    scene.define_material("Coral_Red", PALETTE["Coral_Red"])
    scene.define_material("Warm_Light", PALETTE["Warm_Light"])
    scene.define_material("Melt_Teal", PALETTE["Melt_Teal"], alpha=0.65, double_sided=True)
    tent_glow = build_radial_glow_png(20, "#FFB338", peak_alpha=215)
    scene.define_material("Tent_Halo", "#FFB338", alpha=0.95, double_sided=True, png_bytes=tent_glow)

    tent = scene.part("safari_tent_camp")
    tx, ty, tz = 1.62, 0.09, 1.22
    yaw = -0.58
    cy, sy = math.cos(yaw), math.sin(yaw)

    def wp(lx: float, ly: float, lz: float) -> Vec3:
        return (tx + lx * cy + lz * sy, ty + ly, tz - lx * sy + lz * cy)

    tent.begin_outline()
    fl, fr, bl, br = wp(-0.24, 0.0, -0.26), wp(0.24, 0.0, -0.26), wp(-0.24, 0.0, 0.26), wp(0.24, 0.0, 0.26)
    rf, rb = wp(0.0, 0.38, -0.26), wp(0.0, 0.38, 0.26)
    tent.add_quad("Snow_Cream", fl, bl, rb, rf)
    tent.add_quad("Coral_Red", fr, rf, rb, br)
    tent.add_tri("Snow_Cream", fl, rf, fr)
    tent.add_tri("Snow_Cream", br, rb, bl)
    tent.end_outline("Outline_Navy", thickness=0.014)
    tent.add_tri("Warm_Light", wp(-0.11, 0.01, -0.268), wp(0.0, 0.24, -0.268), wp(0.11, 0.01, -0.268))

    glow = scene.part("tent_lantern_glow")
    add_cross_glow(glow, "Tent_Halo", wp(0.0, 0.16, -0.28), 0.32)

    for idx, (r_in, r_out) in enumerate(((0.32, 0.38), (0.52, 0.59))):
        ripple = scene.part(f"oasis_ripple_{idx}")
        add_flat_annulus(ripple, "Melt_Teal", r_in, r_out, segs=8)

    return export_compact_glb(scene, out_path)


def _add_mini_parrot(part: MeshPart, body_mat: str, wing_mat: str) -> None:
    part.begin_outline()
    add_octahedron(part, body_mat, (0.0, 0.0, 0.0), (0.068, 0.056, 0.115))
    part.end_outline("Outline_Navy", thickness=0.010)
    add_double_sided_blade(part, wing_mat, (-0.03, 0.01, 0.03), (-0.15, 0.04, -0.02), (-0.04, 0.0, -0.06))
    add_double_sided_blade(part, wing_mat, (0.03, 0.01, 0.03), (0.04, 0.0, -0.06), (0.15, 0.04, -0.02))
    add_double_sided_blade(part, wing_mat, (-0.025, 0.0, -0.09), (0.025, 0.0, -0.09), (0.0, -0.02, -0.20))
    add_octahedron(part, "Sub_Yellow", (0.0, 0.02, 0.125), (0.018, 0.018, 0.028))


def generate_rainforest_parrots(out_path: str) -> dict:
    scene = ToonGlbScene("SouvenirRainforestParrots")
    scene.define_material("Outline_Navy", PALETTE["Outline_Navy"])
    scene.define_material("Coral_Red", PALETTE["Coral_Red"])
    scene.define_material("Sub_Yellow", PALETTE["Sub_Yellow"], double_sided=True)
    scene.define_material("Crevice_Cyan", PALETTE["Crevice_Cyan"], double_sided=True)
    scene.define_material("Mint_Pine", PALETTE["Mint_Pine"], double_sided=True)
    gold_glow = build_radial_glow_png(20, "#FFE678", peak_alpha=215)
    scene.define_material("Treehouse_Halo", "#FFE678", alpha=0.95, double_sided=True, png_bytes=gold_glow)

    glow = scene.part("treehouse_warm_glow")
    add_cross_glow(glow, "Treehouse_Halo", (1.19, 1.92, 0.06), 0.30)
    add_cross_glow(glow, "Treehouse_Halo", (0.64, 1.92, -0.40), 0.26)

    p0 = scene.part("mini_parrot_0")
    _add_mini_parrot(p0, "Coral_Red", "Sub_Yellow")

    p1 = scene.part("mini_parrot_1")
    _add_mini_parrot(p1, "Crevice_Cyan", "Mint_Pine")

    return export_compact_glb(scene, out_path)


def generate_mini_fish(out_path: str) -> dict:
    scene = ToonGlbScene("SouvenirMiniFish")
    scene.define_material("Outline_Navy", PALETTE["Outline_Navy"])
    scene.define_material("Crevice_Cyan", PALETTE["Crevice_Cyan"], double_sided=True)
    scene.define_material("Coral_Red", PALETTE["Coral_Red"], double_sided=True)
    scene.define_material("Sub_Yellow", PALETTE["Sub_Yellow"], double_sided=True)
    scene.define_material("Bubble_Cyan", PALETTE["Moon_Blue"], alpha=0.72)

    for idx, body_mat in enumerate(("Crevice_Cyan", "Coral_Red", "Sub_Yellow")):
        fish = scene.part(f"mini_fish_{idx}")
        fish.begin_outline()
        add_octahedron(fish, body_mat, (0.01, 0.0, 0.0), (0.095, 0.048, 0.036))
        fish.end_outline("Outline_Navy", thickness=0.008)
        add_double_sided_blade(fish, body_mat, (-0.075, 0.0, 0.0), (-0.135, 0.045, 0.0), (-0.135, -0.045, 0.0))
        add_double_sided_blade(fish, body_mat, (0.03, 0.04, 0.0), (-0.03, 0.072, 0.0), (-0.04, 0.035, 0.0))

    b0 = scene.part("water_bubble_0")
    add_octahedron(b0, "Bubble_Cyan", (0.0, 0.0, 0.0), (0.026, 0.026, 0.026))
    add_octahedron(b0, "Bubble_Cyan", (0.025, 0.032, 0.01), (0.017, 0.017, 0.017))
    scene.part("water_bubble_1")
    scene.part("water_bubble_2")

    aliases = {"water_bubble_1": "water_bubble_0", "water_bubble_2": "water_bubble_0"}
    return export_compact_glb(scene, out_path, mesh_aliases=aliases)


def main() -> None:
    os.makedirs(MODELS_DIR, exist_ok=True)
    specs = [
        ("souvenir_glacier_aurora.glb", generate_glacier_aurora),
        ("souvenir_watermill_warmth.glb", generate_watermill_warmth),
        ("souvenir_alpine_lift.glb", generate_alpine_lift),
        ("souvenir_savanna_oasis.glb", generate_savanna_oasis),
        ("souvenir_rainforest_parrots.glb", generate_rainforest_parrots),
        ("souvenir_mini_fish.glb", generate_mini_fish),
    ]
    total_kb = 0.0
    for filename, builder in specs:
        out_path = os.path.join(MODELS_DIR, filename)
        info = builder(out_path)
        total_kb += info["sizeKB"]
        print(
            f"[OK] {filename}: {info['sizeKB']} KB, tris={info['triangles']}, "
            f"bounds={info['boundsMin']}..{info['boundsMax']}, nodes={info['nodes']}",
        )
    print(f"Total souvenir props size: {round(total_kb, 1)} KB")


if __name__ == "__main__":
    main()
