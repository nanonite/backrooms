"""Build and validate consolidated module metadata snapshots (issue 229)."""

from __future__ import annotations

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

from deterministic_json import (
    ROOT,
    canonical_bytes,
    repository_state,
    sha256_bytes,
    sha256_file,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import operator_approval_receipts as receipts

CATALOG = Path("godot_walk/room_catalog")
OUTPUT = CATALOG / "module_metadata"
SCHEMA = CATALOG / "module_metadata.schema.json"
ACOUSTICS = CATALOG / "module_acoustics_v0.2.0.json"
# The strict module-metadata record needs measured acoustics and the full layer
# set. A source room that only has accepted poetics gets a map-template
# projection instead; it is the same file the template layer reads, but it
# carries its own version so the eleven-record contract is not widened.
MAP_PROJECTION_VERSION = "module-metadata-map-projection-0.1.0"
ACOUSTIC_FIELDS = (
    "mean_distance_m",
    "max_distance_m",
    "ceiling_height_m",
    "openness",
    "room_size",
    "damping",
    "wet",
    "predelay_msec",
)
MEASURED_FIELDS = frozenset(ACOUSTIC_FIELDS[:4])
CEILING_LIMITATION = "The up-ray ceiling estimate is capped by the profile ceiling hint; it is not an uncapped ceiling measurement."


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _relative(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _reference(path: Path, root: Path) -> dict[str, str]:
    return {"path": _relative(path, root), "sha256": sha256_file(path)}


def _is_authored(item: dict[str, Any], root: Path) -> bool:
    if "origin" in item:
        return item["origin"] == "authored_kit"
    return (
        item["profile"]
        .resolve()
        .is_relative_to((root / CATALOG / "module_profiles").resolve())
    )


def _output_path(item: dict[str, Any], root: Path) -> Path:
    if _is_authored(item, root):
        return root / OUTPUT / f"{item['module_id']}-v1.json"
    try:
        relative_profile = item["profile"].resolve().relative_to(root.resolve())
    except ValueError:
        relative_profile = item["profile"].resolve().relative_to(ROOT.resolve())
    return (root / relative_profile).parent / "module_metadata.json"


def build_map_projection(
    entry: dict[str, Any], poetics_path: Path, root: Path = ROOT
) -> dict[str, Any]:
    """The map-template record for a source room that has accepted poetics only.

    It carries the profile the template layer reads (shape, mood and the
    absorption placeholder) and points at the accepted poetics record. It is
    deliberately not a `module-metadata-1.0.0` record: the measured acoustics,
    surface descriptor and T6 overlay do not exist for the module yet.
    """
    from module_profile import build_profile

    poetics = _load(poetics_path)
    profile = build_profile(
        poetics,
        _relative(poetics_path, root),
        entry,
        poetics["catalog_snapshot_sha256"],
        root,
    )
    poetics_ref = _reference(poetics_path, root)
    return {
        "metadata_version": MAP_PROJECTION_VERSION,
        "module_id": entry["module_id"],
        "origin": "source_room",
        "space_kind": "enclosed",
        "registration_accepted": False,
        "scale_calibrated": False,
        "poetics_ref": poetics_ref,
        "source_layers": {"poetics": poetics_ref},
        "profile": profile,
        "acoustics": {
            "committed_block": {
                "acoustic": profile["acoustics"]["tag"],
                "absorption": profile["acoustics"]["absorption"],
                "probe": profile["acoustics"]["probe"],
            }
        },
        "limitations": [
            "Map-template projection only: no measured acoustic probe exists for this module.",
            "No module_surface_palette_v1 or module_profile_t6_v1 sidecar exists for this module.",
            "The strict module-metadata-1.0.0 record remains a follow-up once those layers exist.",
        ],
    }


def _record_candidates(root: Path = ROOT) -> list[Path]:
    authored = (root / OUTPUT).glob("*-v1.json")
    sources = root.glob(
        "godot_walk/source_library/sources/*/rooms/*/module_metadata.json"
    )
    return sorted([*authored, *sources])


def _record_version(path: Path) -> str | None:
    try:
        record = _load(path)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    version = record.get("metadata_version") if isinstance(record, dict) else None
    return version if isinstance(version, str) else None


def projection_paths(root: Path = ROOT) -> list[Path]:
    """Map-template projections, which are not the strict eleven-record set."""
    return [
        path for path in _record_candidates(root)
        if _record_version(path) == MAP_PROJECTION_VERSION
    ]


def record_paths(root: Path = ROOT) -> list[Path]:
    projections = set(projection_paths(root))
    return [path for path in _record_candidates(root) if path not in projections]


def _record_coverage_errors(
    paths: list[Path], expected: dict[str, Path], root: Path
) -> list[str]:
    errors: list[str] = []
    seen: dict[str, Path] = {}
    for path in paths:
        try:
            record = _load(path)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            errors.append(f"{path}: cannot read module id: {error}")
            continue
        module_id = record.get("module_id") if isinstance(record, dict) else None
        if not isinstance(module_id, str):
            errors.append(f"{path}: module_id must be a string")
            continue
        if module_id in seen:
            errors.append(
                f"{path}: duplicate module record for {module_id}; also at {seen[module_id]}"
            )
        seen[module_id] = path
        expected_path = expected.get(module_id)
        if expected_path is None:
            errors.append(f"{path}: module_id {module_id} is not admitted")
        elif path.resolve() != expected_path.resolve():
            errors.append(
                f"{path}: record for {module_id} must be at {expected_path.relative_to(root)}"
            )
    for module_id, expected_path in expected.items():
        if module_id not in seen:
            errors.append(
                f"{expected_path.relative_to(root)}: missing record for admitted module {module_id}"
            )
    return errors


def _module_inputs(root: Path) -> list[dict[str, Any]]:
    profiles = list((root / CATALOG / "module_profiles").glob("*.json"))
    profiles = [
        p for p in profiles if "-t6-" not in p.name and "-lighting-scale-" not in p.name
    ]
    profiles.extend(
        root.glob("godot_walk/source_library/sources/*/rooms/*/module_profile_v1.json")
    )
    descriptors = list((root / CATALOG / "module_surface_palettes").glob("*.json"))
    descriptors.extend(
        root.glob(
            "godot_walk/source_library/sources/*/rooms/*/module_surface_palette_v1.json"
        )
    )
    t6_files = list((root / CATALOG / "module_profiles").glob("*-t6-v1.json"))
    t6_files.extend(
        root.glob(
            "godot_walk/source_library/sources/*/rooms/*/module_profile_t6_v1.json"
        )
    )
    by_id = lambda paths: {_load(path)["module_id"]: path for path in paths}
    descriptor_by_id, t6_by_id = by_id(descriptors), by_id(t6_files)
    acoustic_index = _load(root / ACOUSTICS)["modules"]
    result = []
    for profile_path in sorted(profiles):
        profile = _load(profile_path)
        module_id = profile["module_id"]
        acoustic_key = f"{module_id}@1"
        if acoustic_key not in acoustic_index:
            continue
        descriptor_path = descriptor_by_id.get(module_id)
        if descriptor_path is None or module_id not in t6_by_id:
            continue
        base = profile_path.parent
        poetics = acoustic_index[acoustic_key]["poetics"]["path"]
        overlay = base / f"{module_id}-v1-lighting-scale-v1.json"
        if not overlay.exists():
            source_root = base.parents[1] if base.name != "module_profiles" else base
            overlay = source_root / "source_lighting_scale_v1.json"
        if not overlay.exists():
            overlay = None
        result.append(
            {
                "module_id": module_id,
                "profile": profile_path,
                "descriptor": descriptor_path,
                "t6": t6_by_id[module_id],
                "poetics": root / poetics,
                "overlay": overlay,
                "acoustic_key": acoustic_key,
                "origin": "authored_kit"
                if profile_path.parent == root / CATALOG / "module_profiles"
                else "source_room",
            }
        )
    return result


def _mapping_table_ref(root: Path) -> dict[str, str]:
    return _reference(root / receipts.MAPPING_TABLE_PATH, root)


def _pointer(document: Any, pointer: str) -> Any:
    value = document
    for part in pointer.strip("/").split("/"):
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def _approval(
    path: str,
    field: str,
    root: Path,
    receipt_cache: tuple[dict[str, Any], ...] | None = None,
) -> dict[str, Any] | None:
    return receipts.operator_approval_for_field(path, field, root, receipt_cache)


def _leaf_paths(document: Any, prefix: str = "") -> list[str]:
    """Return concrete JSON pointers for every scalar leaf in a layer."""
    if isinstance(document, dict):
        return [
            leaf
            for key, value in document.items()
            for leaf in _leaf_paths(value, f"{prefix}/{key}")
        ]
    if isinstance(document, list):
        return [
            leaf
            for index, value in enumerate(document)
            for leaf in _leaf_paths(value, f"{prefix}/{index}")
        ]
    return [prefix or "/"]


def _record_path_for_source(layer: str, source_field: str) -> str:
    if layer == "profile":
        return f"profile{source_field}"
    if layer == "descriptor":
        return f"surfaces{source_field}"
    if layer == "t6":
        return f"t6{source_field}"
    if layer == "acoustics":
        relative = source_field.split("/", 3)[-1]
        if relative.startswith("probe/"):
            field = relative.removeprefix("probe/")
            if field == "provenance":
                return "acoustics.committed_block.probe.provenance"
            if field in ACOUSTIC_FIELDS:
                return f"acoustics.fields.{field}.value"
        return f"acoustics.committed_block.{relative}"
    if layer == "lighting_scale":
        return f"lighting_scale.overlay{source_field}"
    return f"source_layers.{layer}.sha256"


def _record_paths_for_source(layer: str, source_field: str) -> list[str]:
    primary = _record_path_for_source(layer, source_field)
    if layer != "acoustics" or "/probe/" not in source_field:
        return [primary]
    field = source_field.rsplit("/", 1)[-1]
    if field not in ACOUSTIC_FIELDS:
        return [primary]
    return [primary, f"acoustics.committed_block.probe.{field}"]


def _derive_layer_locks(
    locks: dict[str, Any],
    layer: str,
    path: str,
    document: Any,
    root: Path,
    source_prefix: str = "",
    receipt_cache: tuple[dict[str, Any], ...] | None = None,
) -> None:
    source_document = document
    source = _load(root / path)
    for leaf in _leaf_paths(document):
        source_field = f"{source_prefix}{leaf}"
        if layer == "descriptor" and source_field.endswith("/palette_id"):
            continue
        approval = _approval(path, source_field, root, receipt_cache)
        if approval is None:
            continue
        record_path = _record_path_for_source(layer, source_field)
        lock_name = f"{layer}:{source_field}"
        if layer == "lighting_scale" and path.endswith("source_lighting_scale_v1.json"):
            record_path = "lighting_scale.overlay_ref.sha256"
            value = _reference(root / path, root)["sha256"]
        elif layer == "poetics":
            value = _reference(root / path, root)["sha256"]
        else:
            value = _pointer(source_document, leaf)
        receipt_path = (
            root / receipts.RECEIPT_DIR / f"issue-{approval['issue_id']}.json"
        )
        record_paths = (
            [record_path]
            if layer == "poetics"
            or (
                layer == "lighting_scale"
                and path.endswith("source_lighting_scale_v1.json")
            )
            else _record_paths_for_source(layer, source_field)
        )
        locks[lock_name] = {
            "receipt": _reference(receipt_path, root),
            "source_path": path,
            "source_field": source_field,
            "record_value_path": record_path,
            "record_value_paths": record_paths,
            "value": value,
            **(
                {"source_value": _pointer(source, source_field)}
                if value != _pointer(source, source_field)
                else {}
            ),
        }


def _build(item: dict[str, Any], root: Path) -> dict[str, Any]:
    paths = {key: item[key] for key in ("profile", "descriptor", "t6", "poetics")}
    paths["acoustics"] = root / ACOUSTICS
    if item["overlay"] is not None:
        paths["lighting_scale"] = item["overlay"]
    source_layers = {key: _reference(path, root) for key, path in paths.items()}
    profile, surfaces, t6 = (
        _load(item[key]) for key in ("profile", "descriptor", "t6")
    )
    acoustic_record = _load(root / ACOUSTICS)["modules"][item["acoustic_key"]]
    probe = acoustic_record["probe"]
    poetics_ref = _reference(item["poetics"], root)
    approval_refs: dict[str, Any] = {}
    locks: dict[str, Any] = {}
    receipt_cache = receipts.valid_receipts(root)
    for layer, document in (("profile", profile), ("descriptor", surfaces), ("t6", t6)):
        _derive_layer_locks(
            locks,
            layer,
            source_layers[layer]["path"],
            document,
            root,
            receipt_cache=receipt_cache,
        )
    _derive_layer_locks(
        locks,
        "poetics",
        source_layers["poetics"]["path"],
        _load(item["poetics"]),
        root,
        receipt_cache=receipt_cache,
    )
    _derive_layer_locks(
        locks,
        "acoustics",
        source_layers["acoustics"]["path"],
        acoustic_record,
        root,
        f"/modules/{item['acoustic_key']}",
        receipt_cache=receipt_cache,
    )
    if item["overlay"] is not None:
        overlay = _load(item["overlay"])
        overlay_path = source_layers["lighting_scale"]["path"]
        source_level_overlay = item["overlay"].name == "source_lighting_scale_v1.json"
        _derive_layer_locks(locks, "lighting_scale", overlay_path, overlay, root)
        lighting_scale = (
            {"state": "source_overlay", "overlay_ref": source_layers["lighting_scale"]}
            if source_level_overlay
            else {"state": "overlay", "overlay": overlay}
        )
    else:
        lighting_scale = {
            "state": "not_reviewed_uncalibrated",
            "overlay": None,
            "registration_accepted": False,
            "scale_calibrated": False,
        }
    for name, lock in locks.items():
        approval_refs[name] = lock["receipt"]
    inputs = {**source_layers, "approval_refs": approval_refs}
    if any(
        lock["receipt"]["path"].endswith("issue-217.json") for lock in locks.values()
    ):
        inputs["mapping_table"] = _mapping_table_ref(root)
    fields = {}
    for name in ACOUSTIC_FIELDS:
        state = "measured" if name in MEASURED_FIELDS else "derived"
        provenance = {
            "kind": state,
            "source": f"{source_layers['acoustics']['path']}#/modules/{item['acoustic_key']}/probe/{name}",
        }
        if name == "ceiling_height_m":
            provenance["limitation"] = CEILING_LIMITATION
        if state == "derived":
            provenance["basis"] = (
                ["mean_distance_m"]
                if name == "predelay_msec"
                else ["mean_distance_m", "ceiling_height_m"]
                if name == "room_size"
                else ["mean_distance_m", "ceiling_height_m", "openness"]
            )
            provenance["method"] = {
                "room_size": "clamp(0.10 + 0.78 * clamp(mean_distance_m / 10.0, 0, 1) + 0.12 * clamp((ceiling_height_m - 2.2) / (6.0 - 2.2), 0, 1), 0, 1)",
                "damping": "clamp(0.22 + 0.48 * wall_size + 0.18 * height_size + 0.12 * openness, 0, 1)",
                "wet": "clamp((0.18 + 0.48 * wall_size + 0.14 * height_size) * (1.0 - 0.35 * openness), 0, 0.75)",
                "predelay_msec": "clamp(mean_distance_m / 343.0 * 1000.0, 1.0, 50.0)",
            }[name]
            if name in {"damping", "wet"}:
                provenance["intermediate_definitions"] = {
                    "wall_size": "clamp(mean_distance_m / 10.0, 0, 1)",
                    "height_size": "clamp((ceiling_height_m - 2.2) / (6.0 - 2.2), 0, 1)",
                }
            provenance["mapping_source"] = (
                "godot_walk/scripts/room_acoustic_probe.gd#map_metrics"
            )
        fields[name] = {
            "value": probe[name],
            "provenance": provenance,
            "committed_block_label": probe["provenance"],
        }
    return {
        "metadata_version": "module-metadata-1.0.0",
        "module_id": item["module_id"],
        "origin": item["origin"]
        if "origin" in item
        else "authored_kit"
        if _is_authored(item, root)
        else "source_room",
        "space_kind": "enclosed",
        "registration_accepted": False,
        "scale_calibrated": False,
        "poetics_ref": poetics_ref,
        "source_layers": source_layers,
        "inputs": inputs,
        "approval_refs": approval_refs,
        "locks": locks,
        "profile": profile,
        "surfaces": surfaces,
        "lighting_scale": lighting_scale,
        "t6": t6,
        "acoustics": {"committed_block": acoustic_record, "fields": fields},
    }


def _record_path_for_lock(name: str, lock: dict[str, Any]) -> str:
    if lock.get("record_value_path"):
        return lock["record_value_path"]
    if name.startswith("acoustics.fields."):
        return f"{name}.value"
    if name in {"acoustics.acoustic", "acoustics.absorption"}:
        return f"acoustics.committed_block.{name.removeprefix('acoustics.')}"
    if name.startswith("lighting_scale."):
        return f"lighting_scale.overlay.{name.removeprefix('lighting_scale.')}"
    return name


def _dotted_value(document: Any, path: str) -> Any:
    missing = object()
    value = document
    segments = path.strip("/").replace("/", ".").split(".")
    for segment in segments:
        if isinstance(value, dict) and segment in value:
            value = value[segment]
        elif (
            isinstance(value, list) and segment.isdigit() and int(segment) < len(value)
        ):
            value = value[int(segment)]
        else:
            return missing
    return value


def _locked_value_errors(
    existing: dict[str, Any], current: dict[str, Any], target: Path, root: Path = ROOT
) -> list[str]:
    errors = []
    receipt_cache = receipts.valid_receipts(root)
    saved_locks = existing.get("locks", {})
    current_locks = current.get("locks", {})
    for name, current_lock in current_locks.items():
        if name in saved_locks:
            continue
        legacy = next(
            (
                lock
                for lock in saved_locks.values()
                if lock.get("source_path") == current_lock.get("source_path")
                and lock.get("source_field") == current_lock.get("source_field")
            ),
            None,
        )
        if legacy is None:
            errors.append(f"{target}: saved record is missing approved lock {name}")
            for path in current_lock.get(
                "record_value_paths", [current_lock.get("record_value_path", name)]
            ):
                if _dotted_value(existing, path) != current_lock.get("value"):
                    errors.append(
                        f"{target}: saved record value differs from approved input for {name}"
                    )
    for name, saved_lock in saved_locks.items():
        current_lock = current_locks.get(name)
        if current_lock is None:
            current_lock = next(
                (
                    candidate
                    for candidate in current.get("locks", {}).values()
                    if candidate.get("source_path") == saved_lock.get("source_path")
                    and candidate.get("source_field", "").startswith(
                        saved_lock.get("source_field", "") + "/"
                    )
                ),
                None,
            )
            try:
                source_value = _pointer(
                    _load(root / saved_lock["source_path"]), saved_lock["source_field"]
                )
            except (OSError, KeyError, TypeError, ValueError):
                source_value = saved_lock.get("value")
            if (
                current_lock is None
                and _approval(
                    saved_lock.get("source_path", ""),
                    saved_lock.get("source_field", ""),
                    root,
                    receipt_cache,
                )
                is None
            ):
                errors.append(
                    f"{target}: locked input changed or lost approval for {name}"
                )
            elif source_value != saved_lock.get("value"):
                errors.append(f"{target}: locked input changed underneath {name}")
            if _dotted_value(
                existing, saved_lock.get("record_value_path", name)
            ) != saved_lock.get("value"):
                errors.append(
                    f"{target}: saved locked record value was edited for {name}"
                )
            continue
        saved_path = _record_path_for_lock(name, saved_lock)
        record_paths = saved_lock.get("record_value_paths", [saved_path])
        for record_path in record_paths:
            if _dotted_value(existing, record_path) != saved_lock.get("value"):
                errors.append(
                    f"{target}: saved locked record value was edited for {name} at {record_path}"
                )
        if current_lock.get("record_value_path", saved_path) != saved_path:
            errors.append(f"{target}: locked record field changed for {name}")
        for record_path in current_lock.get("record_value_paths", [saved_path]):
            if _dotted_value(existing, record_path) != saved_lock.get("value"):
                errors.append(
                    f"{target}: saved locked record value was edited for {name} at {record_path}"
                )
        for field in ("receipt", "source_path", "source_field", "value"):
            if saved_lock.get(field) != current_lock.get(field):
                errors.append(f"{target}: locked input changed underneath {name}")
                break
    return errors


def generate(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    candidates = []
    try:
        module_inputs = _module_inputs(root)
    except Exception as error:
        return [f"cannot determine admitted module set: {error}"]
    if len(module_inputs) != 11:
        return [
            f"module_metadata generation requires 11 admitted modules, found {len(module_inputs)}"
        ]
    module_ids = [item["module_id"] for item in module_inputs]
    if len(set(module_ids)) != len(module_ids):
        return ["module_metadata generation found duplicate admitted module IDs"]
    for item in module_inputs:
        record = _build(item, root)
        target = _output_path(item, root)
        if target.exists():
            try:
                existing = _load(target)
                errors.extend(_locked_value_errors(existing, record, target, root))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
                errors.append(f"{target}: cannot read existing record: {error}")
        candidates.append((target, canonical_bytes(record)))
    if errors:
        return errors
    for target, data in candidates:
        pin = target.with_suffix(target.suffix + ".sha256")
        expected_pin = sha256_bytes(data) + "\n"
        if (
            target.is_file()
            and target.read_bytes() == data
            and pin.is_file()
            and pin.read_text(encoding="ascii") == expected_pin
        ):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        pin.write_text(expected_pin, encoding="ascii")
    return []


def validate_record(
    record: dict[str, Any], root: Path = ROOT, path: Path | None = None
) -> list[str]:
    try:
        return _validate_record(record, root, path)
    except Exception as error:
        return [f"cannot validate module metadata record: {error}"]


def _validate_record(record: Any, root: Path, path: Path | None) -> list[str]:
    errors: list[str] = []
    if not isinstance(record, dict):
        return ["module metadata record must be an object"]
    source_layers = record.get("source_layers")
    inputs = record.get("inputs")
    approvals = record.get("approval_refs")
    if not isinstance(source_layers, dict):
        errors.append("source_layers must be an object")
        source_layers = {}
    if not isinstance(inputs, dict):
        errors.append("inputs must be an object containing every source reference")
        inputs = {}
    if not isinstance(approvals, dict):
        errors.append("approval_refs must be an object")
        approvals = {}
    for name, reference in source_layers.items():
        if inputs.get(name) != reference:
            errors.append(f"inputs omits or differs from source_layers.{name}")
    if inputs.get("poetics") != record.get("poetics_ref"):
        errors.append("inputs omits or differs from poetics_ref")
    if inputs.get("approval_refs") != approvals:
        errors.append("inputs omits or differs from approval_refs")
    references = [value for key, value in inputs.items() if key != "approval_refs"]
    references.extend(
        inputs.get("approval_refs", {}).values()
        if isinstance(inputs.get("approval_refs"), dict)
        else []
    )
    for reference in references:
        if not isinstance(reference, dict):
            errors.append("input reference must be an object")
            continue
        try:
            input_path = root / reference.get("path", "")
            if sha256_file(input_path) != reference.get("sha256"):
                errors.append(f"stale input hash: {reference.get('path')}")
        except (OSError, ValueError, TypeError):
            errors.append(f"missing or unreadable input: {reference.get('path')}")
    errors.extend(_section_source_errors(record, root))
    if path is not None:
        pin = path.with_suffix(path.suffix + ".sha256")
        try:
            expected = pin.read_text(encoding="ascii").strip()
            if expected != sha256_file(path):
                errors.append("detached sha256 pin does not match record")
        except (OSError, UnicodeDecodeError, ValueError, TypeError):
            errors.append("detached sha256 pin is missing or unreadable")
    return errors


def _palette_errors(record: dict[str, Any], root: Path) -> list[str]:
    try:
        registry = _load(root / CATALOG / "material_palettes/palettes-0.3.0.json")
        known = {palette["palette_id"] for palette in registry["palettes"]}
    except (OSError, KeyError, TypeError, ValueError) as error:
        return [f"cannot load palette registry: {error}"]
    errors = []
    surfaces = record.get("surfaces", {}).get("surfaces", {})
    if not isinstance(surfaces, dict):
        return ["surfaces.surfaces must be an object"]
    for surface, entry in surfaces.items():
        if not isinstance(entry, dict):
            continue
        palette_id = entry.get("palette_id")
        if palette_id is not None and (
            not isinstance(palette_id, str) or palette_id not in known
        ):
            errors.append(
                f"surfaces.surfaces.{surface}.palette_id is not in palettes-0.3.0.json: {palette_id}"
            )
    return errors


def _section_source_errors(record: dict[str, Any], root: Path) -> list[str]:
    errors: list[str] = []
    layers = record.get("source_layers", {})
    try:
        documents = {
            name: _load(root / reference["path"]) for name, reference in layers.items()
        }
        acoustic_root = documents["acoustics"]
        module_key = f"{record['module_id']}@1"
        acoustic = acoustic_root["modules"][module_key]
        expected_sections = {
            "profile": documents["profile"],
            "surfaces": documents["descriptor"],
            "t6": documents["t6"],
        }
        for section, expected in expected_sections.items():
            if record.get(section) != expected:
                errors.append(f"{section} differs from its source layer")
        for section in ("profile", "surfaces", "t6"):
            if expected_sections[section].get("module_id") != record.get("module_id"):
                errors.append(f"{section} module_id differs from the metadata record")
        errors.extend(_source_layer_schema_errors(documents, root))
        if record.get("poetics_ref") != acoustic.get("poetics"):
            errors.append("poetics_ref differs from the acoustics layer reference")
        if record.get("acoustics", {}).get("committed_block") != acoustic:
            errors.append(
                "acoustics.committed_block differs from the committed acoustics layer"
            )
        errors.extend(_acoustic_field_errors(record, acoustic))
        errors.extend(_lighting_source_errors(record, layers, documents, root))
        errors.extend(_locked_source_errors(record, root))
        errors.extend(_expected_lock_errors(record, root))
        if any(
            lock.get("receipt", {}).get("path", "").endswith("issue-217.json")
            for lock in record.get("locks", {}).values()
        ):
            if record.get("inputs", {}).get("mapping_table") != _mapping_table_ref(
                root
            ):
                errors.append(
                    "inputs omits or has a stale issue-217 material mapping table reference"
                )
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        KeyError,
        TypeError,
        ValueError,
    ) as error:
        errors.append(f"cannot compare metadata sections with source layers: {error}")
    return errors


def _acoustic_field_errors(
    record: dict[str, Any], acoustic: dict[str, Any]
) -> list[str]:
    errors = []
    probe = acoustic.get("probe", {})
    fields = record.get("acoustics", {}).get("fields", {})
    if not isinstance(fields, dict) or set(fields) != set(ACOUSTIC_FIELDS):
        return ["acoustics.fields must contain every measured and derived probe field"]
    for name in ACOUSTIC_FIELDS:
        field = fields.get(name)
        expected_kind = "measured" if name in MEASURED_FIELDS else "derived"
        if not isinstance(field, dict) or field.get("value") != probe.get(name):
            errors.append(
                f"acoustics.fields.{name}.value differs from the committed probe value"
            )
            continue
        provenance = field.get("provenance")
        if not isinstance(provenance, dict) or provenance.get("kind") != expected_kind:
            errors.append(
                f"acoustics.fields.{name}.provenance.kind must be {expected_kind}"
            )
        expected_source = (
            f"{record.get('source_layers', {}).get('acoustics', {}).get('path')}"
            f"#/modules/{record.get('module_id')}@1/probe/{name}"
        )
        if (
            not isinstance(provenance, dict)
            or provenance.get("source") != expected_source
        ):
            errors.append(f"acoustics.fields.{name}.provenance.source is incorrect")
        if expected_kind == "derived":
            expected_basis = {
                "room_size": ["mean_distance_m", "ceiling_height_m"],
                "predelay_msec": ["mean_distance_m"],
            }.get(name, ["mean_distance_m", "ceiling_height_m", "openness"])
            if (
                not provenance.get("method")
                or not provenance.get("mapping_source")
                or provenance.get("basis") != expected_basis
            ):
                errors.append(
                    f"acoustics.fields.{name} is missing its basis or derivation method"
                )
        if name == "ceiling_height_m" and "capped" not in provenance.get(
            "limitation", ""
        ):
            errors.append(
                "acoustics.fields.ceiling_height_m is missing the capped up-ray limitation"
            )
        if field.get("committed_block_label") != probe.get("provenance"):
            errors.append(
                f"acoustics.fields.{name} lost the literal committed block label"
            )
    return errors


def _source_layer_schema_errors(documents: dict[str, Any], root: Path) -> list[str]:
    from jsonschema import Draft202012Validator

    errors = []
    schema_paths = {
        "profile": CATALOG / "module_profile.schema.json",
        "t6": CATALOG / "module_profile_t6.schema.json",
    }
    if "lighting_scale" in documents:
        schema_paths["lighting_scale"] = CATALOG / "lighting_scale_overlay.schema.json"
    for section, schema_path in schema_paths.items():
        try:
            schema = _load(root / schema_path)
            validator = Draft202012Validator(schema)
            for error in validator.iter_errors(documents[section]):
                pointer = (
                    "/".join(str(part) for part in error.absolute_path) or "<root>"
                )
                errors.append(f"source {section} schema {pointer}: {error.message}")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
            errors.append(f"cannot validate source {section} schema: {error}")
    return errors


def _lighting_source_errors(
    record: dict[str, Any],
    layers: dict[str, Any],
    documents: dict[str, Any],
    root: Path,
) -> list[str]:
    section = record.get("lighting_scale")
    if not isinstance(section, dict):
        return ["lighting_scale must be an object"]
    reference = layers.get("lighting_scale")
    if reference is None:
        expected = {
            "state": "not_reviewed_uncalibrated",
            "overlay": None,
            "registration_accepted": False,
            "scale_calibrated": False,
        }
        return (
            []
            if section == expected
            else ["lighting_scale default differs from the unreviewed default"]
        )
    path = reference["path"]
    if Path(path).name == "source_lighting_scale_v1.json":
        expected = {"state": "source_overlay", "overlay_ref": reference}
        return (
            []
            if section == expected
            else ["source-level lighting/scale overlay must remain a hash reference"]
        )
    if section != {"state": "overlay", "overlay": documents["lighting_scale"]}:
        return ["lighting_scale overlay differs from its source overlay"]
    return []


def _locked_source_errors(record: dict[str, Any], root: Path) -> list[str]:
    errors = []
    inputs = record.get("inputs", {})
    approved_receipts = (
        inputs.get("approval_refs", {}) if isinstance(inputs, dict) else {}
    )
    for name, lock in record.get("locks", {}).items():
        if not isinstance(lock, dict):
            errors.append(f"locks.{name} must be an object")
            continue
        receipt = lock.get("receipt")
        if not isinstance(receipt, dict) or receipt not in approved_receipts.values():
            errors.append(
                f"locks.{name} receipt is not listed in approval_refs input hashes"
            )
        try:
            source_path = lock["source_path"]
            source = _load(root / source_path)
            source_value = _pointer(source, lock["source_field"])
            expected_source = lock.get("source_value", lock.get("value"))
            if source_value != expected_source:
                errors.append(
                    f"locks.{name} approved source value differs from its input"
                )
            record_paths = lock.get("record_value_paths", [lock["record_value_path"]])
            for record_path in record_paths:
                actual_value = _dotted_value(record, record_path)
                if actual_value != lock.get("value"):
                    errors.append(
                        f"locks.{name} record value differs from its approved value at {record_path}"
                    )
        except (
            OSError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            KeyError,
            TypeError,
            ValueError,
        ) as error:
            errors.append(f"locks.{name} cannot be checked against its source: {error}")
    return errors


def _expected_lock_errors(record: dict[str, Any], root: Path) -> list[str]:
    module = next(
        (
            item
            for item in _module_inputs(root)
            if item["module_id"] == record.get("module_id")
        ),
        None,
    )
    if module is None:
        return [f"no admitted source layers for module {record.get('module_id')}"]
    try:
        expected_locks = _build(module, root)["locks"]
    except Exception as error:
        return [f"cannot derive approved locks for {record.get('module_id')}: {error}"]
    actual_locks = record.get("locks")
    if not isinstance(actual_locks, dict):
        return ["locks must be an object"]
    errors = []
    for name, expected in expected_locks.items():
        if actual_locks.get(name) != expected:
            errors.append(
                f"locks.{name} is missing or differs from its current approval"
            )
    for name in actual_locks.keys() - expected_locks.keys():
        errors.append(f"locks.{name} has no current operator approval")
    return errors


def validate_repository(root: Path = ROOT) -> list[str]:
    return _validate_repository_cached(repository_state(root), str(root.resolve()))


@lru_cache(maxsize=8)
def _validate_repository_cached(
    state: tuple[tuple[str, int, int], ...], root_text: str
) -> list[str]:
    del state
    root = Path(root_text)
    try:
        schema = _load(root / SCHEMA)
        from jsonschema import Draft202012Validator

        Draft202012Validator.check_schema(schema)
    except Exception as error:
        return [f"module_metadata schema cannot be loaded: {error}"]
    errors: list[str] = []
    try:
        paths = record_paths(root)
    except OSError as error:
        return [f"{OUTPUT}: cannot list records: {error}"]
    try:
        module_inputs = _module_inputs(root)
    except Exception as error:
        return [f"cannot determine admitted module set: {error}"]
    expected: dict[str, Path] = {}
    for item in module_inputs:
        if item["module_id"] in expected:
            errors.append(f"duplicate admitted module ID: {item['module_id']}")
            continue
        expected[item["module_id"]] = _output_path(item, root)
    if len(module_inputs) != 11 or len(expected) != 11:
        errors.append(f"expected 11 distinct admitted modules, found {len(expected)}")
    if len(paths) != 11:
        errors.append(f"{OUTPUT}: expected 11 records, found {len(paths)}")
    errors.extend(_record_coverage_errors(paths, expected, root))
    for path in paths:
        try:
            record = _load(path)
            errors.extend(
                f"{path.relative_to(root)}: {error}"
                for error in Draft202012Validator(schema).iter_errors(record)
            )
            errors.extend(
                f"{path.relative_to(root)}: {error}"
                for error in validate_record(record, root, path)
            )
            errors.extend(
                f"{path.relative_to(root)}: {error}"
                for error in _palette_errors(record, root)
            )
        except Exception as error:
            errors.append(f"{path}: cannot read module metadata: {error}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    errors = (
        validate_repository(args.root.resolve())
        if args.check
        else generate(args.root.resolve())
    )
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
