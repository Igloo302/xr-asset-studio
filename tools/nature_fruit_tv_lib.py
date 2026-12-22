"""Shared fruit-TV style nature diorama builders (Unlit + ink outlines)."""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Tuple

from gen_glacier_bear_lighthouse import MeshBuilder, Vec3, rot_y, v_add

KitOffset = Tuple[Vec3, float]

# Hero mesh footprint matches fruit_tv_room.glb (~0.28 m), not portal frameSize (0.42 m).
_TV_MESH_XZ = 0.28
_LAYOUT = _TV_MESH_XZ / 0.42


def L(v: float) -> float:
    return v * _LAYOUT


def define_tv_shell_materials(mb: MeshBuilder) -> None:
    mb.define_material("Outline_Cream", "#c49a62")
    mb.define_material("TV_Cream", "#fff4e0")
    mb.define_material("TV_Trim", "#f0c98a")
    mb.define_material("TV_Screen", "#8ed4ff")
    mb.define_material("Sparkle_Gold", "#ffe875")


def add_tv_shell(mb: MeshBuilder, center: Vec3, yaw: float = 0.0, scale: float = 1.0) -> None:
    cx, cy, cz = center
    r = _LAYOUT
    mb.begin_outline_group()
    mb.add_ellipsoid(
        "TV_Cream",
        (cx, cy + L(0.006) * scale, cz),
        (_TV_MESH_XZ * 0.46 * scale, 0.020 * scale, _TV_MESH_XZ * 0.44 * scale),
        rings=14,
        segs=22,
        ry=yaw,
    )
    mb.add_ellipsoid(
        "TV_Trim",
        (cx, cy + L(0.009) * scale, cz + L(0.010) * scale),
        (0.36 * r * scale, 0.018 * scale, 0.34 * r * scale),
        rings=12,
        segs=18,
        ry=yaw,
    )
    mb.add_box(
        "TV_Screen",
        (cx, cy + L(0.011) * scale, cz + L(0.015) * scale),
        (0.30 * r * scale, 0.014 * scale, 0.005 * scale),
        ry=yaw,
    )
    mb.add_box("TV_Trim", (cx, cy - L(0.004) * scale, cz + L(0.012) * scale), (0.08 * r * scale, 0.006 * scale, 0.012 * scale), ry=yaw)
    mb.end_outline_group("Outline_Cream", thickness=0.0012)


# --- Grassland ---

def palette_grassland(mb: MeshBuilder) -> None:
    define_tv_shell_materials(mb)
    mb.define_material("Outline_Green", "#1a5c32")
    mb.define_material("Grass_Light", "#9fe86a")
    mb.define_material("Grass_Mid", "#6ecf45")
    mb.define_material("Grass_Dark", "#3f9e2e")
    mb.define_material("Windmill_White", "#fffaf2")
    mb.define_material("Windmill_Yellow", "#ffd85a")
    mb.define_material("Windmill_Blue", "#5ec4ff")
    mb.define_material("Beast_Cream", "#fff9ef")
    mb.define_material("Beast_Blush", "#ffb8c8")
    mb.define_material("Beast_Dark", "#2d3a28")
    mb.define_material("Cloud_White", "#f8fcff")
    mb.define_material("Cloud_Shadow", "#d6ecff")


def stamp_grassland_parts(mb: MeshBuilder, ground_y: float, kit: bool) -> None:
    if kit:
        add_tv_shell(mb, (0.0, ground_y, L(-0.14)), yaw=0.25, scale=0.88)
        _grass_mound(mb, (L(-0.11), ground_y - L(0.008), L(0.10)), 0.82 * _LAYOUT)
        _windmill(mb, (L(0.12), ground_y, L(0.08)), 0.78 * _LAYOUT)
        _beast(mb, (L(-0.05), ground_y, L(-0.08)), 0.85 * _LAYOUT)
        _cloud(mb, (L(0.10), ground_y + L(0.09), L(0.12)), 0.80 * _LAYOUT)
    else:
        add_tv_shell(mb, (0.0, ground_y + L(0.012), L(-0.04)), yaw=0.0)
        _grass_mound(mb, (0.0, ground_y - L(0.006), L(0.04)), 1.0 * _LAYOUT)
        _windmill(mb, (L(-0.06), ground_y, L(0.02)), 1.0 * _LAYOUT)
        _beast(mb, (L(0.05), ground_y, L(0.06)), 1.0 * _LAYOUT)
        _cloud(mb, (L(0.02), ground_y + L(0.10), L(0.05)), 0.95 * _LAYOUT)
        mb.add_sparkle_star("Sparkle_Gold", (L(0.10), ground_y + L(0.11), L(0.02)), L(0.0055), ry=0.3)


def _grass_mound(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    mb.begin_outline_group()
    mb.add_ellipsoid("Grass_Mid", (cx, cy + 0.018 * scale, cz), (0.085 * scale, 0.028 * scale, 0.072 * scale), rings=12, segs=20)
    mb.add_ellipsoid("Grass_Light", (cx - 0.02 * scale, cy + 0.032 * scale, cz + 0.01 * scale), (0.05 * scale, 0.018 * scale, 0.045 * scale), rings=10, segs=16)
    mb.add_ellipsoid("Grass_Dark", (cx + 0.03 * scale, cy + 0.012 * scale, cz - 0.02 * scale), (0.04 * scale, 0.012 * scale, 0.035 * scale), rings=8, segs=14)
    mb.end_outline_group("Outline_Green", thickness=0.0012)


def _windmill(mb: MeshBuilder, base: Vec3, scale: float) -> None:
    bx, by, bz = base
    mb.begin_outline_group()
    mb.add_frustum("Windmill_White", (bx, by + 0.038 * scale, bz), 0.004 * scale, 0.0025 * scale, 0.072 * scale, segs=14)
    mb.add_box("Windmill_Blue", (bx, by + 0.074 * scale, bz), (0.022 * scale, 0.012 * scale, 0.014 * scale), ry=0.2)
    hub = (bx, by + 0.080 * scale, bz + 0.002 * scale)
    mb.add_ellipsoid("Windmill_Yellow", hub, (0.006 * scale, 0.006 * scale, 0.004 * scale), rings=8, segs=12)
    for i in range(4):
        ang = math.pi * 0.5 * i + 0.15
        tip = v_add(hub, rot_y((0.0, 0.055 * scale, 0.0), ang))
        mb.add_box("Windmill_White", ((hub[0] + tip[0]) * 0.5, (hub[1] + tip[1]) * 0.5, (hub[2] + tip[2]) * 0.5), (0.035 * scale, 0.003 * scale, 0.010 * scale), ry=ang)
    mb.end_outline_group("Outline_Green", thickness=0.0010)


def _beast(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    mb.begin_outline_group()
    mb.add_ellipsoid("Beast_Cream", (cx, cy + 0.022 * scale, cz), (0.038 * scale, 0.030 * scale, 0.052 * scale), rings=12, segs=18)
    head = (cx + 0.028 * scale, cy + 0.038 * scale, cz + 0.012 * scale)
    mb.add_ellipsoid("Beast_Cream", head, (0.022 * scale, 0.020 * scale, 0.024 * scale), rings=10, segs=16)
    mb.add_ellipsoid("Beast_Dark", (head[0] + 0.012 * scale, head[1] + 0.006 * scale, head[2] + 0.010 * scale), (0.005 * scale, 0.005 * scale, 0.004 * scale), rings=6, segs=8)
    mb.end_outline_group("Outline_Green", thickness=0.0011)


def _cloud(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    mb.begin_outline_group()
    mb.add_ellipsoid("Cloud_White", (cx, cy, cz), (0.042 * scale, 0.016 * scale, 0.028 * scale), rings=10, segs=16)
    mb.add_ellipsoid("Cloud_Shadow", (cx + 0.030 * scale, cy - 0.006 * scale, cz + 0.006 * scale), (0.024 * scale, 0.012 * scale, 0.020 * scale), rings=8, segs=12)
    mb.end_outline_group("Outline_Cream", thickness=0.0009)


# --- Rainforest ---

def palette_rainforest(mb: MeshBuilder) -> None:
    define_tv_shell_materials(mb)
    mb.define_material("Outline_Jungle", "#0d4a28")
    mb.define_material("Leaf_Light", "#5fe08a")
    mb.define_material("Leaf_Mid", "#2db862")
    mb.define_material("Leaf_Dark", "#1a7a42")
    mb.define_material("Flower_Pink", "#ff7eb9")
    mb.define_material("Vine_Green", "#3a9e4a")
    mb.define_material("Frog_Lime", "#b8f04a")
    mb.define_material("Frog_Dark", "#2d5c18")
    mb.define_material("Mist_White", "#e8fff4", alpha=0.35, double_sided=True)


def stamp_rainforest_parts(mb: MeshBuilder, ground_y: float, kit: bool) -> None:
    if kit:
        add_tv_shell(mb, (0.0, ground_y, L(-0.14)), yaw=0.2, scale=0.88)
        _canopy(mb, (L(-0.10), ground_y + L(0.02), L(0.08)), 0.85 * _LAYOUT)
        _vine(mb, (L(0.10), ground_y, L(0.04)), 0.9 * _LAYOUT)
        _frog(mb, (L(-0.04), ground_y, L(-0.10)), 0.88 * _LAYOUT)
        _leaf_cluster(mb, (L(0.12), ground_y + L(0.06), L(0.14)), 0.75 * _LAYOUT)
    else:
        add_tv_shell(mb, (0.0, ground_y + L(0.012), L(-0.04)))
        _canopy(mb, (0.0, ground_y + L(0.04), L(0.02)), 1.0 * _LAYOUT)
        _canopy(mb, (L(0.02), ground_y + L(0.08), L(-0.02)), 0.78 * _LAYOUT)
        _vine(mb, (L(-0.05), ground_y, L(0.06)), 1.0 * _LAYOUT)
        _frog(mb, (L(0.06), ground_y, L(0.05)), 1.0 * _LAYOUT)
        _leaf_cluster(mb, (L(-0.08), ground_y + L(0.07), L(0.04)), 0.9 * _LAYOUT)
        mb.add_ellipsoid("Mist_White", (0.0, ground_y + L(0.09), 0.0), (L(0.12), L(0.04), L(0.10)), rings=8, segs=14)


def _canopy(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    mb.begin_outline_group()
    mb.add_ellipsoid("Leaf_Mid", (cx, cy, cz), (0.10 * scale, 0.05 * scale, 0.09 * scale), rings=10, segs=16)
    mb.add_ellipsoid("Leaf_Light", (cx - 0.04 * scale, cy + 0.02 * scale, cz), (0.06 * scale, 0.03 * scale, 0.06 * scale), rings=8, segs=12)
    mb.add_ellipsoid("Flower_Pink", (cx + 0.05 * scale, cy + 0.01 * scale, cz + 0.04 * scale), (0.018 * scale, 0.018 * scale, 0.018 * scale), rings=6, segs=10)
    mb.end_outline_group("Outline_Jungle", thickness=0.0011)


def _vine(mb: MeshBuilder, base: Vec3, scale: float) -> None:
    bx, by, bz = base
    mb.begin_outline_group()
    for t in range(9):
        y = by + t * 0.010 * scale
        sx = bx + math.sin(t * 0.85) * 0.020 * scale
        sz = bz + math.cos(t * 0.55) * 0.008 * scale
        mb.add_ellipsoid("Vine_Green", (sx, y, sz), (0.011 * scale, 0.013 * scale, 0.011 * scale), rings=8, segs=12)
        if t % 2 == 0:
            mb.add_ellipsoid("Leaf_Dark", (sx + 0.014 * scale, y + 0.008 * scale, sz), (0.018 * scale, 0.006 * scale, 0.012 * scale), rings=6, segs=10)
    mb.end_outline_group("Outline_Jungle", thickness=0.0010)


def _frog(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    mb.begin_outline_group()
    mb.add_ellipsoid("Frog_Lime", (cx, cy + 0.016 * scale, cz), (0.035 * scale, 0.022 * scale, 0.040 * scale), rings=10, segs=14)
    mb.add_ellipsoid("Frog_Dark", (cx, cy + 0.028 * scale, cz + 0.015 * scale), (0.018 * scale, 0.012 * scale, 0.020 * scale), rings=8, segs=10)
    mb.end_outline_group("Outline_Jungle", thickness=0.0010)


def _leaf_cluster(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    specs = [
        (0.0, 0.0, 0.0, 0.028, 0.008, 0.018),
        (0.022, 0.006, 0.014, 0.024, 0.007, 0.016, 0.45),
        (-0.020, 0.004, 0.010, 0.022, 0.006, 0.015, -0.35),
    ]
    for spec in specs:
        ox, oy, oz = spec[0], spec[1], spec[2]
        rx, ry_r, rz = spec[3], spec[4], spec[5]
        rot = spec[6] if len(spec) > 6 else 0.0
        mb.begin_outline_group()
        mb.add_ellipsoid(
            "Leaf_Light",
            (cx + L(ox), cy + oy * scale, cz + L(oz)),
            (rx * scale, ry_r * scale, rz * scale),
            rings=8,
            segs=12,
            ry=rot,
        )
        mb.add_ellipsoid("Leaf_Mid", (cx + L(ox) * 0.9, cy + (oy + 0.002) * scale, cz + L(oz) * 0.9), (rx * 0.55 * scale, ry_r * 0.4 * scale, rz * 0.5 * scale), rings=6, segs=10, ry=rot)
        mb.end_outline_group("Outline_Jungle", thickness=0.0008)


# --- Alpine (snow mountain) ---

def palette_alpine(mb: MeshBuilder) -> None:
    define_tv_shell_materials(mb)
    mb.define_material("Outline_Blue", "#1a3568")
    mb.define_material("Snow_Light", "#f8fcff")
    mb.define_material("Snow_Shadow", "#c8ddf5")
    mb.define_material("Cabin_Red", "#e84a52")
    mb.define_material("Cabin_Cream", "#fff5e8")
    mb.define_material("Pine_Dark", "#1f6a58")
    mb.define_material("Pine_Light", "#3cb892")


def stamp_alpine_parts(mb: MeshBuilder, ground_y: float, kit: bool) -> None:
    if kit:
        add_tv_shell(mb, (0.0, ground_y, L(-0.14)), yaw=0.22, scale=0.88)
        _snow_slope(mb, (L(-0.11), ground_y - L(0.006), L(0.09)), 0.84 * _LAYOUT)
        _cabin(mb, (L(0.11), ground_y, L(0.05)), 0.8 * _LAYOUT)
        _pine(mb, (L(-0.06), ground_y, L(-0.09)), 0.86 * _LAYOUT)
        _snowflakes(mb, (L(0.10), ground_y + L(0.08), L(0.12)), 0.8 * _LAYOUT)
    else:
        add_tv_shell(mb, (0.0, ground_y + L(0.012), L(-0.04)))
        _snow_slope(mb, (0.0, ground_y - L(0.008), L(0.04)), 1.0 * _LAYOUT)
        _cabin(mb, (L(-0.06), ground_y, L(0.02)), 0.95 * _LAYOUT)
        _pine(mb, (L(0.08), ground_y, L(-0.02)), 0.92 * _LAYOUT)
        _snowflakes(mb, (L(0.02), ground_y + L(0.10), L(0.06)), 1.0 * _LAYOUT)


def _snow_slope(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    mb.begin_outline_group()
    mb.add_ellipsoid("Snow_Light", (cx, cy + 0.015 * scale, cz), (0.09 * scale, 0.025 * scale, 0.07 * scale), rings=12, segs=18)
    mb.add_ellipsoid("Snow_Shadow", (cx + 0.03 * scale, cy + 0.008 * scale, cz - 0.02 * scale), (0.05 * scale, 0.015 * scale, 0.045 * scale), rings=8, segs=12)
    mb.end_outline_group("Outline_Blue", thickness=0.0011)


def _cabin(mb: MeshBuilder, base: Vec3, scale: float) -> None:
    bx, by, bz = base
    mb.begin_outline_group()
    mb.add_box("Cabin_Cream", (bx, by + 0.022 * scale, bz), (0.05 * scale, 0.038 * scale, 0.042 * scale))
    mb.add_frustum("Cabin_Red", (bx, by + 0.050 * scale, bz), 0.040 * scale, 0.003 * scale, 0.030 * scale, segs=4)
    mb.add_box("Cabin_Red", (bx, by + 0.012 * scale, bz + 0.022 * scale), (0.010 * scale, 0.014 * scale, 0.006 * scale))
    mb.add_frustum("Snow_Shadow", (bx + 0.028 * scale, by + 0.034 * scale, bz - 0.010 * scale), 0.006 * scale, 0.003 * scale, 0.022 * scale, segs=8)
    mb.end_outline_group("Outline_Blue", thickness=0.0010)


def _pine(mb: MeshBuilder, base: Vec3, scale: float) -> None:
    bx, by, bz = base
    mb.begin_outline_group()
    mb.add_frustum("Pine_Dark", (bx, by + 0.010 * scale, bz), 0.003 * scale, 0.002 * scale, 0.018 * scale, segs=10)
    mb.add_frustum("Pine_Light", (bx, by + 0.028 * scale, bz), 0.022 * scale, 0.004 * scale, 0.024 * scale, segs=18)
    mb.add_frustum("Pine_Dark", (bx, by + 0.044 * scale, bz), 0.016 * scale, 0.003 * scale, 0.020 * scale, segs=16)
    mb.end_outline_group("Outline_Blue", thickness=0.0010)


def _snowflake_crystal(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    mb.begin_outline_group()
    mb.add_ellipsoid("Snow_Light", (cx, cy, cz), (0.007 * scale, 0.003 * scale, 0.007 * scale), rings=6, segs=10)
    for i in range(6):
        ang = i * math.pi / 3.0
        arm = (cx + math.cos(ang) * 0.010 * scale, cy, cz + math.sin(ang) * 0.010 * scale)
        mb.add_box("Snow_Shadow", arm, (0.012 * scale, 0.002 * scale, 0.004 * scale), ry=ang)
    mb.end_outline_group("Outline_Blue", thickness=0.0008)


def _snowflakes(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    for ox, oy, oz in [(-0.03, 0.02, 0.0), (0.02, -0.01, 0.02), (0.04, 0.03, -0.02)]:
        _snowflake_crystal(mb, (cx + ox * scale, cy + oy * scale, cz + oz * scale), scale)


# --- Glacier ---

def palette_glacier(mb: MeshBuilder) -> None:
    define_tv_shell_materials(mb)
    mb.define_material("Outline_Cobalt", "#1a3378")
    mb.define_material("Ice_Light", "#9cf4ff")
    mb.define_material("Ice_Mid", "#52d2f0")
    mb.define_material("Ice_Deep", "#1e88ba")
    mb.define_material("LH_Red", "#ff4f5e")
    mb.define_material("LH_Cream", "#fff8ed")
    mb.define_material("Penguin_Black", "#1c222e")
    mb.define_material("Penguin_White", "#f5f8fc")
    mb.define_material("Penguin_Orange", "#f29a24")


def stamp_glacier_parts(mb: MeshBuilder, ground_y: float, kit: bool) -> None:
    if kit:
        add_tv_shell(mb, (0.0, ground_y, L(-0.14)), yaw=0.18, scale=0.88)
        _ice_floe(mb, (L(-0.10), ground_y - L(0.004), L(0.08)), 0.85 * _LAYOUT)
        _lighthouse(mb, (L(0.12), ground_y, L(0.02)), 0.75 * _LAYOUT)
        _penguin(mb, (L(-0.05), ground_y, L(-0.09)), 0.9 * _LAYOUT)
    else:
        add_tv_shell(mb, (0.0, ground_y + L(0.012), L(-0.04)))
        _ice_floe(mb, (0.0, ground_y - L(0.010), L(0.04)), 1.0 * _LAYOUT)
        _ice_floe(mb, (L(-0.08), ground_y - L(0.006), L(0.02)), 0.55 * _LAYOUT)
        _lighthouse(mb, (L(-0.04), ground_y, L(-0.06)), 0.82 * _LAYOUT)
        _penguin(mb, (L(0.07), ground_y, L(0.06)), 1.0 * _LAYOUT)


def _ice_floe(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    mb.begin_outline_group()
    mb.add_ellipsoid("Ice_Light", (cx, cy + 0.012 * scale, cz), (0.08 * scale, 0.022 * scale, 0.07 * scale), rings=10, segs=16)
    mb.add_ellipsoid("Ice_Mid", (cx, cy + 0.004 * scale, cz), (0.09 * scale, 0.018 * scale, 0.075 * scale), rings=10, segs=16)
    mb.end_outline_group("Outline_Cobalt", thickness=0.0011)


def _lighthouse(mb: MeshBuilder, base: Vec3, scale: float) -> None:
    bx, by, bz = base
    mb.begin_outline_group()
    mb.add_frustum("LH_Cream", (bx, by + 0.035 * scale, bz), 0.008 * scale, 0.005 * scale, 0.065 * scale, segs=12)
    mb.add_frustum("LH_Red", (bx, by + 0.068 * scale, bz), 0.014 * scale, 0.010 * scale, 0.022 * scale, segs=12)
    mb.end_outline_group("Outline_Cobalt", thickness=0.0010)


def _penguin(mb: MeshBuilder, center: Vec3, scale: float) -> None:
    cx, cy, cz = center
    mb.begin_outline_group()
    mb.add_ellipsoid("Penguin_White", (cx, cy + 0.020 * scale, cz), (0.028 * scale, 0.038 * scale, 0.024 * scale), rings=10, segs=14)
    mb.add_ellipsoid("Penguin_Black", (cx, cy + 0.034 * scale, cz + 0.006 * scale), (0.020 * scale, 0.022 * scale, 0.018 * scale), rings=8, segs=12)
    mb.add_ellipsoid("Penguin_Orange", (cx, cy + 0.008 * scale, cz + 0.014 * scale), (0.012 * scale, 0.008 * scale, 0.010 * scale), rings=6, segs=8)
    mb.end_outline_group("Outline_Cobalt", thickness=0.0010)


def stamp_fruit_tv_piece(
    mb: MeshBuilder,
    biome: str,
    piece: str,
    *,
    kit: bool = False,
    scale: float = 1.0,
    layout: bool = True,
) -> None:
    """Stamp a single spec part; when layout=False, geometry is authored at the node pivot."""
    gy = -0.02 if kit else -0.04
    s = scale

    def _xz(kit_off: Vec3, scene_off: Vec3) -> Vec3:
        if layout:
            return kit_off if kit else scene_off
        src = kit_off if kit else scene_off
        return (0.0, src[1], 0.0)

    if biome == "grassland":
        if piece == "shell":
            if kit:
                cz = 0.0 if not layout else L(-0.14)
                add_tv_shell(mb, (0.0, gy, cz), yaw=0.25, scale=0.88 * s)
            else:
                cz = 0.0 if not layout else L(-0.04)
                add_tv_shell(mb, (0.0, gy + L(0.012), cz), scale=s)
        elif piece == "mound":
            off = _xz((L(-0.11), gy - L(0.008), L(0.10)), (0.0, gy - L(0.006), L(0.04)))
            sc = (0.82 if kit else 1.0) * _LAYOUT * s
            _grass_mound(mb, off, sc)
        elif piece == "windmill":
            off = _xz((L(0.12), gy, L(0.08)), (L(-0.06), gy, L(0.02)))
            sc = (0.78 if kit else 1.0) * _LAYOUT * s
            _windmill(mb, off, sc)
        elif piece == "beast":
            off = _xz((L(-0.05), gy, L(-0.08)), (L(0.05), gy, L(0.06)))
            sc = (0.85 if kit else 1.0) * _LAYOUT * s
            _beast(mb, off, sc)
        elif piece == "cloud":
            off = _xz((L(0.10), gy + L(0.09), L(0.12)), (L(0.02), gy + L(0.10), L(0.05)))
            sc = (0.80 if kit else 0.95) * _LAYOUT * s
            _cloud(mb, off, sc)
        else:
            raise KeyError(piece)
    elif biome == "rainforest":
        if piece == "shell":
            if kit:
                cz = 0.0 if not layout else L(-0.14)
                add_tv_shell(mb, (0.0, gy, cz), yaw=0.2, scale=0.88 * s)
            else:
                cz = 0.0 if not layout else L(-0.04)
                add_tv_shell(mb, (0.0, gy + L(0.012), cz), scale=s)
        elif piece == "canopy":
            if kit:
                off = _xz((L(-0.10), gy + L(0.02), L(0.08)), (0.0, gy + L(0.04), L(0.02)))
                sc = 0.85 * _LAYOUT * s
                _canopy(mb, off, sc)
            elif layout:
                _canopy(mb, (0.0, gy + L(0.04), L(0.02)), 1.0 * _LAYOUT * s)
                _canopy(mb, (L(0.02), gy + L(0.08), L(-0.02)), 0.78 * _LAYOUT * s)
            else:
                _canopy(mb, (0.0, gy + L(0.04), L(0.02)), 1.0 * _LAYOUT * s)
                _canopy(mb, (L(0.02), gy + L(0.08), L(-0.02)), 0.78 * _LAYOUT * s)
        elif piece == "vine":
            off = _xz((L(0.10), gy, L(0.04)), (L(-0.05), gy, L(0.06)))
            _vine(mb, off, (0.9 if kit else 1.0) * _LAYOUT * s)
        elif piece == "frog":
            off = _xz((L(-0.04), gy, L(-0.10)), (L(0.06), gy, L(0.05)))
            _frog(mb, off, (0.88 if kit else 1.0) * _LAYOUT * s)
        elif piece == "leaves":
            off = _xz((L(0.12), gy + L(0.06), L(0.14)), (L(-0.08), gy + L(0.07), L(0.04)))
            _leaf_cluster(mb, off, (0.75 if kit else 0.9) * _LAYOUT * s)
        else:
            raise KeyError(piece)
    elif biome == "alpine":
        if piece == "shell":
            if kit:
                cz = 0.0 if not layout else L(-0.14)
                add_tv_shell(mb, (0.0, gy, cz), yaw=0.22, scale=0.88 * s)
            else:
                cz = 0.0 if not layout else L(-0.04)
                add_tv_shell(mb, (0.0, gy + L(0.012), cz), scale=s)
        elif piece == "slope":
            off = _xz((L(-0.11), gy - L(0.006), L(0.09)), (0.0, gy - L(0.008), L(0.04)))
            _snow_slope(mb, off, (0.84 if kit else 1.0) * _LAYOUT * s)
        elif piece == "hut":
            off = _xz((L(0.11), gy, L(0.05)), (L(-0.06), gy, L(0.02)))
            _cabin(mb, off, (0.8 if kit else 0.95) * _LAYOUT * s)
        elif piece == "pine":
            off = _xz((L(-0.06), gy, L(-0.09)), (L(0.08), gy, L(-0.02)))
            _pine(mb, off, (0.86 if kit else 0.92) * _LAYOUT * s)
        elif piece == "snow":
            off = _xz((L(0.10), gy + L(0.08), L(0.12)), (L(0.02), gy + L(0.10), L(0.06)))
            _snowflakes(mb, off, (0.8 if kit else 1.0) * _LAYOUT * s)
        else:
            raise KeyError(piece)
    elif biome == "glacier":
        if piece == "shell":
            if kit:
                cz = 0.0 if not layout else L(-0.14)
                add_tv_shell(mb, (0.0, gy, cz), yaw=0.18, scale=0.88 * s)
            else:
                cz = 0.0 if not layout else L(-0.04)
                add_tv_shell(mb, (0.0, gy + L(0.012), cz), scale=s)
        elif piece == "floe":
            off = _xz((L(-0.10), gy - L(0.004), L(0.08)), (0.0, gy - L(0.010), L(0.04)))
            _ice_floe(mb, off, (0.85 if kit else 1.0) * _LAYOUT * s)
            if layout and not kit:
                _ice_floe(mb, (L(-0.08), gy - L(0.006), L(0.02)), 0.55 * _LAYOUT * s)
        elif piece == "light":
            off = _xz((L(0.12), gy, L(0.02)), (L(-0.04), gy, L(-0.06)))
            _lighthouse(mb, off, (0.75 if kit else 0.82) * _LAYOUT * s)
        elif piece == "penguin":
            off = _xz((L(-0.05), gy, L(-0.09)), (L(0.07), gy, L(0.06)))
            _penguin(mb, off, (0.9 if kit else 1.0) * _LAYOUT * s)
        else:
            raise KeyError(piece)
    else:
        raise KeyError(biome)


BIOME_BUILDERS: Dict[str, Tuple[Callable[[MeshBuilder], None], Callable[[MeshBuilder, float, bool], None]]] = {
    "grassland": (palette_grassland, stamp_grassland_parts),
    "rainforest": (palette_rainforest, stamp_rainforest_parts),
    "alpine": (palette_alpine, stamp_alpine_parts),
    "glacier": (palette_glacier, stamp_glacier_parts),
}


def build_fruit_tv_glb(out_path: str, biome: str, kit: bool) -> None:
    if biome not in BIOME_BUILDERS:
        raise ValueError(f"unknown biome: {biome}")
    palette_fn, stamp_fn = BIOME_BUILDERS[biome]
    mb = MeshBuilder()
    palette_fn(mb)
    ground_y = -0.02 if kit else -0.04
    stamp_fn(mb, ground_y, kit)
    root = f"Nature{biome.title()}{'Kit' if kit else 'Scene'}"
    mb.build_glb(out_path, root_name=root)