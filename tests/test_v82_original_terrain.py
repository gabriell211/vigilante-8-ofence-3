import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_v82_original_terrain as terrain

# A metadata-only fixture. No mesh streams are needed to test reference resolution.
GUID = "0123456789abcdef0123456789abcdef"
SCENE = """--- !u!1 &1
GameObject:
  m_Name: Terrain
  m_Component:
  - component: {fileID: 2}
  - component: {fileID: 3}
--- !u!114 &2
MonoBehaviour:
  m_GameObject: {fileID: 1}
  m_Script: {fileID: 11500000, guid: 0123456789abcdef0123456789abcdef, type: 3}
--- !u!33 &3
MeshFilter:
  m_GameObject: {fileID: 1}
  m_Mesh: {fileID: 4}
--- !u!43 &4
Mesh:
  m_Name: newGeo
  m_SubMeshes:
    indexCount: 6
    topology: 0
    vertexCount: 4
  m_VertexData:
    m_VertexCount: 4
"""


class OriginalTerrainTests(unittest.TestCase):
    def test_seven_standalone_meshes_and_one_scene_only_terrain(self):
        data = terrain.audit()
        self.assertEqual(data["availableTerrainMeshes"], 7)
        self.assertEqual(data["terrainFileScope"], "standalone_geo_asset")
        self.assertEqual(data["missingTerrainSource"], ["v82_meteor_crater"])
        self.assertEqual(len({x["sourceGuid"] for x in data["terrains"]}), 7)
        embedded, = data["sceneOnlyTerrains"]
        self.assertEqual(embedded["stageId"], "v82_meteor_crater")
        self.assertEqual(embedded["terrainFileId"], 1267285631)
        self.assertEqual(embedded["meshFilterFileId"], 1267285633)
        self.assertEqual(embedded["meshFileId"], 1835062423)
        self.assertEqual(embedded["vertexCount"], 98304)
        self.assertEqual(embedded["indexCount"], 147456)
        self.assertEqual(embedded["triangleCount"], 49152)
        self.assertNotIn("importPath", embedded)
        self.assertFalse(embedded["collisionApproved"])
        self.assertFalse(embedded["spawnPointsApproved"])
        self.assertFalse(embedded["isCompleteArena"])

    def test_rejects_misdirected_filter_external_reference_and_invalid_counts(self):
        valid = terrain.scene_terrain_metadata(SCENE.splitlines(), GUID)
        self.assertEqual(valid["triangleCount"], 2)
        for original, replacement in (
            ("m_Name: Terrain", "m_Name: Vehicle"),
            ("component: {fileID: 3}", "component: {fileID: 9}"),
            ("MeshFilter:\n  m_GameObject: {fileID: 1}", "MeshFilter:\n  m_GameObject: {fileID: 9}"),
            (GUID, "a" * 32),
            ("m_Mesh: {fileID: 4}", "m_Mesh: {fileID: 5}"),
            ("m_Mesh: {fileID: 4}", "m_Mesh: {fileID: 4, guid: " + GUID + ", type: 2}"),
            ("!u!43 &4", "!u!43 &3"),
            ("!u!43 &4", "!u!33 &4"),
            ("vertexCount: 4", "vertexCount: 3"),
            ("topology: 0", "topology: 2"),
            ("indexCount: 6", "indexCount: 5"),
        ):
            with self.subTest(change=replacement), self.assertRaises(ValueError):
                terrain.scene_terrain_metadata(SCENE.replace(original, replacement).splitlines(), GUID)

    def test_rejects_corrupt_scene_identity_and_manifest_without_touching_the_archive(self):
        record = json.loads(terrain.MANIFEST.read_text("utf-8"))
        with patch.object(terrain, "git_blob_sha", return_value="0" * 40):
            with self.assertRaisesRegex(ValueError, "scene identity"):
                terrain.verify_scene_only(record)
        scenes = json.loads(terrain.SCENES.read_text("utf-8"))
        scenes["scenes"][terrain.METEOR]["sha256"] = "0" * 64
        with patch.object(terrain, "SCENES") as metadata:
            metadata.read_text.return_value = json.dumps(scenes)
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                terrain.verify_scene_only(record)
        for field, value in (("vertexCount", 1), ("terrainFileId", 0), ("isCompleteArena", True),
                             ("importPath", "unapproved.asset")):
            edited = dict(record["sceneOnlyTerrains"][0], **{field: value})
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "scene-only"):
                terrain.verify_scene_only(dict(record, sceneOnlyTerrains=[edited]))

    def test_no_preview_mesh_becomes_an_official_gameplay_stage(self):
        build = (ROOT / "Assets/Editor/WindowsReleaseBuilder.cs").read_text("utf-8")
        player = (ROOT / "Assets/Scripts/Gameplay/MatchBootstrap.cs").read_text("utf-8")
        self.assertIn("OriginalTerrainPreviewIdentity", build)
        self.assertIn("OriginalTerrainPreviewIdentity", player)
