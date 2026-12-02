"""Build the 0.6.0 acoustic sidecar covering all thirteen admitted modules (#318).

Issue #318 rebuilt the strict module chain against catalog ``0.14.0`` and added
the wooden-verdure-hall socket module. The ``0.5.0`` sidecar covers the twelve
modules of chain 2. Its values are re-projected, not re-measured: the ``0.14.0``
accepted poetics keep every probe input for those modules identical.

The wooden hall was admitted after the twelve-module measurement, so it has no
carry-forward source. It was probed once with the same ``room_acoustic_probe.gd``
(#205) method, the same head offset, ray count and settle frames, using the
existing versioned runner. The result is committed as evidence and copied here
unchanged. Its ``measurement_carry_forward`` block cites the probe result so the
fresh measurement and the copied values stay auditable.

The new document is:

    godot_walk/room_catalog/module_acoustics_v0.6.0.json

It is the only current acoustic document; the older sidecars stay frozen as
history and are read here only as measurement sources.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from backfill_module_profiles import (
    WOODEN_HALL_MODULE_ID,
    ExpectedProfile,
    expected_profiles_v3 as expected_profiles,
)
from deterministic_json import (
    ROOT,
    repo_relative,
    sha256_file,
    write_deterministic,
)
from module_acoustics import derive_acoustic
from module_acoustics_v5 import (
    METRIC_FIELDS,
    PROBE_VERSION,
    _load_json,
    _validate_measurement,
)

OUTPUT = Path("godot_walk/room_catalog/module_acoustics_v0.6.0.json")
PREDECESSOR = Path("godot_walk/room_catalog/module_acoustics_v0.5.0.json")
WOODEN_PROBE = Path(
    "godot_walk/evidence/2026-11-27-issue-318/"
    "module_acoustics_probe_results_wooden.json"
)
WOODEN_RUNNER = Path("godot_walk/scripts/probe_module_acoustics_v3.gd")
MEASUREMENT_SOURCES = (PREDECESSOR,)
GENERATOR_VERSION = "module-acoustics-0.6.0"
DISTANCE_TOLERANCE_M = 0.001
REVERB_TOLERANCE = 0.000001
MODULE_COUNT = 13
WOODEN_KEY = f"{WOODEN_HALL_MODULE_ID}@1"


def _checksum(path: Path, root: Path) -> Path:
    return root / Path(f"{path.as_posix()}.sha256")


def _measurements(root: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    """Resolve each measured record and the document that carries it."""
    resolved: dict[str, tuple[Path, dict[str, Any]]] = {}
    for relative in MEASUREMENT_SOURCES:
        document = _load_json(root / relative)
        for key, record in document["modules"].items():
            if key in resolved:
                raise ValueError(f"{key}: measured record is duplicated")
            _validate_measurement(key, record)
            resolved[key] = (relative, record)
    wooden = _wooden_measurement(root)
    if WOODEN_KEY in resolved:
        raise ValueError(f"{WOODEN_KEY}: measured record is duplicated")
    resolved[WOODEN_KEY] = (WOODEN_PROBE, wooden)
    return resolved


def _wooden_measurement(root: Path) -> dict[str, Any]:
    document = _load_json(root / WOODEN_PROBE)
    if document.get("schema_version") != 1:
        raise TypeError(f"{WOODEN_PROBE}: unsupported probe schema")
    if document.get("probe_version") != PROBE_VERSION:
        raise TypeError(f"{WOODEN_PROBE}: unsupported probe version")
    modules = document.get("modules")
    if not isinstance(modules, dict) or set(modules) != {WOODEN_KEY}:
        raise TypeError(
            f"{WOODEN_PROBE}: probe output must contain exactly {WOODEN_KEY}"
        )
    raw = modules[WOODEN_KEY]
    metrics = raw.get("metrics")
    if not isinstance(metrics, dict):
        raise TypeError(f"{WOODEN_KEY}: probe result is malformed")
    for field in METRIC_FIELDS:
        value = metrics.get(field)
        if not isinstance(value, (int, float)):
            raise TypeError(f"{WOODEN_KEY}: {field} is not a finite measured number")
        if not math.isfinite(value):
            raise ValueError(f"{WOODEN_KEY}: {field} is not a finite measured number")
    if raw.get("sample_method") != "accepted_footprint_area_centroid":
        raise ValueError(f"{WOODEN_KEY}: unsupported probe sample method")
    sample_point = raw.get("sample_point_m")
    if not isinstance(sample_point, list) or len(sample_point) != 3:
        raise TypeError(f"{WOODEN_KEY}: probe sample point is missing")
    probe = dict(metrics)
    probe.update(
        {
            "probe_version": PROBE_VERSION,
            "provenance": "measured",
            "sample_points": [
                {
                    "method": raw["sample_method"],
                    "position_m": sample_point,
                    "floor_y_m": raw["floor_y_m"],
                    "ceiling_hint_m": raw["ceiling_hint_m"],
                }
            ],
            "evidence": [
                {
                    "path": WOODEN_PROBE.as_posix(),
                    "sha256": sha256_file(root / WOODEN_PROBE),
                }
            ],
        }
    )
    _validate_measurement(WOODEN_KEY, {"probe": probe})
    return {"probe": probe}


def _reference(path: Path, root: Path) -> dict[str, str]:
    return {"path": repo_relative(path, root), "sha256": sha256_file(path)}


def _probe_method(root: Path) -> dict[str, Any]:
    document = _load_json(root / PREDECESSOR)
    wooden = _load_json(root / WOODEN_PROBE)
    runner = document["probe_method"]["runs"][0]["runner"]
    return {
        "probe_version": PROBE_VERSION,
        "probe_script": document["probe_method"]["probe_script"],
        "runs": [
            {
                "result": _reference(root / PREDECESSOR, root),
                "runner": runner,
                "runner_version": document["probe_method"]["runs"][0][
                    "runner_version"
                ],
                "settings": document["probe_method"]["runs"][0]["settings"],
                "module_count": document["probe_method"]["runs"][0]["module_count"],
            },
            {
                "result": _reference(root / WOODEN_PROBE, root),
                "runner": _reference(root / WOODEN_RUNNER, root),
                "runner_version": wooden["runner_version"],
                "settings": wooden["settings"],
                "module_count": len(wooden["modules"]),
            },
        ],
        "comparison": (
            "the twelve chain-2 modules copy their probe values unchanged from "
            "the frozen 0.5.0 sidecar; the wooden hall copies one fresh headless "
            "probe result recorded in the listed evidence file"
        ),
    }


def _module_record(
    module: ExpectedProfile,
    measurement_path: Path,
    measurement: dict[str, Any],
    root: Path,
) -> dict[str, Any]:
    poetics_reference = module.record["poetics_ref"]
    poetics_path = root / poetics_reference["path"]
    poetics = _load_json(poetics_path)
    profile_path = module.path
    profile = _load_json(profile_path)
    acoustic, evidence = derive_acoustic(poetics["poetics"]["style_tags"])
    key = f"{module.module_id}@{module.version}"
    probe = json.loads(json.dumps(measurement["probe"]))
    if len(probe["evidence"]) != 1:
        raise ValueError(f"{key}: expected exactly one frozen probe evidence entry")
    if key == WOODEN_KEY:
        reason = (
            "the wooden hall has no earlier measurement; this record copies the "
            "one fresh probe result, recorded in the evidence file, unchanged"
        )
    else:
        reason = (
            "the 0.14.0 accepted poetics keep every probe input identical; "
            "only the catalog version and chain names changed"
        )
    return {
        "acoustic": acoustic,
        "evidence": evidence,
        "poetics": poetics_reference,
        "profile": {
            "path": repo_relative(profile_path, root),
            "sha256": sha256_file(profile_path),
        },
        "probe": probe,
        "absorption": dict(profile["acoustics"]["absorption"]),
        "measurement_carry_forward": {
            "source": repo_relative(root / measurement_path, root),
            "source_sha256": sha256_file(root / measurement_path),
            "module_key": key,
            "values_changed": False,
            "reason": reason,
        },
    }


def mapping_document(index_path: Path, root: Path = ROOT) -> dict[str, Any]:
    """Re-project the frozen measurements onto the chain-3 records.

    ``index_path`` is explicit because the v0.6.0 builder is history-only. There
    is no live index default; a caller that omits the index fails.
    """
    measurements = _measurements(root)
    modules = {}
    for module in expected_profiles(root, index_path):
        key = f"{module.module_id}@{module.version}"
        resolved = measurements.get(key)
        if resolved is None:
            raise ValueError(f"{key}: no frozen measurement")
        measurement_path, measurement = resolved
        modules[key] = _module_record(module, measurement_path, measurement, root)
    if len(modules) != MODULE_COUNT:
        raise ValueError(f"expected {MODULE_COUNT} measured modules, found {len(modules)}")
    return {
        "generator": "godot_walk/scripts/module_acoustics_v6.py",
        "generator_version": GENERATOR_VERSION,
        "schema_version": 6,
        "issue": 318,
        "relationship_to_v0.5.0": (
            "superseding full-set record; module_acoustics_v0.5.0.json remains "
            "frozen as the measurement source for its twelve modules"
        ),
        "supersedes": [_reference(root / path, root) for path in MEASUREMENT_SOURCES],
        "source_index": _reference(root / index_path, root),
        "probe_method": _probe_method(root),
        "reproducibility": {
            "distance_tolerance_m": DISTANCE_TOLERANCE_M,
            "openness_tolerance": 0.0,
            "reverb_parameter_tolerance": REVERB_TOLERANCE,
            "comparison": (
                "this rebuild copies frozen probe values and one fresh headless "
                "probe; the original Godot runs are recorded in the source "
                "documents"
            ),
        },
        "operator_listening": "pending",
        "modules": modules,
    }


def load_v6(root: Path = ROOT) -> dict[str, Any]:
    path = root / OUTPUT
    document = _load_json(path)
    if document.get("schema_version") != 6:
        raise ValueError(f"{OUTPUT.as_posix()} is not module_acoustics schema v6")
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
    return {
        "path": OUTPUT.as_posix(),
        "status": status,
        "sha256_status": pin_status,
        "modules": len(document["modules"]),
    }


def check(index_path: Path, root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    try:
        document = load_v6(root)
        expected = mapping_document(index_path, root)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return [str(error)]
    if document != expected:
        errors.append(f"{OUTPUT.as_posix()}: differs from the derived chain-3 projection")
    errors.extend(_check_pin(root, OUTPUT))
    expected_keys = {
        f"{module.module_id}@{module.version}"
        for module in expected_profiles(root, index_path)
    }
    if set(document.get("modules", {})) != expected_keys:
        errors.append(
            f"{OUTPUT.as_posix()}: module set is not the thirteen admitted modules"
        )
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
