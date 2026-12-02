"""Build the measured chevron v2 acoustic overlay (#308).

The #216 sidecar `module_acoustics_v0.2.0.json` is a pinned eleven-module
measurement. #308 adds a twelfth module, chevron v2, that was admitted after
that measurement. The pinned file is not edited. Instead this module writes a
new additive overlay:

    godot_walk/room_catalog/module_acoustics_v0.4.0.json

The overlay uses the same `room_acoustic_probe.gd` (#205) sample method, the
same head offset, ray count and settle frames, and the same footprint-area
centroid as the #216 run. The only differences are the index the module is read
from (0.11.0) and the versioned probe runner that can select one module.

`module_acoustics_v0.2.0.json` stays authoritative for its eleven modules. This
file is authoritative only for the one measured module it lists.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from deterministic_json import (
    ROOT,
    repo_relative,
    sha256_file,
    write_deterministic,
)
from library_index import load_verified_index
from module_acoustics import derive_acoustic
from module_poetics_paths import versioned_accepted_path

OUTPUT = Path("godot_walk/room_catalog/module_acoustics_v0.4.0.json")
LEGACY = Path("godot_walk/room_catalog/module_acoustics_v0.2.0.json")
PROBE_RESULTS = Path(
    "godot_walk/evidence/2026-11-25-issue-308/"
    "module_acoustics_probe_results_chevron_v2.json"
)
PROBE_RUNNER = Path("godot_walk/scripts/probe_module_acoustics_v2.gd")
PROBE_SCRIPT = Path("godot_walk/scripts/room_acoustic_probe.gd")
MODULE_ID = "video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1"
PROBE_VERSION = "room-acoustic-probe-#205"
GENERATOR_VERSION = "module-acoustics-0.4.0"
DISTANCE_TOLERANCE_M = 0.001
REVERB_TOLERANCE = 0.000001
METRIC_FIELDS = (
    "mean_distance_m",
    "max_distance_m",
    "ceiling_height_m",
    "openness",
    "room_size",
    "damping",
    "wet",
    "predelay_msec",
)


def _checksum(path: Path, root: Path) -> Path:
    return root / Path(f"{path.as_posix()}.sha256")


def _load_json(path: Path) -> dict[str, Any]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"cannot read {path}: {error}") from error
    if not isinstance(document, dict):
        raise TypeError(f"{path} is not a JSON object")
    return document


def _index_entry(index_path: Path, root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    resolved = index_path if index_path.is_absolute() else root / index_path
    index = load_verified_index(resolved, root)
    entries = [entry for entry in index["modules"] if entry["module_id"] == MODULE_ID]
    if len(entries) != 1:
        raise ValueError(f"expected one {MODULE_ID} entry in {index_path}")
    return index, entries[0]


def _read_probe_results(path: Path) -> dict[str, dict[str, Any]]:
    raw = _load_json(path)
    if raw.get("schema_version") != 1 or raw.get("probe_version") != PROBE_VERSION:
        raise TypeError("probe output has an unsupported schema or probe version")
    modules = raw.get("modules")
    if not isinstance(modules, dict) or set(modules) != {f"{MODULE_ID}@1"}:
        raise ValueError("probe output must contain exactly the chevron v2 module")
    for key, record in modules.items():
        _validate_measurement(key, record)
    return modules


def _validate_measurement(key: str, record: Any) -> None:
    if not isinstance(record, dict):
        raise TypeError(f"{key}: probe result is malformed")
    if not isinstance(record.get("metrics"), dict):
        raise TypeError(f"{key}: probe result is malformed")
    for field in METRIC_FIELDS:
        value = record["metrics"].get(field)
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{key}: {field} is not a finite measured number")
    if record.get("sample_method") != "accepted_footprint_area_centroid":
        raise ValueError(f"{key}: unsupported probe sample method")
    if len(record.get("sample_point_m", [])) != 3:
        raise ValueError(f"{key}: probe sample point is missing")


def _probe_method(
    measurements: dict[str, Any], path: Path, root: Path
) -> dict[str, Any]:
    raw = _load_json(root / path)
    return {
        "probe_version": raw["probe_version"],
        "runner_version": raw["runner_version"],
        "runner": {
            "path": PROBE_RUNNER.as_posix(),
            "sha256": sha256_file(root / PROBE_RUNNER),
        },
        "probe_script": {
            "path": PROBE_SCRIPT.as_posix(),
            "sha256": sha256_file(root / PROBE_SCRIPT),
        },
        "result": {
            "path": path.as_posix(),
            "sha256": sha256_file(root / path),
        },
        "settings": dict(raw["settings"]),
        "module_count": len(measurements),
    }


def _module_record(
    poetics: dict[str, Any],
    poetics_path: Path,
    profile: dict[str, Any],
    profile_path: Path,
    measurement: dict[str, Any],
    root: Path,
) -> dict[str, Any]:
    acoustic, evidence = derive_acoustic(poetics["poetics"]["style_tags"])
    measured = dict(measurement["metrics"])
    measured.update(
        {
            "probe_version": PROBE_VERSION,
            "provenance": "measured",
            "sample_points": [
                {
                    "method": measurement["sample_method"],
                    "position_m": measurement["sample_point_m"],
                    "floor_y_m": measurement["floor_y_m"],
                    "ceiling_hint_m": measurement["ceiling_hint_m"],
                }
            ],
            "evidence": [
                {
                    "path": PROBE_RESULTS.as_posix(),
                    "sha256": sha256_file(root / PROBE_RESULTS),
                }
            ],
        }
    )
    return {
        "acoustic": acoustic,
        "evidence": evidence,
        "poetics": {
            "path": repo_relative(poetics_path, root),
            "sha256": sha256_file(poetics_path),
        },
        "profile": {
            "path": repo_relative(profile_path, root),
            "sha256": sha256_file(profile_path),
        },
        "probe": measured,
        "absorption": dict(profile["acoustics"]["absorption"]),
    }


def mapping_document(index_path: Path, root: Path = ROOT) -> dict[str, Any]:
    """Rebuild the v0.4.0 overlay from one explicit history index.

    ``index_path`` is explicit because the v0.4.0 builder is history-only. There
    is no live index default; a caller that omits the index fails.
    """
    resolved = index_path if index_path.is_absolute() else root / index_path
    index, entry = _index_entry(index_path, root)
    poetics_path = versioned_accepted_path(entry, index["catalog_version"], root)
    poetics = _load_json(poetics_path)
    if poetics.get("metadata_status") != "operator_accepted":
        raise ValueError(f"{poetics_path} is not operator-accepted")
    profile_path = root / entry["room_dir"] / "module_profile_v1.json"
    profile = _load_json(profile_path)
    measurements = _read_probe_results(root / PROBE_RESULTS)
    key = f"{MODULE_ID}@{entry['version']}"
    return {
        "generator": "godot_walk/scripts/module_acoustics_v4.py",
        "generator_version": GENERATOR_VERSION,
        "schema_version": 4,
        "issue": 308,
        "relationship_to_v0.2.0": (
            "additive measured overlay; module_acoustics_v0.2.0.json remains "
            "authoritative for its eleven measured modules"
        ),
        "supersedes": None,
        "source_index": {
            "path": repo_relative(resolved, root),
            "sha256": sha256_file(resolved),
        },
        "probe_method": _probe_method(measurements, PROBE_RESULTS, root),
        "reproducibility": {
            "distance_tolerance_m": DISTANCE_TOLERANCE_M,
            "openness_tolerance": 0.0,
            "reverb_parameter_tolerance": REVERB_TOLERANCE,
            "comparison": "a fresh Godot headless run compared with this overlay",
        },
        "operator_listening": "pending",
        "modules": {
            key: _module_record(
                poetics, poetics_path, profile, profile_path, measurements[key], root
            )
        },
    }


def load_v4(root: Path = ROOT) -> dict[str, Any]:
    path = root / OUTPUT
    document = _load_json(path)
    if document.get("schema_version") != 4:
        raise ValueError(f"{OUTPUT.as_posix()} is not module_acoustics schema v4")
    return document


def generate(index_path: Path, root: Path = ROOT) -> dict[str, Any]:
    document = mapping_document(index_path, root)
    data = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode()
    output = root / OUTPUT
    status = write_deterministic(output, data)
    pin = _checksum(OUTPUT, root)
    pin_status = write_deterministic(
        pin, f"{sha256_file(output)}  {output.name}\n".encode()
    )
    result_pin = _checksum(PROBE_RESULTS, root)
    result_pin_status = write_deterministic(
        result_pin,
        f"{sha256_file(root / PROBE_RESULTS)}  {PROBE_RESULTS.name}\n".encode(),
    )
    return {
        "path": OUTPUT.as_posix(),
        "status": status,
        "sha256_status": pin_status,
        "probe_results_sha256_status": result_pin_status,
        "modules": len(document["modules"]),
    }


def check(index_path: Path, root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    try:
        document = load_v4(root)
        expected = mapping_document(index_path, root)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return [str(error)]
    if document != expected:
        errors.append(f"{OUTPUT.as_posix()}: differs from the measured probe projection")
    errors.extend(_check_pin(root, OUTPUT))
    errors.extend(_check_pin(root, PROBE_RESULTS))
    return errors


def _check_pin(root: Path, path: Path) -> list[str]:
    target = root / path
    pin = _checksum(path, root)
    if not target.is_file():
        return [f"{path.as_posix()}: missing"]
    if not pin.is_file():
        return [f"{pin.relative_to(root).as_posix()}: missing"]
    expected = f"{sha256_file(target)}  {target.name}\n"
    if pin.read_text(encoding="utf-8") != expected:
        return [f"{pin.relative_to(root).as_posix()}: stale sha256 pin"]
    return []
