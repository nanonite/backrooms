#!/usr/bin/env python3
"""Measure per-face texel density from the dumped loft meshes (issue 395).

The metric is the geometric mean of the u and v texel scales:
``sqrt(uv_area * sheet_px / triangle_area_3d)`` in texels per metre.  A face
with collapsed UVs (the #385 waist/overhang slivers) shows a low or very high
value; the unique two-sided layout should keep every surface inside 2x.

The script reads the two mesh dumps written by ``fixture/dump_loft_mesh.gd``.
The dumps themselves stay in the runtime directory (they are plain derived
geometry); only this metric table is committed.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-unique-uv-layout"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/unique-uv-layout")
SOURCE_SLUG = "video-22909eb734e4d8e2"
ROOMS = ROOT / "godot_walk/source_library/sources" / SOURCE_SLUG / "rooms"
V2_ROOM = ROOMS / "slot-canyon-loft-v2"
V3_ROOM = ROOMS / "slot-canyon-loft-v3-unique"
FIXTURE = "res://evidence/2026-12-10-unique-uv-layout/fixture/dump_loft_mesh.gd"
TARGET_MAX_RATIO = 2.0


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump_mesh(room_dir: Path, output: Path) -> dict:
    """Run the Godot dump fixture for one room unless the dump already exists."""
    if not output.exists():
        scene = f"res://{room_dir.relative_to(ROOT / 'godot_walk')}/room.tscn"
        command = [
            "godot4",
            "--headless",
            "--path",
            "godot_walk",
            "--script",
            FIXTURE,
            "--",
            f"--scene={scene}",
            f"--out={output.resolve()}",
        ]
        subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
    return load_json(output)


def _triangle_area_3d(
    first: list[float], second: list[float], third: list[float]
) -> float:
    ab = [second[i] - first[i] for i in range(3)]
    ac = [third[i] - first[i] for i in range(3)]
    cross = [
        ab[1] * ac[2] - ab[2] * ac[1],
        ab[2] * ac[0] - ab[0] * ac[2],
        ab[0] * ac[1] - ab[1] * ac[0],
    ]
    return 0.5 * math.sqrt(sum(value * value for value in cross))


def _triangle_area_uv(
    first: list[float], second: list[float], third: list[float]
) -> float:
    ab = [second[i] - first[i] for i in range(2)]
    ac = [third[i] - first[i] for i in range(2)]
    return 0.5 * abs(ab[0] * ac[1] - ab[1] * ac[0])


def _stats(values: list[float]) -> dict:
    if not values:
        return {"count": 0, "min": 0.0, "median": 0.0, "max": 0.0, "ratio": 0.0}
    ordered = sorted(values)
    count = len(ordered)
    return {
        "count": count,
        "min": ordered[0],
        "p05": ordered[int(count * 0.05)],
        "median": ordered[count // 2],
        "p95": ordered[int(count * 0.95)],
        "max": ordered[-1],
        "ratio": ordered[-1] / max(ordered[0], 1e-9),
    }


def _rounded(stats: dict) -> dict:
    return {
        key: round(value, 6) if isinstance(value, float) else value
        for key, value in stats.items()
    }


def measure(dump: dict, wall_px: tuple[int, int], floor_px: tuple[int, int]) -> dict:
    surfaces: dict[str, dict[str, list[float]]] = {}
    worst: list[dict] = []
    for surface in dump["surfaces"]:
        name = surface["name"]
        if name not in surfaces:
            surfaces[name] = {"density": [], "u": [], "v": []}
        pixels = floor_px if name == "floor" else wall_px
        positions = surface["positions"]
        uvs = surface["uvs"]
        indices = surface["indices"]
        for offset in range(0, len(indices), 3):
            triangle = indices[offset : offset + 3]
            corners = [positions[(index * 3) : (index * 3 + 3)] for index in triangle]
            texture = [uvs[(index * 2) : (index * 2 + 2)] for index in triangle]
            area_3d = _triangle_area_3d(corners[0], corners[1], corners[2])
            area_uv = _triangle_area_uv(texture[0], texture[1], texture[2])
            if area_3d <= 0.0:
                continue
            density = math.sqrt(area_uv * pixels[0] * pixels[1] / area_3d)
            surfaces[name]["density"].append(density)
            for first, second in ((0, 1), (1, 2), (2, 0)):
                edge_3d = math.dist(corners[first], corners[second])
                if edge_3d <= 0.0:
                    continue
                du = abs(texture[second][0] - texture[first][0]) * pixels[0]
                dv = abs(texture[second][1] - texture[first][1]) * pixels[1]
                if du >= dv:
                    surfaces[name]["u"].append(du / edge_3d)
                else:
                    surfaces[name]["v"].append(dv / edge_3d)
            worst.append({"surface": name, "triangle": offset // 3, "density": density})
    result = {
        "sheet_px": {"wall": list(wall_px), "floor": list(floor_px)},
        "surfaces": {},
    }
    for name, values in surfaces.items():
        result["surfaces"][name] = {
            "density": _rounded(_stats(values["density"])),
            "u_axis": _rounded(_stats(values["u"])),
            "v_axis": _rounded(_stats(values["v"])),
        }
    wall = surfaces.get("lower", {}).get("density", []) + surfaces.get("upper", {}).get(
        "density", []
    )
    result["wall_combined"] = _rounded(_stats(wall))
    corridor = (
        surfaces.get("lower", {}).get("density", [])
        + surfaces.get("upper", {}).get("density", [])
        + surfaces.get("floor", {}).get("density", [])
    )
    result["corridor_combined"] = _rounded(_stats(corridor))
    worst.sort(key=lambda record: record["density"])
    result["worst_faces"] = [
        {**record, "density": round(record["density"], 6)} for record in worst[:5]
    ] + [{**record, "density": round(record["density"], 6)} for record in worst[-5:]]
    return result


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, default=EVIDENCE / "provenance/texel_density.json"
    )
    parser.add_argument("--force", action="store_true", help="Re-dump both meshes")
    options = parser.parse_args(arguments)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    v2_dump_path = RUNTIME / "mesh_v2.json"
    v3_dump_path = RUNTIME / "mesh_v3.json"
    if options.force:
        for path in (v2_dump_path, v3_dump_path):
            path.unlink(missing_ok=True)
    v2_dump = dump_mesh(V2_ROOM, v2_dump_path)
    v3_dump = dump_mesh(V3_ROOM, v3_dump_path)
    v3_spec = load_json(V3_ROOM / "geometry_spec.json")
    uv = v3_spec["loft"]["uv"]
    wall_px = tuple(int(value) for value in uv["wall_sheet_px"])
    floor_px = (
        int(uv["floor_variants"]) * int(uv["floor_variant_px"][0]),
        int(uv["floor_variant_px"][1]),
    )
    v2_spec = load_json(V2_ROOM / "geometry_spec.json")
    v2_uv = v2_spec["loft"]["uv"]
    v2_wall_px = (
        int(v2_uv["wall_variants"]) * int(v2_uv["wall_variant_px"][0]),
        int(v2_uv["wall_variant_px"][1]),
    )
    v2_floor_px = (
        int(v2_uv["floor_variants"]) * int(v2_uv["floor_variant_px"][0]),
        int(v2_uv["floor_variant_px"][1]),
    )
    unique = measure(v3_dump, wall_px, floor_px)
    swatch = measure(v2_dump, v2_wall_px, v2_floor_px)
    receipt = {
        "schema_version": 1,
        "issue": 395,
        "unit": "texels per metre (geometric mean of the u and v axes)",
        "target_max_over_min": TARGET_MAX_RATIO,
        "unique_two_sided": {
            **unique,
            "target_met": unique["corridor_combined"]["ratio"] <= TARGET_MAX_RATIO,
        },
        "swatch_baseline": {
            **swatch,
            "target_met": swatch["corridor_combined"]["ratio"] <= TARGET_MAX_RATIO,
        },
        "dumps": {
            "v2": {"path": str(v2_dump_path), "sha256": sha256(v2_dump_path)},
            "v3": {"path": str(v3_dump_path), "sha256": sha256(v3_dump_path)},
        },
    }
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(json.dumps(receipt, indent="\t") + "\n", encoding="utf-8")
    print(
        "TEXEL_DENSITY: unique corridor min/median/max = "
        f"{unique['corridor_combined']['min']:.1f} / {unique['corridor_combined']['median']:.1f} / "
        f"{unique['corridor_combined']['max']:.1f} ({unique['corridor_combined']['ratio']:.2f}x); "
        f"swatch {swatch['corridor_combined']['min']:.1f} / {swatch['corridor_combined']['median']:.1f} / "
        f"{swatch['corridor_combined']['max']:.1f} ({swatch['corridor_combined']['ratio']:.2f}x)"
    )
    sys.stdout.flush()
    return 0 if unique["corridor_combined"]["ratio"] <= TARGET_MAX_RATIO else 1


if __name__ == "__main__":
    raise SystemExit(main())
