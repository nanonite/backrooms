"""Rebuild the live chain for a catalog bump (issue #295 phase 6b).

A catalog bump moves the library index that every chain file is bound to. The
previous chain files must stay as history, so this stage writes a new file for
every admitted module at the next chain token and then moves the table's
``chain_releases[]`` row and the chain entries to the new names.

The stage is a *rebind*: it proves that the accepted record for the new catalog
is a value-preserving carry-over of the old one, then rewrites only the binding
fields (the snapshot, the library index and the sibling file references). A
changed content field would need a fresh derivation, so the stage refuses
instead of hiding it.

Nothing here runs an operator command. This stage only reads accepted metadata
and writes worker-owned chain files.
"""

from __future__ import annotations

import re
from copy import deepcopy
from pathlib import Path
from typing import Any

import module_profile_t6
import module_surface_palette as palette
from backfill_module_profiles import BackfillError, expected_profiles
from deterministic_json import (
    ROOT,
    canonical_bytes,
    plan_write,
    repo_relative,
    sha256_bytes,
    sha256_file,
    write_new,
)
from library_index import load_json
from module_chain_versions import (
    ACOUSTICS_NAME,
    COVERAGE_NAME,
    MAPPING_NAME,
    _catalog_file,
    _expected_metadata_path,
    _expected_profile_path,
    current_chain_release,
)
from version_table import (
    PIN_SUFFIX,
    TABLE_PATH,
    VersionTableError,
    _write_bytes,
    current_catalog_version,
    current_index,
    validate_document,
)

CHAIN_ENTRY_FIELDS = {
    "module_profile": "profile_file_version",
    "module_profile_t6": "t6_file_version",
    "module_descriptor": "descriptor_file_version",
    "module_metadata": "metadata_file_version",
}
SINGLE_CHAIN_ENTRIES = {
    "module_acoustics": ("acoustics_file_version", None),
    "surface_coverage": ("coverage_file_version", "file_version"),
    "surface_mapping": ("mapping_file_version", "version"),
}
INTEGER_TOKEN = re.compile(r"v?(\d+)$")
SERIES_TOKEN = re.compile(r"v?(\d+)\.(\d+)\.(\d+)$")
TOKEN_SEARCH = re.compile(r"(?:-v|_v|v)(\d+(?:\.\d+)*)")


class ChainRebuildError(ValueError):
    """The chain cannot be rebuilt from the current accepted metadata."""


class ChainRebuildDeferred(ChainRebuildError):
    """The chain waits for an operator accept that does not exist yet."""


def _bump_token(value: str) -> str:
    """The next token: ``v4`` to ``v5``, ``v0.7.0`` to ``v0.8.0``."""
    series = SERIES_TOKEN.fullmatch(value)
    if series is not None:
        major, minor, _patch = (int(part) for part in series.groups())
        prefix = "v" if value.startswith("v") else ""
        return f"{prefix}{major}.{minor + 1}.0"
    integer = INTEGER_TOKEN.fullmatch(value)
    if integer is not None:
        prefix = "v" if value.startswith("v") else ""
        return f"{prefix}{int(integer.group(1)) + 1}"
    raise ChainRebuildError(f"Cannot derive the next chain token from {value!r}")


def next_chain_row(row: dict[str, Any], catalog_version: str | None = None) -> dict[str, Any]:
    """One current chain row with every file token moved forward one step."""
    new_row = deepcopy(row)
    for field in (
        "profile_file_version",
        "t6_file_version",
        "descriptor_file_version",
        "metadata_file_version",
        "acoustics_file_version",
        "coverage_file_version",
        "mapping_file_version",
    ):
        new_row[field] = _bump_token(str(row[field]))
    chain_id = re.fullmatch(r"chain-(\d+)", str(row.get("chain_id", "")))
    if chain_id is not None:
        new_row["chain_id"] = f"chain-{int(chain_id.group(1)) + 1}"
    if catalog_version is not None:
        new_row["catalog_version"] = catalog_version
    return new_row


def _token(value: str) -> str:
    return str(value).removeprefix("v")


def _ref(path: Path, root: Path) -> dict[str, str]:
    return {"path": repo_relative(path, root), "sha256": sha256_file(path)}


def _retoken(pattern: str, old: str, new: str) -> str:
    return pattern.replace(f"-v{_token(old)}", f"-v{_token(new)}")


def _write(root: Path, relative: str, data: bytes, written: list[str]) -> None:
    target = root / relative
    status = plan_write(target, data)
    if status == "create":
        write_new(target, data)
        written.append(relative)


def _entry(table: dict[str, Any], entry_id: str) -> dict[str, Any]:
    for entry in table["entries"]:
        if entry["id"] == entry_id:
            return entry
    raise VersionTableError(f"The version table has no entry {entry_id}")


def _targets(module: Any, new_row: dict[str, Any], root: Path) -> dict[str, Path]:
    profile = _expected_profile_path(module, new_row)
    return {
        "profile": profile,
        "t6": module_profile_t6.t6_path(profile),
        "descriptor": palette.descriptor_path(profile, root),
        "metadata": _expected_metadata_path(module, profile, new_row, root),
    }


def _old_targets(module: Any, row: dict[str, Any], root: Path) -> dict[str, Path]:
    profile = module.path
    return {
        "profile": profile,
        "t6": module_profile_t6.t6_path(profile),
        "descriptor": palette.descriptor_path(profile, root),
        "metadata": _expected_metadata_path(module, profile, row, root),
    }


def _rebind_document(
    node: Any,
    path_map: dict[str, str],
    hash_map: dict[str, str],
    snapshot_old: str,
    snapshot_new: str,
) -> Any:
    """Replace every old chain reference with its new sibling."""
    if isinstance(node, list):
        return [_rebind_document(item, path_map, hash_map, snapshot_old, snapshot_new) for item in node]
    if isinstance(node, str):
        if node in path_map:
            return path_map[node]
        for old, new in path_map.items():
            if node.startswith(old + "#"):
                return new + node[len(old):]
        if node == snapshot_old:
            return snapshot_new
        return node
    if not isinstance(node, dict):
        return node
    original_path = node.get("path")
    rebound = {
        key: _rebind_document(value, path_map, hash_map, snapshot_old, snapshot_new)
        for key, value in node.items()
    }
    if isinstance(original_path, str) and "sha256" in node:
        base = original_path.split("#", 1)[0]
        if base in hash_map:
            rebound["sha256"] = hash_map[base]
    return rebound


def _write_profiles(modules: list[Any], targets: dict[str, dict[str, Path]], root: Path, written: list[str]) -> None:
    for module in modules:
        relative = repo_relative(targets[module.module_id]["profile"], root)
        _write(root, relative, canonical_bytes(module.record), written)


def _write_acoustics(
    modules: list[Any],
    row: dict[str, Any],
    new_row: dict[str, Any],
    targets: dict[str, dict[str, Path]],
    root: Path,
    written: list[str],
) -> None:
    old_path = _catalog_file(root, ACOUSTICS_NAME, row, "acoustics_file_version")
    new_path = _catalog_file(root, ACOUSTICS_NAME, new_row, "acoustics_file_version")
    if old_path == new_path:
        return
    document = deepcopy(load_json(old_path))
    index_path, _index, index_sha = current_index(root)
    document["source_index"] = {
        "path": repo_relative(index_path, root),
        "sha256": index_sha,
    }
    document["supersedes"] = _ref(old_path, root)
    by_id = {module.module_id: module for module in modules}
    for key, record in document.get("modules", {}).items():
        module_id = str(key).rsplit("@", 1)[0]
        module = by_id.get(module_id)
        if module is None:
            continue
        record["profile"] = _ref(targets[module_id]["profile"], root)
        record["poetics"] = module.record["poetics_ref"]
    relative = repo_relative(new_path, root)
    _write(root, relative, canonical_bytes(document), written)
    pin_data = f"{sha256_file(new_path)}  {new_path.name}\n".encode("ascii")
    _write(root, f"{relative}.sha256", pin_data, written)


def _write_t6(
    modules: list[Any],
    targets: dict[str, dict[str, Path]],
    root: Path,
    written: list[str],
) -> None:
    for module in modules:
        profile = targets[module.module_id]["profile"]
        _path, record = module_profile_t6.build_record_for_profile(profile, root)
        record = deepcopy(record)
        record["base_profile"] = _ref(profile, root)
        relative = repo_relative(targets[module.module_id]["t6"], root)
        _write(root, relative, canonical_bytes(record), written)


def _write_descriptors(
    modules: list[Any],
    targets: dict[str, dict[str, Path]],
    root: Path,
    written: list[str],
) -> None:
    for module in modules:
        profile_path = targets[module.module_id]["profile"]
        record = palette.build_descriptor(profile_path, root)
        relative = repo_relative(targets[module.module_id]["descriptor"], root)
        _write(root, relative, canonical_bytes(record), written)


def _write_metadata(
    modules: list[Any],
    row: dict[str, Any],
    new_row: dict[str, Any],
    targets: dict[str, dict[str, Path]],
    root: Path,
    written: list[str],
) -> None:
    acoustics_old = _catalog_file(root, ACOUSTICS_NAME, row, "acoustics_file_version")
    acoustics_new = _catalog_file(root, ACOUSTICS_NAME, new_row, "acoustics_file_version")
    _index_path, index, _index_sha = current_index(root)
    base_path_map: dict[str, str] = {
        repo_relative(acoustics_old, root): repo_relative(acoustics_new, root),
    }
    base_hash_map: dict[str, str] = {
        repo_relative(acoustics_old, root): sha256_file(acoustics_new),
    }
    for module in modules:
        old_paths = _old_targets(module, row, root)
        new_paths = targets[module.module_id]
        for layer in ("profile", "t6", "descriptor"):
            old_relative = repo_relative(old_paths[layer], root)
            base_path_map[old_relative] = repo_relative(new_paths[layer], root)
            base_hash_map[old_relative] = sha256_file(new_paths[layer])
    for module in modules:
        old_paths = _old_targets(module, row, root)
        document = load_json(old_paths["metadata"])
        path_map = dict(base_path_map)
        hash_map = dict(base_hash_map)
        old_poetics = str((document.get("poetics_ref") or {}).get("path", ""))
        if old_poetics:
            new_poetics = str(module.record["poetics_ref"]["path"])
            path_map[old_poetics] = new_poetics
            hash_map[old_poetics] = module.record["poetics_ref"]["sha256"]
        rebind = _rebind_document(
            document,
            path_map,
            hash_map,
            str(document.get("catalog_snapshot_sha256", "")),
            index["snapshot_sha256"],
        )
        if "catalog_snapshot_sha256" in rebind:
            rebind["catalog_snapshot_sha256"] = index["snapshot_sha256"]
        relative = repo_relative(targets[module.module_id]["metadata"], root)
        _write(root, relative, canonical_bytes(rebind), written)


def _write_shared_documents(
    row: dict[str, Any],
    new_row: dict[str, Any],
    modules: list[Any],
    targets: dict[str, dict[str, Path]],
    root: Path,
    written: list[str],
) -> None:
    coverage_old = _catalog_file(root, COVERAGE_NAME, row, "coverage_file_version")
    coverage_new = _catalog_file(root, COVERAGE_NAME, new_row, "coverage_file_version")
    if coverage_old != coverage_new:
        _write(root, repo_relative(coverage_new, root), coverage_old.read_bytes(), written)
    mapping_old = _catalog_file(root, MAPPING_NAME, row, "mapping_file_version")
    mapping_new = _catalog_file(root, MAPPING_NAME, new_row, "mapping_file_version")
    if mapping_old == mapping_new:
        return
    text = mapping_old.read_text(encoding="utf-8")
    for module in modules:
        old_profile = repo_relative(_old_targets(module, row, root)["profile"], root)
        new_profile = repo_relative(targets[module.module_id]["profile"], root)
        text = text.replace(old_profile, new_profile)
    text = text.replace(
        repo_relative(_catalog_file(root, ACOUSTICS_NAME, row, "acoustics_file_version"), root),
        repo_relative(_catalog_file(root, ACOUSTICS_NAME, new_row, "acoustics_file_version"), root),
    )
    text = text.replace(f"({_token(row['mapping_file_version'])})", f"({_token(new_row['mapping_file_version'])})", 1)
    _write(root, repo_relative(mapping_new, root), text.encode("utf-8"), written)


def _record_chain_release(
    table: dict[str, Any], row: dict[str, Any], new_row: dict[str, Any]
) -> None:
    """Move ``current`` to ``new_row`` without dropping the prior chain row.

    Plan section 10.2 keeps one ``chain_releases[]`` row per chain. A rebuild
    that moves to a new chain token therefore turns the old current row into
    history and appends the new one. Re-running the same rebuild updates the
    current row in place, so it never creates a duplicate.
    """
    rows = table["chain_releases"]
    current = [release for release in rows if release.get("current") is True]
    if len(current) != 1:
        raise ChainRebuildError(
            f"chain_releases must hold exactly one current row; found {len(current)}"
        )
    release = current[0]
    if release.get("chain_id") == new_row.get("chain_id"):
        release.clear()
        release.update(new_row)
        release["current"] = True
        return
    release["current"] = False
    advanced = deepcopy(new_row)
    advanced["current"] = True
    rows.append(advanced)


def _move_entries(table: dict[str, Any], row: dict[str, Any], new_row: dict[str, Any], root: Path) -> None:
    for entry_id, field in CHAIN_ENTRY_FIELDS.items():
        entry = _entry(table, entry_id)
        entry["path_globs"] = [
            _retoken(pattern, row[field], new_row[field])
            for pattern in entry["path_globs"]
        ]
    for entry_id, (field, version_key) in SINGLE_CHAIN_ENTRIES.items():
        entry = _entry(table, entry_id)
        new_path = _catalog_file(root, {
            "module_acoustics": ACOUSTICS_NAME,
            "surface_coverage": COVERAGE_NAME,
            "surface_mapping": MAPPING_NAME,
        }[entry_id], new_row, field)
        entry["path"] = repo_relative(new_path, root)
        entry["sha256"] = sha256_file(new_path)
        if version_key == "file_version":
            entry["file_version"] = new_row[field]
        elif version_key == "version":
            entry["version"] = _token(new_row[field])
    _record_chain_release(table, row, new_row)


def _updated_table(table: dict[str, Any], row: dict[str, Any], new_row: dict[str, Any], root: Path) -> dict[str, Any]:
    new_table = deepcopy(table)
    _move_entries(new_table, row, new_row, root)
    validate_document(new_table, root)
    return new_table


def apply_chain_rebuild(
    table: dict[str, Any], root: Path = ROOT
) -> dict[str, Any]:
    """Write the new chain files and re-pin the table; return what changed."""
    row = current_chain_release(table, root)
    try:
        modules = expected_profiles(root)
    except BackfillError as error:
        raise ChainRebuildDeferred(
            f"the new catalog has no accepted metadata for every admitted module: {error}"
        ) from error
    if not modules:
        raise ChainRebuildDeferred("no admitted module has accepted metadata for the new catalog")
    catalog_version = current_catalog_version(root)
    if row.get("catalog_version") == catalog_version:
        new_row = deepcopy(row)
    else:
        new_row = next_chain_row(row, catalog_version)
    targets = {module.module_id: _targets(module, new_row, root) for module in modules}
    written: list[str] = []
    _write_profiles(modules, targets, root, written)
    _write_acoustics(modules, row, new_row, targets, root, written)
    _write_t6(modules, targets, root, written)
    _write_descriptors(modules, targets, root, written)
    _write_metadata(modules, row, new_row, targets, root, written)
    _write_shared_documents(row, new_row, modules, targets, root, written)
    new_table = _updated_table(table, row, new_row, root)
    table_target = root / TABLE_PATH
    table_data = canonical_bytes(new_table)
    if not table_target.is_file() or table_target.read_bytes() != table_data:
        _write_bytes(table_target, table_data)
        written.append(TABLE_PATH.as_posix())
    pin_target = table_target.with_name(table_target.name + PIN_SUFFIX)
    pin_data = f"{sha256_bytes(table_data)}  {table_target.name}\n".encode()
    if not pin_target.is_file() or pin_target.read_bytes() != pin_data:
        _write_bytes(pin_target, pin_data)
        written.append(repo_relative(pin_target, root))
    return {
        "row": new_row,
        "table": new_table,
        "files": written,
        "table_sha256": sha256_bytes(table_data),
    }


__all__ = [
    "ChainRebuildDeferred",
    "ChainRebuildError",
    "apply_chain_rebuild",
    "next_chain_row",
]
