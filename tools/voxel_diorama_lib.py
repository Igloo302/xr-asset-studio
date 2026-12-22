#!/usr/bin/env python3
"""
Shared 3mm-level voxel grid, soft-AO baker, and GLB (KHR_materials_unlit + BLEND)
exporter for the ObjectionXR Glacier Series. Zero external dependencies.
"""

from __future__ import annotations

import json
import math
import os
import struct
from typing import Dict, List, Optional, Tuple

VOXEL = 0.003  # 3mm per voxel

# Material IDs in voxel grid (0 = air)
MAT_AIR = 0
MAT_SNOW_TOP = 1
MAT_SNOW_SIDE = 2
MAT_ICE_LIGHT = 3
MAT_ICE_MID = 4
MAT_ICE_DEEP = 5
MAT_ICE_SUBMERGED = 6
MAT_ROCK_LIGHT = 7
MAT_ROCK_DARK = 8
MAT_WOOD_LIGHT = 9
MAT_WOOD_DARK = 10
MAT_LH_RED = 11
MAT_LH_WHITE = 12
MAT_LH_DARK = 13
MAT_GLOW_WARM = 14
MAT_PENGUIN_BLACK = 15
MAT_PENGUIN_WHITE = 16
MAT_PENGUIN_ORANGE = 17
MAT_BOAT_HULL = 18
MAT_BOAT_CABIN = 19
MAT_FOAM = 20
MAT_CABIN_ORANGE = 21
MAT_METAL_GREY = 22
MAT_METAL_DARK = 23
MAT_SHIP_RED = 24
MAT_SHIP_DARK = 25
MAT_SOLAR_BLUE = 26
MAT_GLOW_CYAN = 27
MAT_PENGUIN_CHICK = 28

PALETTE_HEX: Dict[int, str] = {
    MAT_SNOW_TOP: "#f7fbff",
    MAT_SNOW_SIDE: "#e4effa",
    MAT_ICE_LIGHT: "#9edcf7",
    MAT_ICE_MID: "#5eb5e3",
    MAT_ICE_DEEP: "#2e7eb8",
    MAT_ICE_SUBMERGED: "#1c5b8c",
    MAT_ROCK_LIGHT: "#8c826b",
    MAT_ROCK_DARK: "#6b6250",
    MAT_WOOD_LIGHT: "#a87449",
    MAT_WOOD_DARK: "#6e4728",
    MAT_LH_RED: "#b82d28",
    MAT_LH_WHITE: "#f2efe9",
    MAT_LH_DARK: "#4a2420",
    MAT_GLOW_WARM: "#ffe375",
    MAT_PENGUIN_BLACK: "#1c222e",
    MAT_PENGUIN_WHITE: "#f5f8fc",
    MAT_PENGUIN_ORANGE: "#f29a24",
    MAT_BOAT_HULL: "#694128",
    MAT_BOAT_CABIN: "#e8edf2",
    MAT_FOAM: "#d6f6ff",
    MAT_CABIN_ORANGE: "#e86a2c",
    MAT_METAL_GREY: "#9aa8b8",
    MAT_METAL_DARK: "#3f4954",
    MAT_SHIP_RED: "#c4342d",
    MAT_SHIP_DARK: "#242c36",
    MAT_SOLAR_BLUE: "#1f4e8c",
    MAT_GLOW_CYAN: "#7ef5ff",
    MAT_PENGUIN_CHICK: "#9aa5b5",
}

EMISSIVE_MATS = {MAT_GLOW_WARM, MAT_GLOW_CYAN}


def srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgb(hex_str: str) -> Tuple[float, float, float]:
    h = hex_str.lstrip("#")
    return (
        srgb_to_linear(int(h[0:2], 16) / 255.0),
        srgb_to_linear(int(h[2:4], 16) / 255.0),
        srgb_to_linear(int(h[4:6], 16) / 255.0),
    )


def hex_to_linear_rgba(hex_str: str, alpha: float) -> Tuple[float, float, float, float]:
    r, g, b = hex_to_linear_rgb(hex_str)
    return (r, g, b, alpha)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def hash2d(x: int, z: int) -> float:
    n = (x * 374761393 + z * 668265263) ^ 0x5BF03635
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def value_noise2d(x: float, z: float) -> float:
    ix = math.floor(x)
    iz = math.floor(z)
    fx = x - ix
    fz = z - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uz = fz * fz * (3.0 - 2.0 * fz)
    a = hash2d(ix, iz)
    b = hash2d(ix + 1, iz)
    c = hash2d(ix, iz + 1)
    d = hash2d(ix + 1, iz + 1)
    return a + (b - a) * ux + (c - a) * uz + (a - b - c + d) * ux * uz


def fbm2d(x: float, z: float, octaves: int = 3) -> float:
    val = 0.0
    amp = 0.5
    freq = 1.0
    for _ in range(octaves):
        val += amp * value_noise2d(x * freq, z * freq)
        freq *= 2.03
        amp *= 0.5
    return val


class VoxelGrid:
    def __init__(self, nx: int, ny: int, nz: int, water_y: int = 14) -> None:
        self.nx = nx
        self.ny = ny
        self.nz = nz
        self.water_y = water_y
        self.data = bytearray(nx * ny * nz)

    def get(self, x: int, y: int, z: int) -> int:
        if 0 <= x < self.nx and 0 <= y < self.ny and 0 <= z < self.nz:
            return self.data[(y * self.nz + z) * self.nx + x]
        return MAT_AIR

    def set(self, x: int, y: int, z: int, mat: int) -> None:
        if 0 <= x < self.nx and 0 <= y < self.ny and 0 <= z < self.nz:
            self.data[(y * self.nz + z) * self.nx + x] = mat

    def fill_box(self, x0: int, y0: int, z0: int, x1: int, y1: int, z1: int, mat: int) -> None:
        for y in range(max(0, y0), min(self.ny, y1 + 1)):
            for z in range(max(0, z0), min(self.nz, z1 + 1)):
                row = (y * self.nz + z) * self.nx
                for x in range(max(0, x0), min(self.nx, x1 + 1)):
                    self.data[row + x] = mat

    def fill_cyl(self, cx: int, cz: int, y0: int, y1: int, r: float, mat: int) -> None:
        ri = int(math.ceil(r))
        for y in range(max(0, y0), min(self.ny, y1 + 1)):
            for dz in range(-ri, ri + 1):
                for dx in range(-ri, ri + 1):
                    if dx * dx + dz * dz <= (r + 0.15) ** 2:
                        self.set(cx + dx, y, cz + dz, mat)


def populate_terrain_columns(grid: VoxelGrid, heights: List[List[int]]) -> None:
    """Fills snow-capped + layered blue ice cliff + submerged root columns from a heightmap."""
    nx, nz, wy = grid.nx, grid.nz, grid.water_y
    for z in range(nz):
        for x in range(nx):
            h = heights[x][z]
            if h <= 0:
                continue
            min_nb = h
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx_i, nz_i = x + dx, z + dz
                nh = heights[nx_i][nz_i] if (0 <= nx_i < nx and 0 <= nz_i < nz) else 0
                if nh < min_nb:
                    min_nb = nh
            drop = h - min_nb
            snow_depth = 1 if drop >= 6 else (2 if drop >= 3 else 3)

            for y in range(2, h + 1):
                if y <= wy - 1:
                    mat = MAT_ICE_SUBMERGED
                elif y >= h - snow_depth + 1 and (drop < 8 or y == h):
                    mat = MAT_SNOW_TOP if y == h else MAT_SNOW_SIDE
                else:
                    rel = (y - wy) / max(1, (h - wy))
                    if rel > 0.62:
                        mat = MAT_ICE_LIGHT
                    elif rel > 0.28:
                        mat = MAT_ICE_MID
                    else:
                        mat = MAT_ICE_DEEP
                grid.set(x, y, z, mat)


def add_shoreline_foam(grid: VoxelGrid, heights: List[List[int]]) -> None:
    nx, nz, wy = grid.nx, grid.nz, grid.water_y
    for z in range(4, nz - 4):
        for x in range(4, nx - 4):
            if heights[x][z] > 0:
                continue
            adj = any(heights[x + dx][z + dz] > 0 for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if adj and hash2d(x * 3, z * 5) > 0.56:
                grid.set(x, wy, z, MAT_FOAM)


# 6 face directions: (normal, 4 corner offsets in CCW outward order)
FACES = [
    ((1, 0, 0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
    ((-1, 0, 0), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0))),
    ((0, 1, 0), ((0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0))),
    ((0, -1, 0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),
    ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
    ((0, 0, -1), ((1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0))),
]

AO_RAYS = [
    (0.0, 1.0, 0.0),
    (0.65, 0.76, 0.0),
    (-0.65, 0.76, 0.0),
    (0.0, 0.76, 0.65),
    (0.0, 0.76, -0.65),
    (0.46, 0.76, 0.46),
    (-0.46, 0.76, 0.46),
    (0.46, 0.76, -0.46),
    (-0.46, 0.76, -0.46),
]


def bake_and_mesh_opaque(grid: VoxelGrid) -> Tuple[List[float], List[float], List[float], List[int]]:
    """Extracts exposed voxel faces, bakes corner + 9-ray soft AO + skylight into COLOR_0."""
    palette_lin = {k: hex_to_linear_rgb(v) for k, v in PALETTE_HEX.items()}

    positions: List[float] = []
    normals: List[float] = []
    colors: List[float] = []
    indices: List[int] = []

    data = grid.data
    nx, ny, nz = grid.nx, grid.ny, grid.nz
    ox = -nx * 0.5 * VOXEL
    oy = -grid.water_y * VOXEL * 0.5
    oz = -nz * 0.5 * VOXEL

    sun_dir = (-0.42, 0.80, 0.42)
    sl = math.sqrt(sum(c * c for c in sun_dir))
    sun_dir = (sun_dir[0] / sl, sun_dir[1] / sl, sun_dir[2] / sl)

    def is_solid(x: int, y: int, z: int) -> int:
        if 0 <= x < nx and 0 <= y < ny and 0 <= z < nz:
            return 1 if data[(y * nz + z) * nx + x] != MAT_AIR else 0
        return 0

    for y in range(ny):
        for z in range(nz):
            row = (y * nz + z) * nx
            for x in range(nx):
                mat = data[row + x]
                if mat == MAT_AIR:
                    continue

                base_r, base_g, base_b = palette_lin[mat]
                is_emissive = mat in EMISSIVE_MATS

                for (fnx, fny, fnz), corners in FACES:
                    ax, ay, az = x + fnx, y + fny, z + fnz
                    if is_solid(ax, ay, az):
                        continue

                    if is_emissive:
                        shade_r = min(1.0, base_r * 1.15)
                        shade_g = min(1.0, base_g * 1.15)
                        shade_b = min(1.0, base_b * 1.10)
                        c_ao = [1.0, 1.0, 1.0, 1.0]
                    else:
                        ndotl = max(0.0, fnx * sun_dir[0] + fny * sun_dir[1] + fnz * sun_dir[2])
                        sky_fac = 0.5 + 0.5 * fny
                        light_r = 0.52 * sky_fac + 0.56 * ndotl + 0.14
                        light_g = 0.56 * sky_fac + 0.54 * ndotl + 0.16
                        light_b = 0.66 * sky_fac + 0.48 * ndotl + 0.20

                        occ_sum = 0.0
                        for rx, ry, rz in AO_RAYS:
                            dx = rx * 0.65 + fnx * 0.35
                            dy = ry * 0.65 + fny * 0.35
                            dz = rz * 0.65 + fnz * 0.35
                            for step in (1, 2, 3, 4, 5):
                                sx = int(round(ax + dx * step))
                                sy = int(round(ay + dy * step))
                                sz = int(round(az + dz * step))
                                if is_solid(sx, sy, sz):
                                    occ_sum += (6 - step) * 0.16
                                    break
                        soft_ao = clamp(1.0 - occ_sum / len(AO_RAYS) * 0.85, 0.46, 1.0)

                        shade_r = base_r * light_r * soft_ao
                        shade_g = base_g * light_g * soft_ao
                        shade_b = base_b * light_b * soft_ao

                        c_ao = []
                        for cx_o, cy_o, cz_o in corners:
                            sx = 1 if cx_o == 1 else -1
                            sy = 1 if cy_o == 1 else -1
                            sz = 1 if cz_o == 1 else -1
                            if fnx != 0:
                                s1 = is_solid(ax, y + sy, z)
                                s2 = is_solid(ax, y, z + sz)
                                cr = is_solid(ax, y + sy, z + sz)
                            elif fny != 0:
                                s1 = is_solid(x + sx, ay, z)
                                s2 = is_solid(x, ay, z + sz)
                                cr = is_solid(x + sx, ay, z + sz)
                            else:
                                s1 = is_solid(x + sx, y, az)
                                s2 = is_solid(x, y + sy, az)
                                cr = is_solid(x + sx, y + sy, az)
                            if s1 and s2:
                                ao_v = 0.56
                            else:
                                ao_v = 1.0 - 0.14 * (s1 + s2 + cr)
                            c_ao.append(ao_v)

                    base_idx = len(positions) // 3
                    for i, (cx_o, cy_o, cz_o) in enumerate(corners):
                        positions.extend([
                            ox + (x + cx_o) * VOXEL,
                            oy + (y + cy_o) * VOXEL,
                            oz + (z + cz_o) * VOXEL,
                        ])
                        normals.extend([float(fnx), float(fny), float(fnz)])
                        ao_m = c_ao[i]
                        colors.extend([
                            clamp(shade_r * ao_m, 0.0, 1.0),
                            clamp(shade_g * ao_m, 0.0, 1.0),
                            clamp(shade_b * ao_m, 0.0, 1.0),
                        ])

                    if c_ao[0] + c_ao[2] > c_ao[1] + c_ao[3]:
                        indices.extend([base_idx, base_idx + 1, base_idx + 2, base_idx, base_idx + 2, base_idx + 3])
                    else:
                        indices.extend([base_idx + 1, base_idx + 2, base_idx + 3, base_idx + 1, base_idx + 3, base_idx])

    return positions, normals, colors, indices


def build_translucent_water_block(nx: int, nz: int, water_y: int = 14) -> Tuple[List[float], List[float], List[float], List[int]]:
    """Builds the crisp translucent cyan-blue resin/ice block at the bottom of a diorama."""
    ox = -nx * 0.5 * VOXEL
    oy = -water_y * VOXEL * 0.5
    oz = -nz * 0.5 * VOXEL

    x0, x1 = ox, ox + nx * VOXEL
    z0, z1 = oz, oz + nz * VOXEL
    y0 = oy + 0.5 * VOXEL
    y1 = oy + (water_y + 0.35) * VOXEL

    top_col = hex_to_linear_rgba("#29d6f0", 0.56)
    rim_col = hex_to_linear_rgba("#7df0ff", 0.66)
    mid_col = hex_to_linear_rgba("#1192bf", 0.68)
    bot_col = hex_to_linear_rgba("#074670", 0.82)

    positions: List[float] = []
    normals: List[float] = []
    colors: List[float] = []
    indices: List[int] = []

    def add_quad(
        p0: Tuple[float, float, float],
        p1: Tuple[float, float, float],
        p2: Tuple[float, float, float],
        p3: Tuple[float, float, float],
        n: Tuple[float, float, float],
        c0: Tuple[float, float, float, float],
        c1: Tuple[float, float, float, float],
        c2: Tuple[float, float, float, float],
        c3: Tuple[float, float, float, float],
    ) -> None:
        base = len(positions) // 3
        for p, c in ((p0, c0), (p1, c1), (p2, c2), (p3, c3)):
            positions.extend(p)
            normals.extend(n)
            colors.extend(c)
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    add_quad((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), (0, 1, 0), top_col, top_col, top_col, top_col)
    add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0), bot_col, bot_col, bot_col, bot_col)

    ym = y0 + (y1 - y0) * 0.45
    walls = [
        ((x0, z1), (x1, z1), (0, 0, 1)),
        ((x1, z1), (x1, z0), (1, 0, 0)),
        ((x1, z0), (x0, z0), (0, 0, -1)),
        ((x0, z0), (x0, z1), (-1, 0, 0)),
    ]
    for (ax, az), (bx, bz), nrm in walls:
        add_quad((ax, y0, az), (bx, y0, bz), (bx, ym, bz), (ax, ym, az), nrm, bot_col, bot_col, mid_col, mid_col)
        add_quad((ax, ym, az), (bx, ym, bz), (bx, y1, bz), (ax, y1, az), nrm, mid_col, mid_col, rim_col, rim_col)

    return positions, normals, colors, indices


def export_voxel_glb(grid: VoxelGrid, out_path: str) -> Tuple[int, int]:
    """Bakes AO, builds translucent base, and writes binary GLB."""
    opaque = bake_and_mesh_opaque(grid)
    include_water = grid.water_y >= 0
    water = build_translucent_water_block(grid.nx, grid.nz, grid.water_y) if include_water else None

    bin_buf = bytearray()
    buffer_views: List[dict] = []
    accessors: List[dict] = []

    def append_bytes(raw: bytes, target: Optional[int] = None) -> int:
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)
        offset = len(bin_buf)
        bin_buf.extend(raw)
        bv: dict = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    def add_vec_accessor(vals: List[float], count: int, acc_type: str, calc_minmax: bool = False) -> int:
        raw = struct.pack(f"<{len(vals)}f", *vals)
        bv_id = append_bytes(raw, 34962)
        acc: dict = {
            "bufferView": bv_id,
            "componentType": 5126,
            "count": count,
            "type": acc_type,
        }
        if calc_minmax and acc_type == "VEC3":
            xs, ys, zs = vals[0::3], vals[1::3], vals[2::3]
            acc["min"] = [min(xs), min(ys), min(zs)]
            acc["max"] = [max(xs), max(ys), max(zs)]
        accessors.append(acc)
        return len(accessors) - 1

    def add_idx_accessor(idxs: List[int]) -> int:
        raw = struct.pack(f"<{len(idxs)}I", *idxs)
        bv_id = append_bytes(raw, 34963)
        accessors.append({
            "bufferView": bv_id,
            "componentType": 5125,
            "count": len(idxs),
            "type": "SCALAR",
        })
        return len(accessors) - 1

    op_pos, op_nrm, op_col, op_idx = opaque
    op_vc = len(op_pos) // 3
    op_prim = {
        "attributes": {
            "POSITION": add_vec_accessor(op_pos, op_vc, "VEC3", True),
            "NORMAL": add_vec_accessor(op_nrm, op_vc, "VEC3", False),
            "COLOR_0": add_vec_accessor(op_col, op_vc, "VEC3", False),
        },
        "indices": add_idx_accessor(op_idx),
        "material": 0,
    }

    meshes = [{"name": "VoxelGlacierMesh", "primitives": [op_prim]}]
    nodes = [{"name": "VoxelGlacierOpaque", "mesh": 0}]
    scene_nodes = [0]
    materials = [
        {
            "name": "VoxelUnlitBakedAO",
            "pbrMetallicRoughness": {"baseColorFactor": [1.0, 1.0, 1.0, 1.0], "metallicFactor": 0.0, "roughnessFactor": 1.0},
            "extensions": {"KHR_materials_unlit": {}},
        },
    ]
    wt_idx_len = 0
    if include_water and water is not None:
        wt_pos, wt_nrm, wt_col, wt_idx = water
        wt_idx_len = len(wt_idx)
        wt_vc = len(wt_pos) // 3
        wt_prim = {
            "attributes": {
                "POSITION": add_vec_accessor(wt_pos, wt_vc, "VEC3", True),
                "NORMAL": add_vec_accessor(wt_nrm, wt_vc, "VEC3", False),
                "COLOR_0": add_vec_accessor(wt_col, wt_vc, "VEC4", False),
            },
            "indices": add_idx_accessor(wt_idx),
            "material": 1,
        }
        meshes.append({"name": "TranslucentIceBaseMesh", "primitives": [wt_prim]})
        nodes.append({"name": "TranslucentIceBase", "mesh": 1})
        scene_nodes.append(1)
        materials.append({
            "name": "TranslucentIceBlock",
            "pbrMetallicRoughness": {"baseColorFactor": [1.0, 1.0, 1.0, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.25},
            "alphaMode": "BLEND",
            "extensions": {"KHR_materials_unlit": {}},
        })

    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)

    gltf = {
        "asset": {"version": "2.0", "generator": "ObjectionXR 3mm Voxel Glacier Series"},
        "extensionsUsed": ["KHR_materials_unlit"],
        "scene": 0,
        "scenes": [{"nodes": scene_nodes}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "buffers": [{"byteLength": len(bin_buf)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(bin_buf), 0x004E4942))
        f.write(bin_buf)

    total_tris = (len(op_idx) + wt_idx_len) // 3
    return total_tris, total_len
