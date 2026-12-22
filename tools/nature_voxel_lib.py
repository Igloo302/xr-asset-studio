"""3 mm voxel nature TV dioramas (cream shell + blocky habitat)."""

from __future__ import annotations

import math
from typing import Callable, Dict, Tuple

import voxel_diorama_lib as vox

V = vox.VOXEL
# Extended material IDs for nature voxel series
NV_TV_CREAM = 40
NV_TV_TRIM = 41
NV_SCREEN = 42
NV_GRASS = 43
NV_GRASS_DK = 44
NV_WINDMILL = 45
NV_CLOUD = 46
NV_LEAF = 47
NV_LEAF_DK = 48
NV_FROG = 49
NV_SNOW = 50
NV_CABIN = 51
NV_PINE = 52
NV_ICE = 53
NV_ICE_DK = 54
NV_LH = 55
NV_PENGUIN = 56
NV_ACCENT = 57

EXTRA_PALETTE = {
    NV_TV_CREAM: "#fff4e0",
    NV_TV_TRIM: "#f0c98a",
    NV_SCREEN: "#8ed4ff",
    NV_GRASS: "#9fe86a",
    NV_GRASS_DK: "#3f9e2e",
    NV_WINDMILL: "#ffd85a",
    NV_CLOUD: "#f8fcff",
    NV_LEAF: "#5fe08a",
    NV_LEAF_DK: "#1a7a42",
    NV_FROG: "#b8f04a",
    NV_SNOW: "#f8fcff",
    NV_CABIN: "#e84a52",
    NV_PINE: "#2cb892",
    NV_ICE: "#9cf4ff",
    NV_ICE_DK: "#52d2f0",
    NV_LH: "#ff4f5e",
    NV_PENGUIN: "#1c222e",
    NV_ACCENT: "#ffe875",
}


def _grid() -> vox.VoxelGrid:
    return vox.VoxelGrid(112, 72, 112, water_y=-1)


def _wx(g: vox.VoxelGrid, gx: int, gy: int, gz: int) -> Tuple[float, float, float]:
    ox = g.nx * V * 0.5
    oz = g.nz * V * 0.5
    return ((gx * V) - ox, gy * V - 0.04, (gz * V) - oz)


def _box(g: vox.VoxelGrid, x0: int, y0: int, z0: int, x1: int, y1: int, z1: int, mat: int) -> None:
    g.fill_box(x0, y0, z0, x1, y1, z1, mat)


def _tv_shell(g: vox.VoxelGrid, base_y: int, kit: bool) -> None:
    del kit  # kit shell is a full TV, not a spread slab
    cx, cz = g.nx // 2, g.nz // 2
    by = base_y
    hx, hz, ht = 24, 24, 8
    _box(g, cx - hx, by, cz - hz, cx + hx, by + ht - 1, cz + hz, NV_TV_CREAM)
    # Front (+z): bezel overwrites cream so trim and screen stay visible in the mesh.
    fz = cz + hz
    _box(g, cx - 20, by + 1, fz - 2, cx + 20, by + ht - 2, fz, NV_TV_TRIM)
    _box(g, cx - 14, by + 2, fz - 1, cx + 14, by + ht - 3, fz, NV_SCREEN)
    _box(g, cx - 6, by, fz - 2, cx + 6, by + 1, fz, NV_TV_TRIM)


def _stamp_grassland(g: vox.VoxelGrid, kit: bool) -> None:
    cx, cz = g.nx // 2, g.nz // 2
    base = 8
    _tv_shell(g, base, kit)
    if kit:
        _box(g, cx - 28, base, cz + 6, cx - 10, base + 5, cz + 22, NV_GRASS)
        _box(g, cx + 14, base, cz + 4, cx + 24, base + 18, cz + 14, NV_WINDMILL)
        _box(g, cx - 8, base, cz - 18, cx + 6, base + 6, cz - 6, NV_GRASS_DK)
        _box(g, cx + 12, base + 14, cz + 16, cx + 22, base + 18, cz + 26, NV_CLOUD)
    else:
        _box(g, cx - 16, base, cz + 2, cx + 16, base + 6, cz + 20, NV_GRASS)
        _box(g, cx - 22, base, cz + 4, cx - 14, base + 20, cz + 12, NV_WINDMILL)
        _box(g, cx + 6, base, cz + 6, cx + 14, base + 8, cz + 16, NV_GRASS_DK)
        _box(g, cx - 4, base + 16, cz + 10, cx + 8, base + 20, cz + 18, NV_CLOUD)


def _stamp_rainforest(g: vox.VoxelGrid, kit: bool) -> None:
    cx, cz = g.nx // 2, g.nz // 2
    base = 8
    _tv_shell(g, base, kit)
    if kit:
        _box(g, cx - 26, base + 8, cz + 8, cx - 8, base + 16, cz + 24, NV_LEAF)
        _box(g, cx + 12, base, cz + 2, cx + 16, base + 14, cz + 6, NV_LEAF_DK)
        _box(g, cx - 6, base, cz - 16, cx + 4, base + 5, cz - 4, NV_FROG)
        _box(g, cx + 14, base + 6, cz + 14, cx + 24, base + 10, cz + 24, NV_LEAF)
    else:
        _box(g, cx - 14, base + 10, cz, cx + 14, base + 18, cz + 14, NV_LEAF)
        _box(g, cx - 10, base + 14, cz - 4, cx + 10, base + 20, cz + 8, NV_LEAF)
        _box(g, cx - 6, base + 4, cz + 8, cx + 2, base + 14, cz + 12, NV_LEAF_DK)
        _box(g, cx + 8, base, cz + 6, cx + 16, base + 6, cz + 16, NV_FROG)
        _box(g, cx - 12, base + 12, cz + 4, cx - 4, base + 16, cz + 12, NV_LEAF)


def _stamp_alpine(g: vox.VoxelGrid, kit: bool) -> None:
    cx, cz = g.nx // 2, g.nz // 2
    base = 8
    _tv_shell(g, base, kit)
    if kit:
        _box(g, cx - 28, base, cz + 6, cx - 8, base + 5, cz + 22, NV_SNOW)
        _box(g, cx + 10, base, cz + 2, cx + 22, base + 10, cz + 14, NV_CABIN)
        _box(g, cx - 8, base, cz - 18, cx + 2, base + 16, cz - 6, NV_PINE)
        _box(g, cx + 14, base + 14, cz + 16, cx + 20, base + 18, cz + 22, NV_ACCENT)
    else:
        _box(g, cx - 16, base, cz + 2, cx + 16, base + 5, cz + 20, NV_SNOW)
        _box(g, cx - 14, base, cz - 2, cx - 4, base + 10, cz + 6, NV_CABIN)
        _box(g, cx + 8, base, cz - 4, cx + 16, base + 18, cz + 6, NV_PINE)
        for ox, oy, oz in [(-6, 18, 10), (4, 20, 14), (8, 16, 8)]:
            _box(g, cx + ox, base + oy, cz + oz, cx + ox + 2, base + oy + 2, cz + oz + 2, NV_ACCENT)


def _stamp_glacier(g: vox.VoxelGrid, kit: bool) -> None:
    cx, cz = g.nx // 2, g.nz // 2
    base = 8
    _tv_shell(g, base, kit)
    if kit:
        _box(g, cx - 26, base, cz + 6, cx - 8, base + 5, cz + 22, NV_ICE)
        _box(g, cx + 14, base, cz, cx + 20, base + 18, cz + 6, NV_LH)
        _box(g, cx - 8, base, cz - 16, cx + 4, base + 8, cz - 4, NV_PENGUIN)
    else:
        _box(g, cx - 16, base, cz + 2, cx + 16, base + 5, cz + 20, NV_ICE)
        _box(g, cx - 18, base, cz - 4, cx - 10, base + 4, cz + 4, NV_ICE_DK)
        _box(g, cx - 8, base, cz - 14, cx - 2, base + 18, cz - 8, NV_LH)
        _box(g, cx + 8, base, cz + 8, cx + 16, base + 10, cz + 16, NV_PENGUIN)


VOXEL_STAMPERS: Dict[str, Callable[[vox.VoxelGrid, bool], None]] = {
    "grassland": _stamp_grassland,
    "rainforest": _stamp_rainforest,
    "alpine": _stamp_alpine,
    "glacier": _stamp_glacier,
}


def init_voxel_palette() -> None:
    merged = dict(vox.PALETTE_HEX)
    merged.update(EXTRA_PALETTE)
    vox.PALETTE_HEX.clear()
    vox.PALETTE_HEX.update(merged)


def piece_grid() -> vox.VoxelGrid:
    return vox.VoxelGrid(64, 48, 64, water_y=-1)


def stamp_voxel_piece(g: vox.VoxelGrid, biome: str, piece: str, *, kit: bool) -> None:
    """Stamp one nature part into a small grid; call init_voxel_palette() first."""
    cx, cz = g.nx // 2, g.nz // 2
    base = 8
    if piece == "shell":
        _tv_shell(g, base, kit)
        return
    if biome == "grassland":
        if piece == "mound":
            if kit:
                _box(g, cx - 28, base, cz + 6, cx - 10, base + 5, cz + 22, NV_GRASS)
            else:
                _box(g, cx - 16, base, cz + 2, cx + 16, base + 6, cz + 20, NV_GRASS)
        elif piece == "windmill":
            if kit:
                _box(g, cx + 14, base, cz + 4, cx + 24, base + 18, cz + 14, NV_WINDMILL)
            else:
                _box(g, cx - 22, base, cz + 4, cx - 14, base + 20, cz + 12, NV_WINDMILL)
        elif piece == "beast":
            if kit:
                _box(g, cx - 8, base, cz - 18, cx + 6, base + 6, cz - 6, NV_GRASS_DK)
            else:
                _box(g, cx + 6, base, cz + 6, cx + 14, base + 8, cz + 16, NV_GRASS_DK)
        elif piece == "cloud":
            if kit:
                _box(g, cx + 12, base + 14, cz + 16, cx + 22, base + 18, cz + 26, NV_CLOUD)
            else:
                _box(g, cx - 4, base + 16, cz + 10, cx + 8, base + 20, cz + 18, NV_CLOUD)
        else:
            raise KeyError(piece)
    elif biome == "rainforest":
        if piece == "canopy":
            if kit:
                _box(g, cx - 26, base + 8, cz + 8, cx - 8, base + 16, cz + 24, NV_LEAF)
            else:
                _box(g, cx - 14, base + 10, cz, cx + 14, base + 18, cz + 14, NV_LEAF)
                _box(g, cx - 10, base + 14, cz - 4, cx + 10, base + 20, cz + 8, NV_LEAF)
        elif piece == "vine":
            if kit:
                _box(g, cx + 12, base, cz + 2, cx + 16, base + 14, cz + 6, NV_LEAF_DK)
            else:
                _box(g, cx - 6, base + 4, cz + 8, cx + 2, base + 14, cz + 12, NV_LEAF_DK)
        elif piece == "frog":
            if kit:
                _box(g, cx - 6, base, cz - 16, cx + 4, base + 5, cz - 4, NV_FROG)
            else:
                _box(g, cx + 8, base, cz + 6, cx + 16, base + 6, cz + 16, NV_FROG)
        elif piece == "leaves":
            if kit:
                _box(g, cx + 14, base + 6, cz + 14, cx + 24, base + 10, cz + 24, NV_LEAF)
            else:
                _box(g, cx - 12, base + 12, cz + 4, cx - 4, base + 16, cz + 12, NV_LEAF)
        else:
            raise KeyError(piece)
    elif biome == "alpine":
        if piece == "slope":
            if kit:
                _box(g, cx - 28, base, cz + 6, cx - 8, base + 5, cz + 22, NV_SNOW)
            else:
                _box(g, cx - 16, base, cz + 2, cx + 16, base + 5, cz + 20, NV_SNOW)
        elif piece == "hut":
            if kit:
                _box(g, cx + 10, base, cz + 2, cx + 22, base + 10, cz + 14, NV_CABIN)
            else:
                _box(g, cx - 14, base, cz - 2, cx - 4, base + 10, cz + 6, NV_CABIN)
        elif piece == "pine":
            if kit:
                _box(g, cx - 8, base, cz - 18, cx + 2, base + 16, cz - 6, NV_PINE)
            else:
                _box(g, cx + 8, base, cz - 4, cx + 16, base + 18, cz + 6, NV_PINE)
        elif piece == "snow":
            if kit:
                _box(g, cx + 14, base + 14, cz + 16, cx + 20, base + 18, cz + 22, NV_ACCENT)
            else:
                for ox, oy, oz in [(-6, 18, 10), (4, 20, 14), (8, 16, 8)]:
                    _box(g, cx + ox, base + oy, cz + oz, cx + ox + 2, base + oy + 2, cz + oz + 2, NV_ACCENT)
        else:
            raise KeyError(piece)
    elif biome == "glacier":
        if piece == "floe":
            if kit:
                _box(g, cx - 26, base, cz + 6, cx - 8, base + 5, cz + 22, NV_ICE)
            else:
                _box(g, cx - 16, base, cz + 2, cx + 16, base + 5, cz + 20, NV_ICE)
                _box(g, cx - 18, base, cz - 4, cx - 10, base + 4, cz + 4, NV_ICE_DK)
        elif piece == "light":
            if kit:
                _box(g, cx + 14, base, cz, cx + 20, base + 18, cz + 6, NV_LH)
            else:
                _box(g, cx - 8, base, cz - 14, cx - 2, base + 18, cz - 8, NV_LH)
        elif piece == "penguin":
            if kit:
                _box(g, cx - 8, base, cz - 16, cx + 4, base + 8, cz - 4, NV_PENGUIN)
            else:
                _box(g, cx + 8, base, cz + 8, cx + 16, base + 10, cz + 16, NV_PENGUIN)
        else:
            raise KeyError(piece)
    else:
        raise KeyError(biome)


def build_voxel_glb(out_path: str, biome: str, kit: bool) -> None:
    if biome not in VOXEL_STAMPERS:
        raise ValueError(biome)
    init_voxel_palette()
    g = _grid()
    VOXEL_STAMPERS[biome](g, kit)
    vox.export_voxel_glb(g, out_path)