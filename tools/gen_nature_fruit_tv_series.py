#!/usr/bin/env python3
"""Generate fruit-TV style nature channel GLBs for all four biomes."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from nature_fruit_tv_lib import BIOME_BUILDERS, build_fruit_tv_glb  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
MODELS = os.path.join(ROOT, "app", "src", "main", "assets", "models")
BIOMES = ("grassland", "rainforest", "alpine", "glacier")


def main() -> None:
    os.makedirs(MODELS, exist_ok=True)
    for biome in BIOMES:
        scene = os.path.join(MODELS, f"nature_{biome}_scene.glb")
        kit = os.path.join(MODELS, f"nature_{biome}_kit.glb")
        build_fruit_tv_glb(scene, biome, kit=False)
        build_fruit_tv_glb(kit, biome, kit=True)
        print(f"OK {biome}: scene + kit")


if __name__ == "__main__":
    main()