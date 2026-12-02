"""Build the 0.5.0 acoustic sidecar covering all twelve admitted modules (#311).

Issue #311 rebuilt the strict module chain against catalog ``0.12.0``. The
pinned ``module_acoustics_v0.2.0.json`` (eleven modules) and the additive
``module_acoustics_v0.4.0.json`` (chevron v2) describe the previous chain, and
their measured values remain valid: the ``0.12.0`` accepted poetics keep every
probe input identical (scene, footprint, ceiling hint, floor height). Only the
catalog version, the accepted-record path and one style tag (``carpet`` became
``carpet_floor`` on chevron v2) changed.

This module therefore copies every measured value forward unchanged and
re-projects the acoustic tag, poetics reference and profile reference against
the chain-2 records. It does not run a probe. The copied values and their
source document are recorded per module under ``measurement_carry_forward``.

The new document is:

    godot_walk/room_catalog/module_acoustics_v0.5.0.json

It is the only current acoustic document; the older sidecars stay frozen as
history and are read here only as the measurement source.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from backfill_module_profiles import (
    CHEVRON_V2_MODULE_ID,
    LEGACY_MODULE_IDS,
    PROFILE_DIR,
    ExpectedProfile,
    _profiles_from_index,
)
from deterministic_json import (
    ROOT,
    repo_relative,
    sha256_file,
    write_deterministic,
)
from module_acoustics import derive_acoustic
from module_poetics_paths import SOURCE_ROOM_PREFIX

OUTPUT = Path("godot_walk/room_catalog/module_acoustics_v0.5.0.json")
LEGACY = Path("godot_walk/room_catalog/module_acoustics_v0.2.0.json")
EXTENSION = Path("godot_walk/room_catalog/module_acoustics_v0.4.0.json")
MEASUREMENT_SOURCES = (LEGACY, EXTENSION)
PROBE_VERSION = "room-acoustic-probe-#205"
GENERATOR_VERSION = "module-acoustics-0.5.0"
DISTANCE_TOLERANCE_M = 0.001
REVERB_TOLERANCE = 0.000001
MODULE_COUNT = 12
CHAIN2_MODULE_IDS = (*LEGACY_MODULE_IDS, CHEVRON_V2_MODULE_ID)


def _chain2_profile_path(entry: dict[str, Any], root: Path = ROOT) -> Path:
    """The chain-2 profile location, frozen for the 0.5.0 reproduction."""
    room_dir = entry.get("room_dir")
    if room_dir and room_dir.startswith(SOURCE_ROOM_PREFIX):
        return root / room_dir / "module_profile_v2.json"
    return root / PROFILE_DIR / f"{entry['module_id']}-v2.json"


def chain2_profiles(index_path: Path, root: Path = ROOT) -> list[ExpectedProfile]:
    """Reproduce the twelve chain-2 profiles from one explicit history index."""
    return _profiles_from_index(
        index_path, CHAIN2_MODULE_IDS, _chain2_profile_path, root
    )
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


def _measurements(root: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    """Resolve each measured record and the frozen document that carries it."""
    resolved: dict[str, tuple[Path, dict[str, Any]]] = {}
    for relative in MEASUREMENT_SOURCES:
        document = _load_json(root / relative)
        for key, record in document["modules"].items():
            if key in resolved:
                raise ValueError(f"{key}: measured record is duplicated")
            _validate_measurement(key, record)
            resolved[key] = (relative, record)
    return resolved


def _validate_measurement(key: str, record: Any) -> None:
    if not isinstance(record, dict):
        raise TypeError(f"{key}: measured record is malformed")
    probe = record.get("probe")
    if not isinstance(probe, dict):
        raise TypeError(f"{key}: measured record has no probe block")
    if probe.get("provenance") != "measured":
        raise ValueError(f"{key}: probe provenance is not measured")
    for field in METRIC_FIELDS:
        value = probe.get(field)
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{key}: {field} is not a finite measured number")


def _reference(path: Path, root: Path) -> dict[str, str]:
    return {"path": repo_relative(path, root), "sha256": sha256_file(path)}


def _probe_method(root: Path) -> dict[str, Any]:
    runs = []
    for relative in MEASUREMENT_SOURCES:
        document = _load_json(root / relative)
        method = document["probe_method"]
        runs.append(
            {
                "result": _reference(root / relative, root),
                "runner": method["runner"],
                "runner_version": method["runner_version"],
                "settings": method["settings"],
                "module_count": method["module_count"],
            }
        )
    return {
        "probe_version": PROBE_VERSION,
        "probe_script": _load_json(root / MEASUREMENT_SOURCES[0])["probe_method"][
            "probe_script"
        ],
        "runs": runs,
        "comparison": (
            "no probe was re-run for this rebuild; every measured value is "
            "copied unchanged from the listed frozen run"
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
            "reason": (
                "the 0.12.0 accepted poetics keep every probe input identical; "
                "only the catalog version and style-tag vocabulary changed"
            ),
        },
    }


def mapping_document(index_path: Path, root: Path = ROOT) -> dict[str, Any]:
    """Re-project the frozen measurements onto the chain-2 records.

    ``index_path`` is explicit because the v0.5.0 builder is history-only. There
    is no live index default; a caller that omits the index fails.
    """
    measurements = _measurements(root)
    modules = {}
    for module in chain2_profiles(index_path, root):
        key = f"{module.module_id}@{module.version}"
        resolved = measurements.get(key)
        if resolved is None:
            raise ValueError(f"{key}: no frozen measurement")
        measurement_path, measurement = resolved
        modules[key] = _module_record(module, measurement_path, measurement, root)
    if len(modules) != MODULE_COUNT:
        raise ValueError(f"expected {MODULE_COUNT} measured modules, found {len(modules)}")
    return {
        "generator": "godot_walk/scripts/module_acoustics_v5.py",
        "generator_version": GENERATOR_VERSION,
        "schema_version": 5,
        "issue": 311,
        "relationship_to_v0.2.0": (
            "superseding full-set record; module_acoustics_v0.2.0.json remains "
            "frozen as the measurement source for its eleven modules"
        ),
        "relationship_to_v0.4.0": (
            "superseding full-set record; module_acoustics_v0.4.0.json remains "
            "frozen as the measurement source for chevron v2"
        ),
        "supersedes": [_reference(root / path, root) for path in MEASUREMENT_SOURCES],
        "source_index": _reference(root / index_path, root),
        "probe_method": _probe_method(root),
        "reproducibility": {
            "distance_tolerance_m": DISTANCE_TOLERANCE_M,
            "openness_tolerance": 0.0,
            "reverb_parameter_tolerance": REVERB_TOLERANCE,
            "comparison": (
                "this rebuild copies the frozen probe values; the original "
                "Godot headless comparison is recorded in each source document"
            ),
        },
        "operator_listening": "pending",
        "modules": modules,
    }


def load_v5(root: Path = ROOT) -> dict[str, Any]:
    path = root / OUTPUT
    document = _load_json(path)
    if document.get("schema_version") != 5:
        raise ValueError(f"{OUTPUT.as_posix()} is not module_acoustics schema v5")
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
        document = load_v5(root)
        expected = mapping_document(index_path, root)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return [str(error)]
    if document != expected:
        errors.append(f"{OUTPUT.as_posix()}: differs from the derived chain-2 projection")
    errors.extend(_check_pin(root, OUTPUT))
    expected_keys = {
        f"{module.module_id}@{module.version}"
        for module in chain2_profiles(index_path, root)
    }
    if set(document.get("modules", {})) != expected_keys:
        errors.append(f"{OUTPUT.as_posix()}: module set is not the twelve admitted modules")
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
