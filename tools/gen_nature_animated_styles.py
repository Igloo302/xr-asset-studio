#!/usr/bin/env python3
"""Paper-cut, painterly, and toon part models for the four nature scenes.

Uses fruit-TV shaped meshes (not placeholder boxes), recolored and post-processed per style.
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "toon_glacier"))

from gen_glacier_bear_lighthouse import MeshBuilder  # noqa: E402
from nature_style_lib import ingest_styled_part, stamp_styled_mesh  # noqa: E402
from toon_glb_core import ToonGlbScene  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
MODELS = os.path.join(ROOT, "app", "src", "main", "assets", "models")
ARTIFACTS = os.path.join(ROOT, "app", "src", "main", "assets", "artifacts")

STYLES = ("paper", "paint", "toon")
STYLE_TITLE = {"paper": "纸雕", "paint": "油画", "toon": "卡通"}
BIOMES = ("grassland", "rainforest", "alpine", "glacier")
BIOME_TITLE = {
    "grassland": "草原",
    "rainforest": "雨林",
    "alpine": "雪山",
    "glacier": "冰川",
}

MOTIONS = {
    "windmill": ("spin", 1.0, 2.4),
    "cloud": ("bob", 0.008, 2.2),
    "beast": ("bob", 0.006, 1.6),
    "leaves": ("sway", 0.18, 1.8),
    "frog": ("bob", 0.007, 1.2),
    "snow": ("bob", 0.010, 2.6),
    "pine": ("sway", 0.15, 2.0),
    "light": ("spin", 1.0, 3.2),
    "penguin": ("bob", 0.005, 1.4),
    "vine": ("sway", 0.12, 2.0),
    "shell": ("bob", 0.003, 3.0),
}

PARTS = {
    "grassland": ("shell", "mound", "windmill", "beast", "cloud"),
    "rainforest": ("shell", "canopy", "vine", "frog", "leaves"),
    "alpine": ("shell", "slope", "hut", "pine", "snow"),
    "glacier": ("shell", "floe", "light", "penguin"),
}


def _place(biome: str, piece: str, kit: bool) -> tuple:
    table = {
        "grassland": {
            "shell": ((0.0, 0.0, -0.06), 1.0),
            "mound": ((0.0, 0.0, 0.03), 1.0),
            "windmill": ((-0.06, 0.0, 0.0), 0.9),
            "beast": ((0.05, 0.0, 0.04), 0.9),
            "cloud": ((0.02, 0.07, 0.0), 0.85),
        },
        "rainforest": {
            "shell": ((0.0, 0.0, -0.06), 1.0),
            "canopy": ((0.0, 0.0, 0.02), 1.0),
            "vine": ((-0.06, 0.0, 0.02), 0.9),
            "frog": ((0.05, 0.0, 0.04), 0.9),
            "leaves": ((0.03, 0.06, -0.01), 0.9),
        },
        "alpine": {
            "shell": ((0.0, 0.0, -0.06), 1.0),
            "slope": ((0.0, 0.0, 0.02), 1.0),
            "hut": ((-0.04, 0.0, 0.03), 0.9),
            "pine": ((0.05, 0.0, 0.02), 0.9),
            "snow": ((0.0, 0.07, 0.0), 0.8),
        },
        "glacier": {
            "shell": ((0.0, 0.0, -0.06), 1.0),
            "floe": ((0.0, 0.0, 0.02), 1.0),
            "light": ((-0.05, 0.0, 0.0), 0.85),
            "penguin": ((0.05, 0.0, 0.04), 0.9),
        },
    }
    origin, scale = table[biome][piece]
    if kit:
        origin = (origin[0] * 1.35, origin[1], origin[2] * 1.15)
        scale *= 0.82
    return origin, scale


def _scene_for(style: str, biome: str) -> ToonGlbScene:
    return ToonGlbScene(root_name=f"style_{style}_{biome}")


def _stamp_node(scene: ToonGlbScene, style: str, biome: str, piece: str, scale: float, *, kit: bool) -> None:
    mb = MeshBuilder()
    stamp_styled_mesh(mb, style, biome, piece, kit=kit, scale=scale)
    node = scene.part(piece)
    ingest_styled_part(node, mb, scene)
    kind, amount, period = MOTIONS.get(piece, ("bob", 0.004, 2.4))
    scene.animate(piece, kind, amount, period)


def build_one(style: str, biome: str, piece: str, out_path: str) -> dict:
    scene = _scene_for(style, biome)
    _stamp_node(scene, style, biome, piece, 1.0, kit=False)
    return scene.export_glb(out_path)


def build_group(style: str, biome: str, kit: bool, out_path: str) -> dict:
    scene = _scene_for(style, biome)
    scene_shrink = ({"paper": 0.61, "paint": 0.61, "toon": 0.56}[style] if not kit else 0.73)
    for piece in PARTS[biome]:
        origin, scale = _place(biome, piece, kit)
        origin = (origin[0] * scene_shrink, origin[1] * scene_shrink, origin[2] * scene_shrink)
        scale *= scene_shrink
        mb = MeshBuilder()
        stamp_styled_mesh(mb, style, biome, piece, kit=kit, scale=scale)
        node = scene.part(piece, translation=origin)
        ingest_styled_part(node, mb, scene)
        kind, amount, period = MOTIONS.get(piece, ("bob", 0.004, 2.4))
        scene.animate(piece, kind, amount, period)
    info = scene.export_glb(out_path)
    limit = 0.40 if kit else 0.30
    size = info["sizeMeters"]
    if size[0] > limit or size[2] > limit:
        raise SystemExit(f"{out_path} exceeds {limit} m: {size}")
    return info


def _manifest(style: str, biome: str, kind: str) -> None:
    title = f"{STYLE_TITLE[style]} · {BIOME_TITLE[biome]} · {'拆开' if kind == 'kit' else '拼好'}"
    bundle = f"style_{style}_{biome}_{kind}"
    asset = f"models/style_{style}_{biome}_{kind}.glb"
    portal = kind == "scene"
    behaviors = [
        {
            "id": "hero_model",
            "type": "xr.model.glb",
            "enabled": True,
            "params": {
                "asset": asset,
                "boundsX": 0.30,
                "boundsY": 0.16,
                "boundsZ": 0.30,
                "scale": 1.0,
                "posZ": -0.18 if portal else 0.0,
                "yawDeg": 0.0,
            },
        },
        {
            "id": "alive",
            "type": "xr.anim.unlit_alive",
            "enabled": True,
            "params": {
                "steppedMode": True,
                "stepBucketSec": 0.10,
                "floatAmpM": 0.008,
                "floatHz": 0.45,
                "swayDeg": 2.0,
                "springK": 160.0,
                "springC": 7.0,
                "shadowPatchVisible": False,
            },
        },
    ]
    triggers = [{
        "event": "onTap",
        "targetBehavior": "alive",
        "action": "squashImpulse",
        "args": {},
    }]
    primary = []
    if portal:
        behaviors.append({
            "id": "portal_flip",
            "type": "xr.portal.flip",
            "enabled": True,
            "params": {
                "apertureSize": 0.36,
                "frameSize": 0.42,
                "caveDepth": 0.34,
                "flipDurationMs": 460.0,
                "overflowBirthRate": 6.0,
                "startOpen": False,
            },
        })
        primary.append({
            "id": "act_flip",
            "label": "翻转传送门",
            "event": "onPrimary:act_flip",
            "emphasized": True,
        })
        triggers.append({
            "event": "onPrimary:act_flip",
            "targetBehavior": "portal_flip",
            "action": "toggleFlip",
            "args": {},
        })
    else:
        behaviors.append({
            "id": "drag_orbit",
            "type": "xr.anim.drag_orbit",
            "enabled": True,
            "params": {"degPerPx": 0.30, "defaultYawDeg": 0.0},
        })
    doc = {
        "schemaVersion": 1,
        "minEngineVersion": 1,
        "id": f"bundle_{bundle}",
        "title": title,
        "subtitle": "零件带动画",
        "accessLevel": "FREE",
        "style": "PORTAL_DIORAMA" if portal else "STANDALONE_MODEL",
        "primaryActions": primary,
        "behaviors": behaviors,
        "triggers": triggers,
    }
    folder = os.path.join(ARTIFACTS, bundle)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def main() -> None:
    os.makedirs(MODELS, exist_ok=True)
    report = []
    for style in STYLES:
        for biome in BIOMES:
            for piece in PARTS[biome]:
                path = os.path.join(MODELS, f"style_{style}_{biome}_{piece}.glb")
                info = build_one(style, biome, piece, path)
                report.append((path, info["sizeMeters"], "Idle" in open(path, "rb").read().decode("latin1")))
            for kind, kit in (("scene", False), ("kit", True)):
                path = os.path.join(MODELS, f"style_{style}_{biome}_{kind}.glb")
                info = build_group(style, biome, kit, path)
                report.append((path, info["sizeMeters"], True))
                _manifest(style, biome, kind)
            print(f"OK {style} {biome}")
    missing = [p for p, _, has in report if not has]
    if missing:
        raise SystemExit(f"missing animation: {missing[:5]}")
    print(f"wrote {len(report)} glbs")


if __name__ == "__main__":
    main()