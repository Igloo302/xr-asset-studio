#!/usr/bin/env python3
"""Asset taxonomy, naming convention linter, completeness scorer, and lineage scanner."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ASSET_TYPE_SPECS: dict[str, dict[str, Any]] = {
    "diorama": {
        "label": "微缩场景包 (Diorama)",
        "prefix": "dio_",
        "acceptedPrefixes": ["dio_"],
        "targetDir": "preview/assets/diorama",
    },
    "hero_prop": {
        "label": "主体摆件 (Hero Prop)",
        "prefix": "prop_",
        "acceptedPrefixes": ["prop_"],
        "targetDir": "preview/assets/props",
    },
    "modular_kit": {
        "label": "模块拆分件 (Modular Kit)",
        "prefix": "kit_",
        "acceptedPrefixes": ["kit_"],
        "targetDir": "preview/assets/kits",
    },
    "character": {
        "label": "角色生物 (Character)",
        "prefix": "chr_",
        "acceptedPrefixes": ["chr_"],
        "targetDir": "preview/assets/characters",
    },
    "environment": {
        "label": "环境底台 (Environment)",
        "prefix": "env_",
        "acceptedPrefixes": ["env_"],
        "targetDir": "preview/assets/environments",
    },
    "fx_shader": {
        "label": "特效与着色器 (FX/Shader)",
        "prefix": "vfx_",
        "acceptedPrefixes": ["vfx_"],
        "targetDir": "preview",
    },
    "audio": {
        "label": "空间音频 (Audio)",
        "prefix": "sfx_",
        "acceptedPrefixes": ["sfx_", "bed_"],
        "targetDir": "app/src/main/assets/artifacts",
    },
    "lighting_ibl": {
        "label": "光照 IBL (Lighting)",
        "prefix": "ibl_",
        "acceptedPrefixes": ["ibl_"],
        "targetDir": "app/src/main/assets/ibl",
    },
    "concept": {
        "label": "2D 概念参考 (Concept)",
        "prefix": "ref_",
        "acceptedPrefixes": ["ref_"],
        "targetDir": "docs/concepts",
    },
    "screenshot": {
        "label": "渲染验证图 (Screenshot)",
        "prefix": "shot_",
        "acceptedPrefixes": ["shot_"],
        "targetDir": "screenshots",
    },
    "generator": {
        "label": "程序化脚本 (Generator)",
        "prefix": "gen_",
        "acceptedPrefixes": ["gen_"],
        "targetDir": "tools",
    },
    "bundle": {
        "label": "App 摆件包 (Bundle)",
        "prefix": "bundle_",
        "acceptedPrefixes": ["bundle_"],
        "targetDir": "app/src/main/assets/artifacts",
    },
}

PIPELINE_STAGES: list[str] = [
    "inbox",
    "wip",
    "lookdev",
    "xr_ready",
    "in_app",
    "archived",
]

SOURCE_PIPELINES: list[str] = [
    "ai_rodin",
    "ai_tripo",
    "ai_meshy",
    "blender_mcp",
    "python_bpy",
    "threejs_export",
    "manual_dcc",
    "pico_capture",
    "unknown",
]

SNAKE_CASE_RE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")


def infer_asset_type(
    asset_id: str,
    category: str | None = None,
    subbucket: str | None = None,
    meta: dict[str, Any] | None = None,
) -> str:
    """Infer unified XR assetType from metadata, category, subbucket, or filename."""
    if isinstance(meta, dict):
        explicit = meta.get("assetType")
        if isinstance(explicit, str) and explicit in ASSET_TYPE_SPECS:
            return explicit

    if category == "bundles":
        return "bundle"
    if category == "prototypes":
        return "fx_shader"
    if category == "generators":
        return "generator"
    if category == "concepts":
        return "concept"
    if category == "screenshots":
        return "screenshot"
    if category == "resources":
        lower_id = asset_id.lower()
        if lower_id.endswith((".ogg", ".wav", ".mp3", ".m4a")):
            return "audio"
        if "ibl" in lower_id or lower_id.endswith((".ktx", ".hdr", ".exr")):
            return "lighting_ibl"
        return "lighting_ibl"

    if subbucket == "modular_kit":
        return "modular_kit"

    name = Path(asset_id).name.lower()
    for type_key, spec in ASSET_TYPE_SPECS.items():
        for pfx in spec["acceptedPrefixes"]:
            if name.startswith(pfx):
                return type_key

    if any(tok in name for tok in ("diorama", "pond", "room", "portal")):
        return "diorama"
    if any(tok in name for tok in ("kit", "modular", "tile")):
        return "modular_kit"
    if any(tok in name for tok in ("chr", "character", "avatar")):
        return "character"
    if any(tok in name for tok in ("env", "terrain", "sky", "floor")):
        return "environment"
    return "hero_prop"


def _to_snake_case(stem: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", stem)
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).lower().strip("_")
    s = re.sub(r"_+", "_", s)
    return s or "asset"


def audit_asset_naming(filename_or_id: str, asset_type: str) -> dict[str, Any]:
    """Audit filename against lowercase snake_case and type prefix rules."""
    spec = ASSET_TYPE_SPECS.get(asset_type, ASSET_TYPE_SPECS["hero_prop"])
    expected_prefix: str = spec["prefix"]
    accepted_prefixes: list[str] = spec["acceptedPrefixes"]

    path_obj = Path(filename_or_id)
    name = path_obj.name
    stem = path_obj.stem
    suffix = path_obj.suffix

    is_snake_case = bool(SNAKE_CASE_RE.match(stem)) and name == name.lower()
    has_valid_prefix = any(stem.startswith(p) for p in accepted_prefixes)

    clean_stem = _to_snake_case(stem)
    if any(clean_stem.startswith(p) for p in accepted_prefixes):
        suggested_stem = clean_stem
    else:
        suggested_stem = f"{expected_prefix}{clean_stem}"

    suggested_filename = f"{suggested_stem}{suffix.lower()}"

    reasons: list[str] = []
    if not has_valid_prefix:
        reasons.append(f"缺少标准前缀 ({'/'.join(accepted_prefixes)})")
    if not is_snake_case:
        reasons.append("非小写 snake_case 命名")

    return {
        "status": "pass" if (has_valid_prefix and is_snake_case) else "warn",
        "hasValidPrefix": has_valid_prefix,
        "isSnakeCase": is_snake_case,
        "expectedPrefix": expected_prefix,
        "reason": "；".join(reasons) if reasons else "符合命名规范",
        "suggestedFilename": suggested_filename,
    }


def compute_completeness(
    item: dict[str, Any],
    meta: dict[str, Any] | None = None,
    naming_audit: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute 0-100 organization completeness score and missing fields."""
    meta = meta or {}
    checks: list[tuple[str, bool]] = [
        ("displayName", bool(meta.get("displayName"))),
        ("assetType", bool(meta.get("assetType") or item.get("assetType"))),
        ("pipelineStage", bool(meta.get("pipelineStage") and meta.get("pipelineStage") != "inbox")),
        ("sourcePipeline", bool(meta.get("sourcePipeline") and meta.get("sourcePipeline") != "unknown")),
        ("styleTags", bool(meta.get("styleTags"))),
        ("collections", bool(meta.get("collections"))),
        ("namingPass", (naming_audit or {}).get("status") == "pass"),
    ]

    is_3d = item.get("category") in ("models",) or str(item.get("id", "")).lower().endswith(".glb")
    if is_3d:
        has_thumb = bool(item.get("thumbnailUrl"))
        checks.append(("thumbnail", has_thumb))

    passed = sum(1 for _, ok in checks if ok)
    total = len(checks)
    score = round((passed / total) * 100) if total else 100
    missing = [name for name, ok in checks if not ok]
    return {
        "score": score,
        "missing": missing,
    }


def scan_asset_references(
    repo_root: Path,
    asset_id: str,
    filename: str | None = None,
) -> dict[str, Any]:
    """Read-only scan for references to an asset across Kotlin, manifests, scenes, and Python scripts."""
    name = filename or Path(asset_id).name
    tokens = {t for t in (asset_id, name) if t}
    if asset_id.startswith("models/"):
        tokens.add(asset_id)
    token_patterns = [re.compile(rf'(?<![A-Za-z0-9_.-]){re.escape(tok)}(?![A-Za-z0-9_.-])') for tok in tokens]

    kotlin_refs: list[dict[str, Any]] = []
    for kt_root in (repo_root / "app" / "src" / "main", repo_root / "app" / "src" / "test"):
        if not kt_root.exists():
            continue
        for kt_file in kt_root.rglob("*.kt"):
            try:
                text = kt_file.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for idx, line in enumerate(text.splitlines(), start=1):
                if any(pat.search(line) for pat in token_patterns):
                    kotlin_refs.append({
                        "file": kt_file.relative_to(repo_root).as_posix(),
                        "line": idx,
                        "snippet": line.strip()[:140],
                    })

    manifest_refs: list[dict[str, Any]] = []
    artifacts_dir = repo_root / "app" / "src" / "main" / "assets" / "artifacts"
    if artifacts_dir.exists():
        for mf in artifacts_dir.glob("*/manifest.json"):
            try:
                text = mf.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if any(tok in text for tok in tokens):
                manifest_refs.append({
                    "file": mf.relative_to(repo_root).as_posix(),
                    "bundleId": mf.parent.name,
                })

    scene_refs: list[dict[str, Any]] = []
    scenes_path = repo_root / "preview" / "studio-scenes.json"
    if scenes_path.exists():
        try:
            scenes_data = json.loads(scenes_path.read_text(encoding="utf-8"))
            for scene in scenes_data.get("scenes", []) if isinstance(scenes_data, dict) else []:
                if not isinstance(scene, dict):
                    continue
                scene_text = json.dumps(scene, ensure_ascii=False)
                if any(tok in scene_text for tok in tokens):
                    scene_refs.append({
                        "file": "preview/studio-scenes.json",
                        "sceneId": scene.get("id", "unknown"),
                        "sceneName": scene.get("name", ""),
                    })
        except (OSError, json.JSONDecodeError):
            pass

    script_refs: list[dict[str, Any]] = []
    tools_dir = repo_root / "tools"
    if tools_dir.exists():
        for py_file in tools_dir.glob("*.py"):
            if py_file.name in ("asset_studio_server.py", "asset_taxonomy.py"):
                continue
            try:
                text = py_file.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for idx, line in enumerate(text.splitlines(), start=1):
                if any(tok in line for tok in tokens):
                    script_refs.append({
                        "file": py_file.relative_to(repo_root).as_posix(),
                        "line": idx,
                    })

    return {
        "kotlinLocked": len(kotlin_refs) > 0,
        "kotlinRefs": kotlin_refs,
        "manifestRefs": manifest_refs,
        "sceneRefs": scene_refs,
        "scriptRefs": script_refs,
    }


def _stem_keywords(name_or_id: str) -> set[str]:
    stem = Path(name_or_id).stem.lower()
    for pfx in ("dio_", "prop_", "kit_", "chr_", "env_", "vfx_", "sfx_", "bed_", "ibl_", "ref_", "shot_", "gen_", "bundle_"):
        if stem.startswith(pfx):
            stem = stem[len(pfx):]
            break
    parts = {p for p in re.split(r"[^a-z0-9]+", stem) if len(p) >= 4}
    return parts


def build_asset_relations(
    all_items: list[dict[str, Any]],
    scenes_data: dict[str, Any] | None = None,
) -> None:
    """Populate bidirectional `relations` and `isOrphan` in-place on catalog items."""
    by_id: dict[str, dict[str, Any]] = {item["id"]: item for item in all_items if "id" in item}
    relations_map: dict[str, list[dict[str, str]]] = {item["id"]: [] for item in all_items if "id" in item}

    def add_rel(src_id: str, rel_type: str, target_id: str, label: str) -> None:
        if src_id not in relations_map:
            return
        existing = relations_map[src_id]
        if not any(r["targetId"] == target_id and r["type"] == rel_type for r in existing):
            existing.append({"type": rel_type, "targetId": target_id, "label": label})

    # 1. Explicit bundle <-> model links
    for item in all_items:
        item_id = item.get("id", "")
        meta = item.get("meta") or {}
        linked_bundle = meta.get("linkedBundleId")
        if isinstance(linked_bundle, str) and linked_bundle:
            bundle_item_id = f"bundles/{linked_bundle}" if f"bundles/{linked_bundle}" in by_id else linked_bundle
            if bundle_item_id in by_id:
                add_rel(item_id, "bundle", bundle_item_id, f"Bundle: {linked_bundle}")
                add_rel(bundle_item_id, "model", item_id, f"Model: {item.get('name', item_id)}")

        if item.get("category") == "bundles":
            model_path = item.get("modelPath") or ""
            if model_path and model_path in by_id:
                add_rel(item_id, "model", model_path, f"Model: {Path(model_path).name}")
                add_rel(model_path, "bundle", item_id, f"Bundle: {item.get('name', item_id)}")

    # 2. Scene <-> model links from studio-scenes.json (supports both items[] and legacy placements[])
    if isinstance(scenes_data, dict):
        for scene in scenes_data.get("scenes", []):
            if not isinstance(scene, dict):
                continue
            scene_id = scene.get("id", "scene")
            scene_name = scene.get("name", scene_id)
            placements = list(scene.get("items") or []) + list(scene.get("placements") or [])
            for placement in placements:
                if not isinstance(placement, dict):
                    continue
                target_asset = placement.get("assetId") or placement.get("modelPath")
                if isinstance(target_asset, str) and target_asset in by_id:
                    add_rel(target_asset, "scene", f"scene:{scene_id}", f"Scene: {scene_name}")

    # 3. Keyword-based Concept / Generator / Screenshot <-> Model links
    models = [it for it in all_items if it.get("category") == "models"]
    aux_items = [it for it in all_items if it.get("category") in ("concepts", "generators", "screenshots")]
    for m in models:
        m_kw = _stem_keywords(m["id"])
        if not m_kw:
            continue
        for aux in aux_items:
            a_kw = _stem_keywords(aux["id"])
            if len(m_kw & a_kw) >= 1:
                cat = aux.get("category", "related")
                add_rel(m["id"], cat, aux["id"], f"{cat[:-1].title()}: {aux.get('name', aux['id'])}")
                add_rel(aux["id"], "model", m["id"], f"Model: {m.get('name', m['id'])}")

    for item in all_items:
        item_id = item.get("id", "")
        rels = relations_map.get(item_id, [])
        item["relations"] = rels
        item["isOrphan"] = len(rels) == 0
