"""Read-only view of the library index plus module_poetics drafts for map stages."""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import ROOT, repo_relative, sha256_file  # noqa: E402
from library_index import load_json, load_verified_index  # noqa: E402
from module_metadata_lookup import (  # noqa: E402
    AcceptedMetadata,
    resolve_accepted_metadata,
)
from module_poetics_paths import accepted_path, draft_path  # noqa: E402

Point = tuple[float, float]

__all__ = [
    "Library",
    "LibraryModule",
    "Socket",
    "accepted_path",
    "cell_footprint_classes",
    "figure_classes",
    "load_library",
    "load_module",
    "load_pinned_library",
    "metadata_records",
]


@dataclass(frozen=True)
class Socket:
    socket_id: str
    pos: Point
    normal: Point
    compatibility_type: str
    tested: bool


@dataclass(frozen=True)
class LibraryModule:
    module_id: str
    version: int
    source_id: str | None
    footprint: tuple[Point, ...]
    sockets: tuple[Socket, ...]
    layout_usable: bool
    # Operator-accepted poetics (issue 188); None / empty for a module that only has a draft.
    form_role: str | None = None
    rarity_tier: int | None = None
    apollonian: float | None = None
    dionysian: float | None = None
    style_tags: tuple[str, ...] = ()
    metadata_record: dict[str, str] | None = None  # {path, sha256} of the record that was read
    draft_layout_usable: bool | None = None  # the v1 draft's flag (gmap-0.1.0/0.2.0 fill files)
    ceiling_height_m: float | None = None
    # Why this module is not layout-usable; empty when it is (issue 304).
    usability_reason: str = ""

    @property
    def tested_socket_count(self) -> int:
        return sum(1 for socket in self.sockets if socket.tested)

    @property
    def legacy_layout_usable(self) -> bool:
        """`layout_usable` as gmap-0.1.0 / 0.2.0 fill files report it (draft-based)."""
        return self.layout_usable if self.draft_layout_usable is None else self.draft_layout_usable


@dataclass(frozen=True)
class Library:
    index_ref: dict[str, str]
    snapshot_ref: dict[str, str]
    modules: tuple[LibraryModule, ...]


def bbox(points: tuple[Point, ...]) -> tuple[float, float, float, float]:
    xs, zs = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(zs), max(xs), max(zs)


def load_module(
    entry: dict, index: dict, index_sha256: str, root: Path
) -> LibraryModule:
    """One entry resolved against the catalog version and hash of the index in use."""
    resolved = resolve_accepted_metadata(
        entry, index["catalog_version"], index_sha256, root
    )
    return _module_from_resolved(entry, resolved, root)


def _module_from_resolved(
    entry: dict, resolved: AcceptedMetadata, root: Path
) -> LibraryModule:
    """Build one module from the record that was resolved for it.

    `resolved.record` is the body the caller decided to trust: the newest
    accepted record for generation, or the record a committed map pinned for
    validation (issue #307).
    """
    draft = resolved.record if resolved.found else load_json(draft_path(entry, root))
    legacy = load_json(draft_path(entry, root))
    tested = {item["socket_id"] for item in draft["ports"]["tested_sockets"]}
    sockets = tuple(
        Socket(
            s["id"],
            (s["local_floor_center"][0], s["local_floor_center"][2]),
            (s["outward_normal"][0], s["outward_normal"][2]),
            s["compatibility_type"],
            s["id"] in tested,
        )
        for s in entry["sockets"]
    )
    footprint = tuple((float(x), float(z)) for x, z in draft["shape"]["footprint_xz"])
    poetics = draft.get("poetics") or {}
    eligible = bool(draft["eligibility"]["layout_eligible_derived"])
    metadata_record = (
        {
            "path": repo_relative(resolved.path, root),
            "sha256": sha256_file(resolved.path),
        }
        if resolved.found
        else None
    )
    return LibraryModule(
        entry["module_id"],
        entry["version"],
        entry["source_id"],
        footprint,
        sockets,
        resolved.found and eligible,
        poetics.get("form_role") if resolved.found else None,
        poetics.get("rarity_tier") if resolved.found else None,
        poetics.get("apollonian") if resolved.found else None,
        poetics.get("dionysian") if resolved.found else None,
        tuple(poetics.get("style_tags") or ()) if resolved.found else (),
        metadata_record,
        bool(legacy["eligibility"]["layout_eligible_derived"]),
        draft["shape"].get("ceiling_height_m"),
        resolved.reason,
    )


def _pinned_record(
    entry: dict, pinned: dict[str, dict[str, str]], catalog_version: str, root: Path
) -> AcceptedMetadata:
    """The record a committed map pinned for one module, or why there is none."""
    record = pinned.get(entry["module_id"])
    if record is None:
        return AcceptedMetadata(
            None,
            None,
            catalog_version,
            f"no metadata record is pinned for {entry['module_id']}",
        )
    path = root / record["path"]
    if not path.is_file():
        return AcceptedMetadata(
            path,
            None,
            catalog_version,
            f"the pinned record {record['path']} is missing",
        )
    return AcceptedMetadata(path, load_json(path), catalog_version, "")


def load_pinned_library(document: dict, root: Path = ROOT) -> Library:
    """The library a committed map pinned, not the newest one the library reads.

    A committed map is immutable history: its `library_index` reference and
    `library_index.metadata_records` list every accepted record it was built
    from. Validation reads exactly those bodies so that a later library upgrade
    cannot make the map stale (issue #307). A module the map did not pin has no
    record and is not layout-usable. New generation keeps using
    `load_library()` and its newest-only lookup.
    """
    reference = document["library_index"]
    index_path = root / reference["path"]
    index = load_verified_index(index_path, root)
    pinned = {
        record["module_id"]: record
        for record in reference.get("metadata_records") or []
    }
    modules = tuple(
        sorted(
            (
                _module_from_resolved(
                    entry,
                    _pinned_record(entry, pinned, index["catalog_version"], root),
                    root,
                )
                for entry in index["modules"]
            ),
            key=lambda module: (module.module_id, module.version),
        )
    )
    return Library(
        {"path": reference["path"], "sha256": sha256_file(index_path)},
        {"path": index["snapshot_path"], "sha256": index["snapshot_sha256"]},
        modules,
    )


def load_library(index_path: Path, root: Path = ROOT) -> Library:
    index = load_verified_index(index_path, root)
    index_sha256 = sha256_file(index_path)
    modules = tuple(
        sorted(
            (load_module(entry, index, index_sha256, root) for entry in index["modules"]),
            key=lambda module: (module.module_id, module.version),
        )
    )
    return Library(
        {"path": repo_relative(index_path, root), "sha256": sha256_file(index_path)},
        {"path": index["snapshot_path"], "sha256": index["snapshot_sha256"]},
        modules,
    )


def metadata_records(library: Library) -> list[dict[str, str]]:
    """[{module_id, path, sha256}] of the record read for each module, sorted by module_id."""
    return sorted(
        ({"module_id": m.module_id, **m.metadata_record} for m in library.modules if m.metadata_record),
        key=lambda record: record["module_id"],
    )


def figure_classes(library: Library) -> list[tuple[int, int]]:
    """Integer-ceiled bbox sizes of source-video modules, deduped and sorted."""
    sizes = set()
    for module in library.modules:
        if module.source_id is None:
            continue
        x0, z0, x1, z1 = bbox(module.footprint)
        sizes.add((math.ceil(round(x1 - x0, 6)), math.ceil(round(z1 - z0, 6))))
    return sorted(sizes)


def cell_footprint_classes(library: Library) -> list[tuple[int, int]]:
    """Canonical (short, long) sizes of modules that must stand inside a generated cell.

    A module with sockets that is not layout-usable cannot enter a map as a leaf
    cell through a tested socket. It therefore needs a cell large enough to hold
    its footprint, at yaw 0 or 90 degrees, so #285 can place it.
    """
    sizes = set()
    for module in library.modules:
        if not module.sockets or module.layout_usable:
            continue
        x0, z0, x1, z1 = bbox(module.footprint)
        width = math.ceil(round(x1 - x0, 6))
        depth = math.ceil(round(z1 - z0, 6))
        sizes.add((min(width, depth), max(width, depth)))
    return sorted(sizes)
