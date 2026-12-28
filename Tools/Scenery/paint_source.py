"""Read per-corner paint data from a supplied XOBF prefab, in stage OBJ order."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

# The existing standalone exporters use sibling imports. Keep their search path
# local to loading these helpers, whether run from the repository or Blender.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
try:
    from export_legacy_geometry import REVERSED, read_tmds
    from export_legacy_uvs import SOURCE_MODE, iter_records
    from port_legacy_textures import REF
finally:
    sys.path.pop(0)


def raw_rgba(bmp: bytes) -> tuple[int, int, bytes]:
    """Decode an uncompressed 32-bit XOBF BMP, bottom row first for Blender.

    The fourth byte carries the TIM mask. Keep all three stored values (0,
    127 and 255) intact. A cutout surface discards zero only; a half-alpha
    texel must remain visible unless handled by a special blending material.
    """
    if len(bmp) < 54 or bmp[:2] != b"BM":
        raise ValueError("Missing BMP header")
    offset, dib, width, signed_height, planes, depth, compression = struct.unpack_from("<IIiiHHI", bmp, 10)
    if dib < 40 or offset < 14 + dib or (planes, depth, compression) != (1, 32, 0):
        raise ValueError("Expected uncompressed BGRA32 bitmap")
    height = abs(signed_height)
    stride = width * 4
    end = offset + stride * height
    if width <= 0 or not height or end > len(bmp):
        raise ValueError("Invalid dimensions or truncated bitmap")
    pixels = bytearray(bmp[offset:end])
    pixels[0::4], pixels[2::4] = pixels[2::4], pixels[0::4]
    if signed_height < 0:
        return (
            width,
            height,
            b"".join(pixels[i : i + stride] for i in range(len(pixels) - stride, -1, -stride)),
        )
    return width, height, bytes(pixels)


def texture_guids(text: str) -> list[str | None]:
    """Ordered timList links, including unbound slots so later IDs stay stable."""
    links = []
    inside = False
    for line in text.splitlines():
        if not inside:
            inside = line.rstrip() == "  timList:"
        elif line.startswith("  - "):
            match = REF.fullmatch(line.rstrip())
            links.append(match.group(1) if match else None)
        elif line.strip():
            break
    return links


def surfaces(text: str) -> list[list[tuple]]:
    """Return one list per TMD, even when that part has no OBJ group.

    Faces are (timList index or None, three pixel coordinates, RGB bytes).
    Coordinates start at the decoded bitmap's top left. For a bottom-left UV
    atlas, flip V when placing each texel centre. Direct TIM faces use white.
    Dynamic slots retain their UVs but have no static image in the record.
    Untextured / generated-reflection faces have no stored UVs.
    """
    links = texture_guids(text)
    parts = []
    for part_index, part in enumerate(read_tmds(text)):
        painted = []
        parts.append(painted)
        for face_index, (mode, record) in enumerate(iter_records(part)):
            if mode == 0x28:  # Occlusion entries never create OBJ faces.
                continue
            corners = struct.unpack_from("<HHH", record, 4)
            if any(offset % 8 or offset // 8 >= part.count for offset in corners):
                raise ValueError(f"TMD {part_index}, face {face_index}: invalid vertex reference")
            if len(set(corners)) < 3:
                continue

            texture = None
            uv = ((0, 0),) * 3
            # 0x0c/1c/2c/3c share the UV layout of their direct counterparts,
            # but their index addresses a mutable runtime slot, not timList.
            layout = SOURCE_MODE.get(mode & ~0x08)
            if layout is not None:
                material_offset, uv_offset = layout
                uv = tuple(struct.unpack_from("BB", record, uv_offset + 4 * i) for i in range(3))
                if mode in REVERSED:
                    uv = uv[::-1]
                if mode in SOURCE_MODE:
                    index = struct.unpack_from("<H", record, material_offset)[0] & 0x3FFF
                    if index < len(links) and links[index] is not None:
                        texture = index
            color = (255, 255, 255) if texture is not None else tuple(record[:3])
            painted.append((texture, uv, color))
    return parts
