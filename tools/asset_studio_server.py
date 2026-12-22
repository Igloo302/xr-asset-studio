#!/usr/bin/env python3
"""
ObjectionXR Asset Studio — Local Stdlib HTTP Server & Asset Scanner.

Provides:
  1. Zero-dependency GLB binary header & AABB parser (`struct` + `json`).
  2. Dynamic repository asset scanner (models, bundles, prototypes, generators, concepts, screenshots, IBL/audio).
  3. Sandboxed REST API bound strictly to 127.0.0.1 with realpath whitelist checks.
  4. Headless `--export-catalog` CLI to generate `preview/catalog.json` for static fallback.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import http.server
import json
import math
import mimetypes
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

try:
    from tools import asset_taxonomy
except ImportError:
    import asset_taxonomy

GLB_MAGIC = 0x46546C67  # "glTF"
GLB_CHUNK_JSON = 0x4E4F534A  # "JSON"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

ALLOWED_BEHAVIOR_TYPES = {
    "xr.model.glb",
    "xr.portal.flip",
    "xr.anim.drag_orbit",
    "xr.anim.tap_elastic",
    "xr.anim.unlit_alive",
    "xr.audio.spatial",
    "xr.light.studio",
    "xr.habitat.part_poke",
    "xr.habitat.ambient_motion",
    "xr.prim.block",
    "xr.stage.config",
}
BEHAVIOR_SUPPORTED_ACTIONS: dict[str, set[str]] = {
    "xr.model.glb": set(),
    "xr.portal.flip": {"toggleFlip", "setOpen"},
    "xr.anim.drag_orbit": set(),
    "xr.anim.tap_elastic": {"playBounce"},
    "xr.anim.unlit_alive": {"squashImpulse"},
    "xr.audio.spatial": {"playSfx", "setBedPlaying", "toggleSurroundMode"},
    "xr.light.studio": set(),
    "xr.habitat.part_poke": set(),
    "xr.habitat.ambient_motion": {"boostPulse"},
    "xr.prim.block": set(),
    "xr.stage.config": set(),
}
BEHAVIOR_EXCLUSIVE_SLOTS: dict[str, set[str]] = {
    "xr.anim.tap_elastic": {"MODEL_BOUNCE_PIVOT"},
    "xr.anim.unlit_alive": {"MODEL_BOUNCE_PIVOT"},
    "xr.anim.drag_orbit": {"ORBIT_PIVOT"},
}
ALLOWED_ACCESS_LEVELS = {"FREE", "LOCKED_PRO"}
ALLOWED_STYLES = {"PORTAL_DIORAMA", "STANDALONE_MODEL", "FULLSPACE_STAGE"}
ALLOWED_TASK_STATUSES = {"pending", "in_progress", "done", "dismissed"}
ALLOWED_FIXED_EVENTS = {
    "onMount",
    "onTap",
    "onDragStart",
    "onFlipStateChanged:open",
    "onFlipStateChanged:closed",
}

BUNDLE_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
SAFE_GLB_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+\.glb$")
SAFE_THUMB_NAME_RE = re.compile(r"^thumb-[A-Za-z0-9_.-]{1,120}\.png$")
SAFE_PREVIEW_REL_GLB_RE = re.compile(r"^(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.glb$")
SAFE_SNAPSHOT_NAME_RE = re.compile(r"^studio-[A-Za-z0-9_.-]+\.png$")
SAFE_EMU_CAPTURE_NAME_RE = re.compile(r"^emu-[A-Za-z0-9_.-]+\.png$")
TITLE_TAG_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
GLB_REF_RE = re.compile(r"([A-Za-z0-9_./-]+\.glb)")

_WRITE_LOCK = threading.Lock()
_EXPORT_GLB_LOCK = threading.Lock()


class SandboxError(PermissionError):
    """Raised when a path or write target violates the repository sandbox."""


class ValidationError(ValueError):
    """Raised when a request payload fails schema or contract validation."""


# ---------------------------------------------------------------------------
# Path Sandbox & Sanitization (mirrors ArtifactBundleSource.kt)
# ---------------------------------------------------------------------------

def sanitize_bundle_id(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    trimmed = raw.strip()
    if not trimmed or not BUNDLE_ID_RE.match(trimmed):
        return None
    return trimmed


def sanitize_bundle_relative_path(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    trimmed = raw.strip()
    if not trimmed:
        return None
    if trimmed.startswith("/") or "\\" in trimmed or ":" in trimmed or "\x00" in trimmed:
        return None
    segments = trimmed.split("/")
    if any(seg in ("", ".", "..") for seg in segments):
        return None
    return "/".join(segments)


def _repo_real(repo_root: Path) -> Path:
    return Path(os.path.realpath(repo_root))


def _ensure_within(candidate: Path, root: Path) -> Path:
    root_real = Path(os.path.realpath(root))
    cand_real = Path(os.path.realpath(candidate))
    try:
        cand_real.relative_to(root_real)
    except ValueError as exc:
        raise SandboxError(f"Path escapes sandbox root: {candidate}") from exc
    return cand_real


def _check_no_symlink_components(path: Path, stop_at: Path) -> None:
    stop_real = Path(os.path.realpath(stop_at))
    cur = path
    while True:
        if cur.exists() and cur.is_symlink():
            raise SandboxError(f"Symlink component rejected: {cur}")
        if Path(os.path.realpath(cur)) == stop_real or cur == cur.parent:
            break
        cur = cur.parent


def resolve_safe_read_path(repo_root: Path, rel_path: str) -> Path:
    if not isinstance(rel_path, str) or "\x00" in rel_path:
        raise SandboxError("Invalid path")
    clean = rel_path.lstrip("/")
    if "\\" in clean:
        raise SandboxError("Backslash rejected")
    parts = [p for p in clean.split("/") if p != ""]
    if any(p in (".", "..") for p in parts):
        raise SandboxError(f"Path traversal rejected: {rel_path}")
    # Block sensitive dotfiles / local config / git internals
    blocked_prefixes = (".git", ".env", "local.properties", ".pico", ".gradle")
    if parts and any(parts[0] == bp or parts[0].startswith(".git") for bp in blocked_prefixes):
        raise SandboxError(f"Protected path rejected: {rel_path}")
    repo_real = _repo_real(repo_root)
    target = repo_real.joinpath(*parts) if parts else repo_real
    return _ensure_within(target, repo_real)


def resolve_writable_path(
    repo_root: Path,
    kind: str,
    *,
    filename: str | None = None,
    bundle_id: str | None = None,
    explicit_path: str | None = None,
) -> Path:
    """Resolve and strictly enforce the write-whitelist sandbox."""
    repo_real = _repo_real(repo_root)

    if explicit_path is not None:
        # Any caller-supplied raw path override that is not the exact allowed target is rejected.
        raise SandboxError(f"Explicit arbitrary target path rejected: {explicit_path}")

    if kind == "studio_meta":
        target = repo_real / "preview" / "studio-meta.json"
        expected_dir = _ensure_within(repo_real / "preview", repo_real)
    elif kind == "agent_inbox":
        target = repo_real / "preview" / "agent-inbox.json"
        expected_dir = _ensure_within(repo_real / "preview", repo_real)
    elif kind == "studio_scenes":
        target = repo_real / "preview" / "studio-scenes.json"
        expected_dir = _ensure_within(repo_real / "preview", repo_real)
    elif kind == "catalog":
        target = repo_real / "preview" / "catalog.json"
        expected_dir = _ensure_within(repo_real / "preview", repo_real)
    elif kind == "snapshot":
        if not filename or not SAFE_SNAPSHOT_NAME_RE.match(filename):
            raise SandboxError(f"Invalid snapshot filename: {filename}")
        expected_dir = _ensure_within(repo_real / "screenshots" / "_tmp", repo_real)
        target = expected_dir / filename
    elif kind == "emu_capture":
        if not filename or not SAFE_EMU_CAPTURE_NAME_RE.match(filename):
            raise SandboxError(f"Invalid emulator capture filename: {filename}")
        expected_dir = _ensure_within(repo_real / "screenshots" / "_tmp", repo_real)
        target = expected_dir / filename
    elif kind == "thumbnail":
        if not filename or not SAFE_THUMB_NAME_RE.match(filename):
            raise SandboxError(f"Invalid thumbnail filename: {filename}")
        expected_dir = _ensure_within(repo_real / "preview" / "thumbnails", repo_real)
        target = expected_dir / filename
    elif kind == "preview_glb":
        if not filename or ".." in filename or filename.startswith("/") or not SAFE_PREVIEW_REL_GLB_RE.match(filename):
            raise SandboxError(f"Invalid preview GLB relative path: {filename}")
        expected_dir = _ensure_within(repo_real / "preview" / "assets", repo_real)
        target = expected_dir / Path(*filename.split("/"))
    elif kind == "app_model":
        if not filename or not SAFE_GLB_NAME_RE.match(filename):
            raise SandboxError(f"Invalid GLB filename: {filename}")
        target_root = repo_real / "app" / "src" / "main" / "assets"
        for root in app_asset_roots(repo_real):
            if (root / "models" / filename).is_file():
                target_root = root
                break
        expected_dir = _ensure_within(target_root / "models", repo_real)
        target = expected_dir / filename
    elif kind == "artifact_manifest":
        safe_bid = sanitize_bundle_id(bundle_id)
        if not safe_bid:
            raise SandboxError(f"Invalid bundleId: {bundle_id}")
        target_root = repo_real / "app" / "src" / "main" / "assets"
        for root in app_asset_roots(repo_real):
            if (root / "artifacts" / safe_bid).is_dir():
                target_root = root
                break
        artifacts_root = _ensure_within(target_root / "artifacts", repo_real)
        expected_dir = _ensure_within(artifacts_root / safe_bid, artifacts_root)
        target = expected_dir / "manifest.json"
    else:
        raise SandboxError(f"Unknown writable target kind: {kind}")

    _check_no_symlink_components(target, repo_real)
    resolved = _ensure_within(target, expected_dir)
    return resolved


# ---------------------------------------------------------------------------
# Pure-Python 4x4 Math + GLB Binary Parser
# ---------------------------------------------------------------------------

def _mat4_identity() -> list[float]:
    return [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]


def _mat4_mul(a: list[float], b: list[float]) -> list[float]:
    # Column-major 4x4 (glTF convention)
    out = [0.0] * 16
    for col in range(4):
        for row in range(4):
            out[col * 4 + row] = (
                a[0 * 4 + row] * b[col * 4 + 0]
                + a[1 * 4 + row] * b[col * 4 + 1]
                + a[2 * 4 + row] * b[col * 4 + 2]
                + a[3 * 4 + row] * b[col * 4 + 3]
            )
    return out


def _mat4_from_trs(t: list[float], r: list[float], s: list[float]) -> list[float]:
    x, y, z, w = r
    x2, y2, z2 = x + x, y + y, z + z
    xx, xy, xz = x * x2, x * y2, x * z2
    yy, yz, zz = y * y2, y * z2, z * z2
    wx, wy, wz = w * x2, w * y2, w * z2
    sx, sy, sz = s
    return [
        (1.0 - (yy + zz)) * sx, (xy + wz) * sx, (xz - wy) * sx, 0.0,
        (xy - wz) * sy, (1.0 - (xx + zz)) * sy, (yz + wx) * sy, 0.0,
        (xz + wy) * sz, (yz - wx) * sz, (1.0 - (xx + yy)) * sz, 0.0,
        t[0], t[1], t[2], 1.0,
    ]


def _node_local_matrix(node: dict[str, Any]) -> list[float]:
    mat = node.get("matrix")
    if isinstance(mat, list) and len(mat) == 16:
        return [float(v) for v in mat]
    t = node.get("translation") or [0.0, 0.0, 0.0]
    r = node.get("rotation") or [0.0, 0.0, 0.0, 1.0]
    s = node.get("scale") or [1.0, 1.0, 1.0]
    return _mat4_from_trs(
        [float(t[0]), float(t[1]), float(t[2])],
        [float(r[0]), float(r[1]), float(r[2]), float(r[3])],
        [float(s[0]), float(s[1]), float(s[2])],
    )


def _transform_aabb(mat: list[float], bmin: list[float], bmax: list[float]) -> tuple[list[float], list[float]]:
    corners = []
    for cx in (bmin[0], bmax[0]):
        for cy in (bmin[1], bmax[1]):
            for cz in (bmin[2], bmax[2]):
                wx = mat[0] * cx + mat[4] * cy + mat[8] * cz + mat[12]
                wy = mat[1] * cx + mat[5] * cy + mat[9] * cz + mat[13]
                wz = mat[2] * cx + mat[6] * cy + mat[10] * cz + mat[14]
                corners.append((wx, wy, wz))
    out_min = [min(c[i] for c in corners) for i in range(3)]
    out_max = [max(c[i] for c in corners) for i in range(3)]
    return out_min, out_max


def parse_glb_header(file_path: Path) -> dict[str, Any]:
    """Parse a GLB file's binary header + JSON chunk with zero external deps."""
    size_bytes = file_path.stat().st_size
    with file_path.open("rb") as fh:
        header = fh.read(12)
        if len(header) < 12:
            raise ValidationError(f"GLB too short: {file_path.name}")
        magic, version, total_length = struct.unpack("<III", header)
        if magic != GLB_MAGIC:
            raise ValidationError(f"Invalid GLB magic in {file_path.name}: 0x{magic:08x}")
        chunk_hdr = fh.read(8)
        if len(chunk_hdr) < 8:
            raise ValidationError(f"Missing GLB chunk header in {file_path.name}")
        chunk_len, chunk_type = struct.unpack("<II", chunk_hdr)
        if chunk_type != GLB_CHUNK_JSON:
            raise ValidationError(f"First GLB chunk is not JSON in {file_path.name}")
        raw_json = fh.read(chunk_len)
        if len(raw_json) < chunk_len:
            raise ValidationError(f"Truncated GLB JSON chunk in {file_path.name}")

    gltf = json.loads(raw_json.decode("utf-8"))
    nodes = gltf.get("nodes") or []
    meshes = gltf.get("meshes") or []
    materials = gltf.get("materials") or []
    images = gltf.get("images") or []
    accessors = gltf.get("accessors") or []
    animations = gltf.get("animations") or []
    extensions_used = gltf.get("extensionsUsed") or []

    node_names = [
        str(n.get("name") or f"node_{idx}")
        for idx, n in enumerate(nodes[:200])
    ]

    material_details = []
    has_unlit = "KHR_materials_unlit" in extensions_used
    has_double_sided = False
    for idx, mat in enumerate(materials):
        exts = mat.get("extensions") or {}
        is_unlit = "KHR_materials_unlit" in exts
        is_ds = bool(mat.get("doubleSided", False))
        if is_unlit:
            has_unlit = True
        if is_ds:
            has_double_sided = True
        material_details.append({
            "name": str(mat.get("name") or f"material_{idx}"),
            "unlit": is_unlit,
            "doubleSided": is_ds,
            "alphaMode": str(mat.get("alphaMode") or "OPAQUE"),
        })

    image_mimes: list[str] = []
    has_webp = False
    for img in images:
        mime = str(img.get("mimeType") or "")
        uri = str(img.get("uri") or "")
        if not mime and uri:
            guessed, _ = mimetypes.guess_type(uri)
            mime = guessed or ""
        if mime:
            image_mimes.append(mime)
        if mime.lower() == "image/webp" or uri.lower().endswith(".webp"):
            has_webp = True

    # Compute mesh-level vertices, triangles, and local AABBs
    vertices_count = 0
    triangles_count = 0
    mesh_aabbs: dict[int, tuple[list[float], list[float]]] = {}

    for m_idx, mesh in enumerate(meshes):
        m_min = [math.inf, math.inf, math.inf]
        m_max = [-math.inf, -math.inf, -math.inf]
        has_bounds = False
        for prim in mesh.get("primitives") or []:
            attrs = prim.get("attributes") or {}
            pos_idx = attrs.get("POSITION")
            pos_count = 0
            if isinstance(pos_idx, int) and 0 <= pos_idx < len(accessors):
                acc = accessors[pos_idx]
                pos_count = int(acc.get("count") or 0)
                vertices_count += pos_count
                acc_min = acc.get("min")
                acc_max = acc.get("max")
                if isinstance(acc_min, list) and len(acc_min) >= 3 and isinstance(acc_max, list) and len(acc_max) >= 3:
                    has_bounds = True
                    for axis in range(3):
                        m_min[axis] = min(m_min[axis], float(acc_min[axis]))
                        m_max[axis] = max(m_max[axis], float(acc_max[axis]))

            mode = int(prim.get("mode", 4))
            idx_acc_idx = prim.get("indices")
            elem_count = pos_count
            if isinstance(idx_acc_idx, int) and 0 <= idx_acc_idx < len(accessors):
                elem_count = int(accessors[idx_acc_idx].get("count") or 0)

            if mode == 4:
                triangles_count += elem_count // 3
            elif mode in (5, 6) and elem_count >= 3:
                triangles_count += elem_count - 2

        if has_bounds:
            mesh_aabbs[m_idx] = (m_min, m_max)

    # Walk scene/node hierarchy for world-space AABB
    world_min = [math.inf, math.inf, math.inf]
    world_max = [-math.inf, -math.inf, -math.inf]
    used_meshes: set[int] = set()

    def walk_node(n_idx: int, parent_mat: list[float]) -> None:
        if not (0 <= n_idx < len(nodes)):
            return
        node = nodes[n_idx]
        world_mat = _mat4_mul(parent_mat, _node_local_matrix(node))
        m_idx = node.get("mesh")
        if isinstance(m_idx, int) and m_idx in mesh_aabbs:
            used_meshes.add(m_idx)
            bmin, bmax = _transform_aabb(world_mat, *mesh_aabbs[m_idx])
            for axis in range(3):
                world_min[axis] = min(world_min[axis], bmin[axis])
                world_max[axis] = max(world_max[axis], bmax[axis])
        for child_idx in node.get("children") or []:
            if isinstance(child_idx, int):
                walk_node(child_idx, world_mat)

    scenes = gltf.get("scenes") or []
    default_scene = gltf.get("scene", 0)
    root_nodes: list[int] = []
    if isinstance(default_scene, int) and 0 <= default_scene < len(scenes):
        root_nodes = [i for i in (scenes[default_scene].get("nodes") or []) if isinstance(i, int)]
    if not root_nodes and nodes:
        child_set = {c for n in nodes for c in (n.get("children") or []) if isinstance(c, int)}
        root_nodes = [i for i in range(len(nodes)) if i not in child_set]

    ident = _mat4_identity()
    for r_idx in root_nodes:
        walk_node(r_idx, ident)

    # Fallback if meshes are unreferenced by scene nodes
    for m_idx, (bmin, bmax) in mesh_aabbs.items():
        if m_idx not in used_meshes:
            for axis in range(3):
                world_min[axis] = min(world_min[axis], bmin[axis])
                world_max[axis] = max(world_max[axis], bmax[axis])

    if not math.isfinite(world_min[0]):
        world_min = [0.0, 0.0, 0.0]
        world_max = [0.0, 0.0, 0.0]

    size_m = [round(max(0.0, world_max[i] - world_min[i]), 4) for i in range(3)]
    center_m = [round((world_min[i] + world_max[i]) * 0.5, 4) for i in range(3)]

    # Recommended portal bounds fitting 0.30 x 0.24 x 0.30 cavity
    max_span = max(size_m)
    if max_span > 1e-5:
        scale_to_cavity = min(0.30 / max(size_m[0], 1e-5), 0.24 / max(size_m[1], 1e-5), 0.30 / max(size_m[2], 1e-5))
        rec_bounds = [
            round(max(0.04, size_m[0] * scale_to_cavity), 3),
            round(max(0.04, size_m[1] * scale_to_cavity), 3),
            round(max(0.04, size_m[2] * scale_to_cavity), 3),
        ]
    else:
        rec_bounds = [0.30, 0.22, 0.30]

    size_mb = round(size_bytes / (1024.0 * 1024.0), 3)
    size_status = "pass" if size_mb <= 4.0 else ("warn" if size_mb <= 6.0 else "fail")
    tris_status = "pass" if triangles_count <= 15000 else ("warn" if triangles_count <= 30000 else "fail")

    return {
        "gltfVersion": version,
        "fileSizeBytes": size_bytes,
        "fileSizeMB": size_mb,
        "nodesCount": len(nodes),
        "nodeNames": node_names,
        "meshesCount": len(meshes),
        "materialsCount": len(materials),
        "materials": material_details,
        "hasUnlit": has_unlit,
        "hasDoubleSided": has_double_sided,
        "imagesCount": len(images),
        "imageMimeTypes": sorted(set(image_mimes)),
        "hasWebP": has_webp,
        "animationsCount": len(animations),
        "verticesCount": vertices_count,
        "trianglesCount": triangles_count,
        "boundsMin": [round(v, 4) for v in world_min],
        "boundsMax": [round(v, 4) for v in world_max],
        "sizeMeters": size_m,
        "centerMeters": center_m,
        "recommendedBounds": rec_bounds,
        "xrBudget": {
            "sizeStatus": size_status,
            "trisStatus": tris_status,
            "webpWarning": has_webp,
        },
    }


# ---------------------------------------------------------------------------
# Persistence Helpers (studio-meta.json & agent-inbox.json)
# ---------------------------------------------------------------------------

def _read_json_safe(path: Path, default_value: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return json.loads(json.dumps(default_value))
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return json.loads(json.dumps(default_value))


def _atomic_write_json(target: Path, data: dict[str, Any]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(target)


def read_studio_meta(repo_root: Path) -> dict[str, Any]:
    meta_path = repo_root / "preview" / "studio-meta.json"
    data = _read_json_safe(meta_path, {"schemaVersion": 2, "collections": [], "assets": {}})
    if not isinstance(data.get("assets"), dict):
        data["assets"] = {}
    if not isinstance(data.get("collections"), list):
        data["collections"] = []
    data.setdefault("schemaVersion", 2)
    return data


def read_agent_inbox(repo_root: Path) -> dict[str, Any]:
    inbox_path = repo_root / "preview" / "agent-inbox.json"
    data = _read_json_safe(inbox_path, {"schemaVersion": 1, "tasks": []})
    if not isinstance(data.get("tasks"), list):
        data["tasks"] = []
    data.setdefault("schemaVersion", 1)
    return data


ALLOWED_ENV_PRESETS = {"gallery", "golden", "daylight", "glacier", "night"}
ALLOWED_ROOM_GUIDES = {"none", "room_4m", "room_8m", "portal_042"}
ALLOWED_PRIMITIVE_TYPES = {"pedestal", "table", "wall", "floor_pad", "pillar", "arch"}
ALLOWED_CAMERA_MODES = {"orbit", "fps"}
SAFE_SCENE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def default_studio_scenes() -> dict[str, Any]:
    """Return an out-of-the-box multi-asset exhibition hall scene."""
    return {
        "schemaVersion": 1,
        "activeSceneId": "scene_exhibition_hall",
        "scenes": [
            {
                "id": "scene_exhibition_hall",
                "name": "微缩奇观展厅 · 示例环境",
                "updatedAt": "2026-12-04T08:30:00+08:00",
                "environment": {
                    "preset": "gallery",
                    "floorSize": 12,
                    "showGrid": True,
                    "showFloor": True,
                    "roomGuide": "room_8m",
                    "ambientIntensity": 0.95,
                    "keyIntensity": 2.2,
                    "fogDensity": 0.012,
                },
                "items": [
                    {
                        "uid": "inst_floor_island",
                        "kind": "primitive",
                        "primitiveType": "floor_pad",
                        "color": "#1c2838",
                        "label": "中央展区地台",
                        "position": [0.0, 0.0, -0.5],
                        "rotationDeg": [0.0, 0.0, 0.0],
                        "scale": [1.8, 1.0, 1.8],
                        "visible": True,
                        "locked": False,
                    },
                    {
                        "uid": "inst_back_wall",
                        "kind": "primitive",
                        "primitiveType": "wall",
                        "color": "#263446",
                        "label": "主背景展墙",
                        "position": [0.0, 0.06, -3.4],
                        "rotationDeg": [0.0, 0.0, 0.0],
                        "scale": [2.2, 1.0, 1.0],
                        "visible": True,
                        "locked": False,
                    },
                    {
                        "uid": "inst_pedestal_center",
                        "kind": "primitive",
                        "primitiveType": "pedestal",
                        "color": "#2d3e52",
                        "label": "主展台 · 水果电视",
                        "position": [0.0, 0.06, -1.7],
                        "rotationDeg": [0.0, 0.0, 0.0],
                        "scale": [1.2, 1.0, 1.2],
                        "visible": True,
                        "locked": False,
                    },
                    {
                        "uid": "inst_fruit_tv",
                        "kind": "model",
                        "assetId": "models/fruit_tv_room.glb",
                        "label": "水果电视微缩窗",
                        "position": [0.0, 0.81, -1.7],
                        "rotationDeg": [0.0, 0.0, 0.0],
                        "scale": [1.0, 1.0, 1.0],
                        "visible": True,
                        "locked": False,
                    },
                    {
                        "uid": "inst_table_left",
                        "kind": "primitive",
                        "primitiveType": "table",
                        "color": "#344458",
                        "label": "左侧长展桌",
                        "position": [-2.2, 0.06, -0.4],
                        "rotationDeg": [0.0, 28.0, 0.0],
                        "scale": [1.0, 1.0, 1.0],
                        "visible": True,
                        "locked": False,
                    },
                    {
                        "uid": "inst_tripo_tw",
                        "kind": "model",
                        "assetId": "models/tripo_typewriter.glb",
                        "label": "Tripo 薄荷打字机",
                        "position": [-2.4, 0.81, -0.6],
                        "rotationDeg": [0.0, 35.0, 0.0],
                        "scale": [0.45, 0.45, 0.45],
                        "visible": True,
                        "locked": False,
                    },
                    {
                        "uid": "inst_blender_tw",
                        "kind": "model",
                        "assetId": "preview/assets/props/blender_typewriter.glb",
                        "label": "Blender 机械打字机",
                        "position": [-1.95, 0.81, -0.15],
                        "rotationDeg": [0.0, 22.0, 0.0],
                        "scale": [0.45, 0.45, 0.45],
                        "visible": True,
                        "locked": False,
                    },
                    {
                        "uid": "inst_pedestal_right",
                        "kind": "primitive",
                        "primitiveType": "pedestal",
                        "color": "#2f4054",
                        "label": "右侧展台 · 池塘跑车",
                        "position": [2.1, 0.06, -0.5],
                        "rotationDeg": [0.0, -25.0, 0.0],
                        "scale": [1.5, 0.9, 1.5],
                        "visible": True,
                        "locked": False,
                    },
                    {
                        "uid": "inst_pond",
                        "kind": "model",
                        "assetId": "models/spike_pond_diorama.glb",
                        "label": "微缩池塘浮岛",
                        "position": [2.1, 0.735, -0.5],
                        "rotationDeg": [0.0, -25.0, 0.0],
                        "scale": [0.09, 0.09, 0.09],
                        "visible": True,
                        "locked": False,
                    },
                    {
                        "uid": "inst_car_front",
                        "kind": "model",
                        "assetId": "models/rodin_car.glb",
                        "label": "Rodin 复古小跑车",
                        "position": [0.9, 0.06, 1.2],
                        "rotationDeg": [0.0, -35.0, 0.0],
                        "scale": [0.45, 0.45, 0.45],
                        "visible": True,
                        "locked": False,
                    },
                ],
                "viewpoints": [
                    {
                        "id": "vp_overview",
                        "name": "全局俯瞰",
                        "mode": "orbit",
                        "position": [5.8, 4.4, 6.4],
                        "target": [0.0, 0.8, -0.6],
                        "yawDeg": -40.0,
                        "pitchDeg": -26.0,
                        "fov": 50.0,
                        "eyeHeight": 1.65,
                    },
                    {
                        "id": "vp_fps_entrance",
                        "name": "第一人称 · 展厅入口",
                        "mode": "fps",
                        "position": [0.0, 1.65, 3.8],
                        "target": [0.0, 1.1, -1.6],
                        "yawDeg": 0.0,
                        "pitchDeg": -6.0,
                        "fov": 72.0,
                        "eyeHeight": 1.65,
                    },
                    {
                        "id": "vp_fps_tv",
                        "name": "第一人称 · 水果电视近景",
                        "mode": "fps",
                        "position": [0.15, 1.22, -0.35],
                        "target": [0.0, 1.0, -1.7],
                        "yawDeg": 6.0,
                        "pitchDeg": -8.0,
                        "fov": 65.0,
                        "eyeHeight": 1.22,
                    },
                    {
                        "id": "vp_fps_table",
                        "name": "第一人称 · 打字机长桌",
                        "mode": "fps",
                        "position": [-1.05, 1.28, 0.45],
                        "target": [-2.2, 0.95, -0.4],
                        "yawDeg": 52.0,
                        "pitchDeg": -12.0,
                        "fov": 68.0,
                        "eyeHeight": 1.28,
                    },
                ],
            }
        ],
    }


def _finite_vec3(raw: Any, default: list[float], *, min_v: float = -1000.0, max_v: float = 1000.0) -> list[float]:
    if not isinstance(raw, list) or len(raw) != 3:
        return list(default)
    out: list[float] = []
    for idx, val in enumerate(raw):
        try:
            num = float(val)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"Expected numeric vector component at index {idx}") from exc
        if not math.isfinite(num):
            raise ValidationError("Vector component must be finite")
        out.append(round(max(min_v, min(max_v, num)), 4))
    return out


def _finite_float(raw: Any, default: float, min_v: float, max_v: float) -> float:
    if raw is None:
        return default
    try:
        num = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Expected finite number, got {raw!r}") from exc
    if not math.isfinite(num):
        raise ValidationError("Number must be finite")
    return round(max(min_v, min(max_v, num)), 4)


def validate_scenes_payload(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValidationError("scenes payload must be a JSON object")
    raw_scenes = raw.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise ValidationError("scenes must be a non-empty list")
    if len(raw_scenes) > 30:
        raise ValidationError("Too many scenes (max 30)")

    now_iso = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    clean_scenes: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for s_idx, sc in enumerate(raw_scenes):
        if not isinstance(sc, dict):
            raise ValidationError(f"scene[{s_idx}] must be an object")
        sid = str(sc.get("id") or f"scene_{s_idx + 1}").strip()
        if not SAFE_SCENE_ID_RE.match(sid):
            raise SandboxError(f"Unsafe scene id rejected: {sid}")
        if sid in seen_ids:
            raise ValidationError(f"Duplicate scene id: {sid}")
        seen_ids.add(sid)

        name = str(sc.get("name") or sid).strip()[:80] or sid
        env_raw = sc.get("environment") if isinstance(sc.get("environment"), dict) else {}
        preset = str(env_raw.get("preset") or "gallery")
        if preset not in ALLOWED_ENV_PRESETS:
            preset = "gallery"
        room_guide = str(env_raw.get("roomGuide") or "none")
        if room_guide not in ALLOWED_ROOM_GUIDES:
            room_guide = "none"

        clean_env = {
            "preset": preset,
            "floorSize": int(_finite_float(env_raw.get("floorSize"), 12.0, 4.0, 80.0)),
            "showGrid": bool(env_raw.get("showGrid", True)),
            "showFloor": bool(env_raw.get("showFloor", True)),
            "roomGuide": room_guide,
            "ambientIntensity": _finite_float(env_raw.get("ambientIntensity"), 0.95, 0.0, 4.0),
            "keyIntensity": _finite_float(env_raw.get("keyIntensity"), 2.2, 0.0, 6.0),
            "fogDensity": _finite_float(env_raw.get("fogDensity"), 0.012, 0.0, 0.2),
        }

        raw_items = sc.get("items") or []
        if not isinstance(raw_items, list):
            raise ValidationError(f"scene[{s_idx}].items must be a list")
        if len(raw_items) > 200:
            raise ValidationError(f"scene[{s_idx}] exceeds 200 items limit")

        clean_items: list[dict[str, Any]] = []
        seen_uids: set[str] = set()
        for i_idx, item in enumerate(raw_items):
            if not isinstance(item, dict):
                raise ValidationError(f"item[{i_idx}] must be an object")
            uid = str(item.get("uid") or f"inst_{i_idx + 1}").strip()
            if not SAFE_SCENE_ID_RE.match(uid):
                raise SandboxError(f"Unsafe item uid rejected: {uid}")
            if uid in seen_uids:
                raise ValidationError(f"Duplicate item uid in scene '{sid}': {uid}")
            seen_uids.add(uid)
            kind = str(item.get("kind") or "model")
            if kind not in ("model", "primitive"):
                raise ValidationError(f"Invalid item kind: {kind}")

            clean_item: dict[str, Any] = {
                "uid": uid,
                "kind": kind,
                "label": str(item.get("label") or uid).strip()[:80] or uid,
                "position": _finite_vec3(item.get("position"), [0.0, 0.0, 0.0], min_v=-200.0, max_v=200.0),
                "rotationDeg": _finite_vec3(item.get("rotationDeg"), [0.0, 0.0, 0.0], min_v=-360.0, max_v=360.0),
                "scale": _finite_vec3(item.get("scale"), [1.0, 1.0, 1.0], min_v=0.005, max_v=100.0),
                "visible": bool(item.get("visible", True)),
                "locked": bool(item.get("locked", False)),
            }
            if kind == "model":
                raw_asset = str(item.get("assetId") or "").strip()
                clean_asset = sanitize_bundle_relative_path(raw_asset)
                if not clean_asset or not clean_asset.lower().endswith((".glb", ".gltf")):
                    raise SandboxError(f"Unsafe or invalid model assetId: {raw_asset}")
                clean_item["assetId"] = clean_asset
            else:
                ptype = str(item.get("primitiveType") or "pedestal")
                if ptype not in ALLOWED_PRIMITIVE_TYPES:
                    raise ValidationError(f"Unknown primitiveType: {ptype}")
                color = str(item.get("color") or "#2d3e52").strip()
                if not HEX_COLOR_RE.match(color):
                    color = "#2d3e52"
                clean_item["primitiveType"] = ptype
                clean_item["color"] = color
            clean_items.append(clean_item)

        raw_vps = sc.get("viewpoints") or []
        if not isinstance(raw_vps, list):
            raise ValidationError(f"scene[{s_idx}].viewpoints must be a list")
        if len(raw_vps) > 50:
            raise ValidationError(f"scene[{s_idx}] exceeds 50 viewpoints limit")

        clean_vps: list[dict[str, Any]] = []
        for v_idx, vp in enumerate(raw_vps):
            if not isinstance(vp, dict):
                raise ValidationError(f"viewpoint[{v_idx}] must be an object")
            vid = str(vp.get("id") or f"vp_{v_idx + 1}").strip()
            if not SAFE_SCENE_ID_RE.match(vid):
                raise SandboxError(f"Unsafe viewpoint id rejected: {vid}")
            mode = str(vp.get("mode") or "orbit")
            if mode not in ALLOWED_CAMERA_MODES:
                mode = "orbit"
            clean_vps.append({
                "id": vid,
                "name": str(vp.get("name") or vid).strip()[:60] or vid,
                "mode": mode,
                "position": _finite_vec3(vp.get("position"), [0.0, 1.65, 3.0], min_v=-250.0, max_v=250.0),
                "target": _finite_vec3(vp.get("target"), [0.0, 0.8, 0.0], min_v=-250.0, max_v=250.0),
                "yawDeg": _finite_float(vp.get("yawDeg"), 0.0, -360.0, 360.0),
                "pitchDeg": _finite_float(vp.get("pitchDeg"), 0.0, -89.0, 89.0),
                "fov": _finite_float(vp.get("fov"), 60.0, 25.0, 110.0),
                "eyeHeight": _finite_float(vp.get("eyeHeight"), 1.65, 0.1, 10.0),
            })

        scene_type = str(sc.get("sceneType") or "fullspace_scene").strip()
        if scene_type not in ("shared_volume", "fullspace_scene"):
            scene_type = "fullspace_scene"

        pico_raw = sc.get("picoTarget") if isinstance(sc.get("picoTarget"), dict) else {}
        volume_mode = str(pico_raw.get("volumeMode") or "standalone").strip()
        if volume_mode not in ("standalone", "portal"):
            volume_mode = "standalone"
        stage_style = str(pico_raw.get("stageStyle") or "mixed").strip()
        if stage_style not in ("mixed", "full"):
            stage_style = "mixed"
        spawn_point = _finite_vec3(
            pico_raw.get("spawnPoint"),
            [0.0, 0.0, 3.2],
            min_v=-200.0,
            max_v=200.0,
        )
        clean_pico: dict[str, Any] = {
            "bundleId": str(pico_raw.get("bundleId") or f"studio_{sid}").strip()[:80] or f"studio_{sid}",
            "title": str(pico_raw.get("title") or name).strip()[:80] or name,
            "subtitle": str(pico_raw.get("subtitle") or "").strip()[:120],
            "volumeMode": volume_mode,
            "stageStyle": stage_style,
            "spawnPoint": spawn_point,
            "spawnYawDeg": _finite_float(pico_raw.get("spawnYawDeg"), 0.0, -360.0, 360.0),
            "autoOrbit": bool(pico_raw.get("autoOrbit", True)),
        }

        clean_scenes.append({
            "id": sid,
            "name": name,
            "sceneType": scene_type,
            "picoTarget": clean_pico,
            "updatedAt": str(sc.get("updatedAt") or now_iso),
            "environment": clean_env,
            "items": clean_items,
            "viewpoints": clean_vps,
        })

    active_id = str(raw.get("activeSceneId") or clean_scenes[0]["id"]).strip()
    if active_id not in seen_ids:
        active_id = clean_scenes[0]["id"]

    return {
        "schemaVersion": 1,
        "activeSceneId": active_id,
        "scenes": clean_scenes,
    }


def read_studio_scenes(repo_root: Path) -> dict[str, Any]:
    scenes_path = repo_root / "preview" / "studio-scenes.json"
    if not scenes_path.exists():
        return default_studio_scenes()
    try:
        raw = json.loads(scenes_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValidationError(f"Corrupt studio-scenes.json: {exc}") from exc
    return validate_scenes_payload(raw)


# ---------------------------------------------------------------------------
# ArtifactManifest Validation (mirrors ArtifactManifestCodec.kt)
# ---------------------------------------------------------------------------

def validate_manifest_payload(raw_manifest: Any, bundle_id_hint: str | None = None) -> tuple[dict[str, Any], list[str]]:
    if not isinstance(raw_manifest, dict):
        raise ValidationError("manifest must be a JSON object")

    warnings: list[str] = []
    schema_ver = raw_manifest.get("schemaVersion", 1)
    min_engine_ver = raw_manifest.get("minEngineVersion", 1)
    if not isinstance(schema_ver, int) or isinstance(schema_ver, bool) or schema_ver < 1:
        raise ValidationError("schemaVersion must be an integer >= 1")
    if not isinstance(min_engine_ver, int) or isinstance(min_engine_ver, bool) or min_engine_ver < 1:
        raise ValidationError("minEngineVersion must be an integer >= 1")

    manifest_id = str(raw_manifest.get("id") or (f"bundle_{bundle_id_hint}" if bundle_id_hint else "")).strip()
    if not manifest_id:
        raise ValidationError("manifest.id must be non-empty")

    title = str(raw_manifest.get("title") or "").strip()
    if not title:
        raise ValidationError("manifest.title must be non-empty")
    subtitle = str(raw_manifest.get("subtitle") or "")

    access_level = str(raw_manifest.get("accessLevel") or "FREE").strip().upper()
    if access_level not in ALLOWED_ACCESS_LEVELS:
        raise ValidationError(f"Invalid accessLevel: {access_level}")

    style = str(raw_manifest.get("style") or "STANDALONE_MODEL").strip().upper()
    if style not in ALLOWED_STYLES:
        raise ValidationError(f"Invalid style: {style}")

    # primaryActions
    raw_actions = raw_manifest.get("primaryActions") or []
    if not isinstance(raw_actions, list):
        raise ValidationError("primaryActions must be an array")
    clean_actions = []
    action_ids = set()
    for idx, act in enumerate(raw_actions):
        if not isinstance(act, dict):
            raise ValidationError(f"primaryActions[{idx}] must be an object")
        act_id = str(act.get("id") or f"action_{idx}").strip()
        if not act_id:
            raise ValidationError(f"primaryActions[{idx}].id must be non-empty")
        action_ids.add(act_id)
        clean_actions.append({
            "id": act_id,
            "label": str(act.get("label") or act_id).strip(),
            "event": str(act.get("event") or f"onPrimary:{act_id}").strip(),
            "emphasized": bool(act.get("emphasized", False)),
        })

    # behaviors
    raw_behaviors = raw_manifest.get("behaviors") or []
    if not isinstance(raw_behaviors, list):
        raise ValidationError("behaviors must be an array")
    clean_behaviors = []
    behavior_ids = set()
    behavior_type_by_id: dict[str, str] = {}
    behavior_types_present = set()
    slot_claimants: dict[str, list[str]] = {}
    for idx, beh in enumerate(raw_behaviors):
        if not isinstance(beh, dict):
            raise ValidationError(f"behaviors[{idx}] must be an object")
        b_id = str(beh.get("id") or f"behavior_{idx}").strip()
        b_type = str(beh.get("type") or "").strip()
        if b_type not in ALLOWED_BEHAVIOR_TYPES:
            raise ValidationError(f"Unsupported behavior type: {b_type}")
        if b_id in behavior_ids:
            raise ValidationError(f"Duplicate behavior id: {b_id}")
        behavior_ids.add(b_id)
        behavior_type_by_id[b_id] = b_type
        enabled = bool(beh.get("enabled", True))
        if enabled:
            behavior_types_present.add(b_type)
            for slot in sorted(BEHAVIOR_EXCLUSIVE_SLOTS.get(b_type, set())):
                slot_claimants.setdefault(slot, []).append(f"{b_id} ({b_type})")

        raw_params = beh.get("params") or {}
        if not isinstance(raw_params, dict):
            raise ValidationError(f"behaviors[{idx}].params must be an object")
        clean_params: dict[str, Any] = {}
        for k, v in sorted(raw_params.items()):
            if not isinstance(k, str) or not k.strip():
                raise ValidationError(f"Invalid param key in {b_id}")
            if isinstance(v, bool):
                clean_params[k] = v
            elif isinstance(v, (int, float)):
                fv = float(v)
                if not math.isfinite(fv):
                    raise ValidationError(f"Non-finite number for {b_id}.{k}")
                clean_params[k] = round(fv, 4)
            elif isinstance(v, str):
                if k in ("asset", "bedAsset", "sfxAsset", "iblAsset") and v.strip():
                    safe_rel = sanitize_bundle_relative_path(v)
                    if not safe_rel:
                        raise ValidationError(f"Unsafe relative asset path in {b_id}.{k}: {v}")
                    clean_params[k] = safe_rel
                else:
                    clean_params[k] = v
            else:
                raise ValidationError(f"Unsupported param value type for {b_id}.{k}")

        if b_type == "xr.model.glb" and not clean_params.get("asset"):
            raise ValidationError("xr.model.glb requires non-empty params.asset")

        clean_behaviors.append({
            "id": b_id,
            "type": b_type,
            "enabled": bool(beh.get("enabled", True)),
            "params": clean_params,
        })

    for slot, claimants in slot_claimants.items():
        if len(claimants) > 1:
            warnings.append(
                f"Mutual exclusion warning: {', '.join(claimants)} all claim exclusive slot {slot}."
            )
    if style == "PORTAL_DIORAMA" and "xr.portal.flip" not in behavior_types_present:
        warnings.append("PORTAL_DIORAMA style usually expects an enabled xr.portal.flip behavior.")

    # triggers
    raw_triggers = raw_manifest.get("triggers") or []
    if not isinstance(raw_triggers, list):
        raise ValidationError("triggers must be an array")
    clean_triggers = []
    for idx, trig in enumerate(raw_triggers):
        if not isinstance(trig, dict):
            raise ValidationError(f"triggers[{idx}] must be an object")
        event = str(trig.get("event") or "").strip()
        target = str(trig.get("targetBehavior") or "").strip()
        action = str(trig.get("action") or "").strip()
        if not event or not target or not action:
            raise ValidationError(f"triggers[{idx}] requires event, targetBehavior, and action")
        if event not in ALLOWED_FIXED_EVENTS and not event.startswith("onPrimary:"):
            raise ValidationError(f"Unsupported trigger event vocabulary: {event}")
        if target not in behavior_ids:
            warnings.append(f"Trigger #{idx} targets missing behavior '{target}'")
        else:
            target_type = behavior_type_by_id.get(target)
            if target_type is not None:
                supported_actions = BEHAVIOR_SUPPORTED_ACTIONS.get(target_type, set())
                if action not in supported_actions:
                    raise ValidationError(
                        f"Behavior '{target}' ({target_type}) does not support action '{action}'"
                    )
        raw_args = trig.get("args") or {}
        if not isinstance(raw_args, dict):
            raise ValidationError(f"triggers[{idx}].args must be an object")
        clean_args: dict[str, Any] = {}
        for k, v in sorted(raw_args.items()):
            if isinstance(v, bool):
                clean_args[k] = v
            elif isinstance(v, (int, float)) and math.isfinite(float(v)):
                clean_args[k] = round(float(v), 4)
            elif isinstance(v, str):
                clean_args[k] = v
            else:
                raise ValidationError(f"Unsupported trigger arg type for {k}")
        clean_triggers.append({
            "event": event,
            "targetBehavior": target,
            "action": action,
            "args": clean_args,
        })

    clean_manifest = {
        "schemaVersion": schema_ver,
        "minEngineVersion": min_engine_ver,
        "id": manifest_id,
        "title": title,
        "subtitle": subtitle,
        "accessLevel": access_level,
        "style": style,
        "primaryActions": clean_actions,
        "behaviors": clean_behaviors,
        "triggers": clean_triggers,
    }
    return clean_manifest, warnings


def app_asset_roots(repo_root: Path) -> list[Path]:
    """Return every `app/src/<sourceSet>/assets` root, flavor roots before `main`.

    Gradle merges flavor source sets over `main`, so flavor roots come first.  The
    asset tooling used to scan only `app/src/main`, which silently reported zero
    bundles after the prod/lab flavor split moved artifacts/IBL into `app/src/lab`.
    """
    src_root = repo_root / "app" / "src"
    if not src_root.is_dir():
        return []
    roots: list[Path] = []
    for child in sorted(src_root.iterdir(), key=lambda p: p.name):
        if child.name == "main" or not child.is_dir():
            continue
        assets = child / "assets"
        if assets.is_dir():
            roots.append(assets)
    main_assets = src_root / "main" / "assets"
    if main_assets.is_dir():
        roots.append(main_assets)
    return roots


def app_asset_roots_or_main(repo_root: Path) -> list[Path]:
    """Like `app_asset_roots`, but always yields a writable default root."""
    return app_asset_roots(repo_root) or [repo_root / "app" / "src" / "main" / "assets"]


def find_app_asset(repo_root: Path, rel: str) -> Path | None:
    """Resolve a manifest-relative asset (`models/x.glb`, `ibl/y.ktx`) across all roots."""
    for assets_root in app_asset_roots(repo_root):
        candidate = _ensure_within(assets_root / rel, assets_root)
        if candidate.is_file():
            return candidate
    return None


def verify_repo_bundles(repo_root: Path) -> tuple[bool, list[str], list[str]]:
    """Validate every `app/src/*/assets/artifacts/*/manifest.json` bundle and referenced files."""
    assets_roots = app_asset_roots(repo_root)
    errors: list[str] = []
    warnings: list[str] = []

    bundle_entries: list[tuple[Path, Path]] = []
    seen_bundle_names: set[str] = set()
    for assets_root in assets_roots:
        artifacts_dir = assets_root / "artifacts"
        if not artifacts_dir.is_dir():
            continue
        for bundle_dir in sorted(p for p in artifacts_dir.iterdir() if p.is_dir()):
            if not (bundle_dir / "manifest.json").is_file():
                continue
            if bundle_dir.name in seen_bundle_names:
                warnings.append(
                    f"{bundle_dir.name}: duplicate bundle id across asset roots; using "
                    f"{assets_root.relative_to(repo_root).as_posix()}"
                )
                continue
            seen_bundle_names.add(bundle_dir.name)
            bundle_entries.append((assets_root, bundle_dir))

    for assets_root, bundle_dir in bundle_entries:
        manifest_path = bundle_dir / "manifest.json"
        bundle_id = bundle_dir.name
        if not sanitize_bundle_id(bundle_id):
            errors.append(f"{bundle_id}: invalid bundle directory name")
            continue
        try:
            raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{bundle_id}: invalid JSON ({exc})")
            continue

        try:
            clean_manifest, man_warnings = validate_manifest_payload(raw_manifest, bundle_id_hint=bundle_id)
        except ValidationError as exc:
            errors.append(f"{bundle_id}: {exc}")
            continue

        for w in man_warnings:
            warnings.append(f"{bundle_id}: {w}")

        if not any(b.get("enabled", True) for b in clean_manifest.get("behaviors", [])):
            errors.append(f"{bundle_id}: no enabled behaviors")

        behavior_ids = {b["id"] for b in clean_manifest.get("behaviors", [])}
        for idx, trig in enumerate(clean_manifest.get("triggers", [])):
            if trig["targetBehavior"] not in behavior_ids:
                errors.append(
                    f"{bundle_id}: trigger[{idx}] targets missing behavior '{trig['targetBehavior']}'"
                )

        for beh in clean_manifest.get("behaviors", []):
            params = beh.get("params") or {}
            for key in ("asset", "bedAsset", "sfxAsset", "iblAsset"):
                rel = params.get(key)
                if not isinstance(rel, str) or not rel.strip():
                    continue
                bundle_file = _ensure_within(bundle_dir / rel, assets_root)
                if bundle_file.is_file() or find_app_asset(repo_root, rel) is not None:
                    continue
                errors.append(
                    f"{bundle_id}: missing asset '{rel}' referenced by {beh['id']}.{key}"
                )

    return len(errors) == 0, errors, warnings


# ---------------------------------------------------------------------------
# Dynamic Repository Asset Catalog Scanner
# ---------------------------------------------------------------------------

def _git_repo_name(repo_root: Path) -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if res.returncode == 0:
            raw = res.stdout.strip()
            if raw:
                common = Path(raw)
                if not common.is_absolute():
                    common = (repo_root / common).resolve()
                else:
                    common = common.resolve()
                if common.name == ".git":
                    return common.parent.name
    except Exception:
        pass
    return repo_root.name


def _git_branch(repo_root: Path) -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout.strip() or "unknown"
    except Exception:
        pass
    return "unknown"


def _compute_repo_fingerprint(repo_root: Path) -> str:
    h = hashlib.sha256()
    scan_dirs: list[Path] = []
    for assets_root in app_asset_roots(repo_root):
        scan_dirs.extend(
            [assets_root / "models", assets_root / "artifacts", assets_root / "ibl"]
        )
    scan_dirs.extend(
        [
            repo_root / "preview" / "assets",
            repo_root / "tools",
            repo_root / "docs" / "concepts",
            repo_root / "screenshots",
        ]
    )
    files: list[Path] = []
    for d in scan_dirs:
        if d.is_dir():
            for p in d.rglob("*"):
                if p.is_file() and "_tmp" not in p.parts and "__pycache__" not in p.parts:
                    files.append(p)
    for extra in (
        repo_root / "preview" / "studio-meta.json",
        repo_root / "preview" / "agent-inbox.json",
        repo_root / "preview" / "studio-scenes.json",
    ):
        if extra.is_file():
            files.append(extra)
    for hp in sorted((repo_root / "preview").glob("*.html")):
        files.append(hp)

    for p in sorted(set(files)):
        try:
            st = p.stat()
            rel = p.relative_to(repo_root).as_posix()
            h.update(f"{rel}:{st.st_size}:{st.st_mtime_ns}\n".encode("utf-8"))
        except OSError:
            continue
    return h.hexdigest()[:16]


def thumbnail_filename_for_asset(asset_id: str) -> str:
    """Deterministic on-disk thumbnail filename for a catalog asset id."""
    clean_id = sanitize_bundle_relative_path(asset_id.strip())
    if not clean_id:
        raise SandboxError(f"Unsafe assetId rejected: {asset_id}")
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", clean_id).strip("_")[:90]
    return f"thumb-{slug}.png"


def _thumbnail_relpath_url(filename: str) -> str:
    return f"./thumbnails/{filename}"


def _resolve_thumbnail_url_for_asset(
    repo_root: Path,
    asset_id: str,
    meta_url: Any,
) -> str | None:
    """Return thumbnailUrl only when the backing PNG exists (no dead links)."""
    thumb_dir = repo_root / "preview" / "thumbnails"

    if isinstance(meta_url, str) and meta_url.strip():
        meta_name = Path(meta_url.strip()).name
        if SAFE_THUMB_NAME_RE.match(meta_name) and (thumb_dir / meta_name).is_file():
            return _thumbnail_relpath_url(meta_name)

    filename = thumbnail_filename_for_asset(asset_id)
    if (thumb_dir / filename).is_file():
        return _thumbnail_relpath_url(filename)
    return None


def _apply_catalog_thumbnail_derivations(
    repo_root: Path,
    models: list[dict[str, Any]],
    bundles: list[dict[str, Any]],
    generators: list[dict[str, Any]],
    prototypes: list[dict[str, Any]],
    resources: list[dict[str, Any]],
    concepts: list[dict[str, Any]],
    screenshots: list[dict[str, Any]],
) -> None:
    model_thumb_by_id: dict[str, str] = {}
    model_thumb_by_name: dict[str, str] = {}

    for m in models:
        user_meta = m.get("meta") if isinstance(m.get("meta"), dict) else {}
        url = _resolve_thumbnail_url_for_asset(repo_root, m["id"], user_meta.get("thumbnailUrl"))
        if url:
            m["thumbnailUrl"] = url
            model_thumb_by_id[m["id"]] = url
            model_thumb_by_name[m["name"]] = url

    for b in bundles:
        user_meta = b.get("meta") if isinstance(b.get("meta"), dict) else {}
        own = _resolve_thumbnail_url_for_asset(repo_root, b["id"], user_meta.get("thumbnailUrl"))
        if own:
            b["thumbnailUrl"] = own
            continue
        ref = b.get("referencedModel")
        if isinstance(ref, str) and ref in model_thumb_by_id:
            b["thumbnailUrl"] = model_thumb_by_id[ref]
            b["thumbnailInheritedFrom"] = ref

    for g in generators:
        user_meta = g.get("meta") if isinstance(g.get("meta"), dict) else {}
        own = _resolve_thumbnail_url_for_asset(repo_root, g["id"], user_meta.get("thumbnailUrl"))
        if own:
            g["thumbnailUrl"] = own
            continue
        for glb_name in g.get("outputGlbs") or []:
            if isinstance(glb_name, str) and glb_name in model_thumb_by_name:
                g["thumbnailUrl"] = model_thumb_by_name[glb_name]
                g["thumbnailInheritedFrom"] = glb_name
                break

    for c in concepts:
        if c.get("kind") == "image" and c.get("webUrl"):
            c["thumbnailUrl"] = c["webUrl"]

    for s in screenshots:
        if s.get("webUrl"):
            s["thumbnailUrl"] = s["webUrl"]

    for catalog_items in (prototypes, resources):
        for it in catalog_items:
            user_meta = it.get("meta") if isinstance(it.get("meta"), dict) else {}
            url = _resolve_thumbnail_url_for_asset(repo_root, it["id"], user_meta.get("thumbnailUrl"))
            if url:
                it["thumbnailUrl"] = url


def build_catalog(repo_root: Path) -> dict[str, Any]:
    repo_root = _repo_real(repo_root)
    meta_doc = read_studio_meta(repo_root)
    meta_assets: dict[str, Any] = meta_doc.get("assets", {})
    inbox_doc = read_agent_inbox(repo_root)

    # 1. Scan generators (tools/**/*.py) first to infer .glb lineage
    generators: list[dict[str, Any]] = []
    glb_to_scripts: dict[str, list[str]] = {}
    tools_dir = repo_root / "tools"
    if tools_dir.is_dir():
        for py_path in sorted(tools_dir.rglob("*.py")):
            if "__pycache__" in py_path.parts or "tests" in py_path.parts:
                continue
            rel = py_path.relative_to(repo_root).as_posix()
            if rel == "tools/asset_studio_server.py":
                continue
            text = ""
            try:
                text = py_path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                pass
            refs = sorted({Path(m).name for m in GLB_REF_RE.findall(text)})
            for glb_name in refs:
                glb_to_scripts.setdefault(glb_name, []).append(rel)
            first_doc = ""
            doc_match = re.search(r'"""(.*?)"""', text, re.DOTALL)
            if doc_match:
                first_doc = doc_match.group(1).strip().splitlines()[0].strip()
            generators.append({
                "id": rel,
                "name": py_path.name,
                "path": rel,
                "summary": first_doc or "Python 程序化资产生成脚本",
                "outputGlbs": refs,
                "sizeBytes": py_path.stat().st_size,
            })

    # 2. Scan models in every app/src/*/assets/models/*.glb and preview/assets/**/*.glb
    models: list[dict[str, Any]] = []
    preview_assets_dir = repo_root / "preview" / "assets"

    # Flavor roots override `main` in Gradle merging; first name wins so the
    # catalog points at the asset the built APK would actually use.
    app_models_by_name: dict[str, Path] = {}
    for assets_root in app_asset_roots(repo_root):
        models_dir = assets_root / "models"
        if not models_dir.is_dir():
            continue
        for glb_path in sorted(models_dir.glob("*.glb")):
            app_models_by_name.setdefault(glb_path.name, glb_path)
    in_app_names: set[str] = set(app_models_by_name)

    preview_by_name: dict[str, str] = {}
    if preview_assets_dir.is_dir():
        for glb_path in sorted(preview_assets_dir.rglob("*.glb")):
            preview_by_name.setdefault(glb_path.name, glb_path.relative_to(repo_root).as_posix())

    def scan_glb_item(glb_path: Path, asset_id: str, web_url: str, location: str, subbucket: str) -> dict[str, Any]:
        inspect: dict[str, Any] = {}
        inspect_error: str | None = None
        try:
            inspect = parse_glb_header(glb_path)
        except Exception as exc:
            inspect_error = str(exc)
        user_meta = meta_assets.get(asset_id, {})
        scripts = list(glb_to_scripts.get(glb_path.name, []))
        if isinstance(user_meta.get("sourceScript"), str) and user_meta["sourceScript"] not in scripts:
            scripts.insert(0, user_meta["sourceScript"])
        return {
            "id": asset_id,
            "name": glb_path.name,
            "stem": glb_path.stem,
            "repoPath": glb_path.relative_to(repo_root).as_posix(),
            "webUrl": web_url,
            "location": location,  # "in_app" | "preview_only"
            "bucket": subbucket,   # "models" | "modular_kit"
            "hasPreviewTwin": glb_path.name in preview_by_name if location == "in_app" else False,
            "hasAppTwin": glb_path.name in in_app_names if location == "preview_only" else True,
            "inferredScripts": scripts,
            "inspect": inspect,
            "inspectError": inspect_error,
            "meta": user_meta,
        }

    for name, glb_path in sorted(app_models_by_name.items()):
        asset_id = f"models/{name}"
        repo_rel = glb_path.relative_to(repo_root).as_posix()
        models.append(
            scan_glb_item(
                glb_path,
                asset_id=asset_id,
                web_url=f"../{repo_rel}",
                location="in_app",
                subbucket="models",
            )
        )

    if preview_assets_dir.is_dir():
        for glb_path in sorted(preview_assets_dir.rglob("*.glb")):
            rel_under_preview = glb_path.relative_to(repo_root / "preview").as_posix()
            asset_id = f"preview/{rel_under_preview}"
            is_kit = "kit" in glb_path.parts or any("kit" in part.lower() for part in glb_path.parts)
            models.append(
                scan_glb_item(
                    glb_path,
                    asset_id=asset_id,
                    web_url=f"./{rel_under_preview}",
                    location="preview_only",
                    subbucket="modular_kit" if is_kit else "models",
                )
            )

    # 3. Scan XR Bundles (app/src/*/assets/artifacts/*/manifest.json)
    bundles: list[dict[str, Any]] = []
    bundle_artifacts_dirs: list[Path] = []
    model_id_to_bundle: dict[str, str] = {}
    seen_bundle_names: set[str] = set()
    for assets_root in app_asset_roots(repo_root):
        artifacts_dir = assets_root / "artifacts"
        if not artifacts_dir.is_dir():
            continue
        bundle_artifacts_dirs.append(artifacts_dir)
        for b_dir in sorted(artifacts_dir.iterdir()):
            if not b_dir.is_dir():
                continue
            m_file = b_dir / "manifest.json"
            if not m_file.is_file():
                continue
            if b_dir.name in seen_bundle_names:
                continue
            seen_bundle_names.add(b_dir.name)
            manifest_data: dict[str, Any] = {}
            parse_err: str | None = None
            try:
                manifest_data = json.loads(m_file.read_text(encoding="utf-8"))
            except Exception as exc:
                parse_err = str(exc)

            bundle_files = [
                p.relative_to(b_dir).as_posix()
                for p in sorted(b_dir.rglob("*"))
                if p.is_file() and p.name != "manifest.json"
            ]
            referenced_model = None
            for beh in manifest_data.get("behaviors") or []:
                if isinstance(beh, dict) and beh.get("type") == "xr.model.glb":
                    asset_val = (beh.get("params") or {}).get("asset")
                    if isinstance(asset_val, str) and asset_val.strip():
                        referenced_model = asset_val.strip()
                        model_id_to_bundle[referenced_model] = manifest_data.get("id") or b_dir.name

            bundles.append({
                "id": f"artifacts/{b_dir.name}",
                "bundleDir": b_dir.name,
                "bundleId": manifest_data.get("id") or b_dir.name,
                "repoPath": m_file.relative_to(repo_root).as_posix(),
                "assetsRoot": assets_root.relative_to(repo_root).as_posix(),
                "manifest": manifest_data,
                "parseError": parse_err,
                "referencedModel": referenced_model,
                "bundleFiles": bundle_files,
                "meta": meta_assets.get(f"artifacts/{b_dir.name}", {}),
            })

    # Attach linkedBundleId back onto models
    for m in models:
        if m["id"] in model_id_to_bundle and "linkedBundleId" not in m["meta"]:
            m["linkedBundleId"] = model_id_to_bundle[m["id"]]
        elif "linkedBundleId" in m["meta"]:
            m["linkedBundleId"] = m["meta"]["linkedBundleId"]

    # 4. Scan WebGL Prototypes (preview/*.html)
    prototypes: list[dict[str, Any]] = []
    preview_dir = repo_root / "preview"
    if preview_dir.is_dir():
        for hp in sorted(preview_dir.glob("*.html")):
            if hp.name == "index.html":
                continue
            title = hp.stem
            try:
                head_text = hp.read_text(encoding="utf-8", errors="ignore")[:4096]
                tm = TITLE_TAG_RE.search(head_text)
                if tm:
                    title = re.sub(r"\s+", " ", tm.group(1)).strip()
            except OSError:
                pass
            prototypes.append({
                "id": f"preview/{hp.name}",
                "name": hp.name,
                "title": title,
                "webUrl": f"./{hp.name}",
                "repoPath": f"preview/{hp.name}",
                "isLegacyViewer": hp.name == "model-viewer.html",
                "meta": meta_assets.get(f"preview/{hp.name}", {}),
            })

    # 5. Scan Concept Art & Docs (docs/concepts/**)
    concepts: list[dict[str, Any]] = []
    concepts_dir = repo_root / "docs" / "concepts"
    if concepts_dir.is_dir():
        for cp in sorted(concepts_dir.rglob("*")):
            if not cp.is_file():
                continue
            rel = cp.relative_to(repo_root).as_posix()
            ext = cp.suffix.lower()
            kind = "image" if ext in (".png", ".jpg", ".jpeg", ".webp") else "doc"
            concepts.append({
                "id": rel,
                "name": cp.name,
                "repoPath": rel,
                "webUrl": f"../{rel}",
                "kind": kind,
                "sizeBytes": cp.stat().st_size,
            })

    # 6. Scan Screenshots (screenshots/**)
    screenshots: list[dict[str, Any]] = []
    tmp_snapshots: list[dict[str, Any]] = []
    shots_dir = repo_root / "screenshots"
    if shots_dir.is_dir():
        for sp in sorted(shots_dir.rglob("*.png")):
            rel = sp.relative_to(repo_root).as_posix()
            item = {
                "id": rel,
                "name": sp.name,
                "repoPath": rel,
                "webUrl": f"../{rel}",
                "sizeBytes": sp.stat().st_size,
                "mtime": sp.stat().st_mtime,
            }
            if "_tmp" in sp.parts:
                tmp_snapshots.append(item)
            else:
                screenshots.append(item)
    tmp_snapshots.sort(key=lambda x: x["mtime"], reverse=True)

    # 7. Scan Resources (IBL + Bundle Audio)
    resources: list[dict[str, Any]] = []
    seen_resource_ids: set[str] = set()
    for assets_root in app_asset_roots(repo_root):
        ibl_dir = assets_root / "ibl"
        if not ibl_dir.is_dir():
            continue
        for ip in sorted(ibl_dir.rglob("*")):
            if not ip.is_file():
                continue
            rel = ip.relative_to(repo_root).as_posix()
            if rel in seen_resource_ids:
                continue
            seen_resource_ids.add(rel)
            resources.append({
                "id": rel,
                "name": ip.name,
                "kind": "ibl",
                "repoPath": rel,
                "webUrl": f"../{rel}",
                "sizeBytes": ip.stat().st_size,
            })
    for artifacts_dir in bundle_artifacts_dirs:
        for ap in sorted(artifacts_dir.rglob("*")):
            if ap.is_file() and ap.suffix.lower() in (".ogg", ".wav", ".mp3"):
                rel = ap.relative_to(repo_root).as_posix()
                if rel in seen_resource_ids:
                    continue
                seen_resource_ids.add(rel)
                resources.append({
                    "id": rel,
                    "name": ap.name,
                    "kind": "audio",
                    "repoPath": rel,
                    "webUrl": f"../{rel}",
                    "sizeBytes": ap.stat().st_size,
                })

    # Enrich all catalog items with unified taxonomy, namingAudit, completeness, thumbnailUrl, and lineage
    all_items: list[dict[str, Any]] = []
    for cat_name, cat_list in (
        ("models", models),
        ("bundles", bundles),
        ("prototypes", prototypes),
        ("generators", generators),
        ("concepts", concepts),
        ("screenshots", screenshots),
        ("resources", resources),
    ):
        for it in cat_list:
            it["category"] = cat_name
            item_id = it["id"]
            user_meta = it.get("meta") if isinstance(it.get("meta"), dict) else dict(meta_assets.get(item_id, {}))
            it["meta"] = user_meta
            asset_type = asset_taxonomy.infer_asset_type(
                item_id,
                category=cat_name,
                subbucket=it.get("bucket"),
                meta=user_meta,
            )
            it["assetType"] = asset_type
            naming_target = user_meta.get("canonicalName") or it.get("name") or item_id
            naming_audit = asset_taxonomy.audit_asset_naming(naming_target, asset_type)
            it["namingAudit"] = naming_audit
            all_items.append(it)

    _apply_catalog_thumbnail_derivations(
        repo_root,
        models,
        bundles,
        generators,
        prototypes,
        resources,
        concepts,
        screenshots,
    )

    for it in all_items:
        user_meta = it.get("meta") if isinstance(it.get("meta"), dict) else {}
        it["completeness"] = asset_taxonomy.compute_completeness(
            it, user_meta, it.get("namingAudit")
        )

    scenes_data = read_studio_scenes(repo_root)
    asset_taxonomy.build_asset_relations(all_items, scenes_data)

    def _is_unorganized(it: dict[str, Any]) -> bool:
        m = it.get("meta") or {}
        stage = m.get("pipelineStage")
        return not stage or stage == "inbox" or it.get("completeness", {}).get("score", 0) < 60

    def _has_xr_issue(it: dict[str, Any]) -> bool:
        insp = it.get("inspect") or {}
        if any(w.get("severity") in ("error", "warn") for w in insp.get("xrWarnings", [])):
            return True
        budget = insp.get("xrBudget") or {}
        return (
            budget.get("sizeStatus") in ("warn", "fail")
            or budget.get("trisStatus") in ("warn", "fail")
            or bool(budget.get("webpWarning"))
        )

    return {
        "schemaVersion": 2,
        "generatedAt": dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds"),
        "repoName": _git_repo_name(repo_root),
        "branch": _git_branch(repo_root),
        "fingerprint": _compute_repo_fingerprint(repo_root),
        "collections": meta_doc.get("collections", []),
        "counts": {
            "models": len(models),
            "inAppModels": sum(1 for m in models if m["location"] == "in_app"),
            "previewOnlyModels": sum(1 for m in models if m["location"] == "preview_only"),
            "modularKit": sum(1 for m in models if m["bucket"] == "modular_kit"),
            "bundles": len(bundles),
            "prototypes": len(prototypes),
            "generators": len(generators),
            "concepts": len(concepts),
            "screenshots": len(screenshots),
            "tmpSnapshots": len(tmp_snapshots),
            "resources": len(resources),
            "inboxPending": sum(1 for t in inbox_doc.get("tasks", []) if t.get("status") == "pending"),
            "unorganized": sum(1 for it in all_items if _is_unorganized(it)),
            "namingWarn": sum(1 for it in all_items if it.get("namingAudit", {}).get("status") == "warn"),
            "orphans": sum(1 for it in all_items if it.get("isOrphan")),
            "xrIssues": sum(1 for it in models if _has_xr_issue(it)),
        },
        "models": models,
        "bundles": bundles,
        "prototypes": prototypes,
        "generators": generators,
        "concepts": concepts,
        "screenshots": screenshots,
        "tmpSnapshots": tmp_snapshots,
        "resources": resources,
    }


def export_catalog(repo_root: Path) -> Path:
    repo_real = _repo_real(repo_root)
    catalog = build_catalog(repo_real)
    target = resolve_writable_path(repo_real, "catalog")
    with _WRITE_LOCK:
        _atomic_write_json(target, catalog)
    return target


# ---------------------------------------------------------------------------
# HTTP Server Implementation
# ---------------------------------------------------------------------------

class StudioRequestHandler(http.server.BaseHTTPRequestHandler):
    server_version = "ObjectionXRStudio/1.0"

    @property
    def repo_root(self) -> Path:
        return self.server.repo_root  # type: ignore[attr-defined]

    def log_message(self, fmt: str, *args: Any) -> None:
        if getattr(self.server, "quiet", False):
            return
        super().log_message(fmt, *args)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, status: int, message: str) -> None:
        self._send_json(status, {"ok": False, "error": message})

    def _read_json_body(self, max_bytes: int = 16 * 1024 * 1024) -> dict[str, Any]:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            raise ValidationError("Missing Content-Length header")
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise ValidationError("Invalid Content-Length header") from exc
        if length <= 0 or length > max_bytes:
            raise ValidationError(f"Request body out of bounds: {length}")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise ValidationError(f"Invalid JSON body: {exc}") from exc
        if not isinstance(data, dict):
            raise ValidationError("JSON body must be an object")
        return data

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/preview/")
            self.end_headers()
            return

        if path == "/api/health":
            self._send_json(200, {
                "ok": True,
                "mode": "studio-rw",
                "repoName": _git_repo_name(self.repo_root),
                "branch": _git_branch(self.repo_root),
                "fingerprint": _compute_repo_fingerprint(self.repo_root),
                "timestamp": int(time.time()),
            })
            return

        if path == "/api/catalog":
            catalog = build_catalog(self.repo_root)
            self._send_json(200, catalog)
            return

        if path == "/api/meta":
            self._send_json(200, read_studio_meta(self.repo_root))
            return

        if path == "/api/inbox":
            self._send_json(200, read_agent_inbox(self.repo_root))
            return

        if path == "/api/scenes":
            try:
                self._send_json(200, read_studio_scenes(self.repo_root))
            except SandboxError as exc:
                self._send_error_json(403, str(exc))
            except ValidationError as exc:
                self._send_error_json(400, str(exc))
            return

        if path.startswith("/api/emulator/"):
            try:
                from tools import emulator_bridge as emu_bridge
            except ImportError:
                import emulator_bridge as emu_bridge  # type: ignore[no-redef]
            try:
                query = urllib.parse.parse_qs(parsed.query)
                payload = emu_bridge.handle_emulator_get(self.repo_root, path, query)
                self._send_json(200, payload)
            except SandboxError as exc:
                self._send_error_json(403, str(exc))
            except ValidationError as exc:
                self._send_error_json(400, str(exc))
            except Exception as exc:
                self._send_error_json(500, f"Internal error: {exc}")
            return

        if path.startswith("/api/"):
            self._send_error_json(404, f"Unknown API endpoint: {path}")
            return

        # Static file serving within sandbox
        try:
            unquoted = urllib.parse.unquote(path)
            target = resolve_safe_read_path(self.repo_root, unquoted)
        except SandboxError as exc:
            self._send_error_json(403, str(exc))
            return

        if target.is_dir():
            target = target / "index.html"
            try:
                target = _ensure_within(target, self.repo_root)
            except SandboxError as exc:
                self._send_error_json(403, str(exc))
                return

        if not target.is_file():
            self._send_error_json(404, f"Not found: {path}")
            return

        mime, _ = mimetypes.guess_type(target.name)
        if target.suffix.lower() == ".glb":
            mime = "model/gltf-binary"
        elif target.suffix.lower() in (".js", ".mjs"):
            mime = "application/javascript; charset=utf-8"
        elif target.suffix.lower() == ".css":
            mime = "text/css; charset=utf-8"
        elif target.suffix.lower() == ".json":
            mime = "application/json; charset=utf-8"
        elif not mime:
            mime = "application/octet-stream"

        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)


    def _handle_export_glb(self, body: dict) -> None:
        """Run the Three.js -> GLB exporter (tools/glb-exporter) into preview/assets/exports."""
        if not _EXPORT_GLB_LOCK.acquire(blocking=False):
            self._send_error_json(409, "GLB export already in progress; try again later")
            return
        try:
            import shutil as _shutil
            node = _shutil.which("node")
            if not node:
                raise ValidationError("node not found on PATH; install Node.js to use Three.js export")
            exporter_dir = self.repo_root / "tools" / "glb-exporter"
            script = exporter_dir / "export_web_demo_glb.mjs"
            if not script.is_file():
                raise ValidationError(f"exporter missing: {script}")
            if not (exporter_dir / "node_modules").is_dir():
                raise ValidationError("exporter deps missing; run: cd tools/glb-exporter && npm install")
            out_dir = self.repo_root / "preview" / "assets" / "exports"
            out_dir.mkdir(parents=True, exist_ok=True)
            proc = subprocess.run(
                [node, str(script), str(out_dir)],
                cwd=str(exporter_dir), capture_output=True, text=True, timeout=180,
            )
            if proc.returncode != 0:
                raise ValidationError(f"export failed: {(proc.stderr or proc.stdout)[-500:]}")
            files = [
                {"name": f.name, "path": f"preview/assets/exports/{f.name}", "sizeKb": round(f.stat().st_size / 1024, 1)}
                for f in sorted(out_dir.glob("*.glb"))
            ]
            self._send_json(200, {"ok": True, "files": files, "log": proc.stdout.strip().splitlines()[-4:]})
        finally:
            _EXPORT_GLB_LOCK.release()

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
            if "targetPath" in body or "writePath" in body or "destinationPath" in body:
                raise SandboxError("Arbitrary targetPath override is forbidden")

            if path == "/api/meta":
                self._handle_post_meta(body)
            elif path == "/api/meta/batch":
                self._handle_post_meta_batch(body)
            elif path == "/api/collections":
                self._handle_post_collections(body)
            elif path == "/api/thumbnail":
                self._handle_post_thumbnail(body)
            elif path == "/api/organize/impact":
                self._handle_post_organize_impact(body)
            elif path == "/api/organize/apply":
                self._handle_post_organize_apply(body)
            elif path == "/api/inbox":
                self._handle_post_inbox(body)
            elif path == "/api/snapshot":
                self._handle_post_snapshot(body)
            elif path == "/api/manifest":
                self._handle_post_manifest(body)
            elif path == "/api/promote":
                self._handle_post_promote(body)
            elif path == "/api/scenes":
                self._handle_post_scenes(body)
            elif path.startswith("/api/scenes/") and path.endswith("/compile"):
                scene_id = urllib.parse.unquote(path[len("/api/scenes/") : -len("/compile")]).strip()
                self._handle_scene_compile(scene_id, body)
            elif path.startswith("/api/scenes/") and path.endswith("/publish"):
                scene_id = urllib.parse.unquote(path[len("/api/scenes/") : -len("/publish")]).strip()
                self._handle_scene_publish(scene_id, body)
            elif path.startswith("/api/scenes/") and path.endswith("/hot-push"):
                scene_id = urllib.parse.unquote(path[len("/api/scenes/") : -len("/hot-push")]).strip()
                self._handle_scene_hot_push(scene_id, body)
            elif path == "/api/export-glb":
                self._handle_export_glb(body)
            elif path.startswith("/api/emulator/"):
                try:
                    from tools import emulator_bridge as emu_bridge
                except ImportError:
                    import emulator_bridge as emu_bridge  # type: ignore[no-redef]
                payload = emu_bridge.handle_emulator_post(self.repo_root, path, body)
                self._send_json(200, payload)
            else:
                self._send_error_json(404, f"Unknown API endpoint: {path}")
        except SandboxError as exc:
            self._send_error_json(403, str(exc))
        except ValidationError as exc:
            self._send_error_json(400, str(exc))
        except PermissionError as exc:
            if type(exc) is PermissionError:
                self._send_error_json(500, f"Internal error: {exc}")
            else:
                self._send_error_json(403, str(exc))
        except Exception as exc:
            self._send_error_json(500, f"Internal error: {exc}")

    def do_PATCH(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
            if path.startswith("/api/inbox/"):
                task_id = urllib.parse.unquote(path[len("/api/inbox/"):]).strip()
                if not task_id or "/" in task_id or ".." in task_id:
                    raise SandboxError("Invalid task id")
                self._handle_patch_inbox(task_id, body)
            else:
                self._send_error_json(404, f"Unknown API endpoint: {path}")
        except SandboxError as exc:
            self._send_error_json(403, str(exc))
        except ValidationError as exc:
            self._send_error_json(400, str(exc))
        except Exception as exc:
            self._send_error_json(500, f"Internal error: {exc}")

    def _handle_post_meta(self, body: dict[str, Any]) -> None:
        asset_id = body.get("assetId")
        if not isinstance(asset_id, str) or not asset_id.strip():
            raise ValidationError("assetId is required")
        clean_id = sanitize_bundle_relative_path(asset_id)
        if not clean_id:
            raise SandboxError(f"Unsafe assetId rejected: {asset_id}")

        meta_fields = body.get("meta")
        if not isinstance(meta_fields, dict):
            raise ValidationError("meta object is required")

        target = resolve_writable_path(self.repo_root, "studio_meta")
        with _WRITE_LOCK:
            doc = read_studio_meta(self.repo_root)
            existing = doc["assets"].get(clean_id, {})
            if not isinstance(existing, dict):
                existing = {}
            allowed_keys = {
                "displayName",
                "description",
                "status",
                "styleTags",
                "sourceScript",
                "conceptRefs",
                "linkedBundleId",
                "preferredPreset",
                "aiPromptHistory",
                "notes",
                "assetType",
                "canonicalName",
                "pipelineStage",
                "sourcePipeline",
                "collections",
                "rating",
                "colorMood",
                "thumbnailUrl",
            }
            updated = dict(existing)
            for k, v in meta_fields.items():
                if k in allowed_keys:
                    updated[k] = v
            updated["updatedAt"] = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
            doc["assets"][clean_id] = updated
            _atomic_write_json(target, doc)

        self._send_json(200, {"ok": True, "assetId": clean_id, "meta": updated})

    def _handle_post_inbox(self, body: dict[str, Any]) -> None:
        prompt = str(body.get("prompt") or "").strip()
        if not prompt:
            raise ValidationError("prompt is required")
        target_asset_id = str(body.get("targetAssetId") or "").strip()
        if target_asset_id and not sanitize_bundle_relative_path(target_asset_id):
            raise SandboxError(f"Unsafe targetAssetId: {target_asset_id}")

        target = resolve_writable_path(self.repo_root, "agent_inbox")
        now = dt.datetime.now(dt.timezone.utc).astimezone()
        with _WRITE_LOCK:
            doc = read_agent_inbox(self.repo_root)
            seq = len(doc["tasks"]) + 1
            task_id = f"task-{now.strftime('%Y%m%d')}-{seq:03d}"
            task = {
                "id": task_id,
                "status": "pending",
                "createdAt": now.isoformat(timespec="seconds"),
                "targetAssetId": target_asset_id,
                "targetKind": str(body.get("targetKind") or "script_edit"),
                "sourceScript": str(body.get("sourceScript") or ""),
                "linkedBundleId": str(body.get("linkedBundleId") or ""),
                "selection": body.get("selection") if isinstance(body.get("selection"), dict) else None,
                "snapshotPath": str(body.get("snapshotPath") or ""),
                "prompt": prompt,
                "resolutionNote": "",
            }
            doc["tasks"].insert(0, task)
            _atomic_write_json(target, doc)

        self._send_json(200, {"ok": True, "task": task})

    def _handle_patch_inbox(self, task_id: str, body: dict[str, Any]) -> None:
        target = resolve_writable_path(self.repo_root, "agent_inbox")
        with _WRITE_LOCK:
            doc = read_agent_inbox(self.repo_root)
            found = None
            for task in doc["tasks"]:
                if task.get("id") == task_id:
                    found = task
                    break
            if found is None:
                self._send_error_json(404, f"Task not found: {task_id}")
                return
            if "status" in body:
                st = str(body["status"]).strip()
                if st not in ALLOWED_TASK_STATUSES:
                    raise ValidationError(f"Invalid task status: {st}")
                found["status"] = st
            if "resolutionNote" in body:
                found["resolutionNote"] = str(body["resolutionNote"])
            if "prompt" in body and str(body["prompt"]).strip():
                found["prompt"] = str(body["prompt"]).strip()
            found["updatedAt"] = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
            _atomic_write_json(target, doc)
        self._send_json(200, {"ok": True, "task": found})

    def _handle_post_snapshot(self, body: dict[str, Any]) -> None:
        raw_b64 = str(body.get("imageBase64") or "").strip()
        if not raw_b64:
            raise ValidationError("imageBase64 is required")
        if raw_b64.startswith("data:image/png;base64,"):
            raw_b64 = raw_b64[len("data:image/png;base64,"):]
        elif raw_b64.startswith("data:"):
            raise ValidationError("Only image/png data URLs are supported")

        try:
            png_bytes = base64.b64decode(raw_b64, validate=True)
        except Exception as exc:
            raise ValidationError(f"Invalid base64 image: {exc}") from exc

        if not png_bytes.startswith(PNG_MAGIC):
            raise ValidationError("Decoded snapshot is not a valid PNG")

        raw_slug = str(body.get("assetId") or "viewport")
        slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", Path(raw_slug).stem).strip("._-") or "viewport"
        ts = int(time.time())
        filename = f"studio-{slug[:48]}-{ts}.png"
        target = resolve_writable_path(self.repo_root, "snapshot", filename=filename)
        with _WRITE_LOCK:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(png_bytes)

        rel_path = target.relative_to(_repo_real(self.repo_root)).as_posix()
        self._send_json(200, {"ok": True, "path": rel_path, "webUrl": f"../{rel_path}", "sizeBytes": len(png_bytes)})

    def _handle_post_manifest(self, body: dict[str, Any]) -> None:
        raw_bid = body.get("bundleDir") or body.get("bundleId")
        if not isinstance(raw_bid, str):
            raise ValidationError("bundleDir or bundleId is required")
        clean_manifest, warnings = validate_manifest_payload(body.get("manifest"), bundle_id_hint=raw_bid)
        target = resolve_writable_path(self.repo_root, "artifact_manifest", bundle_id=raw_bid)
        with _WRITE_LOCK:
            _atomic_write_json(target, clean_manifest)
        rel_path = target.relative_to(_repo_real(self.repo_root)).as_posix()
        self._send_json(200, {
            "ok": True,
            "path": rel_path,
            "manifest": clean_manifest,
            "warnings": warnings,
        })

    def _handle_post_promote(self, body: dict[str, Any]) -> None:
        raw_src = str(body.get("sourcePath") or "").strip()
        if not raw_src:
            raise ValidationError("sourcePath is required")
        src_path = resolve_safe_read_path(self.repo_root, raw_src)
        if not src_path.is_file() or src_path.suffix.lower() != ".glb":
            raise ValidationError(f"Source GLB not found: {raw_src}")
        # Verify GLB magic before copying
        parse_glb_header(src_path)

        target_name = str(body.get("targetName") or src_path.name).strip()
        target = resolve_writable_path(self.repo_root, "app_model", filename=target_name)
        with _WRITE_LOCK:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, target)

        rel_path = target.relative_to(_repo_real(self.repo_root)).as_posix()
        self._send_json(200, {
            "ok": True,
            "path": rel_path,
            "assetId": f"models/{target.name}",
        })

    def _handle_post_scenes(self, body: dict[str, Any]) -> None:
        clean_doc = validate_scenes_payload(body)
        target = resolve_writable_path(self.repo_root, "studio_scenes")
        with _WRITE_LOCK:
            _atomic_write_json(target, clean_doc)
        rel_path = target.relative_to(_repo_real(self.repo_root)).as_posix()
        self._send_json(200, {"ok": True, "path": rel_path, "scenesDoc": clean_doc})

    def _scene_compile_context(self, scene_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
        if not SAFE_SCENE_ID_RE.match(scene_id):
            raise SandboxError(f"Unsafe scene id rejected: {scene_id}")
        scenes_doc = read_studio_scenes(self.repo_root)
        scene = None
        for sc in scenes_doc.get("scenes") or []:
            if isinstance(sc, dict) and str(sc.get("id")) == scene_id:
                scene = sc
                break
        if scene is None:
            raise ValidationError(f"Unknown scene id: {scene_id}")
        catalog = build_catalog(self.repo_root)
        try:
            from tools import scene_to_bundle as stb
        except ImportError:
            import scene_to_bundle as stb  # type: ignore[no-redef]
        compiled = stb.compile_scene_to_bundle(scene, catalog=catalog)
        return scene, compiled

    def _handle_scene_compile(self, scene_id: str, body: dict[str, Any]) -> None:
        _ = body
        _scene, compiled = self._scene_compile_context(scene_id)
        manifest, compile_warnings = validate_manifest_payload(
            compiled["manifest"],
            bundle_id_hint=compiled["bundleId"],
        )
        self._send_json(200, {
            "ok": True,
            "sceneId": scene_id,
            "bundleId": compiled["bundleId"],
            "manifest": manifest,
            "assetPlan": compiled["assetPlan"],
            "warnings": compiled["warnings"] + compile_warnings,
            "sceneType": compiled["sceneType"],
        })

    def _handle_scene_publish(self, scene_id: str, body: dict[str, Any]) -> None:
        _ = body
        try:
            from tools import scene_to_bundle as stb
        except ImportError:
            import scene_to_bundle as stb  # type: ignore[no-redef]
        _scene, compiled = self._scene_compile_context(scene_id)
        bundle_id = sanitize_bundle_id(compiled["bundleId"])
        if not bundle_id:
            raise ValidationError(f"Invalid bundleId from scene: {compiled['bundleId']}")
        repo_real = _repo_real(self.repo_root)
        promoted: list[str] = []
        missing: list[str] = []
        resolved = stb.resolve_local_asset_paths(repo_real, compiled["assetPlan"])
        for rel, src in resolved.items():
            if rel.startswith("models/"):
                parse_glb_header(src)
                target = resolve_writable_path(self.repo_root, "app_model", filename=Path(rel).name)
                if not target.is_file() or target.stat().st_size != src.stat().st_size:
                    with _WRITE_LOCK:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src, target)
                    promoted.append(rel)
        for rel in compiled["assetPlan"]:
            if rel not in resolved:
                missing.append(rel)
        if missing:
            raise ValidationError(f"missing assets for publish: {', '.join(missing)}")
        manifest, manifest_warnings = validate_manifest_payload(
            compiled["manifest"],
            bundle_id_hint=bundle_id,
        )
        try:
            from tools import emulator_bridge as emu_bridge
        except ImportError:
            import emulator_bridge as emu_bridge  # type: ignore[no-redef]
        for rel in emu_bridge._collect_paths_from_manifest(manifest):
            if rel == "manifest.json":
                continue
            asset_path = find_app_asset(repo_real, rel)
            if asset_path is None:
                raise ValidationError(f"published asset missing on disk: {rel}")
        m_target = resolve_writable_path(self.repo_root, "artifact_manifest", bundle_id=bundle_id)
        with _WRITE_LOCK:
            _atomic_write_json(m_target, manifest)
        rel_path = m_target.relative_to(repo_real).as_posix()
        self._send_json(200, {
            "ok": True,
            "sceneId": scene_id,
            "bundleId": bundle_id,
            "path": rel_path,
            "manifest": manifest,
            "promoted": promoted,
            "warnings": compiled["warnings"] + manifest_warnings,
        })

    def _handle_scene_hot_push(self, scene_id: str, body: dict[str, Any]) -> None:
        try:
            from tools import scene_to_bundle as stb
        except ImportError:
            import scene_to_bundle as stb  # type: ignore[no-redef]
        try:
            from tools import emulator_bridge as emu_bridge
        except ImportError:
            import emulator_bridge as emu_bridge  # type: ignore[no-redef]
        device = body.get("device") or body.get("deviceSerial") or body.get("serial")
        if not isinstance(device, str):
            raise ValidationError("device is required")
        _scene, compiled = self._scene_compile_context(scene_id)
        bundle_id = compiled["bundleId"]
        manifest, _ = validate_manifest_payload(compiled["manifest"], bundle_id_hint=bundle_id)
        repo_real = _repo_real(self.repo_root)
        asset_path_map = stb.resolve_local_asset_paths(repo_real, compiled["assetPlan"])
        auto_capture = bool(body.get("autoCapture", True))
        result = emu_bridge.emulator_hot_push(
            repo_real,
            device,
            bundle_id,
            manifest,
            auto_capture=auto_capture,
            asset_path_map={k: str(v) for k, v in asset_path_map.items()},
        )
        self._send_json(200, {
            "ok": result.get("ok", False),
            "sceneId": scene_id,
            "bundleId": bundle_id,
            "manifest": manifest,
            "warnings": compiled["warnings"],
            "hotPush": result,
        })

    def _handle_post_collections(self, body: dict[str, Any]) -> None:
        raw_collections = body.get("collections")
        if not isinstance(raw_collections, list):
            raise ValidationError("collections list is required")
        cleaned: list[dict[str, str]] = []
        seen_ids: set[str] = set()
        for col in raw_collections:
            if not isinstance(col, dict):
                raise ValidationError("each collection must be an object")
            cid = str(col.get("id", "")).strip()
            if not cid or not re.match(r"^[A-Za-z0-9_-]{1,48}$", cid):
                raise ValidationError(f"Invalid collection id: {cid}")
            if cid in seen_ids:
                continue
            seen_ids.add(cid)
            name = str(col.get("name", cid)).strip()[:80] or cid
            color = str(col.get("color", "#4cc9f0")).strip()
            if not HEX_COLOR_RE.match(color):
                color = "#4cc9f0"
            desc = str(col.get("description", "")).strip()[:240]
            cleaned.append({"id": cid, "name": name, "color": color, "description": desc})

        target = resolve_writable_path(self.repo_root, "studio_meta")
        with _WRITE_LOCK:
            doc = read_studio_meta(self.repo_root)
            doc["schemaVersion"] = 2
            doc["collections"] = cleaned
            # Remove deleted collection IDs from assets
            for asset_meta in doc["assets"].values():
                if isinstance(asset_meta, dict) and isinstance(asset_meta.get("collections"), list):
                    asset_meta["collections"] = [c for c in asset_meta["collections"] if c in seen_ids]
            _atomic_write_json(target, doc)

        self._send_json(200, {"ok": True, "collections": cleaned})

    def _handle_post_meta_batch(self, body: dict[str, Any]) -> None:
        asset_ids = body.get("assetIds")
        if not isinstance(asset_ids, list) or not asset_ids:
            raise ValidationError("assetIds non-empty list is required")
        patch = body.get("patch")
        if not isinstance(patch, dict):
            raise ValidationError("patch object is required")

        clean_ids: list[str] = []
        for aid in asset_ids:
            if not isinstance(aid, str) or not aid.strip():
                raise ValidationError("Invalid assetId in assetIds")
            cid = sanitize_bundle_relative_path(aid)
            if not cid:
                raise SandboxError(f"Unsafe assetId rejected: {aid}")
            clean_ids.append(cid)

        target = resolve_writable_path(self.repo_root, "studio_meta")
        with _WRITE_LOCK:
            doc = read_studio_meta(self.repo_root)
            doc["schemaVersion"] = 2
            for cid in clean_ids:
                entry = doc["assets"].get(cid, {})
                if not isinstance(entry, dict):
                    entry = {}
                for scalar_key in ("assetType", "pipelineStage", "sourcePipeline", "colorMood"):
                    if scalar_key in patch and patch[scalar_key] is not None:
                        entry[scalar_key] = patch[scalar_key]
                if "rating" in patch and patch["rating"] is not None:
                    try:
                        entry["rating"] = max(0, min(5, int(patch["rating"])))
                    except (TypeError, ValueError):
                        pass
                if isinstance(patch.get("addTags"), list):
                    tags = list(entry.get("styleTags") or [])
                    for t in patch["addTags"]:
                        if isinstance(t, str) and t.strip() and t.strip() not in tags:
                            tags.append(t.strip())
                    entry["styleTags"] = tags
                if isinstance(patch.get("removeTags"), list):
                    rem = set(str(t) for t in patch["removeTags"])
                    entry["styleTags"] = [t for t in (entry.get("styleTags") or []) if t not in rem]
                if isinstance(patch.get("addCollections"), list):
                    cols = list(entry.get("collections") or [])
                    for c in patch["addCollections"]:
                        if isinstance(c, str) and c.strip() and c.strip() not in cols:
                            cols.append(c.strip())
                    entry["collections"] = cols
                if isinstance(patch.get("removeCollections"), list):
                    rem_c = set(str(c) for c in patch["removeCollections"])
                    entry["collections"] = [c for c in (entry.get("collections") or []) if c not in rem_c]
                doc["assets"][cid] = entry
            _atomic_write_json(target, doc)

        self._send_json(200, {"ok": True, "updatedCount": len(clean_ids)})

    def _handle_post_thumbnail(self, body: dict[str, Any]) -> None:
        asset_id = body.get("assetId")
        image_b64 = body.get("imageBase64")
        if not isinstance(asset_id, str) or not asset_id.strip():
            raise ValidationError("assetId is required")
        clean_id = sanitize_bundle_relative_path(asset_id)
        if not clean_id:
            raise SandboxError(f"Unsafe assetId rejected: {asset_id}")
        if not isinstance(image_b64, str) or not image_b64.strip():
            raise ValidationError("imageBase64 is required")

        if "," in image_b64 and image_b64.startswith("data:"):
            image_b64 = image_b64.split(",", 1)[1]
        try:
            raw_bytes = base64.b64decode(image_b64, validate=True)
        except Exception as exc:
            raise ValidationError(f"Invalid base64 image: {exc}") from exc
        if len(raw_bytes) > 2 * 1024 * 1024:
            raise ValidationError("Thumbnail exceeds 2 MB limit")
        if not raw_bytes.startswith(PNG_MAGIC):
            raise ValidationError("Thumbnail must be a valid PNG")

        filename = thumbnail_filename_for_asset(clean_id)
        target = resolve_writable_path(self.repo_root, "thumbnail", filename=filename)
        meta_target = resolve_writable_path(self.repo_root, "studio_meta")
        thumb_url = f"./thumbnails/{filename}"

        with _WRITE_LOCK:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = target.with_suffix(".png.tmp")
            tmp_path.write_bytes(raw_bytes)
            tmp_path.replace(target)

            doc = read_studio_meta(self.repo_root)
            doc["schemaVersion"] = 2
            entry = doc["assets"].get(clean_id, {})
            if not isinstance(entry, dict):
                entry = {}
            entry["thumbnailUrl"] = thumb_url
            doc["assets"][clean_id] = entry
            _atomic_write_json(meta_target, doc)

        self._send_json(
            200,
            {
                "ok": True,
                "thumbnailUrl": thumb_url,
                "assetId": clean_id,
                "fingerprint": _compute_repo_fingerprint(self.repo_root),
            },
        )

    def _compute_organize_impact_item(self, item: dict[str, Any]) -> dict[str, Any]:
        asset_id = str(item.get("assetId", "")).strip()
        target_name = str(item.get("targetFilename", "")).strip()
        target_type = str(item.get("assetType", "")).strip() or "hero_prop"
        if not asset_id:
            raise ValidationError("assetId is required")
        clean_id = sanitize_bundle_relative_path(asset_id)
        if not clean_id:
            raise SandboxError(f"Unsafe assetId rejected: {asset_id}")
        if not target_name or not SAFE_GLB_NAME_RE.match(target_name):
            raise SandboxError(f"Invalid targetFilename: {target_name}")

        spec = asset_taxonomy.ASSET_TYPE_SPECS.get(target_type, asset_taxonomy.ASSET_TYPE_SPECS["hero_prop"])
        target_dir_rel = spec["targetDir"]
        if not target_dir_rel.startswith("preview/assets/"):
            target_dir_rel = "preview/assets/props"
        sub_rel = target_dir_rel[len("preview/assets/"):]
        proposed_rel_under_assets = f"{sub_rel}/{target_name}" if sub_rel else target_name
        proposed_repo_path = f"preview/assets/{proposed_rel_under_assets}"
        proposed_asset_id = f"preview/assets/{proposed_rel_under_assets}"

        refs = asset_taxonomy.scan_asset_references(self.repo_root, clean_id, Path(clean_id).name)
        can_apply = (not refs["kotlinLocked"]) and clean_id.startswith("preview/assets/")
        return {
            "assetId": clean_id,
            "targetFilename": target_name,
            "assetType": target_type,
            "proposedRepoPath": proposed_repo_path,
            "proposedAssetId": proposed_asset_id,
            "proposedWebUrl": f"./assets/{proposed_rel_under_assets}",
            "kotlinLocked": refs["kotlinLocked"],
            "kotlinRefs": refs["kotlinRefs"],
            "manifestRefs": refs["manifestRefs"],
            "sceneRefs": refs["sceneRefs"],
            "scriptRefs": refs["scriptRefs"],
            "canApplyDiskMove": can_apply,
        }

    def _handle_post_organize_impact(self, body: dict[str, Any]) -> None:
        items = body.get("items")
        if not isinstance(items, list) or not items:
            raise ValidationError("items list is required")
        results = [self._compute_organize_impact_item(it) for it in items if isinstance(it, dict)]
        self._send_json(200, {"ok": True, "impacts": results})

    def _handle_post_organize_apply(self, body: dict[str, Any]) -> None:
        items = body.get("items")
        if not isinstance(items, list) or not items:
            raise ValidationError("items list is required")

        impacts = [self._compute_organize_impact_item(it) for it in items if isinstance(it, dict)]
        locked = [imp for imp in impacts if imp["kotlinLocked"]]
        if locked:
            self._send_json(409, {
                "error": "Asset is referenced in Kotlin source/tests and cannot be renamed on disk",
                "locked": locked,
            })
            return

        repo_real = _repo_real(self.repo_root)
        meta_target = resolve_writable_path(self.repo_root, "studio_meta")
        scenes_target = resolve_writable_path(self.repo_root, "studio_scenes")
        applied: list[dict[str, str]] = []

        with _WRITE_LOCK:
            meta_doc = read_studio_meta(self.repo_root)
            meta_doc["schemaVersion"] = 2
            scenes_doc = read_studio_scenes(self.repo_root)
            scenes_changed = False

            for imp in impacts:
                old_id = imp["assetId"]
                if not old_id.startswith("preview/assets/"):
                    raise SandboxError(f"Only preview/assets/ files can be moved/renamed: {old_id}")
                src_path = resolve_safe_read_path(self.repo_root, old_id)
                if not src_path.is_file():
                    raise ValidationError(f"Source asset not found: {old_id}")

                rel_under_assets = imp["proposedRepoPath"][len("preview/assets/"):]
                dst_path = resolve_writable_path(self.repo_root, "preview_glb", filename=rel_under_assets)
                dst_path.parent.mkdir(parents=True, exist_ok=True)
                if src_path != dst_path:
                    shutil.move(str(src_path), str(dst_path))

                new_id = imp["proposedAssetId"]
                old_meta = meta_doc["assets"].pop(old_id, {})
                if not isinstance(old_meta, dict):
                    old_meta = {}
                old_meta["assetType"] = imp["assetType"]
                old_meta["canonicalName"] = imp["targetFilename"]
                meta_doc["assets"][new_id] = old_meta

                # Sync studio-scenes.json references
                for scene in scenes_doc.get("scenes", []):
                    for placement in scene.get("items", []) + scene.get("placements", []):
                        if placement.get("assetId") == old_id:
                            placement["assetId"] = new_id
                            scenes_changed = True
                        if placement.get("modelPath") == old_id:
                            placement["modelPath"] = new_id
                            scenes_changed = True

                # Sync manifest.json references safely via JSON parse + validation + atomic write
                old_name = Path(old_id).name
                new_name = Path(new_id).name

                def _rewrite_refs(obj: Any) -> Any:
                    if isinstance(obj, str):
                        if obj == old_id:
                            return new_id
                        if obj == old_name:
                            return new_name
                        return obj
                    if isinstance(obj, list):
                        return [_rewrite_refs(x) for x in obj]
                    if isinstance(obj, dict):
                        return {k: _rewrite_refs(v) for k, v in obj.items()}
                    return obj

                for mref in imp["manifestRefs"]:
                    bid = mref.get("bundleId")
                    if bid:
                        m_target = resolve_writable_path(self.repo_root, "artifact_manifest", bundle_id=bid)
                        if m_target.is_file():
                            m_data = json.loads(m_target.read_text(encoding="utf-8"))
                            updated_m = _rewrite_refs(m_data)
                            if isinstance(updated_m, dict) and "behaviors" in updated_m:
                                updated_m, _ = validate_manifest_payload(updated_m, bundle_id_hint=bid)
                            _atomic_write_json(m_target, updated_m)

                applied.append({"from": old_id, "to": new_id, "repoPath": dst_path.relative_to(repo_real).as_posix()})

            _atomic_write_json(meta_target, meta_doc)
            if scenes_changed:
                _atomic_write_json(scenes_target, scenes_doc)

        self._send_json(200, {"ok": True, "applied": applied})


class StudioHTTPServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], repo_root: Path, quiet: bool = False) -> None:
        self.repo_root = _repo_real(repo_root)
        self.quiet = quiet
        super().__init__(server_address, StudioRequestHandler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ObjectionXR Asset Studio local server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (loopback only, default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="Bind port (default 8080)")
    parser.add_argument("--repo-root", default=None, help="Repository root path")
    parser.add_argument("--export-catalog", action="store_true", help="Export preview/catalog.json and exit")
    parser.add_argument("--verify-bundles", action="store_true", help="Validate all artifact bundles and exit")
    parser.add_argument("--quiet", action="store_true", help="Suppress HTTP access logs")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root) if args.repo_root else Path(__file__).resolve().parent.parent

    if args.verify_bundles:
        ok, errors, warnings = verify_repo_bundles(repo_root)
        for w in warnings:
            print(f"[WARN] {w}", file=sys.stderr)
        for err in errors:
            print(f"[ERROR] {err}", file=sys.stderr)
        bundle_names: set[str] = set()
        for assets_root in app_asset_roots(repo_root):
            artifacts_dir = assets_root / "artifacts"
            if artifacts_dir.is_dir():
                bundle_names.update(p.parent.name for p in artifacts_dir.glob("*/manifest.json"))
        bundle_count = len(bundle_names)
        if ok:
            print(f"Verified {bundle_count} bundles: 0 errors, {len(warnings)} warnings")
            return 0
        print(f"Bundle verification failed across {bundle_count} bundles: {len(errors)} errors", file=sys.stderr)
        return 1

    if args.export_catalog:
        out = export_catalog(repo_root)
        print(f"Exported catalog to {out}")
        return 0

    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"Refusing non-loopback host '{args.host}'; bind 127.0.0.1 only.", file=sys.stderr)
        return 2

    server = StudioHTTPServer((args.host, args.port), repo_root=repo_root, quiet=args.quiet)
    print(f"ObjectionXR Studio running at http://{args.host}:{args.port}/preview/ (root: {server.repo_root})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down ObjectionXR Studio server...")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
