#!/usr/bin/env python3
"""Generate voxel-style nature channel GLBs (nature_voxel_<biome>_scene|kit)."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from nature_voxel_lib import build_voxel_glb  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
MODELS = os.path.join(ROOT, "app", "src", "main", "assets", "models")
BIOMES = ("grassland", "rainforest", "alpine", "glacier")


def main() -> None:
    os.makedirs(MODELS, exist_ok=True)
    for biome in BIOMES:
        scene = os.path.join(MODELS, f"nature_voxel_{biome}_scene.glb")
        kit = os.path.join(MODELS, f"nature_voxel_{biome}_kit.glb")
        build_voxel_glb(scene, biome, kit=False)
        build_voxel_glb(kit, biome, kit=True)
        print(f"OK voxel {biome}")


if __name__ == "__main__":
    main()