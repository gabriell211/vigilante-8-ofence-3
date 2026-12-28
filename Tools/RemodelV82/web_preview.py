"""Build a standalone offline preview from the Unity roster and Blender GLB exports."""

import argparse
import base64
import gzip
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = HERE / "WebPreview"
ASSETS = HERE.parents[1] / "Assets"
GARAGE = ASSETS / "Resources/RemodelV82"


def encode(content):
    return base64.b64encode(content).decode("ascii")


def ratings():
    text = (ASSETS / "Scripts/Gameplay/GarageVehicleStats.cs").read_text("utf-8")
    pairs = re.findall(
        r'\["(v82_\w+)"\]\s*=\s*new GarageVehicleStats\(([0-9, ]+)\)', text
    )
    result = {key: [int(n) for n in scores.split(",")] for key, scores in pairs}
    if (
        len(pairs) != 18
        or len(result) != 18
        or any(len(x) != 4 for x in result.values())
    ):
        raise ValueError("Expected 18 distinct sets of four vehicle ratings")
    return result


def content(exports):
    roster = json.loads((ASSETS / "Resources/Catalog/roster.json").read_text("utf-8"))
    drivers = {item["id"]: item for item in roster["characters"]}
    scores = ratings()
    vehicles = [v for v in roster["vehicles"] if v["game"] == "v82"]
    if len(vehicles) != 18 or set(scores) != {v["id"] for v in vehicles}:
        raise ValueError("Missing or duplicate vehicles")
    cars = []
    for v in sorted(
        vehicles, key=lambda x: (x["id"] != "v82_thunderbolt", x["officialName"])
    ):
        key = v["id"][4:]
        pilot = drivers[v["characterId"]]
        team = next(f["name"] for f in pilot["factions"] if f["game"] == "v82")
        mesh = (exports / key / f"{key}.glb").read_bytes()
        if mesh[:4] != b"glTF" or int.from_bytes(mesh[8:12], "little") != len(mesh):
            raise ValueError(f"Expected a complete GLB export for {key}")
        cars.append(
            {
                "key": key,
                "name": v["officialName"],
                "driver": pilot["name"],
                "team": team,
                "stats": scores[v["id"]],
                "photo": encode((GARAGE / f"Renders/{key}.jpg").read_bytes()),
                "helmet": encode((GARAGE / f"Helmets/{key}.jpg").read_bytes()),
                "model": encode(gzip.compress(mesh, compresslevel=5, mtime=0)),
            }
        )
    tracks = [
        {"id": a["id"], "name": a["name"]}
        for a in roster["arenas"]
        if a["game"] == "v82"
    ]
    if len(tracks) != 8:
        raise ValueError("Expected eight V82 arenas")
    return cars, tracks


def build(exports, output):
    if output.suffix.lower() != ".html":
        raise ValueError("Output must be an HTML file")
    cars, tracks = content(exports)
    css = (WEB / "garage.css").read_text("utf-8")
    css = css.replace("HANGAR_DATA", encode((GARAGE / "Hangar.jpg").read_bytes()))
    css = css.replace(
        "FONT_DATA",
        encode((GARAGE / "Fonts/BarlowCondensed_700Bold_Italic.ttf").read_bytes()),
    )
    license_text = (GARAGE / "Fonts/OFL.txt").read_text("utf-8")
    html = (WEB / "panel.html").read_text("utf-8").replace("/*STYLES*/", css)
    html = html.replace(
        "</head>", f'<script type="text/plain" id="ofl">{license_text}</script></head>'
    )
    for marker, script in (("VIEWER", "inspect"), ("CONTROLS", "controls")):
        html = html.replace(f"/*{marker}*/", (WEB / f"{script}.js").read_text("utf-8"))
    # A future roster label containing a closing tag must stay data inside this script.
    data = f"const data={json.dumps(cars)},tracks={json.dumps(tracks)};".replace(
        "<", r"\u003c"
    )
    html = html.replace("/*DATA*/", data)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "exports", type=Path, help="Root of the 18 Blender export directories"
    )
    parser.add_argument("output", type=Path, help="Standalone HTML output path")
    args = parser.parse_args()
    build(args.exports, args.output)
