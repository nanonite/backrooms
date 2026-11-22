"""Read, validate and write versioned operator room labels (issue 290).

Labels follow the one-versioned-JSON-per-module decision (#226): one file per
module under ``godot_walk/room_catalog/operator_labels``. A missing file means
"unlabeled", never "rejected". Pairwise preferences live in the ``pairwise``
subdirectory because a preference names two modules.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from deterministic_json import (
    ROOT,
    canonical_bytes,
    repo_relative,
    sha256_file,
    write_new,
)
from jsonschema import Draft202012Validator, FormatChecker

LABEL_VERSION = "operator-label-1.0.0"
PREFERENCE_VERSION = "operator-preference-1.0.0"
LABEL_SCHEMA = Path("godot_walk/room_catalog/operator_label.schema.json")
PREFERENCE_SCHEMA = Path("godot_walk/room_catalog/operator_preference.schema.json")
LABEL_DIR = Path("godot_walk/room_catalog/operator_labels")
PAIRWISE_DIR = LABEL_DIR / "pairwise"
MODULE_METADATA_DIR = Path("godot_walk/room_catalog/module_metadata")
SOURCE_ROOMS_GLOB = "godot_walk/source_library/sources/*/rooms/*"

VERDICTS = ("accepted", "rejected", "needs-work", "tabled")
REASON_TAGS = (
    "style_mismatch",
    "scale_mismatch",
    "geometry_mismatch",
    "texture_quality",
    "lighting_quality",
    "depth_cues",
    "traversal",
    "capture_quality",
    "reference_style",
    "low_signal",
    "out_of_scope",
    "layer_approval",
    "other",
)
CRITERIA = (
    "overall",
    "style",
    "depth_cues",
    "texture_quality",
    "lighting_quality",
    "traversal",
    "other",
)

_VERSION_SUFFIX = re.compile(r"(?:_v(\d+)|-v(\d+))(?:[-_].*)?$")
_SOURCE_MODULE = re.compile(r"^(?P<source>video-[0-9a-f]+)__(?P<room>.+)$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATE_TIME = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)
DATE_PATTERN = _DATE
DATE_TIME_PATTERN = _DATE_TIME


class LabelError(ValueError):
    """A label, preference or module reference is not valid."""


@dataclass(frozen=True)
class ModuleRef:
    """Identity of one module and the family it belongs to."""

    module_id: str
    module_version: str
    room_family: str
    origin: str
    room_dir: Path | None


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def room_family_of(name: str) -> str:
    """Strip the version and socket suffix from a room or module name."""
    family = _VERSION_SUFFIX.sub("", name).strip("_-")
    return family or name


def version_of(name: str) -> str | None:
    match = _VERSION_SUFFIX.search(name)
    if match is None:
        return None
    number = match.group(1) or match.group(2)
    return f"v{number}"


def _room_name_and_origin(module_id: str) -> tuple[str, str]:
    source_match = _SOURCE_MODULE.match(module_id)
    if source_match is not None:
        return source_match.group("room"), "source_room"
    return module_id, "authored_kit"


def module_ref(module_id: str, room_dir: Path | None = None) -> ModuleRef:
    """Build a ModuleRef, taking the version from the room name or module id."""
    if not module_id.strip():
        raise LabelError("module id is empty")
    room_name, origin = _room_name_and_origin(module_id)
    if room_dir is not None:
        room_name = room_dir.name
    version = version_of(room_name)
    if version is None:
        raise LabelError(
            f"cannot read a version (vN) from {module_id!r}; pass a room or module with a version"
        )
    family_name = room_family_of(room_name)
    if not family_name:
        raise LabelError(f"cannot read a room family from {module_id!r}")
    return ModuleRef(
        module_id=module_id,
        module_version=version,
        room_family=family_name,
        origin=origin,
        room_dir=room_dir,
    )


def module_ref_from_room_dir(room_dir: Path, root: Path = ROOT) -> ModuleRef:
    """Derive ``<source_id>__<room>`` from a source-library room directory."""
    resolved = room_dir.resolve()
    try:
        relative = resolved.relative_to(root.resolve())
    except ValueError as error:
        raise LabelError(f"{room_dir} is outside the repository root") from error
    parts = relative.parts
    if len(parts) < 6 or parts[0] != "godot_walk" or parts[1] != "source_library":
        raise LabelError(f"{room_dir} is not a source-library room directory")
    if parts[2] != "sources" or parts[4] != "rooms":
        raise LabelError(f"{room_dir} is not under a sources/<id>/rooms directory")
    return module_ref(f"{parts[3]}__{parts[5]}", resolved)


def resolve_module(value: str, root: Path = ROOT) -> ModuleRef:
    """Resolve a room directory, a module id, or an unambiguous room name."""
    candidate = Path(value)
    if candidate.is_dir():
        return module_ref_from_room_dir(candidate, root)
    if "/" in value:
        raise LabelError(f"{value} is not an existing room directory")
    known = known_modules(root)
    if value in known:
        return known[value]
    matches = [
        reference
        for reference in known.values()
        if reference.room_dir is not None and reference.room_dir.name == value
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise LabelError(
            f"room name {value!r} is ambiguous across {len(matches)} sources; "
            "pass the room directory or the full module id"
        )
    return module_ref(value)


def label_path(module_id: str, root: Path = ROOT) -> Path:
    return root / LABEL_DIR / f"{module_id}.v1.json"


def preference_path(preference_id: str, root: Path = ROOT) -> Path:
    return root / PAIRWISE_DIR / f"{preference_id}.v1.json"


def preference_id(winner: str, loser: str, pose: str) -> str:
    if winner == loser:
        raise LabelError("a preference needs two different modules")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", pose):
        raise LabelError("pose must be a lowercase slug such as spawn_toward_far_wall")
    return f"{winner}__better_than__{loser}__at__{pose}"


def _schema(root: Path, path: Path) -> dict[str, Any]:
    schema = json.loads((root / path).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def _format_errors(
    record: dict[str, Any], schema: dict[str, Any], path: Path
) -> list[str]:
    errors = [
        f"{path}: {error.message}"
        for error in Draft202012Validator(
            schema, format_checker=FormatChecker()
        ).iter_errors(record)
    ]
    if _DATE.match(str(record.get("date", ""))) is None:
        errors.append(f"{path}: date must be YYYY-MM-DD")
    if _DATE_TIME.match(str(record.get("recorded_at_utc", ""))) is None:
        errors.append(f"{path}: recorded_at_utc must be an ISO 8601 UTC timestamp")
    return errors


def validate_label(record: dict[str, Any], root: Path = ROOT) -> list[str]:
    """Schema errors plus evidence-file hash errors for one label record."""
    path = Path(str(record.get("module_id", "unknown")))
    try:
        errors = _format_errors(record, _schema(root, LABEL_SCHEMA), path)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        return [f"cannot load label schema: {error}"]
    if errors:
        return errors
    try:
        reference = module_ref(record["module_id"])
    except LabelError as error:
        return [f"{path}: {error}"]
    if record["module_version"] != reference.module_version:
        errors.append(f"{path}: module_version does not match the module id")
    if record["room_family"] != reference.room_family:
        errors.append(f"{path}: room_family does not match the module id")
    for evidence in record["evidence"]:
        if "path" not in evidence:
            continue
        target = root / evidence["path"]
        if not target.is_file():
            errors.append(f"{path}: evidence file is missing: {evidence['path']}")
        elif sha256_file(target) != evidence["sha256"]:
            errors.append(f"{path}: evidence sha256 mismatch: {evidence['path']}")
    return errors


def validate_preference(record: dict[str, Any], root: Path = ROOT) -> list[str]:
    path = Path(str(record.get("preference_id", "unknown")))
    try:
        return _format_errors(record, _schema(root, PREFERENCE_SCHEMA), path)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        return [f"cannot load preference schema: {error}"]


def _check_write(
    path: Path, data: bytes, source: str, replace: bool, root: Path
) -> str:
    if not path.exists():
        return "create"
    if path.is_symlink():
        raise LabelError(f"refusing to write through symlink {path}")
    existing = json.loads(path.read_text(encoding="utf-8"))
    if existing == json.loads(data):
        return "unchanged"
    if existing.get("source") == "operator" and source != "operator":
        raise LabelError(
            f"{repo_relative(path, root)} is an operator record; backfill will not overwrite it"
        )
    if not replace:
        raise LabelError(
            f"{repo_relative(path, root)} already exists with different content"
        )
    return "replace"


def write_label(
    record: dict[str, Any], root: Path = ROOT, replace: bool = False
) -> str:
    errors = validate_label(record, root)
    if errors:
        raise LabelError("; ".join(errors))
    path = label_path(record["module_id"], root)
    data = canonical_bytes(record)
    status = _check_write(path, data, record["source"], replace, root)
    if status == "create":
        path.parent.mkdir(parents=True, exist_ok=True)
        write_new(path, data)
        return "created"
    if status == "replace":
        path.write_bytes(data)
        return "updated"
    return "unchanged"


def write_preference(
    record: dict[str, Any], root: Path = ROOT, replace: bool = False
) -> str:
    errors = validate_preference(record, root)
    if errors:
        raise LabelError("; ".join(errors))
    path = preference_path(record["preference_id"], root)
    data = canonical_bytes(record)
    status = _check_write(path, data, record["source"], replace, root)
    if status == "create":
        path.parent.mkdir(parents=True, exist_ok=True)
        write_new(path, data)
        return "created"
    if status == "replace":
        path.write_bytes(data)
        return "updated"
    return "unchanged"


def load_labels(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    directory = root / LABEL_DIR
    labels: dict[str, dict[str, Any]] = {}
    if not directory.is_dir():
        return labels
    for path in sorted(directory.glob("*.v1.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("label_version") != LABEL_VERSION:
            raise LabelError(
                f"{repo_relative(path, root)} is not an operator label record "
                f"({LABEL_VERSION})"
            )
        labels[record["module_id"]] = record
    return labels


def load_preferences(root: Path = ROOT) -> list[dict[str, Any]]:
    directory = root / PAIRWISE_DIR
    if not directory.is_dir():
        return []
    records = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(directory.glob("*.v1.json"))
    ]
    return sorted(records, key=lambda item: item["preference_id"])


def known_modules(root: Path = ROOT) -> dict[str, ModuleRef]:
    """Every source room directory and every authored module metadata record."""
    modules: dict[str, ModuleRef] = {}
    for room_dir in sorted(root.glob(SOURCE_ROOMS_GLOB)):
        reference = module_ref_from_room_dir(room_dir, root)
        modules[reference.module_id] = reference
    for path in sorted((root / MODULE_METADATA_DIR).glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        reference = module_ref(record["module_id"])
        modules[reference.module_id] = ModuleRef(
            module_id=reference.module_id,
            module_version=reference.module_version,
            room_family=reference.room_family,
            origin=record.get("origin", reference.origin),
            room_dir=None,
        )
    return modules
