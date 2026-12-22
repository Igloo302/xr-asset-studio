"""Tests for tools/emulator_bridge.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "tools"))

import emulator_bridge as bridge  # noqa: E402
import asset_studio_server as srv  # noqa: E402


REAL_LOGCAT_MULTILINE = """
12-05 09:10:01.123 12345 12345 I ArtifactLookDev: EXPORT_MANIFEST_JSON:
12-05 09:10:01.124 12345 12345 I ArtifactLookDev: {
12-05 09:10:01.125 12345 12345 I ArtifactLookDev:   "schemaVersion": 1,
12-05 09:10:01.126 12345 12345 I ArtifactLookDev:   "id": "bundle_portal"
12-05 09:10:01.127 12345 12345 I ArtifactLookDev: }
12-05 09:10:02.000 12345 12345 I DioramaLookDev: EXPORT_MANIFEST_JSON: {"id":"diorama_demo","title":"Portal"}
12-05 09:10:03.000 12345 12345 I RenderLabRecipe: EXPORT_RENDERLAB_RECIPE:
12-05 09:10:03.001 12345 12345 I RenderLabRecipe: {"recipe":true,"exposure":1.0}
12-05 09:10:04.000 12345 12345 I ArtifactLookDev: {"schemaVersion":2,"id":"bare_json_bundle"}
""".strip()


class EmulatorBridgeValidationTest(unittest.TestCase):
    def test_device_serial_regex(self) -> None:
        self.assertEqual("emulator-5554", bridge.validate_device_serial("emulator-5554"))
        with self.assertRaises(bridge.ValidationError):
            bridge.validate_device_serial("bad serial!")

    def test_capture_size_validation(self) -> None:
        self.assertEqual("1920x1080", bridge.validate_capture_size("1920x1080"))
        with self.assertRaises(bridge.ValidationError):
            bridge.validate_capture_size("1920x1080;rm -rf /")

    def test_emu_capture_sandbox(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "screenshots" / "_tmp").mkdir(parents=True)
            target = srv.resolve_writable_path(root, "emu_capture", filename="emu-123.png")
            self.assertTrue(str(target).endswith("screenshots/_tmp/emu-123.png"))

    def test_collect_paths_from_manifest(self) -> None:
        manifest = {
            "behaviors": [
                {"params": {"asset": "models/a.glb", "bedAsset": "audio/b.ogg"}},
            ]
        }
        paths = bridge._collect_paths_from_manifest(manifest)
        self.assertIn("models/a.glb", paths)
        self.assertIn("audio/b.ogg", paths)
        self.assertIn("manifest.json", paths)

    def test_extract_recipes_multiline_logcat(self) -> None:
        sample = """
12-05 09:10:01.123 12345 12345 I ArtifactLookDev: EXPORT_MANIFEST_JSON:
12-05 09:10:01.124 12345 12345 I ArtifactLookDev: {
12-05 09:10:01.125 12345 12345 I ArtifactLookDev:   "schemaVersion": 1,
12-05 09:10:01.126 12345 12345 I ArtifactLookDev:   "id": "bundle_portal"
12-05 09:10:01.127 12345 12345 I ArtifactLookDev: }
""".strip()
        recipes = bridge._extract_recipes(sample)
        self.assertIn("bundle_portal", recipes["ArtifactLookDev"])

    def test_extract_recipes_from_real_logcat_lines(self) -> None:
        recipes = bridge._extract_recipes(REAL_LOGCAT_MULTILINE)
        self.assertIn("DioramaLookDev", recipes)
        self.assertEqual("diorama_demo", json.loads(recipes["DioramaLookDev"])["id"])
        self.assertIn("RenderLabRecipe", recipes)
        self.assertTrue(json.loads(recipes["RenderLabRecipe"])["recipe"])
        self.assertIn("bare_json_bundle", recipes["ArtifactLookDev"])


class EmulatorBridgeHotPushTest(unittest.TestCase):
    def test_hot_push_skips_unchanged_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            bundle = repo / "app" / "src" / "main" / "assets" / "artifacts" / "demo_bundle"
            bundle.mkdir(parents=True)
            manifest = {
                "schemaVersion": 1,
                "id": "bundle_demo",
                "title": "Demo",
                "behaviors": [{"params": {"asset": "models/x.glb"}}],
            }
            (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            model = bundle / "models"
            model.mkdir()
            (model / "x.glb").write_bytes(b"glb-stub")

            same_hash = bridge._sha256_file(model / "x.glb")
            live_line = (
                "12-05 09:23:12.793 23765 23765 I LivePreview: "
                "LIVE_RELOAD_OK bundleId=demo_bundle nonce=deadbeef1234"
            )

            def fake_run(argv, **kwargs):
                proc = mock.Mock()
                proc.returncode = 0
                proc.stdout = ""
                proc.stderr = ""
                if "sha256sum" in argv:
                    proc.stdout = f"{same_hash}  /remote/models/x.glb\n"
                return proc

            with mock.patch.object(bridge, "run_argv", side_effect=fake_run):
                with mock.patch.object(bridge, "_pull_log_text", return_value=live_line):
                    with mock.patch.object(bridge.shutil, "which", return_value="/usr/bin/adb"):
                        with mock.patch.object(bridge.uuid, "uuid4", return_value=mock.Mock(hex="deadbeef1234123456789012")):
                            result = bridge.emulator_hot_push(
                                repo,
                                "emulator-5554",
                                "demo_bundle",
                                manifest,
                                auto_capture=False,
                                wait_log_seconds=0.1,
                            )
            self.assertIn("models/x.glb", result["skipped"])
            self.assertTrue(result["ok"])

    def test_hot_push_draft_manifest_without_bundle_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            preview_glb = repo / "preview" / "assets" / "draft_prop.glb"
            preview_glb.parent.mkdir(parents=True)
            preview_glb.write_bytes(b"glTF" + b"\x00" * 8)
            manifest = {
                "schemaVersion": 1,
                "id": "bundle_draft_scene",
                "title": "Draft",
                "behaviors": [
                    {
                        "id": "hero",
                        "type": "xr.model.glb",
                        "enabled": True,
                        "params": {"asset": "models/draft_prop.glb"},
                    },
                ],
            }
            asset_map = {"models/draft_prop.glb": str(preview_glb)}
            live_line = (
                "12-05 09:23:12.793 23765 23765 I LivePreview: "
                "LIVE_RELOAD_OK bundleId=studio_draft_scene nonce=abc123456789"
            )

            def fake_run(argv, **kwargs):
                proc = mock.Mock()
                proc.returncode = 0
                proc.stdout = ""
                proc.stderr = ""
                return proc

            with mock.patch.object(bridge, "run_argv", side_effect=fake_run):
                with mock.patch.object(bridge, "_pull_log_text", return_value=live_line):
                    with mock.patch.object(bridge.shutil, "which", return_value="/usr/bin/adb"):
                        with mock.patch.object(bridge.uuid, "uuid4", return_value=mock.Mock(hex="abc1234567890abcdef1234")):
                            result = bridge.emulator_hot_push(
                                repo,
                                "emulator-5554",
                                "studio_draft_scene",
                                manifest,
                                auto_capture=False,
                                wait_log_seconds=0.1,
                                asset_path_map=asset_map,
                            )
            self.assertTrue(result["ok"])
            self.assertIn("models/draft_prop.glb", result["pushed"])


if __name__ == "__main__":
    unittest.main()