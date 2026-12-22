#!/usr/bin/env python3
"""
Generates a modular series of 3mm-level voxel glacier diorama models +
one large assembled Polar Glacier Archipelago scene (glacier_grand_scene.glb).

Models generated:
  1. app/src/main/assets/models/glacier_research_outpost.glb  (96x80x96)
  2. app/src/main/assets/models/glacier_ice_arch_bay.glb      (96x80x96)
  3. app/src/main/assets/models/glacier_icebreaker_port.glb   (96x80x96)
  4. app/src/main/assets/models/glacier_emperor_colony.glb    (96x80x96)
  5. app/src/main/assets/models/glacier_grand_scene.glb       (160x84x160)
"""

from __future__ import annotations

import math
import os
import sys
from typing import List

sys.path.insert(0, os.path.dirname(__file__))
from voxel_diorama_lib import (
    MAT_BOAT_CABIN,
    MAT_BOAT_HULL,
    MAT_CABIN_ORANGE,
    MAT_FOAM,
    MAT_GLOW_CYAN,
    MAT_GLOW_WARM,
    MAT_ICE_DEEP,
    MAT_ICE_LIGHT,
    MAT_ICE_MID,
    MAT_ICE_SUBMERGED,
    MAT_LH_DARK,
    MAT_LH_RED,
    MAT_LH_WHITE,
    MAT_METAL_DARK,
    MAT_METAL_GREY,
    MAT_PENGUIN_BLACK,
    MAT_PENGUIN_CHICK,
    MAT_PENGUIN_ORANGE,
    MAT_PENGUIN_WHITE,
    MAT_ROCK_DARK,
    MAT_ROCK_LIGHT,
    MAT_SHIP_DARK,
    MAT_SHIP_RED,
    MAT_SNOW_SIDE,
    MAT_SNOW_TOP,
    MAT_SOLAR_BLUE,
    MAT_WOOD_DARK,
    MAT_WOOD_LIGHT,
    VoxelGrid,
    add_shoreline_foam,
    clamp,
    export_voxel_glb,
    fbm2d,
    populate_terrain_columns,
    smoothstep,
)

WATER_Y = 14


# =============================================================================
# MODULAR 3MM-VOXEL STAMP LIBRARY
# =============================================================================

def stamp_penguin(grid: VoxelGrid, cx: int, base_y: int, cz: int, fx: int = 0, fz: int = 1, chick: bool = False) -> None:
    if chick:
        grid.set(cx, base_y, cz, MAT_PENGUIN_ORANGE)
        grid.fill_box(cx - 1, base_y + 1, cz - 1, cx + 1, base_y + 2, cz + 1, MAT_PENGUIN_CHICK)
        grid.set(cx, base_y + 3, cz, MAT_PENGUIN_BLACK)
        grid.set(cx + fx, base_y + 3, cz + fz, MAT_PENGUIN_ORANGE)
        return

    grid.set(cx - 1, base_y, cz, MAT_PENGUIN_ORANGE)
    grid.set(cx + 1, base_y, cz, MAT_PENGUIN_ORANGE)
    for y in range(base_y + 1, base_y + 5):
        for dz in range(-1, 2):
            for dx in range(-1, 2):
                is_front = (dz * fz + dx * fx) > 0
                mat = MAT_PENGUIN_WHITE if (is_front and y < base_y + 4) else MAT_PENGUIN_BLACK
                grid.set(cx + dx, y, cz + dz, mat)
    for dz in range(-1, 2):
        for dx in range(-1, 2):
            is_front = (dz * fz + dx * fx) > 0
            grid.set(cx + dx, base_y + 5, cz + dz, MAT_PENGUIN_BLACK)
            if is_front and (dx == 0 or dz == 0):
                grid.set(cx + dx, base_y + 4, cz + dz, MAT_PENGUIN_WHITE)
    grid.set(cx + fx * 2, base_y + 4, cz + fz * 2, MAT_PENGUIN_ORANGE)
    if fz != 0:
        for y in (base_y + 2, base_y + 3):
            grid.set(cx - 2, y, cz, MAT_PENGUIN_BLACK)
            grid.set(cx + 2, y, cz, MAT_PENGUIN_BLACK)
    else:
        for y in (base_y + 2, base_y + 3):
            grid.set(cx, y, cz - 2, MAT_PENGUIN_BLACK)
            grid.set(cx, y, cz + 2, MAT_PENGUIN_BLACK)


def stamp_lighthouse(grid: VoxelGrid, cx: int, cz: int, base_y: int) -> None:
    grid.fill_cyl(cx, cz, base_y, base_y + 1, 5.4, MAT_LH_DARK)
    grid.fill_cyl(cx, cz, base_y + 2, base_y + 10, 4.9, MAT_LH_RED)
    grid.fill_cyl(cx, cz, base_y + 11, base_y + 19, 4.5, MAT_LH_WHITE)
    grid.fill_cyl(cx, cz, base_y + 20, base_y + 25, 4.2, MAT_LH_RED)

    for y in range(base_y + 2, base_y + 7):
        grid.fill_box(cx - 4, y, cz + 2, cx - 3, y, cz + 3, MAT_WOOD_DARK)
    for y in range(base_y + 13, base_y + 17):
        grid.set(cx - 3, y, cz + 3, MAT_GLOW_WARM)
        grid.set(cx - 4, y, cz + 2, MAT_GLOW_WARM)

    gy = base_y + 26
    grid.fill_cyl(cx, cz, gy, gy + 1, 5.6, MAT_LH_DARK)
    for dz in range(-6, 7):
        for dx in range(-6, 7):
            d = math.sqrt(dx * dx + dz * dz)
            if 4.9 <= d <= 5.8:
                grid.set(cx + dx, gy + 3, cz + dz, MAT_LH_RED)
                if (abs(dx) + abs(dz)) % 2 == 0:
                    grid.set(cx + dx, gy + 2, cz + dz, MAT_LH_DARK)

    ly = gy + 2
    grid.fill_cyl(cx, cz, ly, ly + 4, 3.1, MAT_GLOW_WARM)
    for y in range(ly, ly + 5):
        for mx, mz in ((3, 0), (-3, 0), (0, 3), (0, -3)):
            grid.set(cx + mx, y, cz + mz, MAT_LH_DARK)

    ry = ly + 5
    for i, r in enumerate((4.4, 3.5, 2.6, 1.8, 1.0)):
        grid.fill_cyl(cx, cz, ry + i, ry + i, r, MAT_LH_RED)
    grid.set(cx, ry + 5, cz, MAT_LH_DARK)
    grid.set(cx, ry + 6, cz, MAT_LH_DARK)


def stamp_research_outpost(grid: VoxelGrid, cx: int, base_y: int, cz: int) -> None:
    """Stamps a polar orange-and-white research cabin with stilts, radar dish, and solar array."""
    # Stilts
    for sx in (-8, 0, 8):
        for sz in (-6, 6):
            grid.fill_box(cx + sx, base_y - 1, cz + sz, cx + sx, base_y + 1, cz + sz, MAT_METAL_DARK)

    # Main insulated orange pod
    grid.fill_box(cx - 9, base_y + 2, cz - 7, cx + 9, base_y + 10, cz + 7, MAT_CABIN_ORANGE)
    # Chamfered snow-dusted roof
    grid.fill_box(cx - 8, base_y + 11, cz - 6, cx + 8, base_y + 11, cz + 6, MAT_METAL_GREY)
    grid.fill_box(cx - 7, base_y + 12, cz - 5, cx + 7, base_y + 12, cz + 5, MAT_SNOW_TOP)
    # Dark structural trim band
    grid.fill_box(cx - 9, base_y + 2, cz - 7, cx + 9, base_y + 2, cz + 7, MAT_METAL_DARK)

    # Warm glowing panoramic windows on front (+Z) and side (+X)
    grid.fill_box(cx - 6, base_y + 5, cz + 7, cx - 2, base_y + 8, cz + 7, MAT_GLOW_WARM)
    grid.fill_box(cx + 2, base_y + 5, cz + 7, cx + 6, base_y + 8, cz + 7, MAT_GLOW_WARM)
    grid.fill_box(cx + 9, base_y + 5, cz - 3, cx + 9, base_y + 8, cz + 3, MAT_GLOW_WARM)
    # Airlock door on -X side
    grid.fill_box(cx - 9, base_y + 3, cz - 2, cx - 9, base_y + 8, cz + 2, MAT_METAL_DARK)
    grid.fill_box(cx - 10, base_y + 2, cz - 2, cx - 10, base_y + 2, cz + 2, MAT_WOOD_LIGHT)

    # Roof radar dish + antenna mast
    grid.fill_box(cx - 4, base_y + 13, cz - 2, cx - 4, base_y + 17, cz - 2, MAT_METAL_DARK)
    grid.fill_cyl(cx - 4, cz - 2, base_y + 17, base_y + 17, 2.6, MAT_LH_WHITE)
    grid.set(cx - 4, base_y + 18, cz - 2, MAT_GLOW_CYAN)
    # Comms mast
    grid.fill_box(cx + 5, base_y + 13, cz - 3, cx + 5, base_y + 21, cz - 3, MAT_METAL_GREY)
    grid.set(cx + 5, base_y + 22, cz - 3, MAT_GLOW_WARM)

    # Adjacent solar panel rack
    grid.fill_box(cx + 12, base_y, cz - 2, cx + 12, base_y + 3, cz - 2, MAT_METAL_DARK)
    for i in range(4):
        grid.fill_box(cx + 11 + i, base_y + 3 + i // 2, cz - 5, cx + 11 + i, base_y + 3 + i // 2, cz + 1, MAT_SOLAR_BLUE)


def stamp_ice_arch(grid: VoxelGrid, cx: int, cz: int, base_y: int, span: int = 20, height: int = 26) -> None:
    """Stamps a dramatic natural 3mm-voxel blue ice arch spanning over water or valley."""
    half = span // 2
    for dx in range(-half - 5, half + 6):
        t = abs(dx) / float(half)
        for dz in range(-6, 7):
            # Arch underside curve
            arch_under = int(round(height * 0.68 * max(0.0, 1.0 - (dx / float(half)) ** 2)))
            if abs(dx) > half - 2:
                arch_under = 0
            # Arch top ridge
            top_y = base_y + height - int(round(4.0 * (dx / float(half + 4)) ** 2)) - abs(dz) // 2
            top_y += int(round(2.5 * (fbm2d((cx + dx) * 0.18, (cz + dz) * 0.18, 2) - 0.5)))

            y_start = base_y + arch_under if arch_under > 0 else 2
            # Taper pillars smoothly
            if abs(dz) > 4 - (1 if arch_under > 4 else 0):
                continue

            for y in range(y_start, top_y + 1):
                if y <= WATER_Y - 1:
                    mat = MAT_ICE_SUBMERGED
                elif y >= top_y - 1 and abs(dz) <= 3:
                    mat = MAT_SNOW_TOP if y == top_y else MAT_SNOW_SIDE
                else:
                    rel = (y - WATER_Y) / max(1, height)
                    mat = MAT_ICE_LIGHT if rel > 0.6 else (MAT_ICE_MID if rel > 0.25 else MAT_ICE_DEEP)
                grid.set(cx + dx, y, cz + dz, mat)


def stamp_icebreaker_ship(grid: VoxelGrid, cx: int, cz: int, water_y: int = WATER_Y) -> None:
    """Stamps a detailed red-and-dark polar icebreaker ship along the X axis."""
    # Hull: 34 voxels long (10.2cm), 12 voxels wide (3.6cm)
    for dx in range(-17, 18):
        # Tapered bow (+X) and rounded stern (-X)
        if dx > 8:
            hw = max(1, int(round(6.0 * (1.0 - (dx - 8) / 10.0))))
        elif dx < -12:
            hw = max(2, int(round(6.0 * (1.0 - (-12 - dx) / 7.0))))
        else:
            hw = 6

        for dz in range(-hw, hw + 1):
            # Submerged dark keel
            for y in range(water_y - 3, water_y):
                grid.set(cx + dx, y, cz + dz, MAT_SHIP_DARK)
            # Red icebreaker hull above waterline
            for y in range(water_y, water_y + 4):
                is_edge = abs(dz) == hw or dx == 17 or dx == -17
                if y < water_y + 3 or is_edge:
                    grid.set(cx + dx, y, cz + dz, MAT_SHIP_RED)
                else:
                    grid.set(cx + dx, y, cz + dz, MAT_METAL_GREY)

    # Raised bow forecastle
    for dx in range(8, 16):
        hw = max(1, int(round(5.0 * (1.0 - (dx - 8) / 9.0))))
        for dz in range(-hw, hw + 1):
            grid.set(cx + dx, water_y + 4, cz + dz, MAT_SHIP_RED)

    # White superstructure & bridge (mid-aft)
    grid.fill_box(cx - 10, water_y + 4, cz - 4, cx + 1, water_y + 8, cz + 4, MAT_LH_WHITE)
    grid.fill_box(cx - 6, water_y + 9, cz - 4, cx + 2, water_y + 12, cz + 4, MAT_LH_WHITE)
    # Glowing bridge windows
    grid.fill_box(cx + 2, water_y + 10, cz - 3, cx + 2, water_y + 11, cz + 3, MAT_GLOW_WARM)
    grid.fill_box(cx - 2, water_y + 10, cz + 4, cx + 1, water_y + 11, cz + 4, MAT_GLOW_WARM)
    # Red/black smokestack funnel & radar mast
    grid.fill_box(cx - 9, water_y + 9, cz - 2, cx - 7, water_y + 14, cz + 2, MAT_SHIP_RED)
    grid.fill_box(cx - 9, water_y + 14, cz - 2, cx - 7, water_y + 15, cz + 2, MAT_SHIP_DARK)
    grid.fill_box(cx - 3, water_y + 13, cz, cx - 3, water_y + 19, cz, MAT_METAL_DARK)
    grid.fill_box(cx - 3, water_y + 17, cz - 2, cx - 3, water_y + 17, cz + 2, MAT_METAL_GREY)
    grid.set(cx - 3, water_y + 20, cz, MAT_GLOW_WARM)

    # Front cargo crates on deck
    grid.fill_box(cx + 3, water_y + 4, cz - 2, cx + 6, water_y + 6, cz + 1, MAT_WOOD_LIGHT)


def stamp_orca(grid: VoxelGrid, cx: int, cz: int, water_y: int = WATER_Y, flip_x: int = 1) -> None:
    """Stamps a breaching voxel orca with dorsal fin & white eye patch."""
    for i in range(-6, 7):
        x = cx + i * flip_x
        y = water_y + int(round(2.5 * math.cos(i * 0.25))) - 1
        r = 2 if abs(i) < 4 else 1
        for dy in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if dy * dy + dz * dz <= r * r + 1:
                    mat = MAT_PENGUIN_WHITE if dy < 0 else MAT_PENGUIN_BLACK
                    grid.set(x, y + dy, cz + dz, mat)
        if i == 3:
            grid.set(x, y + 1, cz + r, MAT_PENGUIN_WHITE)
            grid.set(x, y + 1, cz - r, MAT_PENGUIN_WHITE)
    # Dorsal fin
    for fy in range(1, 5):
        grid.set(cx - flip_x * (fy // 2), water_y + 2 + fy, cz, MAT_PENGUIN_BLACK)
    # Splash foam
    for dx in (-3, 0, 3):
        grid.set(cx + dx, water_y, cz + 2, MAT_FOAM)
        grid.set(cx + dx, water_y, cz - 2, MAT_FOAM)


def stamp_ice_spire(grid: VoxelGrid, cx: int, cz: int, base_y: int, rad: int = 6, height: int = 20) -> None:
    for dz in range(-rad, rad + 1):
        for dx in range(-rad, rad + 1):
            d = math.sqrt(dx * dx + dz * dz)
            if d > rad:
                continue
            col_h = int(round(height * (1.0 - d / (rad + 0.8)) ** 1.25))
            for y in range(2, base_y + col_h + 1):
                if y <= WATER_Y - 1:
                    mat = MAT_ICE_SUBMERGED
                elif y >= base_y + col_h - 1 and col_h < height - 2:
                    mat = MAT_SNOW_TOP
                else:
                    rel = (y - base_y) / max(1, height)
                    mat = MAT_ICE_LIGHT if rel > 0.6 else (MAT_ICE_MID if rel > 0.25 else MAT_ICE_DEEP)
                grid.set(cx + dx, y, cz + dz, mat)


def stamp_wooden_bridge(grid: VoxelGrid, x0: int, z0: int, x1: int, z1: int, y: int) -> None:
    steps = max(abs(x1 - x0), abs(z1 - z0), 1)
    for s in range(steps + 1):
        t = s / float(steps)
        px = int(round(x0 + (x1 - x0) * t))
        pz = int(round(z0 + (z1 - z0) * t))
        mat = MAT_WOOD_LIGHT if s % 2 == 0 else MAT_WOOD_DARK
        for dz in range(-2, 3):
            for dx in range(-2, 3):
                if abs(x1 - x0) >= abs(z1 - z0):
                    grid.set(px, y, pz + dz, mat)
                else:
                    grid.set(px + dx, y, pz, mat)
        if s % 8 == 0:
            for py in range(4, y + 1):
                if abs(x1 - x0) >= abs(z1 - z0):
                    grid.set(px, py, pz - 2, MAT_WOOD_DARK)
                    grid.set(px, py, pz + 2, MAT_WOOD_DARK)
                else:
                    grid.set(px - 2, py, pz, MAT_WOOD_DARK)
                    grid.set(px + 2, py, pz, MAT_WOOD_DARK)


def stamp_campfire(grid: VoxelGrid, cx: int, base_y: int, cz: int) -> None:
    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        grid.set(cx + dx, base_y, cz + dz, MAT_WOOD_DARK)
    grid.set(cx, base_y, cz, MAT_GLOW_WARM)
    grid.set(cx, base_y + 1, cz, MAT_GLOW_WARM)


# =============================================================================
# 4 MODULAR HERO MODELS + 1 LARGE ASSEMBLED GRAND SCENE
# =============================================================================

def build_research_outpost(out_path: str) -> None:
    nx, ny, nz = 96, 80, 96
    grid = VoxelGrid(nx, ny, nz, WATER_Y)
    heights = [[0] * nz for _ in range(nx)]

    for z in range(nz):
        for x in range(nx):
            nx_f = (x - nx * 0.5) / (nx * 0.5)
            nz_f = (z - nz * 0.5) / (nz * 0.5)
            n1 = fbm2d(x * 0.09 + 2.0, z * 0.09 + 5.0, 3) - 0.5
            dist = math.sqrt((nx_f * 1.05) ** 2 + (nz_f * 1.08) ** 2) + n1 * 0.14
            if x < 5 or x >= nx - 5 or z < 5 or z >= nz - 5 or dist > 0.78:
                continue
            # Flat shelf in center-right for outpost, snow ridge at back-left
            ridge = 18.0 * math.exp(-(((nx_f + 0.35) * 1.5) ** 2 + ((nz_f + 0.32) * 1.5) ** 2) * 2.2)
            edge = smoothstep(0.80, 0.68, dist)
            h = int(round(clamp(16.0 + (8.0 + ridge) * edge, 16.0, 44.0)))
            if math.sqrt((nx_f - 0.10) ** 2 + (nz_f - 0.05) ** 2) < 0.36:
                h = 24  # Flat pad for outpost
            heights[x][z] = h

    populate_terrain_columns(grid, heights)
    add_shoreline_foam(grid, heights)
    stamp_research_outpost(grid, 52, 25, 50)
    stamp_penguin(grid, 36, heights[36][64] + 1, 64, fx=1, fz=1)
    stamp_penguin(grid, 42, heights[42][67] + 1, 67, fx=-1, fz=1)
    tris, size = export_voxel_glb(grid, out_path)
    print(f"Generated {out_path} ({tris} tris, {size / 1024:.1f} KB)")


def build_ice_arch_bay(out_path: str) -> None:
    nx, ny, nz = 96, 80, 96
    grid = VoxelGrid(nx, ny, nz, WATER_Y)
    heights = [[0] * nz for _ in range(nx)]

    for z in range(nz):
        for x in range(nx):
            nx_f = (x - nx * 0.5) / (nx * 0.5)
            nz_f = (z - nz * 0.5) / (nz * 0.5)
            n1 = fbm2d(x * 0.1 + 8.1, z * 0.1 + 1.3, 3) - 0.5
            # Two flanking ice shelves with a deep cyan channel in the middle
            d_left = math.sqrt(((nx_f + 0.45) * 1.4) ** 2 + (nz_f * 1.1) ** 2) + n1 * 0.12
            d_right = math.sqrt(((nx_f - 0.45) * 1.4) ** 2 + (nz_f * 1.1) ** 2) + n1 * 0.12
            if x < 5 or x >= nx - 5 or z < 5 or z >= nz - 5:
                continue
            if d_left < 0.55 or d_right < 0.55:
                h = 22 + int(round(8.0 * math.exp(-(nz_f + 0.2) ** 2 * 3.0)))
                heights[x][z] = h

    populate_terrain_columns(grid, heights)
    add_shoreline_foam(grid, heights)
    stamp_ice_arch(grid, 48, 44, WATER_Y + 4, span=26, height=30)
    stamp_orca(grid, 46, 66, WATER_Y, flip_x=1)
    stamp_orca(grid, 56, 26, WATER_Y, flip_x=-1)
    stamp_penguin(grid, 28, heights[28][52] + 1, 52, fx=1, fz=1)
    tris, size = export_voxel_glb(grid, out_path)
    print(f"Generated {out_path} ({tris} tris, {size / 1024:.1f} KB)")


def build_icebreaker_port(out_path: str) -> None:
    nx, ny, nz = 96, 80, 96
    grid = VoxelGrid(nx, ny, nz, WATER_Y)
    heights = [[0] * nz for _ in range(nx)]

    for z in range(nz):
        for x in range(nx):
            nx_f = (x - nx * 0.5) / (nx * 0.5)
            nz_f = (z - nz * 0.5) / (nz * 0.5)
            n1 = fbm2d(x * 0.09 + 4.4, z * 0.09 + 9.2, 3) - 0.5
            # Harbor shelf in back-left, open water in front-right for ship
            d = math.sqrt(((nx_f + 0.15) * 1.1) ** 2 + ((nz_f + 0.30) * 1.3) ** 2) + n1 * 0.12
            if x < 5 or x >= nx - 5 or z < 5 or z >= nz - 5 or d > 0.68:
                continue
            peak = 16.0 * math.exp(-(((nx_f + 0.38) * 1.6) ** 2 + ((nz_f + 0.40) * 1.6) ** 2) * 2.5)
            h = int(round(clamp(20.0 + peak, 20.0, 40.0)))
            if nz_f > -0.15:
                h = 19  # Flat harbor quay
            heights[x][z] = h

    populate_terrain_columns(grid, heights)
    add_shoreline_foam(grid, heights)
    stamp_wooden_bridge(grid, 44, 48, 44, 57, WATER_Y + 4)
    # Cargo crates & lantern on quay
    grid.fill_box(34, 20, 42, 37, 22, 45, MAT_WOOD_LIGHT)
    grid.fill_box(39, 20, 43, 41, 21, 45, MAT_WOOD_DARK)
    grid.fill_box(48, 20, 44, 48, 28, 44, MAT_METAL_DARK)
    grid.set(48, 28, 45, MAT_GLOW_WARM)
    stamp_icebreaker_ship(grid, 52, 68, WATER_Y)
    stamp_penguin(grid, 56, 20, 44, fx=0, fz=1)
    tris, size = export_voxel_glb(grid, out_path)
    print(f"Generated {out_path} ({tris} tris, {size / 1024:.1f} KB)")


def build_emperor_colony(out_path: str) -> None:
    nx, ny, nz = 96, 80, 96
    grid = VoxelGrid(nx, ny, nz, WATER_Y)
    heights = [[0] * nz for _ in range(nx)]

    for z in range(nz):
        for x in range(nx):
            nx_f = (x - nx * 0.5) / (nx * 0.5)
            nz_f = (z - nz * 0.5) / (nz * 0.5)
            n1 = fbm2d(x * 0.08 + 1.2, z * 0.08 + 6.7, 3) - 0.5
            dist = math.sqrt((nx_f * 1.04) ** 2 + (nz_f * 1.06) ** 2) + n1 * 0.14
            if x < 5 or x >= nx - 5 or z < 5 or z >= nz - 5 or dist > 0.78:
                continue
            edge = smoothstep(0.80, 0.68, dist)
            heights[x][z] = int(round(clamp(16.0 + 5.0 * edge, 16.0, 24.0)))

    populate_terrain_columns(grid, heights)
    add_shoreline_foam(grid, heights)
    stamp_ice_spire(grid, 30, 30, 20, rad=9, height=28)
    stamp_ice_spire(grid, 64, 34, 20, rad=8, height=23)
    stamp_campfire(grid, 48, heights[48][54] + 1, 54)

    colony_spots = [
        (41, 52, 1, 0), (55, 52, -1, 0), (48, 46, 0, 1),
        (44, 60, 1, -1), (53, 60, -1, -1), (36, 58, 1, 0),
    ]
    for px, pz, fx, fz in colony_spots:
        stamp_penguin(grid, px, heights[px][pz] + 1, pz, fx=fx, fz=fz)
    for px, pz in ((45, 55), (51, 56), (48, 50)):
        stamp_penguin(grid, px, heights[px][pz] + 1, pz, fx=0, fz=1, chick=True)

    tris, size = export_voxel_glb(grid, out_path)
    print(f"Generated {out_path} ({tris} tris, {size / 1024:.1f} KB)")


def build_grand_scene(out_path: str) -> None:
    """
    Assembles a large 160x84x160 (48cm x 48cm at 3mm) Polar Glacier Archipelago
    combining Lighthouse Peak, Ice Arch, Research Outpost, Emperor Colony,
    and Icebreaker Harbor on one continuous translucent cyan-blue ice block.
    """
    nx, ny, nz = 160, 84, 160
    grid = VoxelGrid(nx, ny, nz, WATER_Y)
    heights = [[0] * nz for _ in range(nx)]

    for z in range(nz):
        for x in range(nx):
            if x < 6 or x >= nx - 6 or z < 6 or z >= nz - 6:
                continue
            nx_f = (x - nx * 0.5) / (nx * 0.5)
            nz_f = (z - nz * 0.5) / (nz * 0.5)
            n1 = fbm2d(x * 0.065 + 3.1, z * 0.065 + 7.4, 3) - 0.5

            # Island 1 (Back-Right): Lighthouse Glacier Peak
            d_lh = math.sqrt(((nx_f - 0.32) * 1.6) ** 2 + ((nz_f + 0.34) * 1.6) ** 2) + n1 * 0.14
            # Island 2 (Center-Left): Research Outpost + High Snow Ridge
            d_op = math.sqrt(((nx_f + 0.34) * 1.45) ** 2 + ((nz_f + 0.16) * 1.35) ** 2) + n1 * 0.14
            # Island 3 (Front-Left): Emperor Penguin Colony Shelf
            d_col = math.sqrt(((nx_f + 0.34) * 1.55) ** 2 + ((nz_f - 0.40) * 1.55) ** 2) + n1 * 0.12

            h = 0
            if d_lh < 0.68:
                peak = 26.0 * math.exp(-(((nx_f - 0.16) * 2.4) ** 2 + ((nz_f + 0.42) * 2.4) ** 2) * 2.0)
                edge = smoothstep(0.70, 0.56, d_lh)
                h = max(h, int(round(clamp(17.0 + (12.0 + peak) * edge, 17.0, 56.0))))
                if math.sqrt((nx_f - 0.42) ** 2 + (nz_f + 0.34) ** 2) < 0.18:
                    h = 30  # Flat lighthouse pad

            if d_op < 0.72:
                ridge = 22.0 * math.exp(-(((nx_f + 0.52) * 2.2) ** 2 + ((nz_f + 0.28) * 2.2) ** 2) * 2.0)
                edge = smoothstep(0.74, 0.58, d_op)
                h_op = int(round(clamp(16.0 + (9.0 + ridge) * edge, 16.0, 48.0)))
                if math.sqrt((nx_f + 0.24) ** 2 + (nz_f + 0.06) ** 2) < 0.20:
                    h_op = 23  # Flat outpost pad
                h = max(h, h_op)

            if d_col < 0.58:
                edge = smoothstep(0.60, 0.46, d_col)
                h = max(h, int(round(clamp(16.0 + 4.0 * edge, 16.0, 22.0))))

            heights[x][z] = h

    populate_terrain_columns(grid, heights)
    add_shoreline_foam(grid, heights)

    # 1. Lighthouse on back-right peak pad
    lh_x, lh_z = 114, 52
    stamp_lighthouse(grid, lh_x, lh_z, heights[lh_x][lh_z] + 1)

    # 2. Research Outpost on center-left pad
    op_x, op_z = 60, 74
    stamp_research_outpost(grid, op_x, heights[op_x][op_z] + 1, op_z)

    # 3. Ice Arch spanning the channel between Back-Left & Back-Right
    stamp_ice_arch(grid, 84, 34, WATER_Y + 3, span=22, height=26)

    # 4. Connecting wooden boardwalks between Outpost <-> Colony & Outpost -> Harbor
    stamp_wooden_bridge(grid, 56, 94, 56, 108, WATER_Y + 4)
    stamp_wooden_bridge(grid, 76, 80, 96, 80, WATER_Y + 4)

    # 5. Icebreaker ship in front-right deep harbor channel
    stamp_icebreaker_ship(grid, 118, 122, WATER_Y)
    stamp_orca(grid, 92, 134, WATER_Y, flip_x=1)

    # 6. Emperor Penguin Colony + Ice Spires on front-left shelf
    stamp_ice_spire(grid, 34, 118, 19, rad=7, height=22)
    stamp_campfire(grid, 54, heights[54][118] + 1, 118)
    for px, pz, fx, fz in ((47, 116, 1, 0), (61, 116, -1, 0), (54, 110, 0, 1), (50, 124, 1, -1), (58, 124, -1, -1)):
        stamp_penguin(grid, px, heights[px][pz] + 1, pz, fx=fx, fz=fz)
    for px, pz in ((52, 120), (57, 119)):
        stamp_penguin(grid, px, heights[px][pz] + 1, pz, fx=0, fz=1, chick=True)

    # 7. Penguins near lighthouse & outpost
    stamp_penguin(grid, 102, heights[102][58] + 1, 58, fx=0, fz=1)
    stamp_penguin(grid, 72, heights[72][84] + 1, 84, fx=-1, fz=1)

    # 8. Floating ice floes in harbor
    for fx, fz in ((86, 108), (138, 92), (104, 142)):
        for dz in range(-2, 3):
            for dx in range(-2, 3):
                if dx * dx + dz * dz <= 4:
                    grid.set(fx + dx, WATER_Y - 1, fz + dz, MAT_ICE_MID)
                    if dx * dx + dz * dz <= 2:
                        grid.set(fx + dx, WATER_Y, fz + dz, MAT_SNOW_TOP)

    tris, size = export_voxel_glb(grid, out_path)
    print(f"Generated {out_path} ({tris} tris, {size / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    build_research_outpost("app/src/main/assets/models/glacier_research_outpost.glb")
    build_ice_arch_bay("app/src/main/assets/models/glacier_ice_arch_bay.glb")
    build_icebreaker_port("app/src/main/assets/models/glacier_icebreaker_port.glb")
    build_emperor_colony("app/src/main/assets/models/glacier_emperor_colony.glb")
    build_grand_scene("app/src/main/assets/models/glacier_grand_scene.glb")
