"""Build the current-chain acoustic sidecar for the fifteen admitted modules."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backfill_module_profiles import ExpectedProfile, expected_profiles
from deterministic_json import ROOT, repo_relative, sha256_file, write_deterministic
from library_index import load_json
from module_acoustics import derive_acoustic
from module_acoustics_v5 import METRIC_FIELDS, PROBE_VERSION, _validate_measurement
from version_table import current_chain_release, current_index, load_table

PREDECESSOR = Path("godot_walk/room_catalog/module_acoustics_v0.6.0.json")
PROBE_RESULTS = (
    Path("godot_walk/evidence/2026-11-27-issue-317-chevron-pair/module_acoustics_probe_corridor.json"),
    Path("godot_walk/evidence/2026-11-27-issue-317-chevron-pair/module_acoustics_probe_cross.json"),
)
GENERATOR_VERSION = "module-acoustics-0.7.0"
MODULE_COUNT = 15
PROBE_RUNNER = Path("godot_walk/scripts/probe_module_acoustics_v3.gd")


def output_path(root: Path = ROOT) -> Path:
    """The acoustics file named by the current ``chain_releases[]`` row."""
    token = current_chain_release(root=root)["acoustics_file_version"]
    return root / "godot_walk/room_catalog" / f"module_acoustics_v{token.removeprefix('v')}.json"


def _previous_acoustics_path(root: Path) -> Path:
    """The acoustics file of the chain row immediately before the current one."""
    rows = load_table(root=root)["chain_releases"]
    index = next(
        index for index, row in enumerate(rows) if row.get("current") is True
    )
    if index == 0:
        raise ValueError("the current chain row has no predecessor")
    token = rows[index - 1]["acoustics_file_version"]
    return root / "godot_walk/room_catalog" / f"module_acoustics_v{token.removeprefix('v')}.json"


def _reference(path: Path, root: Path) -> dict[str, str]:
    return {"path": repo_relative(root / path, root), "sha256": sha256_file(root / path)}


def _new_probe(path: Path, key: str, root: Path) -> dict[str, Any]:
    document = load_json(root / path)
    raw = document["modules"].get(key)
    if raw is None:
        raise ValueError(f"{path}: missing probe result for {key}")
    metrics = raw["metrics"]
    probe = {field: metrics[field] for field in METRIC_FIELDS}
    probe.update(
        {
            "probe_version": PROBE_VERSION,
            "provenance": "measured",
            "sample_points": [
                {
                    "method": raw["sample_method"],
                    "position_m": raw["sample_point_m"],
                    "floor_y_m": raw["floor_y_m"],
                    "ceiling_hint_m": raw["ceiling_hint_m"],
                }
            ],
            "evidence": [{"path": path.as_posix(), "sha256": sha256_file(root / path)}],
        }
    )
    _validate_measurement(key, {"probe": probe})
    return probe


def _measurements(root: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    prior = load_json(root / PREDECESSOR)
    measurements = {
        key: (PREDECESSOR, {"probe": record["probe"]})
        for key, record in prior["modules"].items()
    }
    added = {
        "video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1@1": PROBE_RESULTS[0],
        "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1@1": PROBE_RESULTS[1],
    }
    for key, path in added.items():
        measurements[key] = (path, {"probe": _new_probe(path, key, root)})
    return measurements


def _record(item: ExpectedProfile, source: Path, measurement: dict[str, Any], root: Path) -> dict[str, Any]:
    poetics_reference = item.record["poetics_ref"]
    poetics = load_json(root / poetics_reference["path"])
    profile = load_json(item.path)
    acoustic, evidence = derive_acoustic(poetics["poetics"]["style_tags"])
    key = f"{item.module_id}@{item.version}"
    reason = (
        "copies the committed 0.6.0 probe values unchanged while rebinding to the 0.15.0 index and chain-4 profile"
        if source == PREDECESSOR
        else "copies the fresh headless probe metrics unchanged; these are numeric measurements, not listening or acoustic approval"
    )
    return {
        "acoustic": acoustic,
        "evidence": evidence,
        "poetics": poetics_reference,
        "profile": {"path": repo_relative(item.path, root), "sha256": sha256_file(item.path)},
        "probe": json.loads(json.dumps(measurement["probe"])),
        "absorption": dict(profile["acoustics"]["absorption"]),
        "measurement_carry_forward": {
            "source": source.as_posix(),
            "source_sha256": sha256_file(root / source),
            "module_key": key,
            "values_changed": False,
            "reason": reason,
        },
    }


def build_document(root: Path = ROOT) -> dict[str, Any]:
    measurements = _measurements(root)
    modules = {}
    for item in expected_profiles(root):
        key = f"{item.module_id}@{item.version}"
        if key not in measurements:
            raise ValueError(f"{key}: no committed measurement")
        path, measurement = measurements[key]
        modules[key] = _record(item, path, measurement, root)
    if len(modules) != MODULE_COUNT:
        raise ValueError(f"expected {MODULE_COUNT} acoustic records, found {len(modules)}")
    return {
        "generator": "godot_walk/scripts/module_acoustics_v7.py",
        "generator_version": GENERATOR_VERSION,
        "schema_version": 7,
        "issue": 317,
        "supersedes": _reference(_previous_acoustics_path(root), root),
        "source_index": _reference(current_index(root)[0], root),
        "probe_method": {
            "probe_version": PROBE_VERSION,
            "runner": _reference(PROBE_RUNNER, root),
            "carry_forward_source": _reference(PREDECESSOR, root),
            "new_probe_results": [_reference(path, root) for path in PROBE_RESULTS],
            "comparison": "Thirteen existing measurement records are copied unchanged; two new variant measurements come from one headless probe each. No audio was rendered or listened to.",
        },
        "operator_listening": "pending",
        "modules": modules,
    }


def generate(root: Path = ROOT) -> dict[str, Any]:
    document = build_document(root)
    target = output_path(root)
    status = write_deterministic(target, json.dumps(document, indent=2, sort_keys=True).encode() + b"\n")
    pin = root / f"{repo_relative(target, root)}.sha256"
    write_deterministic(pin, f"{sha256_file(target)}  {target.name}\n".encode("ascii"))
    return {"path": repo_relative(target, root), "status": status, "modules": len(document["modules"])}


def check(root: Path = ROOT) -> list[str]:
    target = output_path(root)
    output = repo_relative(target, root)
    errors = []
    if not target.is_file():
        return [f"{output}: missing"]
    try:
        actual = json.loads(target.read_text(encoding="utf-8"))
        expected = build_document(root)
    except (OSError, ValueError, KeyError) as error:
        return [str(error)]
    if actual != expected:
        errors.append(f"{output}: differs from its current inputs")
    pin = root / f"{output}.sha256"
    expected_pin = f"{sha256_file(target)}  {target.name}\n"
    if not pin.is_file() or pin.read_text(encoding="ascii") != expected_pin:
        errors.append(f"{pin}: missing or stale")
    return errors
