#!/usr/bin/env python3
"""Fruit-TV nature channel parts + animated scene/kit GLBs (Idle clips per spec §3)."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "toon_glacier"))

from gen_glacier_bear_lighthouse import MeshBuilder  # noqa: E402
from gen_nature_animated_styles import MOTIONS, PARTS, _place  # noqa: E402
from mesh_builder_bridge import ingest_mesh_builder  # noqa: E402
from nature_fruit_tv_lib import BIOME_BUILDERS, stamp_fruit_tv_piece  # noqa: E402
from toon_glb_core import ToonGlbScene  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
MODELS = os.path.join(ROOT, "app", "src", "main", "assets", "models")
BIOMES = ("grassland", "rainforest", "alpine", "glacier")
PREFIX = "nature"


def _palette_mb(biome: str) -> MeshBuilder:
    mb = MeshBuilder()
    BIOME_BUILDERS[biome][0](mb)
    return mb


def _scene_for(biome: str, root: str) -> ToonGlbScene:
    return ToonGlbScene(root_name=root)


def build_part(biome: str, piece: str, out_path: str) -> dict:
    scene = _scene_for(biome, piece)
    mb = _palette_mb(biome)
    stamp_fruit_tv_piece(mb, biome, piece, kit=False, scale=1.0, layout=False)
    node = scene.part(piece)
    ingest_mesh_builder(node, mb, scene)
    kind, amount, period = MOTIONS.get(piece, ("bob", 0.004, 2.4))
    scene.animate(piece, kind, amount, period)
    return scene.export_glb(out_path)


def build_group(biome: str, kit: bool, out_path: str) -> dict:
    kind_name = "kit" if kit else "scene"
    scene = _scene_for(biome, f"nature_{biome}_{kind_name}")
    scene_shrink = 0.59 if not kit else 0.73
    for piece in PARTS[biome]:
        origin, scale = _place(biome, piece, kit)
        origin = (origin[0] * scene_shrink, origin[1] * scene_shrink, origin[2] * scene_shrink)
        scale *= scene_shrink
        mb = _palette_mb(biome)
        stamp_fruit_tv_piece(mb, biome, piece, kit=kit, scale=scale, layout=False)
        node = scene.part(piece, translation=origin)
        ingest_mesh_builder(node, mb, scene)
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
        print(f"OK fruit-tv {biome}")


if __name__ == "__main__":
    main()