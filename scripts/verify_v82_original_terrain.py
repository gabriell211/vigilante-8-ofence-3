#!/usr/bin/env python3
"""Audit seven standalone Geo.asset files and the scene-only Meteor Crater terrain.

The schema-1 terrains, availableTerrainMeshes and missingTerrainSource fields
describe the standalone importer. A scene-only reference is never an import job.
"""
import hashlib
import json
import re
from pathlib import Path

from audit_legacy_v82_scene_layouts import STAGES, git_blob_sha

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "Assets/GameContent/LegacyTerrainV82/manifest.json"
SCENES = ROOT / "Assets/GameContent/LegacyStageManifests/scene-audit.json"
ARCHIVE = ROOT / "LegacySources/Vigilante2Unity/Assets"
METEOR = "v82_meteor_crater"


def git_blob(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def _one(values, label):
    if len(values) != 1:
        raise ValueError("Missing or ambiguous " + label)
    return values[0]


def scene_terrain_metadata(lines, script_guid: str) -> dict:
    """Follow Terrain -> MeshFilter -> local Mesh. Ignore all serialized geometry."""
    documents = {}
    current = None
    fields = ("  m_Name:", "  - component:", "  m_Mesh:", "  m_GameObject:", "  m_Script:",
              "    topology:", "    vertexCount:", "    indexCount:", "    m_VertexCount:")
    for line in lines:
        if line.startswith("--- "):
            current = None
            header = re.fullmatch(r"--- !u!(\d+) &(-?\d+)", line.rstrip())
            if header:
                kind, file_id = map(int, header.groups())
                if file_id in documents:
                    raise ValueError("Duplicate scene file ID")
                current = []
                documents[file_id] = (kind, current)
        elif current is not None and line.startswith(fields):
            current.append(line.rstrip())

    terrain_id = _one([key for key, (kind, doc) in documents.items()
                       if kind == 1 and "  m_Name: Terrain" in doc], "Terrain object")
    components = [int(match[1]) for line in documents[terrain_id][1]
                  if (match := re.fullmatch(r"  - component: \{fileID: (-?\d+)\}", line))]
    owner = f"  m_GameObject: {{fileID: {terrain_id}}}"
    filters = []
    scripts = []
    for component in components:
        kind, doc = documents.get(component, (None, []))
        if kind == 33 and owner in doc:
            filters.append(component)
        if kind == 114 and owner in doc and any(f"guid: {script_guid}," in line for line in doc):
            scripts.append(component)
    _one(scripts, "Terrain VigTerrain component")
    filter_id = _one(filters, "Terrain MeshFilter")
    mesh_id = _one([int(match[1]) for line in documents[filter_id][1]
                    if (match := re.fullmatch(r"  m_Mesh: \{fileID: (-?\d+)\}", line))],
                   "local terrain mesh reference")
    kind, mesh = documents.get(mesh_id, (None, []))
    if kind != 43 or "  m_Name: newGeo" not in mesh:
        raise ValueError("Terrain does not reference the archived local Mesh")

    def count(field):
        return _one([int(match[1]) for line in mesh
                     if (match := re.fullmatch(rf"    {field}: (\d+)", line))], field)

    vertices, indices = count("m_VertexCount"), count("indexCount")
    if (vertices < 3 or vertices != count("vertexCount") or count("topology") != 0 or
            indices < 3 or indices % 3):
        raise ValueError("Invalid embedded terrain triangle or vertex counts")
    return {"terrainFileId": terrain_id, "meshFilterFileId": filter_id, "meshFileId": mesh_id,
            "vertexCount": vertices, "indexCount": indices, "triangleCount": indices // 3}


def verify_scene_only(record: dict) -> None:
    scene_manifest = json.loads(SCENES.read_text("utf-8"))
    source = scene_manifest["scenes"][METEOR]
    relative, expected_blob = STAGES[METEOR]
    path = ARCHIVE / "Levels" / relative
    if (scene_manifest["sourceRevision"] != record["sourceRevision"] or
            source["sourcePath"] != path.relative_to(ROOT).as_posix() or
            source["sizeBytes"] != path.stat().st_size or git_blob_sha(path) != expected_blob):
        raise ValueError("Meteor Crater scene identity mismatch")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != source["sha256"]:
        raise ValueError("Meteor Crater scene SHA-256 mismatch")

    meta = (ARCHIVE / "Scripts/VigTerrain.cs.meta").read_text("utf-8")
    guid = _one(re.findall(r"^guid: ([a-f0-9]{32})$", meta, re.MULTILINE), "VigTerrain GUID")
    with path.open(encoding="utf-8-sig") as stream:
        counts = scene_terrain_metadata(stream, guid)
    expected = {"stageId": METEOR, "sourceScenePath": source["sourcePath"], **counts,
                "isCompleteArena": False, "collisionApproved": False, "spawnPointsApproved": False}
    if record.get("sceneOnlyTerrains") != [expected]:
        raise ValueError("Invalid scene-only terrain metadata")


def audit() -> dict:
    record = json.loads(MANIFEST.read_text("utf-8"))
    roster = json.loads((ROOT / "Assets/Resources/Catalog/roster.json").read_text("utf-8"))
    all_stages = {x["id"] for x in roster["arenas"] if x["game"] == "v82"}
    if not (record["schemaVersion"] == 1 and record["availableTerrainMeshes"] == 7
            and record["expectedV82Arenas"] == 8 and len(record["terrains"]) == 7
            and record.get("terrainFileScope") == "standalone_geo_asset"
            and record["missingTerrainSource"] == [METEOR]
            and record["status"] == "original_native_unity_terrain_meshes_inspection_only"
            and len(all_stages) == 8):
        raise ValueError("Original terrain inventory is inconsistent")
    found, guids, hashes = set(), set(), set()
    for item in record["terrains"]:
        sid = item["stageId"]
        source = Path(item["sourcePath"])
        if (sid not in all_stages or sid == METEOR or sid in found
            or source.is_absolute() or ".." in source.parts
            or not source.as_posix().startswith("LegacySources/Vigilante2Unity/Assets/Levels/")
            or not source.name.endswith("Geo.asset")
            or item["importPath"] !=
                f"Assets/GameContent/ImportedOriginalTerrainV82/{sid}.asset"
            or any(item[k] for k in ("isCompleteArena", "collisionApproved", "spawnPointsApproved"))):
            raise ValueError("Invalid original terrain entry: " + sid)
        raw = (ROOT / source).read_bytes()
        if len(raw) != item["sourceBytes"] or len(raw) < 100000:
            raise ValueError("Truncated native Mesh: " + sid)
        if not raw.startswith(b"%YAML 1.1") or not all(
            b in raw for b in
            (b"Mesh:", b"m_IndexBuffer:", b"m_VertexData:", b"m_SubMeshes:")
        ):
            raise ValueError("Original asset is not a serialized Unity Mesh: " + sid)
        digest = git_blob(raw)
        if digest != item["sourceGitBlobSha"] or digest in hashes:
            raise ValueError("Original terrain Git blob hash mismatch: " + sid)
        meta = (ROOT / (str(source) + ".meta")).read_text("utf-8")
        guid = re.search(r"^guid: ([a-f0-9]{32})$", meta, re.MULTILINE)
        if (guid is None or guid.group(1) != item["sourceGuid"] or
            guid.group(1) in guids or "NativeFormatImporter:" not in meta):
            raise ValueError("Original native Mesh GUID mismatch: " + sid)
        found.add(sid)
        hashes.add(digest)
        guids.add(guid.group(1))
    if all_stages - found != {METEOR}:
        raise ValueError("Unexpected standalone terrain coverage")
    verify_scene_only(record)
    return record


if __name__ == "__main__":
    report = audit()
    mesh = report["sceneOnlyTerrains"][0]
    print("PASS: 7 standalone V82 Geo.asset files verified by hash and GUID.")
    print(f"PASS: Meteor Crater terrain embedded in ROUTE66.unity, {mesh['vertexCount']} vertices, "
          f"{mesh['triangleCount']} triangles. Metadata only. No standalone Geo.asset.")
    print("Collision, spawns and complete arena gameplay remain unverified.")
