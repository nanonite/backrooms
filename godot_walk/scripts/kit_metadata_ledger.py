"""Append-only ledger for authored kit module metadata (#309).

A source room logs `module_metadata_derived` and `module_metadata_accepted` in
`<source>/events.jsonl`. The authored kit modules have no source, so their
equivalent record is the append-only
`godot_walk/room_catalog/module_poetics/decisions.jsonl` that `accept-kit` has
already used for acceptance.

One record is one flat JSON object with `event_type`, `module_id`, `version`,
the file it writes and its SHA-256, and the record it supersedes. A legacy
acceptance line has no `event_type`; it is read as `module_metadata_accepted`.
The file is never rewritten. Nothing here writes accepted metadata, a draft, a
map, the catalog or a frozen file.
"""

from __future__ import annotations

import fcntl
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from deterministic_json import ROOT

KIT_LEDGER = "godot_walk/room_catalog/module_poetics/decisions.jsonl"
EVENT_DERIVED = "module_metadata_derived"
EVENT_ACCEPTED = "module_metadata_accepted"


class KitLedgerError(ValueError):
    """The kit metadata ledger is missing, unsafe or not readable."""


def ledger_path(root: Path = ROOT) -> Path:
    return root / KIT_LEDGER


def load_kit_events(root: Path = ROOT) -> list[dict[str, Any]]:
    """Every ledger record in file order; a legacy line is an accepted record."""
    path = ledger_path(root)
    if path.is_symlink():
        raise KitLedgerError(f"Kit metadata ledger is a symlink: {KIT_LEDGER}")
    if not path.is_file():
        return []
    events: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise KitLedgerError(
                f"{KIT_LEDGER} line {number} is not valid JSON"
            ) from error
        if not isinstance(record, dict):
            raise KitLedgerError(f"{KIT_LEDGER} line {number} is not a JSON object")
        record.setdefault("event_type", EVENT_ACCEPTED)
        record["sequence"] = len(events) + 1
        events.append(record)
    return events


def append_kit_event(record: dict[str, Any], root: Path = ROOT) -> int:
    """Append one typed record under a file lock; return its 1-based position."""
    if record.get("event_type") not in (EVENT_DERIVED, EVENT_ACCEPTED):
        raise KitLedgerError("Kit ledger record needs a known event_type")
    path = ledger_path(root)
    if path.is_symlink() or not path.parent.is_dir():
        raise KitLedgerError(f"Kit metadata ledger is missing or unsafe: {KIT_LEDGER}")
    sequence = len(load_kit_events(root)) + 1
    line = dict(record)
    line["recorded_at_utc"] = datetime.now(timezone.utc).isoformat()
    with path.open("a", encoding="utf-8") as stream:
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        stream.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
        stream.flush()
    return sequence


def newest_event(
    events: list[dict[str, Any]], event_type: str, entry: dict[str, Any]
) -> dict[str, Any] | None:
    """The newest record of one type for one module; the newest record decides."""
    found = [
        event for event in events
        if event.get("event_type") == event_type
        and event.get("module_id") == entry["module_id"]
        and event.get("version") == entry["version"]
    ]
    return found[-1] if found else None


__all__ = [
    "EVENT_ACCEPTED",
    "EVENT_DERIVED",
    "KIT_LEDGER",
    "KitLedgerError",
    "append_kit_event",
    "ledger_path",
    "load_kit_events",
    "newest_event",
]
