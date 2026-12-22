#!/usr/bin/env python3
"""Voxel nature channel parts + animated scene/kit GLBs (no cyan ice base, Idle per spec §3)."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "toon_glacier"))

from gen_nature_animated_styles import MOTIONS, PARTS, _place  # noqa: E402
from mesh_builder_bridge import ingest_voxel_grid  # noqa: E402
from nature_voxel_lib import init_voxel_palette, piece_grid, stamp_voxel_piece  # noqa: E402
from toon_glb_core import ToonGlbScene  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
MODELS = os.path.join(ROOT, "app", "src", "main", "assets", "models")
BIOMES = ("grassland", "rainforest", "alpine", "glacier")
PREFIX = "nature_voxel"


def _scene(biome: str, root: str) -> ToonGlbScene:
    return ToonGlbScene(root_name=root)


def _stamp_into_scene(scene: ToonGlbScene, biome: str, piece: str, *, kit: bool, translation) -> None:
    init_voxel_palette()
    grid = piece_grid()
    stamp_voxel_piece(grid, biome, piece, kit=kit)
    node = scene.part(piece, translation=translation)
    ingest_voxel_grid(node, grid, scene)


def build_part(biome: str, piece: str, out_path: str) -> dict:
    scene = _scene(biome, piece)
    _stamp_into_scene(scene, biome, piece, kit=False, translation=(0.0, 0.0, 0.0))
    kind, amount, period = MOTIONS.get(piece, ("bob", 0.004, 2.4))
    scene.animate(piece, kind, amount, period)
    return scene.export_glb(out_path)


def build_group(biome: str, kit: bool, out_path: str) -> dict:
    kind_name = "kit" if kit else "scene"
    scene = _scene(biome, f"{PREFIX}_{biome}_{kind_name}")
    for piece in PARTS[biome]:
        origin, _scale = _place(biome, piece, kit)
        _stamp_into_scene(scene, biome, piece, kit=kit, translation=origin)
        motion_kind, amount, period = MOTIONS.get(piece, ("bob", 0.004, 2.4))
        scene.animate(piece, motion_kind, amount, period)
    info = scene.export_glb(out_path)
    lim = 0.40 if kit else 0.30
    sz = info["sizeMeters"]
    if sz[0] > lim or sz[2] > lim:
        raise SystemExit(f"{out_path} exceeds {lim} m footprint: {sz}")
    return info


def main() -> None:
    os.makedirs(MODELS, exist_ok=True)
    for biome in BIOMES:
        for piece in PARTS[biome]:
            path = os.path.join(MODELS, f"{PREFIX}_{biome}_{piece}.glb")
            build_part(biome, piece, path)
        for kind, kit in (("scene", False), ("kit", True)):
            path = os.path.join(MODELS, f"{PREFIX}_{biome}_{kind}.glb")
            build_group(biome, kit, path)
        print(f"OK voxel {biome}")


if __name__ == "__main__":
    main()