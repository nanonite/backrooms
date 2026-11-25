"""Read-only inventory of library-index-bound artifacts (#291 plan, section 4).

The inventory lists every artifact class that a catalog bump can affect, reads
the library-index hash that each artifact records, and checks the seals that
pin artifacts by hash. It writes nothing. `library_upgrade.py` uses it for the
preflight and postcheck reports.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import ROOT, repo_relative, sha256_file
from video_source_library import LIBRARY

CATALOG_PATH = "godot_walk/room_catalog/catalog.json"
CATALOG_DIR = "godot_walk/room_catalog"
INDEX_DIR = "godot_walk/room_catalog/library_index"
SNAPSHOT_DIR = "godot_walk/room_catalog/catalog_snapshots"
MAP_DIR = "godot_walk/room_catalog/generative_maps"
KIT_DIR = "godot_walk/room_catalog/module_poetics"
RECEIPT_DIR = "godot_walk/room_catalog/operator_approval_receipts"
EVIDENCE_DIR = "godot_walk/evidence"

# Section 4.2 order. A report must name every class, even when it has no file.
SOURCE_DRAFT = "source_derived_draft"
KIT_DRAFT = "kit_derived_draft"
SOURCE_ACCEPTED = "source_accepted_metadata"
KIT_ACCEPTED = "kit_accepted_metadata"
KIT_LEDGER = "kit_metadata_ledger"
COMMITTED_MAP = "committed_map"
MAP_FILL = "map_fill"
MAP_DRAWING = "map_drawing"
CATALOG_SNAPSHOT = "catalog_snapshot"
LIBRARY_INDEX = "library_index"
LIVE_CATALOG = "live_catalog"
INTEGRATION_PROPOSAL = "integration_proposal"
APPROVAL_RECEIPT = "operator_approval_receipt"
HASH_PIN_FILE = "hash_pin_file"
CATALOG_EVIDENCE = "catalog_admission_evidence"
EVIDENCE_LAYOUT = "evidence_layout"
SOURCE_LEDGER = "source_ledger"

CLASS_LABELS = (
    SOURCE_DRAFT, KIT_DRAFT, SOURCE_ACCEPTED, KIT_ACCEPTED, KIT_LEDGER,
    COMMITTED_MAP, MAP_FILL, MAP_DRAWING, CATALOG_SNAPSHOT, LIBRARY_INDEX,
    LIVE_CATALOG, INTEGRATION_PROPOSAL, APPROVAL_RECEIPT, HASH_PIN_FILE,
    CATALOG_EVIDENCE, EVIDENCE_LAYOUT, SOURCE_LEDGER,
)
# Rows 8, 9, 12, 13, 14, 15, 16 and 17 of section 4.2. A bump must not touch
# them. The two ledgers are append-only history, so a new record is not a bump
# change and never makes them stale.
FROZEN_CLASSES = (
    CATALOG_SNAPSHOT, LIBRARY_INDEX, APPROVAL_RECEIPT, HASH_PIN_FILE,
    CATALOG_EVIDENCE, EVIDENCE_LAYOUT, SOURCE_LEDGER, KIT_LEDGER,
)
# Classes that record a library-index hash of their own.
BOUND_CLASSES = (SOURCE_DRAFT, KIT_DRAFT, SOURCE_ACCEPTED, KIT_ACCEPTED, COMMITTED_MAP, MAP_FILL)
FLAT_BOUND_CLASSES = (INTEGRATION_PROPOSAL,)
MAP_CLASSES = (COMMITTED_MAP, MAP_FILL)
# Artifacts that are immutable decisions rather than a current library view. An
# integration proposal is history: it stays valid while the index it cites is
# present and unchanged (issue #307, Option A).
IMMUTABLE_HISTORY_CLASSES = (INTEGRATION_PROPOSAL,)


@dataclass(frozen=True)
class Artifact:
    path: str
    artifact_class: str
    kind: str  # "bound" | "map" | "frozen" | "unbound"
    index_sha256: str | None = None
    index_path: str | None = None
    snapshot_sha256: str | None = None
    map_path: str | None = None
    map_sha256: str | None = None
    module_id: str | None = None
    note: str | None = None


def read_document(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _sorted(root: Path, *patterns: str) -> list[Path]:
    found: dict[str, Path] = {}
    for pattern in patterns:
        for path in root.glob(pattern):
            if path.is_file():
                found[path.as_posix()] = path
    return [found[key] for key in sorted(found)]


def _reference(document: dict[str, Any] | None) -> tuple[str | None, str | None]:
    reference = (document or {}).get("library_index")
    if not isinstance(reference, dict):
        return None, None
    path, digest = reference.get("path"), reference.get("sha256")
    return (path if isinstance(path, str) else None, digest if isinstance(digest, str) else None)


def _class_paths(root: Path) -> dict[str, list[Path]]:
    return {
        SOURCE_DRAFT: _sorted(root, f"{LIBRARY}/sources/*/rooms/*/module_poetics_v1*.json"),
        KIT_DRAFT: [
            path for path in _sorted(root, f"{KIT_DIR}/*-v*.json")
            if not path.name.endswith(".accepted.json")
        ],
        SOURCE_ACCEPTED: _sorted(root, f"{LIBRARY}/sources/*/rooms/*/module_poetics_v2*.json"),
        KIT_ACCEPTED: _sorted(root, f"{KIT_DIR}/*-v*.accepted.json"),
        KIT_LEDGER: _sorted(root, f"{KIT_DIR}/decisions.jsonl"),
        COMMITTED_MAP: [
            path for path in _sorted(root, f"{MAP_DIR}/*.json")
            if not path.name.endswith(".fill.json")
        ],
        MAP_FILL: _sorted(root, f"{MAP_DIR}/*.fill.json"),
        MAP_DRAWING: _sorted(root, f"{MAP_DIR}/*.svg"),
        CATALOG_SNAPSHOT: _sorted(root, f"{SNAPSHOT_DIR}/*.json"),
        LIBRARY_INDEX: _sorted(root, f"{INDEX_DIR}/*.json"),
        LIVE_CATALOG: _sorted(root, CATALOG_PATH),
        INTEGRATION_PROPOSAL: _sorted(
            root, f"{LIBRARY}/sources/*/rooms/*/integration_proposals/*/*.json"
        ),
        APPROVAL_RECEIPT: _sorted(root, f"{RECEIPT_DIR}/*.json"),
        HASH_PIN_FILE: _sorted(root, f"{CATALOG_DIR}/*.sha256"),
        CATALOG_EVIDENCE: _sorted(
            root,
            f"{LIBRARY}/sources/*/rooms/*/catalog_admission_decision.json",
            f"{LIBRARY}/sources/*/rooms/*/adaptation_*accepted*.json",
            f"{CATALOG_DIR}/catalog_admission_decision.json",
            f"{CATALOG_DIR}/catalog_pair_admission_decision.json",
            f"{CATALOG_DIR}/adaptation_*accepted*.json",
            f"{EVIDENCE_DIR}/**/catalog_admission_decision.json",
            f"{EVIDENCE_DIR}/**/catalog_pair_admission_decision.json",
            f"{EVIDENCE_DIR}/**/adaptation_*accepted*.json",
        ),
        EVIDENCE_LAYOUT: _sorted(root, f"{EVIDENCE_DIR}/**/layout_*.json"),
        SOURCE_LEDGER: _sorted(root, f"{LIBRARY}/sources/*/events.jsonl"),
    }


def _index_paths_by_sha(root: Path) -> dict[str, str]:
    """`{sha256: relative index path}` for every library index on disk."""
    return {
        sha256_file(path): repo_relative(path, root)
        for path in _sorted(root, f"{INDEX_DIR}/*.json")
    }


def _bound_artifact(
    path: Path, root: Path, artifact_class: str, document: dict[str, Any] | None, kind: str
) -> Artifact:
    index_path, digest = _reference(document)
    module_id = (document or {}).get("module_id")
    return Artifact(
        repo_relative(path, root), artifact_class, kind,
        index_sha256=digest, index_path=index_path,
        module_id=module_id if isinstance(module_id, str) else None,
    )


def _relative(path: Path, root: Path) -> str:
    try:
        return repo_relative(path, root)
    except ValueError:
        return str(path)


def collect_artifacts(root: Path = ROOT) -> tuple[list[Artifact], list[dict[str, str]]]:
    """Every artifact of section 4.2, plus the files that could not be read."""
    class_paths = _class_paths(root)
    maps = {path.name: path for path in class_paths[COMMITTED_MAP]}
    index_paths = _index_paths_by_sha(root)
    artifacts: list[Artifact] = []
    problems: list[dict[str, str]] = []
    for artifact_class, paths in class_paths.items():
        for path in paths:
            relative = repo_relative(path, root)
            if artifact_class in FROZEN_CLASSES:
                artifacts.append(Artifact(relative, artifact_class, "frozen"))
                continue
            if artifact_class == LIVE_CATALOG:
                artifacts.append(Artifact(
                    relative, artifact_class, "unbound",
                    note="The root of the change; the operator bumps it by hand.",
                ))
                continue
            if artifact_class == MAP_DRAWING:
                artifacts.append(Artifact(
                    relative, artifact_class, "unbound",
                    note="A drawing records no hash; redraw it with the map.",
                ))
                continue
            document = read_document(path)
            if document is None:
                problems.append({"path": relative, "reason": "not a readable JSON object"})
                continue
            if artifact_class in MAP_CLASSES:
                artifacts.append(_map_artifact(path, root, artifact_class, document, maps))
                continue
            if artifact_class in FLAT_BOUND_CLASSES:
                digest = document.get("library_index_sha256")
                snapshot = document.get("catalog_snapshot_sha256")
                index_sha256 = digest if isinstance(digest, str) else None
                artifacts.append(Artifact(
                    relative, artifact_class, "bound",
                    index_sha256=index_sha256,
                    index_path=index_paths.get(index_sha256) if index_sha256 else None,
                    snapshot_sha256=snapshot if isinstance(snapshot, str) else None,
                ))
                continue
            artifacts.append(_bound_artifact(path, root, artifact_class, document, "bound"))
    artifacts.sort(key=lambda item: (item.artifact_class, item.path))
    return artifacts, problems


def _map_artifact(
    path: Path, root: Path, artifact_class: str,
    document: dict[str, Any], maps: dict[str, Path],
) -> Artifact:
    index_path, digest = _reference(document)
    snapshot = (document.get("catalog_snapshot") or {}).get("sha256")
    relative = repo_relative(path, root)
    if artifact_class == COMMITTED_MAP:
        return Artifact(
            relative, artifact_class, "map",
            index_sha256=digest, index_path=index_path,
            snapshot_sha256=snapshot if isinstance(snapshot, str) else None,
        )
    reference = document.get("map_file") or {}
    name = reference.get("name")
    target = maps.get(name) if isinstance(name, str) else None
    return Artifact(
        relative, artifact_class, "map",
        index_sha256=digest, index_path=index_path,
        map_path=_relative(target, root) if target is not None else None,
        map_sha256=reference.get("sha256") if isinstance(reference.get("sha256"), str) else None,
    )


def _hash_pin_targets(seal: Path) -> Iterator[tuple[Path, str]]:
    """(target, expected digest) for one `*.sha256` file."""
    lines = [line.strip() for line in seal.read_text(encoding="utf-8").splitlines()]
    for line in lines:
        if not line:
            continue
        parts = line.split()
        if len(parts) == 2:
            digest, name = parts
        elif len(parts) == 1 and seal.name.endswith(".sha256"):
            digest, name = parts[0], seal.name[: -len(".sha256")]
        else:
            raise ValueError(f"Unreadable hash pin line in {seal.name}: {line}")
        yield seal.parent / name, digest


def _citation_pairs(value: Any) -> Iterator[tuple[str, str]]:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(item, str):
                continue
            sibling = "sha256" if key == "path" else (
                f"{key[:-len('_path')]}_sha256" if key.endswith("_path") else None
            )
            digest = value.get(sibling) if sibling else None
            if isinstance(digest, str):
                yield item, digest
        for item in value.values():
            yield from _citation_pairs(item)
    elif isinstance(value, list):
        for item in value:
            yield from _citation_pairs(item)


def _seal(problems: list[dict[str, str]], kind: str, seal: str, target: str, reason: str) -> None:
    problems.append({"kind": kind, "path": seal, "target": target, "reason": reason})


def seal_problems(
    root: Path = ROOT, artifacts: list[Artifact] | None = None
) -> tuple[list[dict[str, str]], int]:
    """Every seal of section 9.1 that no longer matches the file it names."""
    if artifacts is None:
        artifacts, _ = collect_artifacts(root)
    problems: list[dict[str, str]] = []
    checked = 0
    for artifact in artifacts:
        seal = root / artifact.path
        if artifact.artifact_class == HASH_PIN_FILE:
            try:
                pairs = list(_hash_pin_targets(seal))
            except (OSError, ValueError) as error:
                _seal(problems, "hash_pin_file", artifact.path, "", str(error))
                checked += 1
                continue
            for target, digest in pairs:
                checked += 1
                relative = _relative(target, root)
                if not target.is_file():
                    _seal(problems, "hash_pin_file", artifact.path, relative, "pinned file is missing")
                elif sha256_file(target) != digest:
                    _seal(problems, "hash_pin_file", artifact.path, relative, "pinned hash changed")
        elif artifact.artifact_class == APPROVAL_RECEIPT:
            document = read_document(seal) or {}
            for entry in document.get("scope") or []:
                checked += 1
                target = root / str(entry.get("path", ""))
                if not target.is_file():
                    _seal(problems, "approval_receipt", artifact.path, str(entry.get("path")), "approved file is missing")
                elif sha256_file(target) != entry.get("sha256"):
                    _seal(problems, "approval_receipt", artifact.path, str(entry.get("path")), "approved hash changed")
        elif artifact.artifact_class in MAP_CLASSES:
            document = read_document(seal) or {}
            records = (document.get("library_index") or {}).get("metadata_records") or []
            records = list(records) + list(document.get("module_metadata") or [])
            for record in records:
                checked += 1
                target = root / str(record.get("path", ""))
                if not target.is_file():
                    _seal(problems, "map_metadata", artifact.path, str(record.get("path")), "cited metadata is missing")
                elif sha256_file(target) != record.get("sha256"):
                    _seal(problems, "map_metadata", artifact.path, str(record.get("path")), "cited metadata hash changed")
        elif artifact.artifact_class in (SOURCE_LEDGER, KIT_LEDGER):
            for line in seal.read_text(encoding="utf-8").splitlines():
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    _seal(problems, "ledger_citation", artifact.path, "", "event line is not valid JSON")
                    checked += 1
                    continue
                payload = event.get("payload")
                cited = payload if isinstance(payload, dict) else event
                for path, digest in _citation_pairs(cited):
                    checked += 1
                    target = root / path
                    if not target.is_file():
                        _seal(problems, "ledger_citation", artifact.path, path, "cited file is missing")
                    elif sha256_file(target) != digest:
                        _seal(problems, "ledger_citation", artifact.path, path, "cited hash changed")
    return problems, checked


def class_counts(artifacts: list[Artifact]) -> dict[str, int]:
    counts = {label: 0 for label in CLASS_LABELS}
    for artifact in artifacts:
        counts[artifact.artifact_class] += 1
    return counts


__all__ = [
    "APPROVAL_RECEIPT",
    "BOUND_CLASSES",
    "CATALOG_EVIDENCE",
    "CATALOG_PATH",
    "CATALOG_SNAPSHOT",
    "CLASS_LABELS",
    "COMMITTED_MAP",
    "EVIDENCE_LAYOUT",
    "FROZEN_CLASSES",
    "HASH_PIN_FILE",
    "IMMUTABLE_HISTORY_CLASSES",
    "INDEX_DIR",
    "INTEGRATION_PROPOSAL",
    "KIT_ACCEPTED",
    "KIT_DIR",
    "KIT_DRAFT",
    "KIT_LEDGER",
    "LIBRARY_INDEX",
    "LIVE_CATALOG",
    "MAP_CLASSES",
    "MAP_DIR",
    "MAP_DRAWING",
    "MAP_FILL",
    "SNAPSHOT_DIR",
    "SOURCE_ACCEPTED",
    "SOURCE_DRAFT",
    "SOURCE_LEDGER",
    "Artifact",
    "class_counts",
    "collect_artifacts",
    "read_document",
    "seal_problems",
]
