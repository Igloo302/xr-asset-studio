#!/usr/bin/env python3
"""
Procedural 3mm-level ultra-fine voxel GLB generator for the Glacier Lighthouse
& Penguins desk-toy diorama (潮玩桌搭风格).

Key techniques:
- 3mm voxel grid (96 x 80 x 96, voxel_size = 0.003 m -> 28.8cm x 24cm x 28.8cm)
- Sculpted snow terraces, layered blue ice cliffs + submerged roots, mossy rocks,
  red-and-white striped lighthouse with glowing lantern room, wooden pier with
  pilings & hanging lantern, moored voxel boat, and 3 penguins
- Exposed-face culling + merged mesh with per-vertex corner AO & 9-ray soft
  hemisphere AO + directional skylight baked into COLOR_0 (KHR_materials_unlit)
- Translucent gradient cyan-blue resin/ice block base (alphaMode: BLEND)

Zero external dependencies (pure Python stdlib).
Outputs: app/src/main/assets/models/voxel_glacier_diorama.glb
"""

from __future__ import annotations

import json
import math
import os
import struct
from typing import Dict, List, Optional, Tuple

VOXEL = 0.003  # 3mm per voxel
NX = 96
NY = 88
NZ = 96
WATER_Y = 14  # 42mm thick translucent ice/water base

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

# sRGB hex palette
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
}

EMISSIVE_MATS = {MAT_GLOW_WARM}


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
    def __init__(self, nx: int, ny: int, nz: int) -> None:
        self.nx = nx
        self.ny = ny
        self.nz = nz
        self.data = bytearray(nx * ny * nz)

    def in_bounds(self, x: int, y: int, z: int) -> bool:
        return 0 <= x < self.nx and 0 <= y < self.ny and 0 <= z < self.nz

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


def build_glacier_terrain(grid: VoxelGrid) -> List[List[int]]:
    """Sculpts the terraced snow slope, main peak, lighthouse plateau, beach, and ice cliffs."""
    heights = [[0] * NZ for _ in range(NX)]

    # Margin from outer edge so translucent water surrounds the island
    for z in range(NZ):
        for x in range(NX):
            # Normalized coords in [-1, 1]
            nx = (x - NX * 0.5) / (NX * 0.5)
            nz = (z - NZ * 0.5) / (NZ * 0.5)

            # Organic island mask (leaves open water around edges and a bay at front-right)
            n1 = fbm2d(x * 0.08 + 3.1, z * 0.08 + 7.4, 3) - 0.5
            n2 = fbm2d(x * 0.16 + 11.2, z * 0.16 + 2.7, 2) - 0.5

            # Core island shape: elliptical + shifted slightly back-left, with front beach
            island_dist = math.sqrt((nx * 1.06) ** 2 + (nz * 1.08) ** 2) + n1 * 0.14
            # Carve out front-right harbor bay for pier & boat
            bay_dist = math.sqrt(((nx - 0.42) * 1.35) ** 2 + ((nz - 0.48) * 1.35) ** 2)
            # Keep front-center snow beach sticking out
            beach_lobe = math.exp(-(((nx + 0.06) / 0.34) ** 2 + ((nz - 0.44) / 0.26) ** 2))

            in_island = (island_dist < 0.78 or beach_lobe > 0.42) and (bay_dist > 0.38)
            # Also trim outer 4 voxels so water rim is clean
            if x < 5 or x >= NX - 5 or z < 5 or z >= NZ - 5:
                in_island = False

            if not in_island:
                heights[x][z] = 0
                continue

            # Base submerged cliff height
            h = 15.0

            # 1. Main snow peak (center-back-left, natural rounded dome without flat clamp)
            peak_d = math.sqrt(((nx + 0.08) * 1.55) ** 2 + ((nz + 0.22) * 1.65) ** 2)
            peak_h = 26.0 * math.exp(-(peak_d ** 2) * 3.0)

            # 2. Left snow shoulder & ridge
            left_d = math.sqrt(((nx + 0.48) * 1.45) ** 2 + ((nz + 0.04) * 1.35) ** 2)
            left_h = 12.0 * math.exp(-(left_d ** 2) * 2.4)

            # 3. Back-left high ridge connecting left shoulder to main peak
            ridge_d = math.sqrt(((nx + 0.28) * 1.5) ** 2 + ((nz + 0.20) * 1.8) ** 2)
            ridge_h = 12.0 * math.exp(-(ridge_d ** 2) * 2.6)

            # 4. Sweeping snow ramp down toward front-center beach
            ramp_mask = math.exp(-(((nx + 0.14) / 0.44) ** 2 + ((nz - 0.14) / 0.42) ** 2))
            ramp_h = 7.0 * ramp_mask * smoothstep(0.62, -0.25, nz)

            # 5. Flat lighthouse plateau on the right-back (+X, -Z)
            lh_d = math.sqrt(((nx - 0.40) * 1.7) ** 2 + ((nz + 0.16) * 1.6) ** 2)

            # 6. Front-center flat snow beach
            beach_h = 2.0 * beach_lobe

            raw_h = h + peak_h + left_h + ridge_h + ramp_h + beach_h
            # Blend smoothly with lighthouse plateau on the right side
            lh_blend = smoothstep(0.54, 0.24, lh_d)
            raw_h = raw_h * (1.0 - lh_blend) + max(raw_h * 0.45, 30.0) * lh_blend
            if lh_d < 0.22:
                raw_h = 30.0  # Crisp flat pad for the lighthouse

            # Add subtle micro-variation (except on the lighthouse pad & beach)
            if lh_d > 0.26 and beach_lobe < 0.5:
                raw_h += n2 * 2.6

            # Steep vertical ice cliff drop near island perimeter (keeps cliff walls tall & dramatic)
            edge_factor = smoothstep(0.84, 0.72, island_dist)
            if beach_lobe > 0.42:
                edge_factor = max(edge_factor, 0.65)
            if lh_d < 0.34:
                edge_factor = max(edge_factor, 0.96)

            final_h = int(round(clamp(16.0 + (raw_h - 14.0) * edge_factor, 16.0, 74.0)))
            # Keep front-center beach low & flat for penguins + pier connection
            if beach_lobe > 0.55 and nz > 0.28:
                final_h = min(final_h, WATER_Y + 3)
            heights[x][z] = final_h

    # Populate voxels with snow cap + layered ice cliffs + submerged roots
    for z in range(NZ):
        for x in range(NX):
            h = heights[x][z]
            if h <= 0:
                continue

            # Compute local steepness (max height drop to 4-neighbors)
            min_nb = h
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx_i, nz_i = x + dx, z + dz
                nh = heights[nx_i][nz_i] if (0 <= nx_i < NX and 0 <= nz_i < NZ) else 0
                if nh < min_nb:
                    min_nb = nh
            drop = h - min_nb

            # Steep cliffs expose ice right up near the top; gentle slopes have thick snow
            snow_depth = 1 if drop >= 6 else (2 if drop >= 3 else 3)

            for y in range(2, h + 1):
                if y <= WATER_Y - 1:
                    mat = MAT_ICE_SUBMERGED
                elif y >= h - snow_depth + 1 and (drop < 8 or y == h):
                    mat = MAT_SNOW_TOP if y == h else MAT_SNOW_SIDE
                else:
                    # Layered ice cliff blues
                    rel = (y - WATER_Y) / max(1, (h - WATER_Y))
                    if rel > 0.62:
                        mat = MAT_ICE_LIGHT
                    elif rel > 0.28:
                        mat = MAT_ICE_MID
                    else:
                        mat = MAT_ICE_DEEP
                grid.set(x, y, z, mat)

            # Add subtle vertical ice striations on exposed peak cliff
            if drop >= 4 and h > 34:
                for y in range(max(WATER_Y, h - 7), h):
                    grid.set(x, y, z, MAT_ICE_LIGHT if (x + z) % 2 == 0 else MAT_ICE_MID)

    # Mossy/tan rock cluster behind-left of the lighthouse
    rock_spots = [
        (56, 33, 3), (58, 35, 4), (55, 36, 3), (59, 32, 3), (61, 34, 2)
    ]
    for rx, rz, rr in rock_spots:
        base_y = heights[rx][rz]
        if base_y < 20:
            continue
        for dz in range(-rr, rr + 1):
            for dx in range(-rr, rr + 1):
                if dx * dx + dz * dz <= rr * rr + 1:
                    rh = base_y + rr - int(math.sqrt(dx * dx + dz * dz))
                    for y in range(base_y, rh + 1):
                        mat = MAT_ROCK_LIGHT if (y == rh or (dx + y) % 3 != 0) else MAT_ROCK_DARK
                        grid.set(rx + dx, y, rz + dz, mat)

    return heights


def build_lighthouse(grid: VoxelGrid, cx: int, cz: int, base_y: int) -> None:
    """Builds a 3mm-voxel red-and-white striped lighthouse with glowing lantern room."""
    def fill_cyl(y0: int, y1: int, r: float, mat: int, hollow: bool = False) -> None:
        ri = int(math.ceil(r))
        for y in range(y0, y1 + 1):
            for dz in range(-ri, ri + 1):
                for dx in range(-ri, ri + 1):
                    d = math.sqrt(dx * dx + dz * dz)
                    if hollow:
                        if r - 1.2 <= d <= r + 0.15:
                            grid.set(cx + dx, y, cz + dz, mat)
                    else:
                        if d <= r + 0.15:
                            grid.set(cx + dx, y, cz + dz, mat)

    # Stone/dark base plinth
    fill_cyl(base_y, base_y + 1, 5.6, MAT_LH_DARK)
    # Red lower band
    fill_cyl(base_y + 2, base_y + 10, 5.1, MAT_LH_RED)
    # White middle band
    fill_cyl(base_y + 11, base_y + 19, 4.7, MAT_LH_WHITE)
    # Red upper band
    fill_cyl(base_y + 20, base_y + 25, 4.4, MAT_LH_RED)

    # Wooden front door facing front-left (-X, +Z)
    for y in range(base_y + 2, base_y + 7):
        for dx in range(-1, 1):
            grid.set(cx - 4 + dx, y, cz + 3, MAT_WOOD_DARK)
            grid.set(cx - 3 + dx, y, cz + 4, MAT_WOOD_DARK)
    # Warm glowing window on the white band facing front-left
    for y in range(base_y + 13, base_y + 17):
        grid.set(cx - 3, y, cz + 3, MAT_GLOW_WARM)
        grid.set(cx - 4, y, cz + 2, MAT_GLOW_WARM)

    # Gallery deck & railing
    gy = base_y + 26
    fill_cyl(gy, gy + 1, 5.8, MAT_LH_DARK)
    # Railing posts & top rail
    for dz in range(-6, 7):
        for dx in range(-6, 7):
            d = math.sqrt(dx * dx + dz * dz)
            if 5.1 <= d <= 6.0:
                grid.set(cx + dx, gy + 3, cz + dz, MAT_LH_RED)
                if (abs(dx) + abs(dz)) % 2 == 0:
                    grid.set(cx + dx, gy + 2, cz + dz, MAT_LH_DARK)

    # Lantern room (glowing core + 4 dark mullions)
    ly = gy + 2
    fill_cyl(ly, ly + 4, 3.2, MAT_GLOW_WARM)
    for y in range(ly, ly + 5):
        for mx, mz in ((3, 0), (-3, 0), (0, 3), (0, -3)):
            grid.set(cx + mx, y, cz + mz, MAT_LH_DARK)

    # Conical red roof + finial
    ry = ly + 5
    fill_cyl(ry, ry, 4.5, MAT_LH_RED)
    fill_cyl(ry + 1, ry + 1, 3.6, MAT_LH_RED)
    fill_cyl(ry + 2, ry + 2, 2.7, MAT_LH_RED)
    fill_cyl(ry + 3, ry + 3, 1.8, MAT_LH_RED)
    fill_cyl(ry + 4, ry + 4, 1.0, MAT_LH_RED)
    grid.set(cx, ry + 5, cz, MAT_LH_DARK)
    grid.set(cx, ry + 6, cz, MAT_LH_DARK)


def build_pier_and_boat(grid: VoxelGrid) -> None:
    """Builds the wooden pier with pilings, hanging lantern post, and moored boat."""
    # Pier extending from x=55..70, z=66..71 at y=WATER_Y+3
    py = WATER_Y + 3
    for x in range(55, 71):
        for z in range(66, 72):
            # Subtle plank variation along x
            mat = MAT_WOOD_LIGHT if (x % 2 == 0) else MAT_WOOD_DARK
            if z == 66 or z == 71:
                mat = MAT_WOOD_DARK
            grid.set(x, py, z, mat)

    # Support pilings descending into the translucent water
    for px in (57, 63, 69):
        for pz in (66, 71):
            for y in range(5, py + 2):
                grid.set(px, y, pz, MAT_WOOD_DARK)

    # Hanging lantern post at pier corner (67, 65)
    for y in range(py, py + 11):
        grid.set(67, y, 65, MAT_WOOD_DARK)
    for x in range(67, 71):
        grid.set(x, py + 10, 65, MAT_WOOD_DARK)
    grid.set(70, py + 9, 65, MAT_WOOD_DARK)
    grid.set(70, py + 8, 65, MAT_GLOW_WARM)
    grid.set(70, py + 7, 65, MAT_GLOW_WARM)

    # Tiny voxel boat moored beside the pier at x=73..84, z=67..72
    by = WATER_Y
    for x in range(73, 85):
        # Tapered bow/stern
        half_w = 2 if (75 <= x <= 82) else 1
        for dz in range(-half_w, half_w + 1):
            z = 70 + dz
            grid.set(x, by, z, MAT_BOAT_HULL)
            if abs(dz) == half_w or x == 73 or x == 84:
                grid.set(x, by + 1, z, MAT_BOAT_HULL)
                grid.set(x, by + 2, z, MAT_WOOD_LIGHT if abs(dz) == half_w else MAT_BOAT_HULL)
    # Cabin on boat
    grid.fill_box(76, by + 1, 69, 79, by + 4, 71, MAT_BOAT_CABIN)
    grid.set(79, by + 3, 70, MAT_PENGUIN_BLACK)  # Cabin window


def build_penguin(grid: VoxelGrid, cx: int, base_y: int, cz: int, facing_x: int = 0, facing_z: int = 1) -> None:
    """Builds a cute 3mm-voxel penguin (approx 4x6x4 voxels)."""
    # Feet
    grid.set(cx - 1, base_y, cz, MAT_PENGUIN_ORANGE)
    grid.set(cx + 1, base_y, cz, MAT_PENGUIN_ORANGE)
    # Body (3x4x3)
    for y in range(base_y + 1, base_y + 5):
        for dz in range(-1, 2):
            for dx in range(-1, 2):
                is_front = (dz * facing_z + dx * facing_x) > 0
                mat = MAT_PENGUIN_WHITE if (is_front and y < base_y + 4) else MAT_PENGUIN_BLACK
                grid.set(cx + dx, y, cz + dz, mat)
    # Head
    for dz in range(-1, 2):
        for dx in range(-1, 2):
            is_front = (dz * facing_z + dx * facing_x) > 0
            grid.set(cx + dx, base_y + 5, cz + dz, MAT_PENGUIN_BLACK)
            if is_front and (dx == 0 or dz == 0):
                grid.set(cx + dx, base_y + 4, cz + dz, MAT_PENGUIN_WHITE)
    # Beak
    grid.set(cx + facing_x * 2, base_y + 4, cz + facing_z * 2, MAT_PENGUIN_ORANGE)
    # Little flippers
    if facing_z != 0:
        grid.set(cx - 2, base_y + 2, cz, MAT_PENGUIN_BLACK)
        grid.set(cx + 2, base_y + 2, cz, MAT_PENGUIN_BLACK)
        grid.set(cx - 2, base_y + 3, cz, MAT_PENGUIN_BLACK)
        grid.set(cx + 2, base_y + 3, cz, MAT_PENGUIN_BLACK)
    else:
        grid.set(cx, base_y + 2, cz - 2, MAT_PENGUIN_BLACK)
        grid.set(cx, base_y + 2, cz + 2, MAT_PENGUIN_BLACK)


def add_floating_ice_and_foam(grid: VoxelGrid, heights: List[List[int]]) -> None:
    """Adds subtle shoreline foam and a couple of floating ice chunks."""
    for z in range(4, NZ - 4):
        for x in range(4, NX - 4):
            if heights[x][z] > 0:
                continue
            # Check if adjacent to island
            adj = any(heights[x + dx][z + dz] > 0 for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if adj and hash2d(x * 3, z * 5) > 0.55:
                grid.set(x, WATER_Y, z, MAT_FOAM)

    # Two small floating ice floes in the water
    for fx, fz in ((20, 78), (82, 52), (46, 82)):
        for dz in range(-2, 3):
            for dx in range(-2, 3):
                if dx * dx + dz * dz <= 4:
                    grid.set(fx + dx, WATER_Y - 1, fz + dz, MAT_ICE_MID)
                    if dx * dx + dz * dz <= 2:
                        grid.set(fx + dx, WATER_Y, fz + dz, MAT_SNOW_TOP)


# 6 face directions: (normal, 4 corner offsets in CCW outward order)
FACES = [
    # +X (right: +Y x +Z = +X)
    ((1, 0, 0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
    # -X (left: +Z x +Y = -X)
    ((-1, 0, 0), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0))),
    # +Y (top: +X x -Z = +Y)
    ((0, 1, 0), ((0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0))),
    # -Y (bottom: +X x +Z = -Y)
    ((0, -1, 0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),
    # +Z (front: +X x +Y = +Z)
    ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
    # -Z (back: -X x +Y = -Z)
    ((0, 0, -1), ((1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0))),
]

# 9 hemisphere ray directions for soft multi-voxel AO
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
    """
    Extracts exposed voxel faces, bakes corner voxel AO + 9-ray soft hemisphere AO
    + directional skylight into linear RGB vertex colors (COLOR_0), and merges into one mesh.
    """
    palette_lin = {k: hex_to_linear_rgb(v) for k, v in PALETTE_HEX.items()}

    positions: List[float] = []
    normals: List[float] = []
    colors: List[float] = []
    indices: List[int] = []

    data = grid.data
    nx, ny, nz = grid.nx, grid.ny, grid.nz
    ox = -nx * 0.5 * VOXEL
    oy = -WATER_Y * VOXEL * 0.5  # Center nicely vertically
    oz = -nz * 0.5 * VOXEL

    # Sunlight from upper-left-front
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
                        # Bright warm glow, no dark AO
                        shade_r = min(1.0, base_r * 1.15)
                        shade_g = min(1.0, base_g * 1.15)
                        shade_b = min(1.0, base_b * 1.10)
                        c_ao = [1.0, 1.0, 1.0, 1.0]
                    else:
                        # Directional sun + cool sky hemisphere
                        ndotl = max(0.0, fnx * sun_dir[0] + fny * sun_dir[1] + fnz * sun_dir[2])
                        sky_fac = 0.5 + 0.5 * fny
                        light_r = 0.52 * sky_fac + 0.56 * ndotl + 0.14
                        light_g = 0.56 * sky_fac + 0.54 * ndotl + 0.16
                        light_b = 0.66 * sky_fac + 0.48 * ndotl + 0.20

                        # 9-ray short soft hemisphere AO from the neighbor air cell
                        occ_sum = 0.0
                        for rx, ry, rz in AO_RAYS:
                            # Bias ray toward face normal slightly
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

                        # Per-corner 3-neighbor voxel AO for crisp soft contact shadows
                        c_ao = []
                        for cx_o, cy_o, cz_o in corners:
                            # Tangent directions from center of corner toward neighbor cells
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

                    # Flip quad diagonal based on corner AO to avoid interpolation artifacts
                    if c_ao[0] + c_ao[2] > c_ao[1] + c_ao[3]:
                        indices.extend([base_idx, base_idx + 1, base_idx + 2, base_idx, base_idx + 2, base_idx + 3])
                    else:
                        indices.extend([base_idx + 1, base_idx + 2, base_idx + 3, base_idx + 1, base_idx + 3, base_idx])

    return positions, normals, colors, indices


def build_translucent_water_block() -> Tuple[List[float], List[float], List[float], List[int]]:
    """Builds the crisp translucent cyan-blue resin/ice block at the bottom of the diorama."""
    ox = -NX * 0.5 * VOXEL
    oy = -WATER_Y * VOXEL * 0.5
    oz = -NZ * 0.5 * VOXEL

    x0, x1 = ox, ox + NX * VOXEL
    z0, z1 = oz, oz + NZ * VOXEL
    y0 = oy + 0.5 * VOXEL  # slightly above bottom of submerged roots
    y1 = oy + (WATER_Y + 0.35) * VOXEL

    # Subdivided grid on top & sides for smooth resin gradient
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

    # Top face (+Y)
    add_quad((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), (0, 1, 0), top_col, top_col, top_col, top_col)
    # Bottom face (-Y)
    add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0), bot_col, bot_col, bot_col, bot_col)

    # 4 vertical walls with 2 vertical bands (bot -> mid -> rim) for rich depth gradient
    ym = y0 + (y1 - y0) * 0.45
    walls = [
        ((x0, z1), (x1, z1), (0, 0, 1)),   # +Z
        ((x1, z1), (x1, z0), (1, 0, 0)),   # +X
        ((x1, z0), (x0, z0), (0, 0, -1)),  # -Z
        ((x0, z0), (x0, z1), (-1, 0, 0)),  # -X
    ]
    for (ax, az), (bx, bz), nrm in walls:
        add_quad((ax, y0, az), (bx, y0, bz), (bx, ym, bz), (ax, ym, az), nrm, bot_col, bot_col, mid_col, mid_col)
        add_quad((ax, ym, az), (bx, ym, bz), (bx, y1, bz), (ax, y1, az), nrm, mid_col, mid_col, rim_col, rim_col)

    return positions, normals, colors, indices


def pack_glb(
    out_path: str,
    opaque: Tuple[List[float], List[float], List[float], List[int]],
    water: Tuple[List[float], List[float], List[float], List[int]],
) -> Tuple[int, int]:
    """Packs opaque voxel mesh (VEC3 COLOR_0) and translucent water mesh (VEC4 COLOR_0) into a GLB."""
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
        bv_id = append_bytes(raw, 34962)  # ARRAY_BUFFER
        acc: dict = {
            "bufferView": bv_id,
            "componentType": 5126,  # FLOAT
            "count": count,
            "type": acc_type,
        }
        if calc_minmax and acc_type == "VEC3":
            xs = vals[0::3]
            ys = vals[1::3]
            zs = vals[2::3]
            acc["min"] = [min(xs), min(ys), min(zs)]
            acc["max"] = [max(xs), max(ys), max(zs)]
        accessors.append(acc)
        return len(accessors) - 1

    def add_idx_accessor(idxs: List[int]) -> int:
        raw = struct.pack(f"<{len(idxs)}I", *idxs)
        bv_id = append_bytes(raw, 34963)  # ELEMENT_ARRAY_BUFFER
        accessors.append({
            "bufferView": bv_id,
            "componentType": 5125,  # UNSIGNED_INT
            "count": len(idxs),
            "type": "SCALAR",
        })
        return len(accessors) - 1

    op_pos, op_nrm, op_col, op_idx = opaque
    op_vcount = len(op_pos) // 3
    op_prim = {
        "attributes": {
            "POSITION": add_vec_accessor(op_pos, op_vcount, "VEC3", True),
            "NORMAL": add_vec_accessor(op_nrm, op_vcount, "VEC3", False),
            "COLOR_0": add_vec_accessor(op_col, op_vcount, "VEC3", False),
        },
        "indices": add_idx_accessor(op_idx),
        "material": 0,
    }

    wt_pos, wt_nrm, wt_col, wt_idx = water
    wt_vcount = len(wt_pos) // 3
    wt_prim = {
        "attributes": {
            "POSITION": add_vec_accessor(wt_pos, wt_vcount, "VEC3", True),
            "NORMAL": add_vec_accessor(wt_nrm, wt_vcount, "VEC3", False),
            "COLOR_0": add_vec_accessor(wt_col, wt_vcount, "VEC4", False),
        },
        "indices": add_idx_accessor(wt_idx),
        "material": 1,
    }

    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)

    gltf = {
        "asset": {"version": "2.0", "generator": "ObjectionXR 3mm Voxel Glacier Generator"},
        "extensionsUsed": ["KHR_materials_unlit"],
        "scene": 0,
        "scenes": [{"nodes": [0, 1]}],
        "nodes": [
            {"name": "VoxelGlacierOpaque", "mesh": 0},
            {"name": "TranslucentIceBase", "mesh": 1},
        ],
        "meshes": [
            {"name": "VoxelGlacierMesh", "primitives": [op_prim]},
            {"name": "TranslucentIceBaseMesh", "primitives": [wt_prim]},
        ],
        "materials": [
            {
                "name": "VoxelUnlitBakedAO",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 1.0,
                },
                "extensions": {"KHR_materials_unlit": {}},
            },
            {
                "name": "TranslucentIceBlock",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.25,
                },
                "alphaMode": "BLEND",
                "extensions": {"KHR_materials_unlit": {}},
            },
        ],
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

    total_tris = (len(op_idx) + len(wt_idx)) // 3
    return total_tris, total_len


def build_scene(out_path: str) -> None:
    grid = VoxelGrid(NX, NY, NZ)
    heights = build_glacier_terrain(grid)

    # Lighthouse on right-back plateau
    lh_cx, lh_cz = 67, 40
    build_lighthouse(grid, lh_cx, lh_cz, heights[lh_cx][lh_cz] + 1)

    # Wooden pier, lantern post, and moored boat
    build_pier_and_boat(grid)

    # Three penguins: two on front snow beach (+ tiny lantern between them), one near lighthouse
    p1_y = heights[42][67] + 1
    p2_y = heights[52][66] + 1
    p3_y = heights[58][46] + 1
    build_penguin(grid, 42, p1_y, 67, facing_x=1, facing_z=1)
    build_penguin(grid, 52, p2_y, 66, facing_x=-1, facing_z=1)
    build_penguin(grid, 58, p3_y, 46, facing_x=0, facing_z=1)

    # Tiny warm lantern on snow beach between the two front penguins
    ly = heights[47][68] + 1
    grid.set(47, ly, 68, MAT_WOOD_DARK)
    grid.set(47, ly + 1, 68, MAT_GLOW_WARM)

    # Floating ice floes & shoreline foam
    add_floating_ice_and_foam(grid, heights)

    opaque = bake_and_mesh_opaque(grid)
    water = build_translucent_water_block()
    n_tris, n_bytes = pack_glb(out_path, opaque, water)
    print(f"Generated {out_path}")
    print(f"  Opaque vertices: {len(opaque[0]) // 3}, Water vertices: {len(water[0]) // 3}")
    print(f"  Total triangles: {n_tris}")
    print(f"  File size: {n_bytes / 1024:.1f} KB ({n_bytes / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    build_scene("app/src/main/assets/models/voxel_glacier_diorama.glb")
