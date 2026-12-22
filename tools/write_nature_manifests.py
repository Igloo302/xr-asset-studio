#!/usr/bin/env python3
"""Write nature channel artifact manifests and copy shared OGG audio stubs."""

from __future__ import annotations

import json
import os
import shutil
from typing import Any, Dict, List, Tuple

ROOT = os.path.join(os.path.dirname(__file__), "..")
ASSETS = os.path.join(ROOT, "app", "src", "main", "assets")
ARTIFACTS = os.path.join(ASSETS, "artifacts")
SRC_AUDIO = os.path.join(ASSETS, "artifacts", "fruit_tv_portal", "audio")

BIOME_META: Dict[str, Tuple[str, str, str, str, str, float]] = {
    "grassland": ("草原", "风车草坡", "草坡 × 风车 × 小兽 × 云 × 电视机壳", "grassland_wind_bed.ogg", "grassland_chime_tap.ogg", 0.72),
    "rainforest": ("雨林", "层叠树冠", "树冠 × 藤 × 蛙 × 落叶 × 电视机壳", "rainforest_rain_bed.ogg", "rainforest_frog_tap.ogg", 0.68),
    "alpine": ("雪山", "雪坡小屋", "雪坡 × 小屋 × 松 × 雪片 × 电视机壳", "alpine_wind_bed.ogg", "alpine_chime_tap.ogg", 0.58),
    "glacier": ("冰川", "浮冰灯塔", "浮冰 × 灯塔 × 企鹅 × 电视机壳", "glacier_wind_bed.ogg", "glacier_chime_tap.ogg", 0.65),
}

VOXEL_SUFFIX = " · 体素"

STUDIO_WARM_TOY: Dict[str, Any] = {
    "id": "studio_light",
    "type": "xr.light.studio",
    "enabled": True,
    "params": {
        "preset": "golden_mini",
        "useSpotKey": False,
        "keyYawDeg": 34.0,
        "keyPitchDeg": -26.0,
        "keyIntensity": 1280.0,
        "fillIntensity": 520.0,
        "rimIntensity": 640.0,
        "colorTempK": "4500",
        "envLightingScale": 0.38,
        "castsShadow": False,
    },
}


def _scene_manifest(
    prefix: str,
    biome: str,
    label: str,
    subtitle: str,
    bed: str,
    sfx: str,
    vol: float,
    voxel: bool,
) -> Dict[str, Any]:
    title_prefix = label + (VOXEL_SUFFIX if voxel else "")
    return {
        "schemaVersion": 1,
        "minEngineVersion": 1,
        "id": f"bundle_{prefix}_{biome}_scene",
        "title": f"{title_prefix} · 拼好",
        "subtitle": f"传送门 × {subtitle}",
        "accessLevel": "FREE",
        "style": "PORTAL_DIORAMA",
        "primaryActions": [
            {"id": "act_flip", "label": "翻转传送门", "event": "onPrimary:act_flip", "emphasized": True},
            {"id": "act_audio", "label": "切换声场", "event": "onPrimary:act_audio", "emphasized": False},
        ],
        "behaviors": [
            {
                "id": "hero_model",
                "type": "xr.model.glb",
                "enabled": True,
                "params": {
                    "asset": f"models/{prefix}_{biome}_scene.glb",
                    "boundsX": 0.30,
                    "boundsY": 0.22,
                    "boundsZ": 0.30,
                    "scale": 1.0,
                    "posZ": -0.18,
                    "yawDeg": -24.0,
                },
            },
            {
                "id": "portal_flip",
                "type": "xr.portal.flip",
                "enabled": True,
                "params": {
                    "apertureSize": 0.36,
                    "frameSize": 0.42,
                    "caveDepth": 0.34,
                    "flipDurationMs": 460.0,
                    "overflowBirthRate": 8.0,
                    "startOpen": False,
                },
            },
            {
                "id": "unlit_alive",
                "type": "xr.anim.unlit_alive",
                "enabled": True,
                "params": {
                    "steppedMode": True,
                    "stepBucketSec": 0.10,
                    "floatAmpM": 0.014,
                    "floatHz": 0.60,
                    "swayDeg": 4.0,
                    "springK": 160.0,
                    "springC": 7.0,
                    "shadowPatchVisible": True,
                },
            },
            STUDIO_WARM_TOY,
            {
                "id": "spatial_sound",
                "type": "xr.audio.spatial",
                "enabled": True,
                "params": {
                    "bedAsset": f"audio/{bed}",
                    "sfxAsset": f"audio/{sfx}",
                    "surroundMode": False,
                    "volume": vol,
                    "soundRadiusLevel": 0.15,
                    "inverseSquared": True,
                },
            },
        ],
        "triggers": [
            {"event": "onTap", "targetBehavior": "unlit_alive", "action": "squashImpulse", "args": {}},
            {"event": "onTap", "targetBehavior": "spatial_sound", "action": "playSfx", "args": {}},
            {"event": "onPrimary:act_flip", "targetBehavior": "portal_flip", "action": "toggleFlip", "args": {}},
            {"event": "onFlipStateChanged:open", "targetBehavior": "spatial_sound", "action": "setBedPlaying", "args": {"playing": True}},
            {"event": "onFlipStateChanged:closed", "targetBehavior": "spatial_sound", "action": "setBedPlaying", "args": {"playing": False}},
            {"event": "onPrimary:act_audio", "targetBehavior": "spatial_sound", "action": "toggleSurroundMode", "args": {}},
        ],
    }


def _kit_manifest(prefix: str, biome: str, label: str, kit_sub: str, voxel: bool) -> Dict[str, Any]:
    title_prefix = label + (VOXEL_SUFFIX if voxel else "")
    return {
        "schemaVersion": 1,
        "minEngineVersion": 1,
        "id": f"bundle_{prefix}_{biome}_kit",
        "title": f"{title_prefix} · 拆开",
        "subtitle": kit_sub,
        "accessLevel": "FREE",
        "style": "STANDALONE_MODEL",
        "primaryActions": [],
        "behaviors": [
            {
                "id": "hero_model",
                "type": "xr.model.glb",
                "enabled": True,
                "params": {
                    "asset": f"models/{prefix}_{biome}_kit.glb",
                    "boundsX": 0.40,
                    "boundsY": 0.22,
                    "boundsZ": 0.40,
                    "scale": 1.0,
                    "posZ": 0.0,
                    "yawDeg": -24.0,
                },
            },
            {
                "id": "drag_orbit",
                "type": "xr.anim.drag_orbit",
                "enabled": True,
                "params": {"degPerPx": 0.30, "defaultYawDeg": -24.0},
            },
            {
                "id": "unlit_alive",
                "type": "xr.anim.unlit_alive",
                "enabled": True,
                "params": {
                    "steppedMode": True,
                    "stepBucketSec": 0.10,
                    "floatAmpM": 0.013,
                    "floatHz": 0.58,
                    "swayDeg": 3.8,
                    "springK": 150.0,
                    "springC": 7.0,
                    "shadowPatchVisible": True,
                },
            },
        ],
        "triggers": [
            {"event": "onTap", "targetBehavior": "unlit_alive", "action": "squashImpulse", "args": {}},
        ],
    }


def _write_json(path: str, data: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _copy_audio(bundle_dir: str, bed_name: str, sfx_name: str) -> None:
    audio_dir = os.path.join(bundle_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)
    bed_src = os.path.join(SRC_AUDIO, "tv_lofi_bed.ogg")
    sfx_src = os.path.join(SRC_AUDIO, "cat_purr_tap.ogg")
    shutil.copy2(bed_src, os.path.join(audio_dir, bed_name))
    shutil.copy2(sfx_src, os.path.join(audio_dir, sfx_name))


def main() -> None:
    written: List[str] = []
    for biome, (label, scene_sub, kit_sub, bed, sfx, vol) in BIOME_META.items():
        for prefix, voxel in (("nature", False),):
            scene_dir = os.path.join(ARTIFACTS, f"{prefix}_{biome}_scene")
            kit_dir = os.path.join(ARTIFACTS, f"{prefix}_{biome}_kit")
            scene_path = os.path.join(scene_dir, "manifest.json")
            kit_path = os.path.join(kit_dir, "manifest.json")
            _write_json(scene_path, _scene_manifest(prefix, biome, label, scene_sub, bed, sfx, vol, voxel))
            _write_json(kit_path, _kit_manifest(prefix, biome, label, kit_sub, voxel))
            written.extend([scene_path, kit_path])
    print(f"Wrote {len(written)} manifests")


if __name__ == "__main__":
    main()