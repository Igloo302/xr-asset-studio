"""Unit tests for tools/scene_to_bundle.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import scene_to_bundle as compiler  # noqa: E402


class SceneToBundleTest(unittest.TestCase):
    def test_fullspace_compiles_stage_config_and_primitives(self) -> None:
        scene = {
            "id": "scene_hall",
            "name": "展厅",
            "sceneType": "fullspace_scene",
            "picoTarget": {
                "bundleId": "studio_scene_hall",
                "title": "大厅",
                "spawnPoint": [0, 0, 4],
                "stageStyle": "mixed",
            },
            "environment": {"preset": "gallery", "floorSize": 16, "showFloor": True},
            "items": [
                {
                    "uid": "p1",
                    "kind": "primitive",
                    "primitiveType": "pedestal",
                    "color": "#2d3e52",
                    "position": [1, 0, 2],
                    "rotationDeg": [0, 15, 0],
                    "scale": [1, 1, 1],
                    "visible": True,
                },
                {
                    "uid": "m1",
                    "kind": "model",
                    "assetId": "models/fruit_tv_room.glb",
                    "position": [0, 1, 0],
                    "rotationDeg": [0, 0, 0],
                    "scale": [1, 1, 1],
                    "visible": True,
                },
            ],
        }
        out = compiler.compile_scene_to_bundle(scene)
        self.assertEqual(out["sceneType"], "fullspace_scene")
        manifest = out["manifest"]
        self.assertEqual(manifest["style"], "FULLSPACE_STAGE")
        types = [b["type"] for b in manifest["behaviors"]]
        self.assertIn("xr.stage.config", types)
        self.assertIn("xr.prim.block", types)
        self.assertIn("xr.model.glb", types)
        self.assertIn("xr.light.studio", types)
        stage = next(b for b in manifest["behaviors"] if b["type"] == "xr.stage.config")
        self.assertEqual(stage["params"]["spawnZ"], 4.0)
        model = next(b for b in manifest["behaviors"] if b["type"] == "xr.model.glb")
        self.assertEqual(model["params"]["posY"], 1.0)
        self.assertEqual(model["params"]["yawDeg"], 0.0)
        self.assertEqual(out["assetPlan"]["models/fruit_tv_room.glb"]["bucket"], "bundled")

    def test_shared_volume_budget_warning(self) -> None:
        scene = {
            "id": "vol",
            "sceneType": "shared_volume",
            "picoTarget": {"bundleId": "vol_scene", "volumeMode": "standalone"},
            "environment": {"preset": "daylight"},
            "items": [
                {
                    "uid": "m1",
                    "kind": "model",
                    "assetId": "models/big.glb",
                    "scale": [2, 2, 2],
                    "position": [0, 0, 0],
                    "rotationDeg": [0, 0, 0],
                    "visible": True,
                },
            ],
        }
        catalog = {
            "models": [
                {
                    "id": "models/big.glb",
                    "inspection": {"recommendedBounds": [0.35, 0.35, 0.35]},
                },
            ],
        }
        out = compiler.compile_scene_to_bundle(scene, catalog=catalog)
        self.assertEqual(out["manifest"]["style"], "STANDALONE_MODEL")
        self.assertTrue(any("0.50" in w for w in out["warnings"]))

    def test_light_preset_mapping(self) -> None:
        for env_key, light_key in compiler.ENV_PRESET_TO_STUDIO_LIGHT.items():
            scene = {
                "id": "s",
                "environment": {"preset": env_key},
                "items": [],
            }
            manifest = compiler.compile_scene_to_bundle(scene)["manifest"]
            light = next(b for b in manifest["behaviors"] if b["type"] == "xr.light.studio")
            self.assertEqual(light["params"]["preset"], light_key)

    def test_preview_asset_plan(self) -> None:
        scene = {
            "id": "draft",
            "items": [
                {
                    "uid": "m1",
                    "kind": "model",
                    "assetId": "preview/assets/props/draft.glb",
                    "position": [0, 0, 0],
                    "rotationDeg": [0, 0, 0],
                    "scale": [1, 1, 1],
                    "visible": True,
                },
            ],
        }
        out = compiler.compile_scene_to_bundle(scene)
        plan = out["assetPlan"]["models/draft.glb"]
        self.assertEqual(plan["bucket"], "preview_draft")
        self.assertEqual(plan["sourceAssetId"], "preview/assets/props/draft.glb")


if __name__ == "__main__":
    unittest.main()