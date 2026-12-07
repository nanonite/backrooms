#!/usr/bin/env python3
"""Read-only replay of the collision probes and the staged collider transform.

Three subcommands, because they answer three different questions about the same
saved evidence:

``probes``
    Replay the acceptance probes against one saved voxel octree and split the
    result into free, in-grid solid and outside-grid counts at chest and floor
    height.  Outside is reported separately, which the historic benchmark cannot
    do because it counts outside as solid.

``parity``
    Compare a staged scene's collision node -- basis, origin, carrying body and
    the floor height a downward ray reaches -- with the transform its contract
    demands and with a known-good GLB.

``fixtures``
    Run both over the pinned route fixtures in
    ``fixtures/collision_replay/index.json`` and fail on any drift from the
    research record.

Nothing is written except an optional ``--json`` report.  The command exists to
re-derive #356's numbers from the saved artifacts, so it reads the production
readers rather than its own copies of the formats.

Usage::

    python3 scripts/splat_pipeline/replay_collision.py fixtures
    python3 scripts/splat_pipeline/replay_collision.py probes \\
        --manifest <alignment_manifest.json> \\
        --voxel <collision.voxel.json> \\
        --cameras <cameras.json>
    python3 scripts/splat_pipeline/replay_collision.py parity \\
        --manifest <alignment_manifest.json> \\
        --glb <collision.collision.glb> \\
        --scene <staged.tscn>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from collider_parity import compare_staged_collider  # noqa: E402
from collision_params import contract_from_path  # noqa: E402
from probe_replay import load_camera_positions, replay_route  # noqa: E402
from voxel_octree import VoxelOctree  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

DEFAULT_INDEX = ROOT / "scripts" / "splat_pipeline" / "fixtures" / "collision_replay" / "index.json"

EXIT_OK = 0
EXIT_MISMATCH = 1
EXIT_INPUT = 2

_PROBE_FIELDS = ("free", "solid", "outside", "reported_support")


def _resolve(path_text: str) -> Path:
    """Resolve a fixture path against the repository root, never the cwd."""
    path = Path(path_text)
    return path if path.is_absolute() else ROOT / path


def _load_json(path) -> dict:
    """Read a JSON object, naming the file when it cannot be read."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _compare_counts(actual: dict, expected: dict) -> list[str]:
    """Return the human-readable differences between two probe counts."""
    problems = []
    for field in _PROBE_FIELDS:
        if field in expected and int(actual[field]) != int(expected[field]):
            problems.append("%s expected %d, got %d" % (field, int(expected[field]), actual[field]))
    return problems


def _sha256(path: Path) -> str:
    """Return the file's SHA-256, so a fixture cannot pin a moved target."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _route_report(entry: dict) -> tuple[dict, list[str]]:
    """Replay one fixture route and compare it with its pinned counts."""
    manifest = _resolve(entry["manifest"])
    voxel_path = _resolve(entry["voxel"])
    contract = contract_from_path(manifest)
    voxel = VoxelOctree.load(voxel_path)
    cameras = load_camera_positions(_resolve(entry["cameras"]))
    replay = replay_route(contract, voxel, cameras)
    problems = []
    if entry.get("manifest_sha256", "") and _sha256(manifest) != entry["manifest_sha256"]:
        problems.append("manifest sha256 no longer matches the fixture")
    if entry.get("voxel_sha256", "") and _sha256(voxel_path) != entry["voxel_sha256"]:
        problems.append("voxel sha256 no longer matches the fixture")
    for height in ("chest", "floor"):
        problems.extend(
            "%s: %s" % (height, problem)
            for problem in _compare_counts(replay[height], entry["expected"][height])
        )
    record = {
        "id": entry["id"],
        "issue": entry.get("issue", ""),
        "label": entry.get("label", ""),
        "replay": replay,
        "expected": entry["expected"],
        "matches": not problems,
        "differences": problems,
    }
    return record, problems


def _parity_report(entry: dict) -> tuple[dict, list[str]]:
    """Compare one pinned staged scene with its contract and GLB."""
    contract = contract_from_path(_resolve(entry["manifest"]))
    record = compare_staged_collider(
        contract, _resolve(entry["glb"]), _resolve(entry["scene"])
    )
    record["id"] = entry.get("id", "parity")
    expected_passed = bool(entry.get("expect_passed", True))
    problems = []
    if record["passed"] != expected_passed:
        problems.append(
            "expected parity to %s; %s" % (
                "pass" if expected_passed else "fail", record.get("detail", "")
            )
        )
    return record, problems


def run_fixtures(args: argparse.Namespace) -> int:
    """Replay every pinned route and parity fixture in the index."""
    index = _load_json(_resolve(args.index))
    routes, parity_entries = [], []
    problems = []
    for entry in index.get("routes", []):
        record, differences = _route_report(entry)
        routes.append(record)
        problems.extend("%s %s" % (entry["id"], difference) for difference in differences)
    for entry in index.get("parity", []):
        record, differences = _parity_report(entry)
        parity_entries.append(record)
        problems.extend("%s %s" % (record["id"], difference) for difference in differences)
    report = {
        "index": str(_resolve(args.index)),
        "routes": routes,
        "parity": parity_entries,
        "matches": not problems,
        "differences": problems,
    }
    _print_route_table(routes)
    _print_parity(parity_entries)
    print("fixtures: %d routes, %d parity checks, %s"
          % (len(routes), len(parity_entries), "MATCH" if not problems else "DRIFT"))
    for problem in problems:
        print("  MISMATCH %s" % problem)
    _write_json(args.json, report)
    return EXIT_OK if not problems else EXIT_MISMATCH


def run_probes(args: argparse.Namespace) -> int:
    """Replay one route and print its free/solid/outside split."""
    contract = contract_from_path(_resolve(args.manifest))
    voxel = VoxelOctree.load(_resolve(args.voxel))
    cameras = load_camera_positions(_resolve(args.cameras))
    replay = replay_route(contract, voxel, cameras)
    problems = []
    if args.expect:
        expected = _load_json(_resolve(args.expect))
        for height in ("chest", "floor"):
            problems.extend(
                "%s: %s" % (height, problem)
                for problem in _compare_counts(replay[height], expected.get(height, {}))
            )
    _print_route_table([{"id": contract.scene_id, "replay": replay, "matches": not problems}])
    for problem in problems:
        print("  MISMATCH %s" % problem)
    _write_json(args.json, replay)
    return EXIT_OK if not problems else EXIT_MISMATCH


def run_parity(args: argparse.Namespace) -> int:
    """Compare one staged scene's collider against its contract."""
    contract = contract_from_path(_resolve(args.manifest))
    record = compare_staged_collider(contract, _resolve(args.glb), _resolve(args.scene))
    _print_parity([record])
    _write_json(args.json, record)
    return EXIT_OK if record["passed"] else EXIT_MISMATCH


def _print_route_table(routes: list) -> None:
    """Print one line per route with both probe heights."""
    for route in routes:
        replay = route["replay"]
        chest, floor = replay["chest"], replay["floor"]
        print(
            "%-28s chest free=%d solid=%d outside=%d (reported %d/%d)  "
            "floor free=%d solid=%d outside=%d (reported %d/%d)  %s"
            % (
                route["id"], chest["free"], chest["solid"], chest["outside"],
                chest["reported_support"], chest["total"],
                floor["free"], floor["solid"], floor["outside"],
                floor["reported_support"], floor["total"],
                "MATCH" if route["matches"] else "DRIFT",
            )
        )


def _print_parity(entries: list) -> None:
    """Print the parity fields a reviewer checks: basis, origin, body, height."""
    for entry in entries:
        if entry["body"] is None:
            print("parity %-22s NO COLLIDER: %s" % (entry.get("id", ""), entry.get("detail", "")))
            continue
        print(
            "parity %-22s body=%s basis_delta=%.6f origin_delta=%.6f m "
            "floor_hit=%s contract_floor=%.4f delta=%s m %s"
            % (
                entry.get("id", ""), entry["body"], entry["basis_delta"],
                entry["origin_delta_m"], entry["floor_hit_m"], entry["contract_floor_m"],
                entry["floor_delta_m"], "PASS" if entry["passed"] else "FAIL",
            )
        )


def _write_json(path: str | None, payload: dict) -> None:
    """Write the optional machine-readable report."""
    if not path:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser for every subcommand."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    subcommands = parser.add_subparsers(dest="mode", required=True)

    fixtures = subcommands.add_parser("fixtures", help="replay every pinned fixture")
    fixtures.add_argument("--index", default=str(DEFAULT_INDEX))
    fixtures.add_argument("--json", default="")
    fixtures.set_defaults(handler=run_fixtures)

    probes = subcommands.add_parser("probes", help="replay one route's probes")
    probes.add_argument("--manifest", required=True)
    probes.add_argument("--voxel", required=True)
    probes.add_argument("--cameras", required=True)
    probes.add_argument("--expect", default="", help="expected counts JSON")
    probes.add_argument("--json", default="")
    probes.set_defaults(handler=run_probes)

    parity = subcommands.add_parser("parity", help="compare one staged collider")
    parity.add_argument("--manifest", required=True)
    parity.add_argument("--glb", required=True)
    parity.add_argument("--scene", required=True)
    parity.add_argument("--json", default="")
    parity.set_defaults(handler=run_parity)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and dispatch to the requested subcommand."""
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except (OSError, ValueError, KeyError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return EXIT_INPUT


if __name__ == "__main__":
    raise SystemExit(main())
