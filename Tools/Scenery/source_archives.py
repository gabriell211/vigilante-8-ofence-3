"""Validate the uploaded stage sources without extracting or executing any member.

    python -B Tools/Scenery/source_archives.py ../upload
    python -B Tools/Scenery/source_archives.py objects.zip LEVELS.zip Levels.zip

    with open_sources(upload_dir) as sources:
        data = sources["objects"].read("v82_meteor_crater.obj")
        if "Levels" in sources:
            scene = sources["Levels"].read("Route66/ROUTE66.unity")

Names are relative to the corresponding source tree. LEVELS and Levels are
different directories, as are LEVELS/ROUTE66 and LEVELS/Route66.
Only local source bytes are trusted. A shallow clone or an exported checkout
works without Git metadata if it preserves case and line endings.
"""

import argparse
import hashlib
import posixpath
import stat
import zipfile
import zlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "LegacySources/Vigilante2Unity/Assets"
TREES = {
    "objects": ROOT / "Assets/GameContent/ExtractedStageObjectsV82",
    "LEVELS": ASSETS / "LEVELS",
    "Levels": ASSETS / "Levels",
}
REQUIRED = {"objects", "LEVELS"}


def _name(raw):
    """Normalize ZIP separators without depending on host filesystem case rules."""
    raw = raw.replace("\\", "/")
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    if not parts or raw.startswith("/") or ".." in parts or ":" in raw or "\0" in raw:
        raise ValueError(f"Unsafe member name: {raw!r}")
    return "/".join(parts)


def _members(archive):
    entries = {}
    for info in archive.infolist():
        name = _name(info.orig_filename)
        mode = stat.S_IFMT(info.external_attr >> 16)
        if mode not in (0, stat.S_IFREG, stat.S_IFDIR) or info.flag_bits & 1:
            raise ValueError(f"Non-regular or encrypted member: {name!r}")
        if info.orig_filename.endswith(("/", "\\")):
            if info.file_size:
                raise ValueError(f"Directory has payload: {name!r}")
            continue
        if mode == stat.S_IFDIR or name in entries:
            raise ValueError(f"Ambiguous member: {name!r}")
        entries[name] = info
    # All three trees contain several distinct top-level entries. Remove only
    # enclosing folders common to every file, never lower-case a relative path.
    if not entries:
        return {}
    parent = posixpath.commonpath([posixpath.dirname(p) for p in entries])
    return {p.removeprefix(parent + "/"): info for p, info in entries.items()}


def _inventory(tree):
    if not tree.is_dir():
        raise ValueError(f"Source tree missing: {tree}")
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob("*") if p.is_file()}


class VerifiedArchive:
    """Only return bytes matching the repository digest captured at validation."""

    def __init__(self, archive, entries, expected):
        self.path = Path(archive.filename)
        self.names = tuple(sorted(entries))
        self.size = sum(info.file_size for info in entries.values())
        self._archive = archive
        self._entries = entries
        self._digests = {}
        for name in self.names:
            source = expected[name]
            if entries[name].compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError(f"{self.path.name}: expected stored or deflated member at {name}")
            if source.is_symlink() or source.stat().st_size != entries[name].file_size:
                raise ValueError(f"{self.path.name}: invalid size or link at {name}")
            self._digests[name] = hashlib.sha256(source.read_bytes()).digest()
            self.read(name)

    def read(self, relative_name):
        name = _name(str(relative_name))
        info = self._entries[name]
        data = self._archive.read(info)
        if len(data) != info.file_size or hashlib.sha256(data).digest() != self._digests[name]:
            raise ValueError(f"{self.path.name}: SHA-256 mismatch at {name}")
        return data

    def close(self):
        self._archive.close()


class Sources(dict):
    def close(self):
        for archive in self.values():
            archive.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def open_sources(*paths, require_scenes=False):
    """Accept one upload directory or explicit ZIP paths, in any order."""
    if not paths:
        raise ValueError("Provide an upload directory or the source ZIPs")
    paths = [Path(p) for p in paths]
    discover = len(paths) == 1 and paths[0].is_dir()
    if discover:
        paths = sorted(p for p in paths[0].iterdir() if p.suffix.lower() == ".zip")
    expected = {key: _inventory(tree) for key, tree in TREES.items()}
    sources = Sources()
    try:
        for path in paths:
            archive = zipfile.ZipFile(path)
            try:
                entries = _members(archive)
                # The vehicle archive shares manifest.json with the stage objects.
                # In directory mode ignore unrelated uploads, never partial scene ZIPs.
                hits = {
                    key: len((files.keys() & entries.keys()) - {"manifest.json"})
                    for key, files in expected.items()
                }
                key = max(hits, key=hits.get)
                if not hits[key]:
                    looks_like_scenes = path.stem.endswith("Levels") or any(
                        name.lower().endswith((".unity", "geo.asset")) for name in entries
                    )
                    if discover and not looks_like_scenes:
                        continue
                    raise ValueError(f"{path.name}: unrecognized stage source or incorrect case")
                if key in sources:
                    raise ValueError(f"Multiple archives for {key}")
                missing = sorted(expected[key].keys() - entries.keys())
                extra = sorted(entries.keys() - expected[key].keys())
                if missing or extra:
                    raise ValueError(
                        f"{path.name}: {key} has {len(missing)} missing {missing[:3]} "
                        f"and {len(extra)} unexpected members {extra[:3]}"
                    )
                sources[key] = VerifiedArchive(archive, entries, expected[key])
                archive = None  # Sources owns the handle after successful validation.
            finally:
                if archive is not None:
                    archive.close()
        required = set(TREES) if require_scenes else REQUIRED
        missing = required - sources.keys()
        if missing:
            raise ValueError(f"Missing source archives: {sorted(missing)}")
        return sources
    except BaseException:
        sources.close()
        raise


def main():
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("paths", nargs="+", type=Path, help="Upload directory or source ZIP files")
    cli.add_argument("--require-scenes", action="store_true", help="Require Levels too")
    args = cli.parse_args()
    try:
        with open_sources(*args.paths, require_scenes=args.require_scenes) as sources:
            for key in TREES:
                if key not in sources:
                    print(f"{key}: optional archive absent")
                    continue
                source = sources[key]
                counts = Counter(Path(n).suffix for n in source.names)
                types = ", ".join(f"{n} {ext}" for ext, n in sorted(counts.items()))
                print(f"{key}: SHA-256 OK, {len(source.names)} files, {source.size} bytes ({types})")
    except (OSError, ValueError, zipfile.BadZipFile, NotImplementedError, zlib.error) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
