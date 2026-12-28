"""Bake one compact scene per arena. No legacy render assets are inputs."""

import argparse
import gzip
import io
import struct
import sys
import zlib

import dressing
import frontier
import industry
from geometry import PAINT
from land import PITCH, ROOT, SIZE, ZONES, Land

OUT = ROOT / "Assets/Resources/Scenery"


def create(stage):
    land = Land(stage)
    module = (
        frontier
        if stage in ("alaskan_pipeline", "ghastly_bayou", "meteor_crater", "winter_games")
        else industry
    )
    dressing.decorate(land, module.build)
    return land


def encode(land):
    stream = io.BytesIO()

    def emit(fmt, *values):
        stream.write(struct.pack("<" + fmt, *values))

    def rgb(hex_string):
        emit("3s", bytes.fromhex(hex_string))

    emit("4s24s2iHH", b"ALP1", land.stage.encode(), *land.center, SIZE, PITCH)
    for color in land.params[:5]:
        rgb(color)
    emit("3h", *land.params[5:7], land.bend)
    for x, y in land.pads:
        emit("hh", x, y)
    emit(f"{SIZE * SIZE}h", *land.grid)
    emit("B", len(PAINT))
    for color, metal, polish, glow in PAINT.values():
        rgb(color)
        emit("3B", round(metal * 255), round(polish * 255), glow)
    models = [name for name in land.models if any(obj[0] == name for obj in land.objects)]
    emit("B", len(models))
    for name in models:
        s = land.models[name]
        triangles = list(s.triangles())
        emit("12sHI", name.encode(), len(s.verts), len(triangles))
        for pos in s.verts:
            emit("3h", *(round(p * 100) for p in pos))
        for i, j, k, material in triangles:
            emit("3HB", i, j, k, list(PAINT).index(material))
    emit("H", len(land.objects))
    for name, *values in land.objects:
        emit("B5f", models.index(name), *values)
    data = stream.getvalue()
    # mtime and OS-independent header, followed by a raw RFC 1951 stream.
    compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
    payload = compressor.compress(data) + compressor.flush()
    return bytes.fromhex("1f8b08000000000002ff") + payload + struct.pack("<II", zlib.crc32(data), len(data))


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("stages", nargs="*")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    for stage in args.stages or ZONES:
        if stage not in ZONES:
            cli.error("Unknown stage")
        path = OUT / (stage + ".bytes")
        land = create(stage)
        data = encode(land)
        if args.check:
            if gzip.decompress(path.read_bytes()) != gzip.decompress(data):
                sys.exit("Outdated scenery: " + stage)
        else:
            path.write_bytes(data)
        print(
            stage,
            len(data),
            "bytes,",
            len(land.objects),
            "instances,",
            sum(1 for _ in land.models["landmark"].triangles()),
            "landmark triangles",
        )


if __name__ == "__main__":
    main()
