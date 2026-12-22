#!/usr/bin/env python3
"""
Blender Python 批量后处理脚本：生态系列 6 场景 AI-3D .glb -> 标准化 PICO 原生 KHR_materials_unlit 资产包

用法示例（在 Blender 3.6 / 4.x / 5.x 中执行）：
  blender --background --python tools/blender/process_eco_series_glb.py --
  blender --background --python tools/blender/process_eco_series_glb.py -- --only 01 --add-outline --export-sketch

说明：
- 仅读取 tools/assets_raw/eco_series/*_raw.glb，输出至 preview/assets/eco_series/。
- 严禁修改 app/ 目录及现有已上线 .glb。
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import bpy  # type: ignore
    import bmesh  # type: ignore
    from mathutils import Euler, Matrix, Vector  # type: ignore
except ImportError:
    bpy = None  # type: ignore
    bmesh = None  # type: ignore
    Euler = Matrix = Vector = None  # type: ignore

try:
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
except ImportError:
    Image = ImageEnhance = ImageFilter = ImageOps = None  # type: ignore


REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "tools" / "assets_raw" / "eco_series"
OUT_DIR = REPO_ROOT / "preview" / "assets" / "eco_series"

TARGET_MAX_SPAN_M = 0.280
MERGE_DISTANCE_M = 0.0005
MIN_SUBPART_VOLUME_RATIO = 0.008
OUTLINE_THICKNESS_M = 0.0016
OUTLINE_COLOR_HEX = "#1C254A"
SKETCH_BG_HEX = "#FAF7EE"
JPEG_QUALITY = 88
SATURATION_BOOST = 1.08
BRIGHTNESS_BOOST = 1.05

# 按场景序号微调 AI 图生 3D 正面朝向偏差（绕 glTF +Y 轴旋转角度，使主立面朝向 +Z）
YAW_DEG_BY_ID: Dict[str, float] = {
    "01": 0.0,
    "02": 0.0,
    "03": 0.0,
    "04": 0.0,
    "05": 0.0,
    "06": 0.0,
}

SCENE_SPECS: List[Dict[str, Any]] = [
    {
        "id": "01",
        "key": "polar_glacier",
        "label": "01 · 极地冰川",
        "raw_name": "01_polar_glacier_raw.glb",
        "out_name": "01_polar_glacier.glb",
        "max_tris": 30_000,
        "tex_size": 2048,
        "fx_nodes": ["fx_aurora", "fx_lighthouse_halo", "fx_sparkles"],
    },
    {
        "id": "02",
        "key": "rainforest_canopy",
        "label": "02 · 热带雨林",
        "raw_name": "02_rainforest_canopy_raw.glb",
        "out_name": "02_rainforest_canopy.glb",
        "max_tris": 25_000,
        "tex_size": 1024,
        "fx_nodes": ["fx_fireflies", "fx_sparkles"],
    },
    {
        "id": "03",
        "key": "savanna_oasis",
        "label": "03 · 非洲草原",
        "raw_name": "03_savanna_oasis_raw.glb",
        "out_name": "03_savanna_oasis.glb",
        "max_tris": 25_000,
        "tex_size": 1024,
        "fx_nodes": ["fx_sparkles"],
    },
    {
        "id": "04",
        "key": "snow_mountain",
        "label": "04 · 高寒雪山",
        "raw_name": "04_snow_mountain_raw.glb",
        "out_name": "04_snow_mountain.glb",
        "max_tris": 25_000,
        "tex_size": 1024,
        "fx_nodes": ["fx_sparkles"],
    },
    {
        "id": "05",
        "key": "valley_wetland",
        "label": "05 · 溪谷湿地",
        "raw_name": "05_valley_wetland_raw.glb",
        "out_name": "05_valley_wetland.glb",
        "max_tris": 25_000,
        "tex_size": 1024,
        "fx_nodes": ["fx_fireflies", "fx_sparkles"],
    },
    {
        "id": "06",
        "key": "coral_bay",
        "label": "06 · 珊瑚海湾",
        "raw_name": "06_coral_bay_raw.glb",
        "out_name": "06_coral_bay.glb",
        "max_tris": 25_000,
        "tex_size": 1024,
        "fx_nodes": ["fx_sparkles"],
    },
]


def hex_to_srgb_tuple(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def hex_to_linear_rgba(hex_color: str, alpha: float = 1.0) -> Tuple[float, float, float, float]:
    r, g, b = hex_to_srgb_tuple(hex_color)
    def srgb_to_linear(c: float) -> float:
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), alpha)


def parse_cli_args(argv: List[str]) -> argparse.Namespace:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Process AI-3D eco_series raw GLBs into Storybook Unlit PICO assets")
    parser.add_argument("--only", type=str, default=None, help="Only process one scene id (e.g. 01, 02, ... 06)")
    parser.add_argument("--add-outline", action="store_true", help="Add 0.0016m #1C254A inverted-hull outline")
    parser.add_argument("--export-sketch", action="store_true", help="Export *_sketch.jpg line-art sleep texture")
    parser.add_argument("--raw-dir", type=str, default=str(RAW_DIR), help="Override raw GLB input directory")
    parser.add_argument("--out-dir", type=str, default=str(OUT_DIR), help="Override processed GLB output directory")
    return parser.parse_args(argv)


def clear_blender_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for data_block in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for item in list(data_block):
            if item.users == 0:
                data_block.remove(item)


def count_mesh_tris(obj: Any) -> int:
    if obj.type != "MESH" or not obj.data:
        return 0
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    try:
        mesh.calc_loop_triangles()
        return len(mesh.loop_triangles)
    finally:
        eval_obj.to_mesh_clear()


def world_bbox_from_mesh_objs(mesh_objs: List[Any]) -> Tuple[Vector, Vector]:
    mins = Vector((float("inf"), float("inf"), float("inf")))
    maxs = Vector((float("-inf"), float("-inf"), float("-inf")))
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for obj in mesh_objs:
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            mw = eval_obj.matrix_world
            for v in mesh.vertices:
                wp = mw @ v.co
                mins.x = min(mins.x, wp.x)
                mins.y = min(mins.y, wp.y)
                mins.z = min(mins.z, wp.z)
                maxs.x = max(maxs.x, wp.x)
                maxs.y = max(maxs.y, wp.y)
                maxs.z = max(maxs.z, wp.z)
        finally:
            eval_obj.to_mesh_clear()
    return mins, maxs


def bbox_volume(bmin: Vector, bmax: Vector) -> float:
    return max(0.0, bmax.x - bmin.x) * max(0.0, bmax.y - bmin.y) * max(0.0, bmax.z - bmin.z)


def bboxes_close_or_touch(a_min: Vector, a_max: Vector, b_min: Vector, b_max: Vector, margin: float) -> bool:
    return not (
        b_max.x < a_min.x - margin
        or b_min.x > a_max.x + margin
        or b_max.y < a_min.y - margin
        or b_min.y > a_max.y + margin
        or b_max.z < a_min.z - margin
        or b_min.z > a_max.z + margin
    )


def join_imported_meshes(objs: List[Any], name: str = "EcoDioramaMain") -> Any:
    if not objs:
        raise RuntimeError("Imported GLB contains no mesh objects")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    main_obj = bpy.context.view_layer.objects.active
    main_obj.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return main_obj


def clean_floating_fragments_bmesh(obj: Any) -> Dict[str, int]:
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=MERGE_DISTANCE_M)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    visited = set()
    islands: List[Dict[str, Any]] = []
    for start_v in bm.verts:
        if start_v.index in visited:
            continue
        stack = [start_v]
        comp_verts = []
        visited.add(start_v.index)
        while stack:
            v = stack.pop()
            comp_verts.append(v)
            for edge in v.link_edges:
                ov = edge.other_vert(v)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        if not comp_verts:
            continue
        xs = [v.co.x for v in comp_verts]
        ys = [v.co.y for v in comp_verts]
        zs = [v.co.z for v in comp_verts]
        bmin = Vector((min(xs), min(ys), min(zs)))
        bmax = Vector((max(xs), max(ys), max(zs)))
        islands.append({
            "verts": comp_verts,
            "bmin": bmin,
            "bmax": bmax,
            "vol": bbox_volume(bmin, bmax),
        })

    if not islands:
        bm.free()
        return {"total_islands": 0, "kept_islands": 0, "removed_islands": 0}

    islands.sort(key=lambda item: item["vol"], reverse=True)
    main_island = islands[0]
    main_vol = max(main_island["vol"], 1e-9)
    main_span = max(
        main_island["bmax"].x - main_island["bmin"].x,
        main_island["bmax"].y - main_island["bmin"].y,
        main_island["bmax"].z - main_island["bmin"].z,
    )
    touch_margin = max(0.015 * main_span, 0.004)

    remove_verts = []
    kept_count = 0
    for idx, isl in enumerate(islands):
        if idx == 0:
            kept_count += 1
            continue
        vol_ratio = isl["vol"] / main_vol
        is_near = bboxes_close_or_touch(
            main_island["bmin"], main_island["bmax"],
            isl["bmin"], isl["bmax"],
            touch_margin,
        )
        if vol_ratio >= MIN_SUBPART_VOLUME_RATIO and is_near:
            kept_count += 1
        else:
            remove_verts.extend(isl["verts"])

    if remove_verts:
        bmesh.ops.delete(bm, geom=remove_verts, context="VERTS")

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return {
        "total_islands": len(islands),
        "kept_islands": kept_count,
        "removed_islands": len(islands) - kept_count,
    }


def decimate_preserving_uv(obj: Any, max_tris: int) -> int:
    cur_tris = count_mesh_tris(obj)
    if cur_tris <= max_tris:
        return cur_tris
    ratio = max(0.05, min(0.98, (max_tris * 0.96) / float(cur_tris)))
    mod = obj.modifiers.new(name="EcoDecimate", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    if hasattr(mod, "use_collapse_triangulate"):
        mod.use_collapse_triangulate = True
    if hasattr(mod, "delimit"):
        try:
            mod.delimit = {"UV", "SEAM"}
        except Exception:
            try:
                mod.delimit = {"UV"}
            except Exception:
                pass
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return count_mesh_tris(obj)


def normalize_scale_pivot_and_yaw(obj: Any, yaw_deg: float) -> Tuple[float, float, float]:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    if abs(yaw_deg) > 1e-4:
        obj.rotation_euler = Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    bmin, bmax = world_bbox_from_mesh_objs([obj])
    span_x = bmax.x - bmin.x
    span_y = bmax.y - bmin.y
    max_horiz = max(span_x, span_y, 1e-6)
    scale_factor = TARGET_MAX_SPAN_M / max_horiz
    obj.scale = (scale_factor, scale_factor, scale_factor)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    bmin, bmax = world_bbox_from_mesh_objs([obj])
    cx = 0.5 * (bmin.x + bmax.x)
    cy = 0.5 * (bmin.y + bmax.y)
    min_z = bmin.z
    obj.location = (-cx, -cy, -min_z)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    final_min, final_max = world_bbox_from_mesh_objs([obj])
    return (
        final_max.x - final_min.x,
        final_max.z - final_min.z,
        final_max.y - final_min.y,
    )


def find_base_color_image(mat: Any) -> Optional[Any]:
    if not mat or not mat.use_nodes or not mat.node_tree:
        return None
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            bc_input = node.inputs.get("Base Color")
            if bc_input and bc_input.is_linked:
                src = bc_input.links[0].from_node
                if src.type == "TEX_IMAGE" and src.image is not None:
                    return src.image
        if node.type == "EMISSION":
            col_input = node.inputs.get("Color")
            if col_input and col_input.is_linked:
                src = col_input.links[0].from_node
                if src.type == "TEX_IMAGE" and src.image is not None:
                    return src.image
    for node in mat.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image is not None:
            return node.image
    return None


def process_texture_with_pil(
    bl_image: Any,
    tex_size: int,
    out_jpg_path: Path,
    sketch_jpg_path: Optional[Path] = None,
) -> Path:
    if Image is None:
        raise RuntimeError(
            "Pillow (PIL) is required for texture resize, storybook color boost, and sketch generation. "
            "Install it into Blender's Python: `<blender_python> -m pip install Pillow`."
        )
    temp_raw = out_jpg_path.with_suffix(".raw_tmp.png")
    bl_image.filepath_raw = str(temp_raw)
    bl_image.file_format = "PNG"
    bl_image.save()

    try:
        with Image.open(temp_raw) as img:
            rgb = img.convert("RGB")
            resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
            rgb = rgb.resize((tex_size, tex_size), resample)
            rgb = ImageEnhance.Color(rgb).enhance(SATURATION_BOOST)
            rgb = ImageEnhance.Brightness(rgb).enhance(BRIGHTNESS_BOOST)
            rgb.save(out_jpg_path, format="JPEG", quality=JPEG_QUALITY, optimize=True)

            if sketch_jpg_path is not None:
                gray = ImageOps.grayscale(rgb)
                edges = gray.filter(ImageFilter.FIND_EDGES)
                edges = ImageOps.autocontrast(edges, cutoff=2)
                bg_rgb = hex_to_srgb_tuple(SKETCH_BG_HEX)
                ink_rgb = hex_to_srgb_tuple(OUTLINE_COLOR_HEX)
                sketch = Image.new("RGB", rgb.size, bg_rgb)
                ink_layer = Image.new("RGB", rgb.size, ink_rgb)
                mask = edges.point(lambda p: min(255, int(p * 1.45)) if p > 28 else 0)
                sketch.paste(ink_layer, (0, 0), mask)
                sketch.save(sketch_jpg_path, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    finally:
        if temp_raw.exists():
            temp_raw.unlink()

    return out_jpg_path


def make_unlit_image_material(name: str, image_path: Path) -> Any:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = bpy.data.images.load(str(image_path), check_existing=False)
    try:
        tex_node.image.colorspace_settings.name = "sRGB"
    except Exception:
        pass
    tex_node.location = (-360, 0)

    emission = nt.nodes.new("ShaderNodeEmission")
    emission.inputs["Strength"].default_value = 1.0
    emission.location = (-80, 0)

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (180, 0)

    nt.links.new(tex_node.outputs["Color"], emission.inputs["Color"])
    nt.links.new(emission.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_unlit_color_material(name: str, hex_color: str, double_sided: bool = False, backface_cull: bool = False) -> Any:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = backface_cull
    nt = mat.node_tree
    nt.nodes.clear()

    emission = nt.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = hex_to_linear_rgba(hex_color, 1.0)
    emission.inputs["Strength"].default_value = 1.0
    emission.location = (-80, 0)

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (180, 0)
    nt.links.new(emission.outputs["Emission"], out.inputs["Surface"])
    return mat


def convert_materials_to_unlit(
    obj: Any,
    spec: Dict[str, Any],
    out_dir: Path,
    export_sketch: bool,
) -> Optional[str]:
    sketch_out: Optional[str] = None
    slots = obj.material_slots
    if not slots:
        fallback_mat = make_unlit_color_material(f"{spec['key']}_unlit_default", "#DCE8F2")
        obj.data.materials.append(fallback_mat)
        return None

    for idx, slot in enumerate(slots):
        old_mat = slot.material
        src_img = find_base_color_image(old_mat)
        if src_img is not None:
            tex_path = out_dir / f"{spec['id']}_{spec['key']}_albedo_{idx}.jpg"
            sketch_path = (
                out_dir / f"{spec['id']}_{spec['key']}_sketch.jpg"
                if (export_sketch and idx == 0)
                else None
            )
            process_texture_with_pil(src_img, spec["tex_size"], tex_path, sketch_path)
            if sketch_path is not None and sketch_path.exists():
                sketch_out = sketch_path.name
            slot.material = make_unlit_image_material(f"{spec['key']}_unlit_{idx}", tex_path)
        else:
            base_rgba = (0.86, 0.90, 0.94, 1.0)
            if old_mat and old_mat.use_nodes and old_mat.node_tree:
                for node in old_mat.node_tree.nodes:
                    if node.type == "BSDF_PRINCIPLED" and "Base Color" in node.inputs:
                        base_rgba = tuple(node.inputs["Base Color"].default_value)
                        break
            mat = bpy.data.materials.new(name=f"{spec['key']}_unlit_solid_{idx}")
            mat.use_nodes = True
            nt = mat.node_tree
            nt.nodes.clear()
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = base_rgba
            em.inputs["Strength"].default_value = 1.0
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
            slot.material = mat
    return sketch_out


def apply_inverted_hull_outline(obj: Any) -> None:
    outline_mat = make_unlit_color_material(
        "Eco_Toon_Outline", OUTLINE_COLOR_HEX, double_sided=False, backface_cull=True
    )
    outline_idx = len(obj.data.materials)
    obj.data.materials.append(outline_mat)

    mod = obj.modifiers.new(name="EcoOutlineSolidify", type="SOLIDIFY")
    mod.thickness = OUTLINE_THICKNESS_M
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = outline_idx
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def build_fx_node(name: str, dims_gltf: Tuple[float, float, float]) -> Any:
    w, h, d = dims_gltf
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()

    if name == "fx_sparkles":
        obj.data.materials.append(make_unlit_color_material(f"{name}_mat", "#FFF5C8", double_sided=True))
        offsets = [
            (w * 0.36, -d * 0.24, h * 0.85),
            (-w * 0.34, d * 0.26, h * 0.78),
            (w * 0.20, d * 0.34, h * 0.96),
            (-w * 0.28, -d * 0.28, h * 0.68),
            (0.0, 0.0, h * 1.12),
        ]
        s = 0.0055
        for cx, cy, cz in offsets:
            top = bm.verts.new((cx, cy, cz + s * 1.4))
            bot = bm.verts.new((cx, cy, cz - s * 1.4))
            l = bm.verts.new((cx - s, cy, cz))
            r = bm.verts.new((cx + s, cy, cz))
            f = bm.verts.new((cx, cy - s, cz))
            b = bm.verts.new((cx, cy + s, cz))
            for tri in [(top, l, f), (top, f, r), (top, r, b), (top, b, l), (bot, f, l), (bot, r, f), (bot, b, r), (bot, l, b)]:
                bm.faces.new(tri)

    elif name == "fx_aurora":
        obj.data.materials.append(make_unlit_color_material(f"{name}_mat", "#59D6C4", double_sided=True))
        segs = 14
        prev_pair = None
        for i in range(segs + 1):
            t = i / segs
            ang = (t - 0.5) * math.pi * 1.15
            rx = math.sin(ang) * (w * 0.42)
            ry = -math.cos(ang) * (d * 0.28) + d * 0.05
            rz_bot = h * 0.92 + 0.012 * math.sin(t * math.pi * 2.0)
            rz_top = rz_bot + 0.028 * (0.5 + 0.5 * math.sin(t * math.pi))
            v0 = bm.verts.new((rx, ry, rz_bot))
            v1 = bm.verts.new((rx, ry, rz_top))
            if prev_pair is not None:
                bm.faces.new((prev_pair[0], prev_pair[1], v1, v0))
            prev_pair = (v0, v1)

    elif name == "fx_fireflies":
        obj.data.materials.append(make_unlit_color_material(f"{name}_mat", "#FFE87A", double_sided=True))
        spots = [
            (-w * 0.30, -d * 0.18, h * 0.44),
            (w * 0.28, -d * 0.20, h * 0.50),
            (-w * 0.18, d * 0.28, h * 0.62),
            (w * 0.22, d * 0.24, h * 0.38),
            (0.02, -d * 0.32, h * 0.55),
        ]
        for sx, sy, sz in spots:
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.0028, matrix=Matrix.Translation((sx, sy, sz)))

    elif name == "fx_lighthouse_halo":
        obj.data.materials.append(make_unlit_color_material(f"{name}_mat", "#FFF2B2", double_sided=True))
        segs = 16
        r_in, r_out, z_ring = 0.016, 0.026, h * 0.88
        ring_verts = []
        for i in range(segs):
            a = (i / segs) * math.tau
            vi = bm.verts.new((math.cos(a) * r_in, math.sin(a) * r_in, z_ring))
            vo = bm.verts.new((math.cos(a) * r_out, math.sin(a) * r_out, z_ring))
            ring_verts.append((vi, vo))
        for i in range(segs):
            vi0, vo0 = ring_verts[i]
            vi1, vo1 = ring_verts[(i + 1) % segs]
            bm.faces.new((vi0, vo0, vo1, vi1))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def inspect_glb_chunk(glb_path: Path) -> Dict[str, Any]:
    raw = glb_path.read_bytes()
    if len(raw) < 20 or raw[:4] != b"glTF":
        raise RuntimeError(f"Invalid GLB header: {glb_path}")
    json_len, _chunk_type = struct.unpack_from("<II", raw, 12)
    gltf = json.loads(raw[20 : 20 + json_len].decode("utf-8"))
    acc = gltf.get("accessors", [])
    tris = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if "indices" in prim:
                tris += acc[prim["indices"]]["count"] // 3
            elif "POSITION" in prim.get("attributes", {}):
                tris += acc[prim["attributes"]["POSITION"]]["count"] // 3
    extensions_used = gltf.get("extensionsUsed", [])
    materials = gltf.get("materials", [])
    has_unlit = (
        "KHR_materials_unlit" in extensions_used
        and all("KHR_materials_unlit" in m.get("extensions", {}) for m in materials)
        if materials
        else False
    )
    return {
        "triangles": tris,
        "has_khr_materials_unlit": has_unlit,
        "extensions_used": extensions_used,
        "nodes": [n.get("name", "") for n in gltf.get("nodes", []) if n.get("name")],
        "size_bytes": len(raw),
        "size_mb": round(len(raw) / (1024 * 1024), 3),
    }


def export_gltf_scene(out_path: Path) -> None:
    kwargs: Dict[str, Any] = {
        "filepath": str(out_path),
        "export_format": "GLB",
        "export_yup": True,
        "export_apply": True,
        "export_materials": "EXPORT",
    }
    op_props = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    bpy.ops.export_scene.gltf(**{k: v for k, v in kwargs.items() if k in op_props})


def process_one_scene(
    spec: Dict[str, Any],
    raw_dir: Path,
    out_dir: Path,
    add_outline: bool,
    export_sketch: bool,
) -> Optional[Dict[str, Any]]:
    raw_path = raw_dir / spec["raw_name"]
    if not raw_path.exists():
        print(f"[skip] raw missing: {raw_path}")
        return None

    clear_blender_scene()
    bpy.ops.import_scene.gltf(filepath=str(raw_path))
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    main_obj = join_imported_meshes(mesh_objs, name=f"eco_{spec['id']}_{spec['key']}")

    cleanup_stats = clean_floating_fragments_bmesh(main_obj)
    decimated_tris = decimate_preserving_uv(main_obj, spec["max_tris"])
    yaw_deg = YAW_DEG_BY_ID.get(spec["id"], 0.0)
    w_m, h_m, d_m = normalize_scale_pivot_and_yaw(main_obj, yaw_deg)

    sketch_name = convert_materials_to_unlit(main_obj, spec, out_dir, export_sketch)
    if add_outline:
        apply_inverted_hull_outline(main_obj)

    created_fx = []
    for fx_name in spec["fx_nodes"]:
        build_fx_node(fx_name, (w_m, h_m, d_m))
        created_fx.append(fx_name)

    out_path = out_dir / spec["out_name"]
    export_gltf_scene(out_path)
    for tmp_albedo in out_dir.glob(f"{spec['id']}_{spec['key']}_albedo_*.jpg"):
        tmp_albedo.unlink()
    glb_info = inspect_glb_chunk(out_path)

    return {
        "id": spec["id"],
        "key": spec["key"],
        "label": spec["label"],
        "raw_file": spec["raw_name"],
        "file": spec["out_name"],
        "sketch_texture": sketch_name,
        "triangles": glb_info["triangles"],
        "max_tris_budget": spec["max_tris"],
        "main_island_tris": decimated_tris,
        "cleanup": cleanup_stats,
        "bounds_m": {"w": round(w_m, 4), "h": round(h_m, 4), "d": round(d_m, 4)},
        "size_mb": glb_info["size_mb"],
        "size_bytes": glb_info["size_bytes"],
        "has_khr_materials_unlit": glb_info["has_khr_materials_unlit"],
        "fx_nodes": created_fx,
        "yaw_deg": yaw_deg,
        "outline_applied": add_outline,
    }


def main() -> int:
    if bpy is None:
        print("Run inside Blender: blender --background --python tools/blender/process_eco_series_glb.py --")
        return 1

    args = parse_cli_args(sys.argv)
    raw_dir = Path(args.raw_dir)
    out_dir = Path(args.out_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    targets = [s for s in SCENE_SPECS if (args.only is None or s["id"] == args.only)]
    if not targets:
        print(f"No scene matched --only={args.only}")
        return 2

    items: List[Dict[str, Any]] = []
    for spec in targets:
        result = process_one_scene(spec, raw_dir, out_dir, args.add_outline, args.export_sketch)
        if result is not None:
            items.append(result)
            print(
                f"[ok] {result['file']}: {result['triangles']} tris, "
                f"{result['bounds_m']} m, {result['size_mb']} MB, "
                f"unlit={result['has_khr_materials_unlit']}"
            )

    manifest_path = out_dir / "eco_manifest.json"
    merged_by_id: Dict[str, Dict[str, Any]] = {}
    if args.only is not None and manifest_path.exists():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            for old_item in existing.get("items", []):
                if "id" in old_item:
                    merged_by_id[str(old_item["id"])] = old_item
        except Exception:
            pass
    for item in items:
        merged_by_id[str(item["id"])] = item
    final_items = [merged_by_id[k] for k in sorted(merged_by_id.keys())]

    manifest = {
        "series": "eco_series",
        "target_max_span_m": TARGET_MAX_SPAN_M,
        "items": final_items,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote manifest: {manifest_path} ({len(final_items)} models)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
