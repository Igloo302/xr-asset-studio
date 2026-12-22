"""Fruit-TV mesh geometry recolored and styled for paper / paint / toon GLBs."""

from __future__ import annotations

import math
from typing import Dict, Tuple

from gen_glacier_bear_lighthouse import MeshBuilder, Vec3
from mesh_builder_bridge import ingest_mesh_builder
from nature_fruit_tv_lib import BIOME_BUILDERS, stamp_fruit_tv_piece

if True:
    from toon_glb_core import MeshPart, ToonGlbScene

STYLE_BIOME_COLORS: Dict[str, Dict[str, Tuple[str, str, str, str]]] = {
    "paper": {
        "grassland": ("#f4e2c4", "#7dba4a", "#e7c15a", "#f7fbff"),
        "rainforest": ("#f4e2c4", "#1f8a4c", "#d24a6a", "#8fd18a"),
        "alpine": ("#f4e2c4", "#f7fbff", "#6aaed6", "#2f6d4f"),
        "glacier": ("#f4e2c4", "#d7f4ff", "#3d7ea6", "#f28b3a"),
    },
    "paint": {
        "grassland": ("#ffe7c2", "#b6e36a", "#f2c14e", "#fffaf0"),
        "rainforest": ("#ffe7c2", "#2f9e57", "#ef6b8a", "#c6f08a"),
        "alpine": ("#ffe7c2", "#f4fbff", "#7eb6e0", "#3f8f68"),
        "glacier": ("#ffe7c2", "#bfefff", "#4c93c4", "#ffb15e"),
    },
    "toon": {
        "grassland": ("#fff6e4", "#8ee05a", "#ffd15c", "#ffffff"),
        "rainforest": ("#fff6e4", "#22a35a", "#ff5d8f", "#b6f27a"),
        "alpine": ("#fff6e4", "#ffffff", "#79c0f2", "#3d9a72"),
        "glacier": ("#fff6e4", "#e7fbff", "#3f86c8", "#ff9a3c"),
    },
}

INK = "#1c254a"


def _role_for_material(name: str) -> str:
    lo = name.lower()
    if lo.startswith("outline"):
        return "outline"
    if "tv_" in lo or lo in ("shell",):
        return "shell"
    if any(
        k in lo
        for k in (
            "cream",
            "white",
            "snow_light",
            "cloud",
            "mist",
            "penguin_white",
            "lh_cream",
            "windmill_white",
        )
    ):
        if "beast" not in lo and "cabin" not in lo and "tv" not in lo:
            return "c"
        if "cabin" in lo or "beast" in lo or "lh_cream" in lo or "windmill" in lo:
            return "shell"
    if any(k in lo for k in ("red", "yellow", "pink", "flower", "frog", "accent", "orange", "lh_red", "cabin_red")):
        return "b"
    if any(k in lo for k in ("dark", "shadow", "deep", "pine_dark", "penguin_black", "beast_dark", "ink")):
        return "b"
    return "a"


def apply_style_colors(mb: MeshBuilder, style: str, biome: str) -> None:
    shell, a, b, c = STYLE_BIOME_COLORS[style][biome]
    role_color = {
        "shell": shell,
        "a": a,
        "b": b,
        "c": c,
        "outline": INK if style == "toon" else "#2a2418" if style == "paper" else "#3d3020",
    }
    for name in list(mb.materials.keys()):
        role = _role_for_material(name)
        mb.define_material(name, role_color[role])


def _bucket_centroid(pos: list) -> Vec3:
    if not pos:
        return (0.0, 0.0, 0.0)
    sx = sy = sz = 0.0
    for p in pos:
        sx += p[0]
        sy += p[1]
        sz += p[2]
    n = float(len(pos))
    return (sx / n, sy / n, sz / n)


def _paper_layers(mb: MeshBuilder) -> None:
    new_buckets = {}
    for mname, (pos, nrm, idx) in mb.buckets.items():
        if not idx or mname.lower().startswith("outline"):
            new_buckets[mname] = (pos, nrm, idx)
            continue
        cx, cy, cz = _bucket_centroid(pos)
        thin_pos: list = []
        thin_nrm: list = []
        thin_idx: list = []
        for layer, dz in enumerate((0.0, 0.0035, 0.0070)):
            base = len(thin_pos)
            for p, n in zip(pos, nrm):
                thin_pos.append((p[0], cy + (p[1] - cy) * 0.12, p[2] + dz))
                thin_nrm.append(n)
            for i in idx:
                thin_idx.append(i + base)
        new_buckets[mname] = (thin_pos, thin_nrm, thin_idx)
    mb.buckets = new_buckets


def _paint_jitter(mb: MeshBuilder, amp: float = 0.0035) -> None:
    for mname, (pos, nrm, idx) in mb.buckets.items():
        if not idx or mname.lower().startswith("outline"):
            continue
        jittered = []
        for i, p in enumerate(pos):
            phase = (p[0] * 17.3 + p[1] * 9.1 + p[2] * 23.7) * 3.1
            jittered.append(
                (
                    p[0] + math.sin(phase) * amp,
                    p[1] + math.cos(phase * 1.3) * amp * 0.7,
                    p[2] + math.sin(phase * 0.8) * amp,
                )
            )
        mb.buckets[mname] = (jittered, nrm, idx)


def _toon_thicken_outlines(mb: MeshBuilder) -> None:
    """Slightly expand outline hull buckets for readable cartoon ink."""
    for mname, (pos, nrm, idx) in mb.buckets.items():
        if not idx or not mname.lower().startswith("outline"):
            continue
        cx, cy, cz = _bucket_centroid(pos)
        out = []
        for p in pos:
            out.append(
                (
                    cx + (p[0] - cx) * 1.08,
                    cy + (p[1] - cy) * 1.08,
                    cz + (p[2] - cz) * 1.08,
                )
            )
        mb.buckets[mname] = (out, nrm, idx)


def prepare_mb_for_style(mb: MeshBuilder, style: str) -> None:
    if style == "paper":
        _paper_layers(mb)
    elif style == "paint":
        _paint_jitter(mb)
    elif style == "toon":
        _toon_thicken_outlines(mb)


def stamp_styled_mesh(
    mb: MeshBuilder,
    style: str,
    biome: str,
    piece: str,
    *,
    kit: bool,
    scale: float,
) -> None:
    BIOME_BUILDERS[biome][0](mb)
    apply_style_colors(mb, style, biome)
    stamp_fruit_tv_piece(mb, biome, piece, kit=kit, scale=scale, layout=False)
    prepare_mb_for_style(mb, style)


def ingest_styled_part(part: MeshPart, mb: MeshBuilder, scene: ToonGlbScene) -> None:
    ingest_mesh_builder(part, mb, scene)