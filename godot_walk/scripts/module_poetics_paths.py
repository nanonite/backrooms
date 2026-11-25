"""File-name rules for module poetics drafts and accepted records (#291, #309).

A source room keeps its files under the room folder. An authored kit module
keeps its files in `godot_walk/room_catalog/module_poetics/`. The first accepted
name stays reserved; a refresh writes a versioned name that names the catalog
version (plan section 5.2).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from deterministic_json import ROOT

KIT_DRAFT_DIR = Path("godot_walk/room_catalog/module_poetics")
SOURCE_ROOM_PREFIX = "godot_walk/source_library/sources/"
SOURCE_DRAFT_NAME = "module_poetics_v1.json"
SOURCE_ACCEPTED_NAME = "module_poetics_v2.json"
CATALOG_VERSION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def checked_catalog_version(catalog_version: str) -> str:
    if (
        not isinstance(catalog_version, str)
        or CATALOG_VERSION_PATTERN.fullmatch(catalog_version) is None
    ):
        raise ValueError(f"Catalog version is not safe in a file name: {catalog_version!r}")
    return catalog_version


def is_source_entry(entry: dict[str, Any]) -> bool:
    room_dir = entry.get("room_dir")
    return bool(room_dir and room_dir.startswith(SOURCE_ROOM_PREFIX))


def draft_path(entry: dict[str, Any], root: Path = ROOT) -> Path:
    if is_source_entry(entry):
        return root / entry["room_dir"] / SOURCE_DRAFT_NAME
    return root / KIT_DRAFT_DIR / f"{entry['module_id']}-v{entry['version']}.json"


def versioned_draft_path(
    entry: dict[str, Any], catalog_version: str, root: Path = ROOT
) -> Path:
    """`module_poetics_v1.<catalog_version>.json` (plan section 5.2)."""
    version = checked_catalog_version(catalog_version)
    if is_source_entry(entry):
        return root / entry["room_dir"] / f"module_poetics_v1.{version}.json"
    return root / KIT_DRAFT_DIR / f"{entry['module_id']}-v{entry['version']}.{version}.json"


def accepted_path(entry: dict[str, Any], root: Path = ROOT) -> Path:
    """The first accepted record; the name `module_poetics_v2.json` stays reserved."""
    if is_source_entry(entry):
        return root / entry["room_dir"] / SOURCE_ACCEPTED_NAME
    return root / KIT_DRAFT_DIR / f"{entry['module_id']}-v{entry['version']}.accepted.json"


def versioned_accepted_path(
    entry: dict[str, Any], catalog_version: str, root: Path = ROOT
) -> Path:
    """`module_poetics_v2.<catalog_version>.json` (plan section 5.2)."""
    version = checked_catalog_version(catalog_version)
    if is_source_entry(entry):
        return root / entry["room_dir"] / f"module_poetics_v2.{version}.json"
    return root / KIT_DRAFT_DIR / (
        f"{entry['module_id']}-v{entry['version']}.{version}.accepted.json"
    )


__all__ = [
    "CATALOG_VERSION_PATTERN",
    "KIT_DRAFT_DIR",
    "SOURCE_ACCEPTED_NAME",
    "SOURCE_DRAFT_NAME",
    "SOURCE_ROOM_PREFIX",
    "accepted_path",
    "checked_catalog_version",
    "draft_path",
    "is_source_entry",
    "versioned_accepted_path",
    "versioned_draft_path",
]
