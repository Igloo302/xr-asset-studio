"""Studio asset path sandbox shared by scene_to_bundle and emulator_bridge.

Intentionally does not import asset_studio_server (avoids __main__ dual-module and
import cycles when loading tools as a package).
"""

from __future__ import annotations

import os
from pathlib import Path


class StudioAssetSandboxError(PermissionError):
    """Raised when a resolved asset path violates preview/assets or app/assets bounds."""


def repo_real(repo_root: Path) -> Path:
    return Path(os.path.realpath(repo_root))


def _allowed_asset_roots(repo_real_path: Path) -> tuple[Path, ...]:
    return (
        repo_real_path / "preview" / "assets",
        repo_real_path / "app" / "src" / "main" / "assets",
    )


def _align_private_var(path_str: str) -> str:
    if path_str.startswith("/var/"):
        return "/private" + path_str
    return path_str


def _logical_rel_parts(repo_root: Path, candidate: Path) -> tuple[Path, tuple[str, ...]]:
    """Relative path segments without resolving symlink components in the candidate."""
    root = repo_real(repo_root)
    root_str = _align_private_var(os.path.normpath(str(root)))
    cand_str = (
        _align_private_var(os.path.normpath(str(candidate)))
        if candidate.is_absolute()
        else os.path.normpath(os.path.join(root_str, str(candidate)))
    )
    try:
        rel = os.path.relpath(cand_str, root_str)
    except ValueError as exc:
        raise StudioAssetSandboxError(f"Asset path escapes sandbox: {candidate}") from exc
    if rel.startswith(".."):
        raise StudioAssetSandboxError(f"Asset path escapes sandbox: {candidate}")
    parts = tuple(p for p in rel.replace("\\", "/").split("/") if p and p != ".")
    return Path(root_str), parts


def reject_symlink_components_before_resolve(repo_root: Path, candidate: Path) -> None:
    """Reject symlink components on the unresolved path from repo root to candidate."""
    root, rel_parts = _logical_rel_parts(repo_root, candidate)
    cur = root
    for part in rel_parts:
        cur = cur / part
        if cur.is_symlink():
            raise StudioAssetSandboxError(f"Symlink component rejected: {cur}")


def sandbox_studio_asset_file(repo_root: Path, candidate: Path) -> Path:
    cand_path = Path(candidate)
    reject_symlink_components_before_resolve(repo_root, cand_path)
    cand_real = Path(os.path.realpath(cand_path))
    if not cand_real.is_file():
        raise FileNotFoundError(candidate)
    root = repo_real(repo_root)
    for allowed in _allowed_asset_roots(root):
        root_real = Path(os.path.realpath(allowed))
        if not root_real.is_dir():
            continue
        try:
            cand_real.relative_to(root_real)
        except ValueError:
            continue
        return cand_real
    raise StudioAssetSandboxError(f"Asset path escapes sandbox: {candidate}")