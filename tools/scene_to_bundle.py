"""
Compile ObjectionXR Studio scene dicts into PICO ArtifactManifest payloads.

Pure functions only — no I/O. Used by asset_studio_server compile/publish/hot-push routes.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

ENV_PRESET_TO_STUDIO_LIGHT: dict[str, str] = {
    "gallery": "neutral_inspect",
    "golden": "golden_mini",
    "daylight": "studio_3pt",
    "glacier": "high_contrast_rim",
    "night": "high_contrast_rim",
}

VOLUME_SPAN_LIMIT_M = 0.50
PORTAL_FRAME_M = 0.42

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _vec3(raw: Any, default: tuple[float, float, float]) -> tuple[float, float, float]:
    if not isinstance(raw, (list, tuple)) or len(raw) < 3:
        return default
    out: list[float] = []
    for i in range(3):
        try:
            v = float(raw[i])
        except (TypeError, ValueError):
            v = default[i]
        if not math.isfinite(v):
            v = default[i]
        out.append(v)
    return out[0], out[1], out[2]


def _finite(raw: Any, default: float) -> float:
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


def _model_catalog_entry(catalog: dict[str, Any] | None, asset_id: str) -> dict[str, Any] | None:
    if not catalog:
        return None
    for model in catalog.get("models") or []:
        if not isinstance(model, dict):
            continue
        mid = str(model.get("id") or model.get("path") or "").strip()
        if mid == asset_id or mid.endswith("/" + Path(asset_id).name):
            return model
    return None


def _manifest_asset_path(asset_id: str) -> tuple[str, str]:
    """
    Returns (manifest_relative_path, plan_bucket) where bucket is 'bundled' or 'preview_draft'.
    """
    clean = asset_id.strip().lstrip("/")
    if clean.startswith("preview/assets/"):
        name = Path(clean).name
        return f"models/{name}", "preview_draft"
    if clean.startswith("models/"):
        return clean, "bundled"
    if clean.lower().endswith(".glb"):
        return f"models/{Path(clean).name}", "preview_draft" if "preview" in clean else "bundled"
    return f"models/{Path(clean).name}", "bundled"


def _bounds_for_model(
    item: dict[str, Any],
    catalog: dict[str, Any] | None,
    asset_id: str,
    scene_type: str,
) -> tuple[float, float, float]:
    entry = _model_catalog_entry(catalog, asset_id)
    if entry:
        insp = entry.get("inspection") or entry.get("glbInspection") or {}
        rec = insp.get("recommendedBounds")
        if isinstance(rec, list) and len(rec) >= 3:
            return float(rec[0]), float(rec[1]), float(rec[2])
        size_m = insp.get("sizeMeters")
        if isinstance(size_m, list) and len(size_m) >= 3:
            if scene_type == "shared_volume":
                span = max(float(size_m[0]), float(size_m[1]), float(size_m[2]))
                if span > 1e-5:
                    scale = min(0.30 / max(float(size_m[0]), 1e-5), 0.24 / max(float(size_m[1]), 1e-5), 0.30 / max(float(size_m[2]), 1e-5))
                    return (
                        max(0.04, float(size_m[0]) * scale),
                        max(0.04, float(size_m[1]) * scale),
                        max(0.04, float(size_m[2]) * scale),
                    )
            return max(0.04, float(size_m[0])), max(0.04, float(size_m[1])), max(0.04, float(size_m[2]))
    sx, sy, sz = _vec3(item.get("scale"), (1.0, 1.0, 1.0))
    if scene_type == "shared_volume":
        return 0.30 * sx, 0.22 * sy, 0.30 * sz
    return 0.50 * sx, 0.40 * sy, 0.50 * sz


def _volume_budget_warning(items: list[dict[str, Any]], catalog: dict[str, Any] | None) -> str | None:
    max_span = 0.0
    for item in items:
        if item.get("kind") != "model" or not item.get("visible", True):
            continue
        asset_id = str(item.get("assetId") or "")
        bx, by, bz = _bounds_for_model(item, catalog, asset_id, "shared_volume")
        sx, sy, sz = _vec3(item.get("scale"), (1.0, 1.0, 1.0))
        span = max(bx * sx, by * sy, bz * sz)
        max_span = max(max_span, span)
    if max_span > VOLUME_SPAN_LIMIT_M + 1e-4:
        return f"shared_volume 包络约 {max_span:.2f}m，超出推荐 {VOLUME_SPAN_LIMIT_M:.2f}m 预算"
    return None


def compile_scene_to_bundle(
    scene: dict[str, Any],
    *,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Compile one validated studio scene into manifest + asset_plan + warnings.
    """
    warnings: list[str] = []
    scene_type = str(scene.get("sceneType") or "fullspace_scene").strip()
    if scene_type not in ("shared_volume", "fullspace_scene"):
        scene_type = "fullspace_scene"

    pico = scene.get("picoTarget") if isinstance(scene.get("picoTarget"), dict) else {}
    bundle_id = str(pico.get("bundleId") or f"studio_{scene.get('id', 'scene')}").strip()
    title = str(pico.get("title") or scene.get("name") or bundle_id).strip() or bundle_id
    subtitle = str(pico.get("subtitle") or ("Studio 全空间大场景" if scene_type == "fullspace_scene" else "Studio 微缩 Volume")).strip()
    volume_mode = str(pico.get("volumeMode") or "standalone").strip()
    stage_style = str(pico.get("stageStyle") or "mixed").strip()
    if stage_style not in ("mixed", "full"):
        stage_style = "mixed"
    spawn = _vec3(pico.get("spawnPoint"), (0.0, 0.0, 3.2))
    spawn_yaw = _finite(pico.get("spawnYawDeg"), 0.0)
    auto_orbit = bool(pico.get("autoOrbit", True))

    env = scene.get("environment") if isinstance(scene.get("environment"), dict) else {}
    env_preset = str(env.get("preset") or "gallery")
    light_preset = ENV_PRESET_TO_STUDIO_LIGHT.get(env_preset, "neutral_inspect")
    floor_size = _finite(env.get("floorSize"), 12.0)

    items = [it for it in (scene.get("items") or []) if isinstance(it, dict)]
    if scene_type == "shared_volume":
        budget_warn = _volume_budget_warning(items, catalog)
        if budget_warn:
            warnings.append(budget_warn)

    if scene_type == "fullspace_scene":
        style = "FULLSPACE_STAGE"
    elif volume_mode == "portal":
        style = "PORTAL_DIORAMA"
    else:
        style = "STANDALONE_MODEL"

    behaviors: list[dict[str, Any]] = []
    asset_plan: dict[str, dict[str, str]] = {}

    behavior_index = 0

    def next_id(prefix: str) -> str:
        nonlocal behavior_index
        behavior_index += 1
        return f"{prefix}_{behavior_index}"

    if scene_type == "fullspace_scene":
        behaviors.append({
            "id": "stage_config",
            "type": "xr.stage.config",
            "enabled": True,
            "params": {
                "stageStyle": stage_style,
                "spawnX": spawn[0],
                "spawnY": spawn[1],
                "spawnZ": spawn[2],
                "spawnYawDeg": spawn_yaw,
                "floorSize": floor_size,
                "showFloor": bool(env.get("showFloor", True)),
                "envPreset": env_preset,
            },
        })

    for item in items:
        if not item.get("visible", True):
            continue
        uid = str(item.get("uid") or next_id("item"))
        pos = _vec3(item.get("position"), (0.0, 0.0, 0.0))
        rot = _vec3(item.get("rotationDeg"), (0.0, 0.0, 0.0))
        scale = _vec3(item.get("scale"), (1.0, 1.0, 1.0))
        kind = str(item.get("kind") or "model")
        if kind == "primitive":
            color = str(item.get("color") or "#3b4b63").strip()
            if not _HEX_RE.match(color):
                color = "#3b4b63"
            behaviors.append({
                "id": f"prim_{uid}",
                "type": "xr.prim.block",
                "enabled": True,
                "params": {
                    "primitiveType": str(item.get("primitiveType") or "pedestal"),
                    "colorHex": color,
                    "roughness": 0.72,
                    "metallic": 0.05,
                    "posX": pos[0],
                    "posY": pos[1],
                    "posZ": pos[2],
                    "pitchDeg": rot[0],
                    "yawDeg": rot[1],
                    "rollDeg": rot[2],
                    "scale": 1.0,
                    "scaleX": scale[0],
                    "scaleY": scale[1],
                    "scaleZ": scale[2],
                    "visible": True,
                },
            })
            continue

        asset_id = str(item.get("assetId") or "").strip()
        if not asset_id:
            warnings.append(f"跳过无 assetId 的模型条目：{uid}")
            continue
        rel_asset, bucket = _manifest_asset_path(asset_id)
        bx, by, bz = _bounds_for_model(item, catalog, asset_id, scene_type)
        behaviors.append({
            "id": f"model_{uid}",
            "type": "xr.model.glb",
            "enabled": True,
            "params": {
                "asset": rel_asset,
                "boundsX": round(bx, 4),
                "boundsY": round(by, 4),
                "boundsZ": round(bz, 4),
                "scale": 1.0,
                "posX": pos[0],
                "posY": pos[1],
                "posZ": pos[2],
                "pitchDeg": rot[0],
                "yawDeg": rot[1],
                "rollDeg": rot[2],
                "scaleX": scale[0],
                "scaleY": scale[1],
                "scaleZ": scale[2],
                "visible": True,
            },
        })
        asset_plan[rel_asset] = {
            "sourceAssetId": asset_id,
            "bucket": bucket,
        }

    key_raw = _finite(env.get("keyIntensity"), 2.2)
    key_candelas = max(0.0, min(4000.0, key_raw * 650.0))
    env_scale = _finite(env.get("ambientIntensity"), 0.95)
    if env_preset == "night":
        env_scale = min(env_scale, 0.35)
    behaviors.append({
        "id": "studio_light",
        "type": "xr.light.studio",
        "enabled": True,
        "params": {
            "preset": light_preset,
            "keyIntensity": round(key_candelas, 2),
            "envLightingScale": round(env_scale, 4),
        },
    })

    primary_actions: list[dict[str, Any]] = []
    triggers: list[dict[str, Any]] = []

    if scene_type == "fullspace_scene":
        primary_actions.append({
            "id": "enter_fullspace",
            "label": "进入 Full Space 大场景",
            "event": "onPrimary:enter_fullspace",
            "emphasized": True,
        })
    elif volume_mode == "portal":
        behaviors.extend([
            {
                "id": "portal_flip",
                "type": "xr.portal.flip",
                "enabled": True,
                "params": {
                    "apertureSize": 0.36,
                    "frameSize": PORTAL_FRAME_M,
                    "caveDepth": 0.34,
                    "flipDurationMs": 460.0,
                    "overflowBirthRate": 8.0,
                    "startOpen": False,
                },
            },
        ])
        primary_actions.append({
            "id": "act_flip",
            "label": "翻转传送门",
            "event": "onPrimary:act_flip",
            "emphasized": True,
        })
        triggers.extend([
            {"event": "onPrimary:act_flip", "targetBehavior": "portal_flip", "action": "toggleFlip", "args": {}},
        ])
        if auto_orbit:
            behaviors.append({
                "id": "drag_orbit",
                "type": "xr.anim.drag_orbit",
                "enabled": True,
                "params": {"degPerPx": 0.32, "defaultYawDeg": 0.0},
            })
    elif auto_orbit and scene_type == "shared_volume":
        behaviors.append({
            "id": "drag_orbit",
            "type": "xr.anim.drag_orbit",
            "enabled": True,
            "params": {"degPerPx": 0.32, "defaultYawDeg": 0.0},
        })

    manifest_id = f"bundle_{bundle_id}" if not bundle_id.startswith("bundle_") else bundle_id
    manifest: dict[str, Any] = {
        "schemaVersion": 1,
        "minEngineVersion": 1,
        "id": manifest_id,
        "title": title,
        "subtitle": subtitle,
        "accessLevel": "FREE",
        "style": style,
        "primaryActions": primary_actions,
        "behaviors": behaviors,
        "triggers": triggers,
    }

    return {
        "manifest": manifest,
        "bundleId": bundle_id,
        "assetPlan": asset_plan,
        "warnings": warnings,
        "sceneType": scene_type,
    }


def find_scene_by_id(scenes_doc: dict[str, Any], scene_id: str) -> dict[str, Any] | None:
    for scene in scenes_doc.get("scenes") or []:
        if isinstance(scene, dict) and str(scene.get("id")) == scene_id:
            return scene
    return None


def _sandbox_studio_asset(repo_root: Path, candidate: Path) -> Path:
    try:
        from tools.studio_asset_sandbox import sandbox_studio_asset_file
    except ImportError:
        from studio_asset_sandbox import sandbox_studio_asset_file  # type: ignore[no-redef]

    return sandbox_studio_asset_file(repo_root, candidate)


def resolve_local_asset_paths(
    repo_root: Path,
    asset_plan: dict[str, dict[str, str]],
) -> dict[str, Path]:
    """Map manifest-relative paths to existing local files for hot-push."""
    resolved: dict[str, Path] = {}
    for rel, meta in asset_plan.items():
        source_id = str(meta.get("sourceAssetId") or "")
        bucket = str(meta.get("bucket") or "bundled")
        candidates: list[Path] = []
        if source_id:
            candidates.append(repo_root / source_id)
        if bucket == "preview_draft" and source_id.startswith("preview/assets/"):
            candidates.append(repo_root / source_id)
        # Assets moved out of `main` during the prod/lab flavor split, so search
        # every source set before giving up (flavor roots first, then `main`).
        src_root = repo_root / "app" / "src"
        if src_root.is_dir():
            for child in sorted(src_root.iterdir(), key=lambda p: p.name):
                if child.name == "main" or not child.is_dir():
                    continue
                assets = child / "assets"
                if assets.is_dir():
                    candidates.append(assets / rel)
        candidates.append(repo_root / "app" / "src" / "main" / "assets" / rel)
        for cand in candidates:
            if cand.is_file():
                resolved[rel] = _sandbox_studio_asset(repo_root, cand)
                break
    return resolved