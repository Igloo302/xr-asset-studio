"""Unit and integration tests for tools/asset_studio_server.py (stdlib unittest)."""

from __future__ import annotations

import base64
import json
import os
import shutil
import struct
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import asset_studio_server as srv  # noqa: E402


def build_minimal_glb(
    *,
    pos_min: tuple[float, float, float] = (-0.1, 0.0, -0.1),
    pos_max: tuple[float, float, float] = (0.1, 0.2, 0.1),
    vertex_count: int = 24,
    index_count: int = 36,
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
    unlit: bool = True,
    double_sided: bool = False,
    image_mime: str = "image/png",
) -> bytes:
    """Build a minimal valid GLB 2.0 binary buffer with JSON chunk."""
    materials = [
        {
            "name": "mat_hero",
            "doubleSided": double_sided,
            "extensions": {"KHR_materials_unlit": {}} if unlit else {},
        }
    ]
    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [
            {
                "name": "hero_root",
                "mesh": 0,
                "scale": list(scale),
            }
        ],
        "meshes": [
            {
                "name": "hero_mesh",
                "primitives": [
                    {
                        "attributes": {"POSITION": 0},
                        "indices": 1,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "materials": materials,
        "images": [{"mimeType": image_mime}] if image_mime else [],
        "accessors": [
            {
                "componentType": 5126,
                "count": vertex_count,
                "type": "VEC3",
                "min": list(pos_min),
                "max": list(pos_max),
            },
            {
                "componentType": 5123,
                "count": index_count,
                "type": "SCALAR",
            },
        ],
        "extensionsUsed": ["KHR_materials_unlit"] if unlit else [],
    }
    json_bytes = json.dumps(gltf).encode("utf-8")
    pad = (-len(json_bytes)) % 4
    json_bytes += b" " * pad
    total_len = 12 + 8 + len(json_bytes)
    header = struct.pack("<III", srv.GLB_MAGIC, 2, total_len)
    chunk_hdr = struct.pack("<II", len(json_bytes), srv.GLB_CHUNK_JSON)
    return header + chunk_hdr + json_bytes


def http_json(url: str, method: str = "GET", payload: dict | None = None) -> tuple[int, dict]:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


class GlbParserTest(unittest.TestCase):
    def test_parses_geometry_aabb_unlit_and_webp_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            glb_path = Path(tmp) / "test_prop.glb"
            glb_path.write_bytes(
                build_minimal_glb(
                    pos_min=(-0.5, 0.0, -0.5),
                    pos_max=(0.5, 1.0, 0.5),
                    vertex_count=120,
                    index_count=300,
                    scale=(0.2, 0.2, 0.2),
                    unlit=True,
                    double_sided=True,
                    image_mime="image/webp",
                )
            )
            info = srv.parse_glb_header(glb_path)
            self.assertEqual(2, info["gltfVersion"])
            self.assertEqual(120, info["verticesCount"])
            self.assertEqual(100, info["trianglesCount"])
            self.assertTrue(info["hasUnlit"])
            self.assertTrue(info["hasDoubleSided"])
            self.assertTrue(info["hasWebP"])
            self.assertEqual(["hero_root"], info["nodeNames"])
            self.assertAlmostEqual(0.2, info["sizeMeters"][0], places=4)
            self.assertAlmostEqual(0.2, info["sizeMeters"][1], places=4)
            self.assertAlmostEqual(0.2, info["sizeMeters"][2], places=4)

    def test_rejects_invalid_magic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.glb"
            bad.write_bytes(b"NOT_A_GLB_FILE_12345")
            with self.assertRaises(srv.ValidationError):
                srv.parse_glb_header(bad)


class SandboxAndManifestTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="oxr_studio_test_"))
        (self.tmp_dir / "preview").mkdir(parents=True)
        (self.tmp_dir / "preview" / "index.html").write_text("<html><title>Studio</title></html>", encoding="utf-8")
        (self.tmp_dir / "preview" / "model-viewer.html").write_text("<html><title>Viewer</title></html>", encoding="utf-8")
        (self.tmp_dir / "app" / "src" / "main" / "assets" / "models").mkdir(parents=True)
        (self.tmp_dir / "app" / "src" / "main" / "assets" / "artifacts" / "demo_bundle").mkdir(parents=True)
        (self.tmp_dir / "app" / "src" / "main" / "AndroidManifest.xml").write_text("<manifest/>", encoding="utf-8")
        (self.tmp_dir / "screenshots" / "_tmp").mkdir(parents=True)

        (self.tmp_dir / "app" / "src" / "main" / "assets" / "models" / "hero.glb").write_bytes(build_minimal_glb())
        (self.tmp_dir / "app" / "src" / "main" / "assets" / "artifacts" / "demo_bundle" / "manifest.json").write_text(
            json.dumps({
                "schemaVersion": 1,
                "minEngineVersion": 1,
                "id": "bundle_demo",
                "title": "Demo Bundle",
                "subtitle": "Test",
                "accessLevel": "FREE",
                "style": "STANDALONE_MODEL",
                "primaryActions": [],
                "behaviors": [
                    {"id": "m", "type": "xr.model.glb", "enabled": True, "params": {"asset": "models/hero.glb"}}
                ],
                "triggers": [],
            }),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_scans_lab_flavor_asset_root(self) -> None:
        lab_assets = self.tmp_dir / "app" / "src" / "lab" / "assets"
        (lab_assets / "models").mkdir(parents=True)
        (lab_assets / "models" / "lab_hero.glb").write_bytes(build_minimal_glb())
        bundle_dir = lab_assets / "artifacts" / "lab_bundle"
        bundle_dir.mkdir(parents=True)
        (bundle_dir / "manifest.json").write_text(
            json.dumps({
                "schemaVersion": 1,
                "minEngineVersion": 1,
                "id": "bundle_lab",
                "title": "Lab Bundle",
                "subtitle": "Lab flavor",
                "accessLevel": "FREE",
                "style": "STANDALONE_MODEL",
                "primaryActions": [],
                "behaviors": [
                    {"id": "m", "type": "xr.model.glb", "enabled": True, "params": {"asset": "models/lab_hero.glb"}},
                    {"id": "a", "type": "xr.habitat.ambient_motion", "enabled": True, "params": {"preset": "coralcove"}},
                ],
                "triggers": [],
            }),
            encoding="utf-8",
        )

        ok, errors, warnings = srv.verify_repo_bundles(self.tmp_dir)
        self.assertTrue(ok, errors)
        self.assertEqual([], errors)

        catalog = srv.build_catalog(self.tmp_dir)
        models = {m["id"]: m for m in catalog["models"]}
        self.assertIn("models/lab_hero.glb", models)
        self.assertIn("artifacts/lab_bundle", {b["id"] for b in catalog["bundles"]})
        self.assertEqual(
            "app/src/lab/assets/models/lab_hero.glb",
            models["models/lab_hero.glb"]["repoPath"],
        )

        target = srv.resolve_writable_path(self.tmp_dir, "artifact_manifest", bundle_id="lab_bundle")
        self.assertEqual((bundle_dir / "manifest.json").resolve(), target.resolve())

    def test_flavor_bundle_reports_missing_asset(self) -> None:
        lab_assets = self.tmp_dir / "app" / "src" / "lab" / "assets"
        bundle_dir = lab_assets / "artifacts" / "lab_broken"
        bundle_dir.mkdir(parents=True)
        (bundle_dir / "manifest.json").write_text(
            json.dumps({
                "schemaVersion": 1,
                "minEngineVersion": 1,
                "id": "bundle_lab_broken",
                "title": "Broken",
                "subtitle": "Missing asset",
                "accessLevel": "FREE",
                "style": "STANDALONE_MODEL",
                "primaryActions": [],
                "behaviors": [
                    {"id": "m", "type": "xr.model.glb", "enabled": True, "params": {"asset": "models/absent.glb"}},
                ],
                "triggers": [],
            }),
            encoding="utf-8",
        )

        ok, errors, _warnings = srv.verify_repo_bundles(self.tmp_dir)
        self.assertFalse(ok)
        self.assertTrue(any("missing asset 'models/absent.glb'" in e for e in errors), errors)

    def test_blocks_traversal_and_symlink_escape(self) -> None:
        with self.assertRaises(srv.SandboxError):
            srv.resolve_safe_read_path(self.tmp_dir, "../etc/passwd")
        with self.assertRaises(srv.SandboxError):
            srv.resolve_safe_read_path(self.tmp_dir, ".git/config")
        with self.assertRaises(srv.SandboxError):
            srv.resolve_writable_path(self.tmp_dir, "artifact_manifest", bundle_id="../evil")
        with self.assertRaises(srv.SandboxError):
            srv.resolve_writable_path(self.tmp_dir, "app_model", filename="../AndroidManifest.xml")
        with self.assertRaises(srv.SandboxError):
            srv.resolve_writable_path(
                self.tmp_dir,
                "studio_meta",
                explicit_path="app/src/main/AndroidManifest.xml",
            )

        import os

        if os.name != "nt":
            outside = Path(tempfile.mkdtemp(prefix="oxr_outside_"))
            try:
                escape_link = self.tmp_dir / "preview" / "escape.glb"
                os.symlink(outside, escape_link)
                with self.assertRaises(srv.SandboxError):
                    srv.resolve_safe_read_path(self.tmp_dir, "preview/escape.glb")
            finally:
                shutil.rmtree(outside, ignore_errors=True)

    def test_scene_resolve_local_asset_paths_sandbox(self) -> None:
        from tools import scene_to_bundle as stb
        from tools.studio_asset_sandbox import StudioAssetSandboxError

        outside = Path(tempfile.mkdtemp(prefix="oxr_out_"))
        try:
            outside_glb = outside / "outside.glb"
            outside_glb.write_bytes(build_minimal_glb())
            plan = {
                "models/outside.glb": {
                    "sourceAssetId": str(outside_glb),
                    "bucket": "preview_draft",
                },
            }
            with self.assertRaises(StudioAssetSandboxError):
                stb.resolve_local_asset_paths(self.tmp_dir, plan)
        finally:
            shutil.rmtree(outside, ignore_errors=True)

    def test_scene_resolve_local_asset_paths_rejects_symlink(self) -> None:
        import os

        if os.name == "nt":
            self.skipTest("symlink rejection test is Unix-only")
        from tools import scene_to_bundle as stb
        from tools.studio_asset_sandbox import StudioAssetSandboxError

        real = self.tmp_dir / "preview" / "assets" / "real.glb"
        real.parent.mkdir(parents=True, exist_ok=True)
        real.write_bytes(build_minimal_glb())
        link = self.tmp_dir / "preview" / "assets" / "linked.glb"
        link.symlink_to(real)
        plan = {
            "models/linked.glb": {
                "sourceAssetId": "preview/assets/linked.glb",
                "bucket": "preview_draft",
            },
        }
        with self.assertRaises(StudioAssetSandboxError):
            stb.resolve_local_asset_paths(self.tmp_dir, plan)

    def test_scene_resolve_rejects_symlink_middle_directory(self) -> None:
        import os

        if os.name == "nt":
            self.skipTest("symlink rejection test is Unix-only")
        from tools import scene_to_bundle as stb
        from tools.studio_asset_sandbox import StudioAssetSandboxError

        real_dir = self.tmp_dir / "preview" / "assets" / "real_dir"
        real_dir.mkdir(parents=True, exist_ok=True)
        glb = real_dir / "inner.glb"
        glb.write_bytes(build_minimal_glb())
        link_dir = self.tmp_dir / "preview" / "assets" / "link_dir"
        link_dir.symlink_to(real_dir)
        plan = {
            "models/inner.glb": {
                "sourceAssetId": "preview/assets/link_dir/inner.glb",
                "bucket": "preview_draft",
            },
        }
        with self.assertRaises(StudioAssetSandboxError):
            stb.resolve_local_asset_paths(self.tmp_dir, plan)

    def test_tools_package_imports(self) -> None:
        from tools import asset_studio_server, emulator_bridge, scene_to_bundle

        self.assertTrue(callable(scene_to_bundle.compile_scene_to_bundle))
        self.assertTrue(callable(emulator_bridge.emulator_hot_push))
        self.assertTrue(callable(asset_studio_server.sanitize_bundle_id))

    def test_http_endpoints_and_403_protection(self) -> None:
        server = srv.StudioHTTPServer(("127.0.0.1", 0), repo_root=self.tmp_dir, quiet=True)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{port}"
        try:
            # 1. Health & catalog (works even without preview/assets or tools/gen_*.py)
            code, health = http_json(f"{base}/api/health")
            self.assertEqual(200, code)
            self.assertEqual("studio-rw", health["mode"])

            code, catalog = http_json(f"{base}/api/catalog")
            self.assertEqual(200, code)
            self.assertEqual(1, catalog["counts"]["models"])
            self.assertEqual(1, catalog["counts"]["bundles"])

            # 2. Protected path / traversal returns 403
            code, _ = http_json(
                f"{base}/api/meta",
                method="POST",
                payload={"assetId": "../AndroidManifest.xml", "meta": {"title": "evil"}},
            )
            self.assertEqual(403, code)

            code, _ = http_json(
                f"{base}/api/meta",
                method="POST",
                payload={
                    "assetId": "models/hero.glb",
                    "targetPath": "app/src/main/AndroidManifest.xml",
                    "meta": {"displayName": "x"},
                },
            )
            self.assertEqual(403, code)

            code, _ = http_json(
                f"{base}/api/manifest",
                method="POST",
                payload={"bundleDir": "../diorama/api", "manifest": {"id": "x", "title": "x"}},
            )
            self.assertEqual(403, code)

            # 3. Valid meta + inbox + snapshot + manifest
            code, meta_res = http_json(
                f"{base}/api/meta",
                method="POST",
                payload={"assetId": "models/hero.glb", "meta": {"displayName": "测试摆件", "styleTags": ["unlit"]}},
            )
            self.assertEqual(200, code)
            self.assertEqual("测试摆件", meta_res["meta"]["displayName"])

            code, inbox_res = http_json(
                f"{base}/api/inbox",
                method="POST",
                payload={"targetAssetId": "models/hero.glb", "prompt": "请调亮顶点色"},
            )
            self.assertEqual(200, code)
            task_id = inbox_res["task"]["id"]

            code, patch_res = http_json(
                f"{base}/api/inbox/{task_id}",
                method="PATCH",
                payload={"status": "done", "resolutionNote": "已调亮"},
            )
            self.assertEqual(200, code)
            self.assertEqual("done", patch_res["task"]["status"])

            # Minimal 1x1 PNG
            png_1x1 = (
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
                b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
                b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
            )
            code, snap_res = http_json(
                f"{base}/api/snapshot",
                method="POST",
                payload={
                    "assetId": "models/hero.glb",
                    "imageBase64": "data:image/png;base64," + base64.b64encode(png_1x1).decode("ascii"),
                },
            )
            self.assertEqual(200, code)
            self.assertTrue(snap_res["path"].startswith("screenshots/_tmp/studio-"))
            self.assertTrue((self.tmp_dir / snap_res["path"]).is_file())

            # Manifest save + mutual exclusion warning
            code, man_res = http_json(
                f"{base}/api/manifest",
                method="POST",
                payload={
                    "bundleDir": "demo_bundle",
                    "manifest": {
                        "schemaVersion": 1,
                        "minEngineVersion": 1,
                        "id": "bundle_demo",
                        "title": "Demo Updated",
                        "subtitle": "Updated",
                        "accessLevel": "FREE",
                        "style": "PORTAL_DIORAMA",
                        "primaryActions": [
                            {"id": "act_flip", "label": "翻转", "event": "onPrimary:act_flip", "emphasized": True}
                        ],
                        "behaviors": [
                            {"id": "hero", "type": "xr.model.glb", "enabled": True, "params": {"asset": "models/hero.glb"}},
                            {"id": "tap", "type": "xr.anim.tap_elastic", "enabled": True, "params": {}},
                            {"id": "alive", "type": "xr.anim.unlit_alive", "enabled": True, "params": {}},
                        ],
                        "triggers": [
                            {"event": "onTap", "targetBehavior": "alive", "action": "squashImpulse", "args": {}}
                        ],
                    },
                },
            )
            self.assertEqual(200, code)
            self.assertTrue(any("Mutual exclusion" in w for w in man_res["warnings"]))

            # Invalid manifest asset traversal -> 400
            code, _ = http_json(
                f"{base}/api/manifest",
                method="POST",
                payload={
                    "bundleDir": "demo_bundle",
                    "manifest": {
                        "id": "bundle_demo",
                        "title": "Bad",
                        "behaviors": [
                            {"id": "hero", "type": "xr.model.glb", "params": {"asset": "../secret.glb"}}
                        ],
                    },
                },
            )
            self.assertEqual(400, code)

            # Promote preview GLB -> app models
            (self.tmp_dir / "preview" / "assets" / "sub").mkdir(parents=True)
            (self.tmp_dir / "preview" / "assets" / "sub" / "new_ice.glb").write_bytes(build_minimal_glb())
            code, prom_res = http_json(
                f"{base}/api/promote",
                method="POST",
                payload={"sourcePath": "preview/assets/sub/new_ice.glb", "targetName": "new_ice.glb"},
            )
            self.assertEqual(200, code)
            self.assertTrue((self.tmp_dir / "app" / "src" / "main" / "assets" / "models" / "new_ice.glb").is_file())

            # Scenes GET (default) + POST + Sandbox 403 protection
            code, sc_get = http_json(f"{base}/api/scenes")
            self.assertEqual(200, code)
            self.assertEqual("scene_exhibition_hall", sc_get["activeSceneId"])
            self.assertGreaterEqual(len(sc_get["scenes"][0]["items"]), 1)

            code, sc_post = http_json(
                f"{base}/api/scenes",
                method="POST",
                payload={
                    "activeSceneId": "custom_hall",
                    "scenes": [
                        {
                            "id": "custom_hall",
                            "name": "自定义大展厅",
                            "environment": {"preset": "golden", "floorSize": 24, "roomGuide": "room_4m"},
                            "items": [
                                {
                                    "uid": "ped_1",
                                    "kind": "primitive",
                                    "primitiveType": "pedestal",
                                    "color": "#334455",
                                    "label": "展台",
                                    "position": [0, 0, 0],
                                    "rotationDeg": [0, 0, 0],
                                    "scale": [1, 1, 1],
                                },
                                {
                                    "uid": "hero_1",
                                    "kind": "model",
                                    "assetId": "models/hero.glb",
                                    "label": "主模型",
                                    "position": [0, 0.75, 0],
                                    "rotationDeg": [0, 45, 0],
                                    "scale": [0.5, 0.5, 0.5],
                                },
                            ],
                            "viewpoints": [
                                {
                                    "id": "vp_fps",
                                    "name": "第一人称入口",
                                    "mode": "fps",
                                    "position": [0, 1.65, 3.0],
                                    "target": [0, 1.0, 0],
                                    "yawDeg": 0,
                                    "pitchDeg": -10,
                                    "fov": 72,
                                    "eyeHeight": 1.65,
                                }
                            ],
                        }
                    ],
                },
            )
            self.assertEqual(200, code)
            self.assertEqual("preview/studio-scenes.json", sc_post["path"])
            self.assertTrue((self.tmp_dir / "preview" / "studio-scenes.json").is_file())

            # Traversal assetId in scenes -> 403
            code, _ = http_json(
                f"{base}/api/scenes",
                method="POST",
                payload={
                    "activeSceneId": "evil_hall",
                    "scenes": [
                        {
                            "id": "evil_hall",
                            "name": "Evil",
                            "items": [
                                {"uid": "x1", "kind": "model", "assetId": "../AndroidManifest.xml"}
                            ],
                        }
                    ],
                },
            )
            self.assertEqual(403, code)

            # Target path override in scenes -> 403
            code, _ = http_json(
                f"{base}/api/scenes",
                method="POST",
                payload={
                    "targetPath": "app/src/main/AndroidManifest.xml",
                    "scenes": [{"id": "s1", "name": "s1", "items": []}],
                },
            )
            self.assertEqual(403, code)

            # Empty scenes / duplicate uid / non-finite number -> 400
            code, _ = http_json(f"{base}/api/scenes", method="POST", payload={"scenes": []})
            self.assertEqual(400, code)

            code, _ = http_json(
                f"{base}/api/scenes",
                method="POST",
                payload={
                    "scenes": [
                        {
                            "id": "dup_test",
                            "name": "Dup",
                            "items": [
                                {"uid": "same_uid", "kind": "primitive", "primitiveType": "pedestal"},
                                {"uid": "same_uid", "kind": "primitive", "primitiveType": "table"},
                            ],
                        }
                    ]
                },
            )
            self.assertEqual(400, code)

            code, _ = http_json(
                f"{base}/api/scenes",
                method="POST",
                payload={
                    "scenes": [
                        {
                            "id": "bad_num",
                            "name": "BadNum",
                            "items": [
                                {"uid": "p1", "kind": "primitive", "primitiveType": "pedestal", "position": ["nan", 0, 0]}
                            ],
                        }
                    ]
                },
            )
            self.assertEqual(400, code)

            # Corrupt studio-scenes.json on disk -> GET /api/scenes returns 400
            (self.tmp_dir / "preview" / "studio-scenes.json").write_text("{corrupt", encoding="utf-8")
            code, err_doc = http_json(f"{base}/api/scenes")
            self.assertEqual(400, code)
            self.assertFalse(err_doc["ok"])
        finally:
            server.shutdown()
            server.server_close()


class RealRepoCatalogTest(unittest.TestCase):
    def test_real_repo_scan_and_existing_manifests(self) -> None:
        catalog = srv.build_catalog(REPO_ROOT)
        self.assertGreaterEqual(catalog["counts"]["models"], 5)
        self.assertGreaterEqual(catalog["counts"]["bundles"], 1)
        self.assertGreaterEqual(catalog["counts"]["prototypes"], 7)

        # Verify every existing bundle manifest passes validate_manifest_payload
        for b in catalog["bundles"]:
            clean, _ = srv.validate_manifest_payload(b["manifest"], bundle_id_hint=b["bundleDir"])
            self.assertEqual(b["manifest"]["id"], clean["id"])


class AssetOrganizationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="oxr_org_test_"))
        (self.tmp_dir / "app" / "src" / "main" / "assets" / "models").mkdir(parents=True)
        (self.tmp_dir / "app" / "src" / "main" / "assets" / "artifacts" / "bundle_demo").mkdir(parents=True)
        (self.tmp_dir / "app" / "src" / "main" / "java" / "com" / "pico").mkdir(parents=True)
        (self.tmp_dir / "preview" / "assets").mkdir(parents=True)

        # Kotlin-locked model
        (self.tmp_dir / "app" / "src" / "main" / "assets" / "models" / "fruit_tv_room.glb").write_bytes(
            build_minimal_glb()
        )
        (self.tmp_dir / "app" / "src" / "main" / "java" / "com" / "pico" / "Demo.kt").write_text(
            'val model = "models/fruit_tv_room.glb"\n',
            encoding="utf-8",
        )

        # Preview-only model (movable)
        (self.tmp_dir / "preview" / "assets" / "TempCar.glb").write_bytes(build_minimal_glb())
        (self.tmp_dir / "preview" / "studio-meta.json").write_text(
            json.dumps({
                "schemaVersion": 1,
                "assets": {
                    "preview/assets/TempCar.glb": {"displayName": "Temp Car", "styleTags": ["retro"]}
                },
            }),
            encoding="utf-8",
        )
        (self.tmp_dir / "preview" / "studio-scenes.json").write_text(
            json.dumps({
                "schemaVersion": 1,
                "scenes": [
                    {
                        "id": "scene_1",
                        "name": "Demo Scene",
                        "items": [{"id": "item_1", "assetId": "preview/assets/TempCar.glb", "position": [0, 0, 0]}],
                    }
                ],
            }),
            encoding="utf-8",
        )
        (self.tmp_dir / "app" / "src" / "main" / "assets" / "artifacts" / "bundle_demo" / "manifest.json").write_text(
            json.dumps({"id": "bundle_demo", "title": "Demo", "model": "preview/assets/TempCar.glb"}),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_naming_audit_and_v1_compat(self) -> None:
        from tools import asset_taxonomy

        res_warn = asset_taxonomy.audit_asset_naming("TempCar.glb", "hero_prop")
        self.assertEqual("warn", res_warn["status"])
        self.assertFalse(res_warn["isSnakeCase"])
        self.assertFalse(res_warn["hasValidPrefix"])
        self.assertEqual("prop_temp_car.glb", res_warn["suggestedFilename"])

        res_pass = asset_taxonomy.audit_asset_naming("dio_fruit_tv_room.glb", "diorama")
        self.assertEqual("pass", res_pass["status"])

        meta = srv.read_studio_meta(self.tmp_dir)
        self.assertIsInstance(meta["collections"], list)
        self.assertIn("preview/assets/TempCar.glb", meta["assets"])

    def test_collections_batch_thumbnail_and_organize_endpoints(self) -> None:
        server = srv.StudioHTTPServer(("127.0.0.1", 0), repo_root=self.tmp_dir, quiet=True)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{port}"
        try:
            # 1. Collections
            code, col_res = http_json(
                f"{base}/api/collections",
                method="POST",
                payload={"collections": [{"id": "col_retro", "name": "Retro", "color": "#4cc9f0"}]},
            )
            self.assertEqual(200, code)
            self.assertEqual(1, len(col_res["collections"]))

            # 2. Batch meta
            code, batch_res = http_json(
                f"{base}/api/meta/batch",
                method="POST",
                payload={
                    "assetIds": ["preview/assets/TempCar.glb"],
                    "patch": {"pipelineStage": "lookdev", "rating": 5, "addCollections": ["col_retro"]},
                },
            )
            self.assertEqual(200, code)
            self.assertEqual(1, batch_res["updatedCount"])

            # 3. Thumbnail (valid PNG + 403 traversal)
            png_b64 = base64.b64encode(srv.PNG_MAGIC + b"IHDR_FAKE").decode("ascii")
            code, thumb_res = http_json(
                f"{base}/api/thumbnail",
                method="POST",
                payload={"assetId": "preview/assets/TempCar.glb", "imageBase64": f"data:image/png;base64,{png_b64}"},
            )
            self.assertEqual(200, code)
            self.assertTrue((self.tmp_dir / "preview" / "thumbnails" / Path(thumb_res["thumbnailUrl"]).name).is_file())

            code, _ = http_json(
                f"{base}/api/thumbnail",
                method="POST",
                payload={"assetId": "../AndroidManifest.xml", "imageBase64": png_b64},
            )
            self.assertEqual(403, code)

            # 4. Impact + Apply: Kotlin-locked asset -> 409 Conflict
            code, imp_locked = http_json(
                f"{base}/api/organize/impact",
                method="POST",
                payload={"items": [{"assetId": "models/fruit_tv_room.glb", "targetFilename": "dio_fruit_tv_room.glb", "assetType": "diorama"}]},
            )
            self.assertEqual(200, code)
            self.assertTrue(imp_locked["impacts"][0]["kotlinLocked"])

            code, _ = http_json(
                f"{base}/api/organize/apply",
                method="POST",
                payload={"items": [{"assetId": "models/fruit_tv_room.glb", "targetFilename": "dio_fruit_tv_room.glb", "assetType": "diorama"}]},
            )
            self.assertEqual(409, code)

            # 5. Apply on preview/assets/ -> moves file and syncs meta, scenes, manifest
            code, apply_res = http_json(
                f"{base}/api/organize/apply",
                method="POST",
                payload={"items": [{"assetId": "preview/assets/TempCar.glb", "targetFilename": "prop_temp_car.glb", "assetType": "hero_prop"}]},
            )
            self.assertEqual(200, code)
            new_id = "preview/assets/props/prop_temp_car.glb"
            self.assertEqual(new_id, apply_res["applied"][0]["to"])
            self.assertTrue((self.tmp_dir / new_id).is_file())
            self.assertFalse((self.tmp_dir / "preview" / "assets" / "TempCar.glb").exists())

            scenes_after = json.loads((self.tmp_dir / "preview" / "studio-scenes.json").read_text(encoding="utf-8"))
            self.assertEqual(new_id, scenes_after["scenes"][0]["items"][0]["assetId"])

            # Verify build_catalog() emits scene relation from studio-scenes.json items[]
            code, cat_after = http_json(f"{base}/api/catalog")
            self.assertEqual(200, code)
            moved_item = next((m for m in cat_after["models"] if m["id"] == new_id), None)
            self.assertIsNotNone(moved_item)
            self.assertTrue(any(r.get("type") == "scene" and r.get("targetId") == "scene:scene_1" for r in moved_item.get("relations", [])))

            # 6. Sandbox 403 on traversal targetFilename
            code, _ = http_json(
                f"{base}/api/organize/apply",
                method="POST",
                payload={"items": [{"assetId": new_id, "targetFilename": "../evil.glb", "assetType": "hero_prop"}]},
            )
            self.assertEqual(403, code)
        finally:
            server.shutdown()
            server.server_close()

    def test_validate_manifest_rejects_unknown_action_and_accepts_studio_light(self) -> None:
        with self.assertRaises(srv.ValidationError):
            srv.validate_manifest_payload({
                "id": "bundle_bad_bounce",
                "title": "Bad Bounce",
                "behaviors": [
                    {"id": "hero", "type": "xr.model.glb", "enabled": True, "params": {"asset": "models/hero.glb"}},
                    {"id": "tap", "type": "xr.anim.tap_elastic", "enabled": True, "params": {}},
                ],
                "triggers": [
                    {"event": "onTap", "targetBehavior": "tap", "action": "bounce", "args": {}},
                ],
            })

        clean, warnings = srv.validate_manifest_payload({
            "id": "bundle_good_studio_light",
            "title": "Good Studio Light",
            "behaviors": [
                {"id": "hero", "type": "xr.model.glb", "enabled": True, "params": {"asset": "models/hero.glb"}},
                {"id": "tap", "type": "xr.anim.tap_elastic", "enabled": True, "params": {}},
                {
                    "id": "studio_light",
                    "type": "xr.light.studio",
                    "enabled": True,
                    "params": {
                        "preset": "golden_mini",
                        "useSpotKey": True,
                        "keyIntensity": 1850,
                        "iblAsset": "ibl/stinson_beach.hdr",
                    },
                },
            ],
            "triggers": [
                {"event": "onTap", "targetBehavior": "tap", "action": "playBounce", "args": {}},
            ],
        })
        self.assertEqual([], warnings)
        self.assertEqual("xr.light.studio", clean["behaviors"][2]["type"])

    def test_verify_repo_bundles_passes_on_real_assets(self) -> None:
        ok, errors, _warnings = srv.verify_repo_bundles(REPO_ROOT)
        self.assertTrue(ok, f"Unexpected bundle errors: {errors}")
        self.assertEqual([], errors)

    def test_catalog_repo_name_resolves_canonical_name_in_worktree(self) -> None:
        catalog = srv.build_catalog(REPO_ROOT)
        self.assertEqual("ObjectionXR", catalog["repoName"])

    def test_thumbnail_filename_discovery_inheritance_and_fingerprint(self) -> None:
        asset_id = "preview/assets/props/prop_temp_car.glb"
        filename = srv.thumbnail_filename_for_asset(asset_id)
        self.assertTrue(srv.SAFE_THUMB_NAME_RE.match(filename))

        glb_path = self.tmp_dir / "preview" / "assets" / "props" / "prop_temp_car.glb"
        glb_path.parent.mkdir(parents=True, exist_ok=True)
        glb_path.write_bytes(build_minimal_glb())

        meta_path = self.tmp_dir / "preview" / "studio-meta.json"
        meta_path.write_text(
            json.dumps(
                {
                    "schemaVersion": 2,
                    "assets": {
                        asset_id: {"thumbnailUrl": "./thumbnails/missing-thumb.png"},
                    },
                    "collections": [],
                }
            ),
            encoding="utf-8",
        )

        catalog_dead = srv.build_catalog(self.tmp_dir)
        model_dead = next(m for m in catalog_dead["models"] if m["id"] == asset_id)
        self.assertIsNone(model_dead.get("thumbnailUrl"))
        self.assertIn("thumbnail", model_dead["completeness"]["missing"])

        thumb_dir = self.tmp_dir / "preview" / "thumbnails"
        thumb_dir.mkdir(parents=True, exist_ok=True)
        (thumb_dir / filename).write_bytes(srv.PNG_MAGIC + b"FAKE")

        catalog = srv.build_catalog(self.tmp_dir)
        model = next(m for m in catalog["models"] if m["id"] == asset_id)
        self.assertEqual(f"./thumbnails/{filename}", model["thumbnailUrl"])
        self.assertNotIn("thumbnail", model["completeness"]["missing"])

        gen_path = self.tmp_dir / "tools" / "gen_thumb_inherit_test.py"
        gen_path.parent.mkdir(parents=True, exist_ok=True)
        gen_path.write_text(
            f'"""Thumb inherit test."""\nOUTPUT = "prop_temp_car.glb"\n',
            encoding="utf-8",
        )
        catalog_gen = srv.build_catalog(self.tmp_dir)
        generator = next(
            g for g in catalog_gen["generators"] if g["id"] == "tools/gen_thumb_inherit_test.py"
        )
        self.assertEqual(model["thumbnailUrl"], generator["thumbnailUrl"])
        self.assertEqual("prop_temp_car.glb", generator["thumbnailInheritedFrom"])

        concept_img = self.tmp_dir / "docs" / "concepts" / "ref_thumb_test.png"
        concept_img.parent.mkdir(parents=True, exist_ok=True)
        concept_img.write_bytes(srv.PNG_MAGIC + b"CONCEPT")
        rel_concept = concept_img.relative_to(self.tmp_dir).as_posix()
        shot_img = self.tmp_dir / "screenshots" / "shot_thumb_test.png"
        shot_img.parent.mkdir(parents=True, exist_ok=True)
        shot_img.write_bytes(srv.PNG_MAGIC + b"SHOT")
        rel_shot = shot_img.relative_to(self.tmp_dir).as_posix()
        catalog_media = srv.build_catalog(self.tmp_dir)
        concept = next(c for c in catalog_media["concepts"] if c["id"] == rel_concept)
        screenshot = next(s for s in catalog_media["screenshots"] if s["id"] == rel_shot)
        self.assertEqual(concept["webUrl"], concept["thumbnailUrl"])
        self.assertEqual(screenshot["webUrl"], screenshot["thumbnailUrl"])

        bundle_dir = self.tmp_dir / "app" / "src" / "main" / "assets" / "artifacts" / "bundle_thumb_test"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        (bundle_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "id": "bundle_thumb_test",
                    "title": "Thumb Bundle",
                    "behaviors": [
                        {"type": "xr.model.glb", "params": {"asset": asset_id}},
                    ],
                }
            ),
            encoding="utf-8",
        )
        catalog2 = srv.build_catalog(self.tmp_dir)
        bundle = next(b for b in catalog2["bundles"] if b["bundleId"] == "bundle_thumb_test")
        self.assertEqual(model["thumbnailUrl"], bundle["thumbnailUrl"])
        self.assertEqual(asset_id, bundle["thumbnailInheritedFrom"])

        server = srv.StudioHTTPServer(("127.0.0.1", 0), repo_root=self.tmp_dir, quiet=True)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{port}"
        try:
            png_b64 = base64.b64encode(srv.PNG_MAGIC + b"IHDR_FAKE").decode("ascii")
            code, thumb_res = http_json(
                f"{base}/api/thumbnail",
                method="POST",
                payload={"assetId": asset_id, "imageBase64": png_b64},
            )
            self.assertEqual(200, code)
            self.assertIn("fingerprint", thumb_res)
            self.assertTrue(isinstance(thumb_res["fingerprint"], str) and thumb_res["fingerprint"])
        finally:
            server.shutdown()
            server.server_close()


class ExportGlbLockTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="oxr_studio_export_"))
        self.server = srv.StudioHTTPServer(("127.0.0.1", 0), repo_root=self.tmp_dir, quiet=True)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.thread.join(timeout=2.0)
        self.server.server_close()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_export_glb_returns_409_when_lock_busy(self) -> None:
        self.assertTrue(srv._EXPORT_GLB_LOCK.acquire(blocking=False))
        try:
            code, data = http_json(f"{self.base}/api/export-glb", method="POST", payload={})
            self.assertEqual(409, code)
            self.assertIs(False, data.get("ok"))
            self.assertIn("in progress", data.get("error", ""))
        finally:
            srv._EXPORT_GLB_LOCK.release()

    def test_export_glb_releases_lock_on_error(self) -> None:
        code, data = http_json(f"{self.base}/api/export-glb", method="POST", payload={})
        self.assertEqual(400, code)
        self.assertIs(False, data.get("ok"))
        self.assertTrue(srv._EXPORT_GLB_LOCK.acquire(timeout=2.0))
        srv._EXPORT_GLB_LOCK.release()


if __name__ == "__main__":
    unittest.main()
