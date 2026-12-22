"""Merge [MeshBuilder] triangles into [ToonGlbScene] / [MeshPart] nodes."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gen_glacier_bear_lighthouse import MeshBuilder
    from toon_glb_core import MeshPart, ToonGlbScene
    from voxel_diorama_lib import VoxelGrid


def ingest_mesh_builder(part: "MeshPart", mb: "MeshBuilder", scene: "ToonGlbScene") -> None:
    for name, mat in mb.materials.items():
        if name not in scene.materials and len(mb.buckets.get(name, ([], [], []))[2]) > 0:
            scene.materials[name] = mat
    for mname, (pos, nrm, idx) in mb.buckets.items():
        if not idx:
            continue
        dpos, dnrm, duvs, didx = part._bucket(mname)  # noqa: SLF001
        base = len(dpos)
        for p, n in zip(pos, nrm):
            dpos.append(p)
            dnrm.append(n)
            duvs.append((0.0, 0.0))
        for i in idx:
            didx.append(i + base)


def ingest_voxel_grid(part: "MeshPart", grid: "VoxelGrid", scene: "ToonGlbScene") -> None:
    """Bake a voxel grid into a part mesh centered on its local pivot (for node spin/sway)."""
    import voxel_diorama_lib as vox

    voxel_mat = "VoxelUnlitBakedAO"
    if voxel_mat not in scene.materials:
        scene.define_material(voxel_mat, "#ffffff")

    pos_f, nrm_f, col_f, idx = vox.bake_and_mesh_opaque(grid)
    if not idx:
        return
    xs, ys, zs = pos_f[0::3], pos_f[1::3], pos_f[2::3]
    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    cz = (min(zs) + max(zs)) * 0.5
    recentered: list[float] = []
    for i in range(0, len(pos_f), 3):
        recentered.extend((pos_f[i] - cx, pos_f[i + 1] - cy, pos_f[i + 2] - cz))
    part.voxel_baked = (recentered, nrm_f, col_f, idx)