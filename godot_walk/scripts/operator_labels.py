#!/usr/bin/env python3
"""Record operator room labels and pairwise preferences (issue 290).

Low-friction walk-review line, run right after walking a map:

    python3 godot_walk/scripts/operator_labels.py accept \\
        godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v2 \\
        --tag depth_cues --note "eye-level depth reads well"

A label is a record of what the operator said. It never admits a room to the
catalog; the operator still walks and approves each map.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import operator_label_backfill as backfill
import operator_label_records as records
import operator_label_status as status_report

VERDICT_ALIASES = {
    "accept": "accepted",
    "reject": "rejected",
    "needs-work": "needs-work",
    "table": "tabled",
}


def _ref(value: str, root: Path) -> records.ModuleRef:
    return records.resolve_module(value, root)


def _label_replacement_error(
    existing: Path, verdict: str, force: bool, root: Path
) -> str | None:
    if not existing.is_file():
        return None
    previous = json.loads(existing.read_text(encoding="utf-8"))
    if previous["verdict"] == verdict:
        return None
    if not force:
        return (
            f"{records.repo_relative(existing, root)} already says "
            f"{previous['verdict']!r}; pass --force to change it"
        )
    if previous.get("source") != "operator":
        print(
            f"{records.repo_relative(existing, root)} was backfilled; an operator "
            "record may replace it",
            file=sys.stderr,
        )
    return None


def _record_label(args: argparse.Namespace, verdict: str, root: Path) -> int:
    reference = _ref(args.module, root)
    existing = records.label_path(reference.module_id, root)
    error = _label_replacement_error(existing, verdict, args.force, root)
    if error is not None:
        print(error, file=sys.stderr)
        return 1
    record = {
        "label_version": records.LABEL_VERSION,
        "module_id": reference.module_id,
        "module_version": reference.module_version,
        "room_family": reference.room_family,
        "verdict": verdict,
        "date": args.date or records.today(),
        "recorded_at_utc": records.utc_now(),
        "source": "operator",
        "evidence": [{"kind": "operator_attestation"}],
    }
    if args.tag:
        record["reason_tags"] = list(dict.fromkeys(args.tag))
    if args.note:
        record["note"] = args.note
    written = records.write_label(record, root, replace=True)
    path = records.label_path(reference.module_id, root)
    print(f"{written} {records.repo_relative(path, root)}")
    return 0


def _preference_replacement_error(args, existing: Path, root: Path) -> str | None:
    if not existing.is_file() or args.force:
        return None
    previous = json.loads(existing.read_text(encoding="utf-8"))
    if (previous.get("criterion"), previous.get("note")) == (args.criterion, args.note):
        return None
    return f"{records.repo_relative(existing, root)} already exists; pass --force"


def _preference_record(args, winner, loser) -> dict:
    identifier = records.preference_id(winner.module_id, loser.module_id, args.at)
    record = {
        "preference_version": records.PREFERENCE_VERSION,
        "preference_id": identifier,
        "winner_module_id": winner.module_id,
        "winner_module_version": winner.module_version,
        "loser_module_id": loser.module_id,
        "loser_module_version": loser.module_version,
        "pose": args.at,
        "view_kind": args.view_kind,
        "criterion": args.criterion,
        "date": args.date or records.today(),
        "recorded_at_utc": records.utc_now(),
        "source": "operator",
    }
    if args.note:
        record["note"] = args.note
    return record


def _record_preference(args: argparse.Namespace, root: Path) -> int:
    winner = _ref(args.winner, root)
    loser = _ref(args.loser, root)
    identifier = records.preference_id(winner.module_id, loser.module_id, args.at)
    existing = records.preference_path(identifier, root)
    error = _preference_replacement_error(args, existing, root)
    if error is not None:
        print(error, file=sys.stderr)
        return 1
    record = _preference_record(args, winner, loser)
    written = records.write_preference(record, root, replace=True)
    print(
        f"{written} "
        f"{records.repo_relative(records.preference_path(identifier, root), root)}"
    )
    return 0


def _backfill(args: argparse.Namespace, root: Path) -> int:
    summary = backfill.backfill(root)
    print(
        f"labels={summary['labels']} modules={summary['modules']} "
        f"created={summary['statuses']['created']} "
        f"updated={summary['statuses']['updated']} "
        f"unchanged={summary['statuses']['unchanged']} "
        f"conflicted={summary['statuses']['conflicted']}"
    )
    for warning in summary["warnings"]:
        print(f"warning: {warning}", file=sys.stderr)
    return 1 if args.strict and summary["warnings"] else 0


def _status(args: argparse.Namespace, root: Path) -> int:
    report = status_report.build_status(root, generated_on=args.date)
    if args.json:
        print(status_report.status_json(report))
        return 0
    paths = status_report.write_status(report, root)
    print(status_report.summarize(report))
    for path in paths:
        print(records.repo_relative(path, root))
    return 0


def _validate(root: Path) -> int:
    errors: list[str] = []
    for module_id, label in sorted(records.load_labels(root).items()):
        errors.extend(records.validate_label(label, root))
        expected = records.label_path(module_id, root)
        if expected.name != f"{label['module_id']}.v1.json":
            errors.append(
                f"{records.repo_relative(expected)}: filename does not match module id"
            )
    for preference in records.load_preferences(root):
        errors.extend(records.validate_preference(preference, root))
    for error in errors:
        print(error, file=sys.stderr)
    print(f"labels={len(records.load_labels(root))} errors={len(errors)}")
    return 1 if errors else 0


def _add_label_parser(subparsers, name: str) -> None:
    parser = subparsers.add_parser(name)
    parser.add_argument("module", help="room directory or module id")
    _add_label_arguments(parser)
    parser.set_defaults(
        handler=lambda args, root: _record_label(args, VERDICT_ALIASES[name], root)
    )


def _add_record_parser(subparsers) -> None:
    parser = subparsers.add_parser("record")
    parser.add_argument("module", help="room directory or module id")
    parser.add_argument("verdict", choices=records.VERDICTS)
    _add_label_arguments(parser)
    parser.set_defaults(
        handler=lambda args, root: _record_label(args, args.verdict, root)
    )


def _add_label_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--tag", action="append", choices=records.REASON_TAGS)
    parser.add_argument("--note", help="free-text operator note")
    parser.add_argument("--date", help="verdict date, YYYY-MM-DD (default today)")
    parser.add_argument(
        "--force", action="store_true", help="replace an earlier verdict"
    )


def _add_prefer_parser(subparsers) -> None:
    prefer = subparsers.add_parser("prefer")
    prefer.add_argument("winner")
    prefer.add_argument("loser")
    prefer.add_argument("--at", required=True, help="shared pose or view slug")
    prefer.add_argument("--view-kind", choices=("pose", "view"), default="pose")
    prefer.add_argument("--criterion", choices=records.CRITERIA, default="overall")
    prefer.add_argument("--note")
    prefer.add_argument("--date")
    prefer.add_argument("--force", action="store_true")
    prefer.set_defaults(handler=_record_preference)


def _add_maintenance_parsers(subparsers) -> None:
    backfill_parser = subparsers.add_parser("backfill")
    backfill_parser.add_argument(
        "--strict", action="store_true", help="fail on warnings"
    )
    backfill_parser.set_defaults(handler=_backfill)
    status_parser = subparsers.add_parser("status")
    status_parser.add_argument(
        "--json", action="store_true", help="print JSON, do not write"
    )
    status_parser.add_argument("--date", help="report date override")
    status_parser.set_defaults(handler=_status)
    validate_parser = subparsers.add_parser("validate")
    validate_parser.set_defaults(handler=lambda args, root: _validate(root))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", type=Path, default=records.ROOT)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name in ("accept", "reject", "needs-work", "table"):
        _add_label_parser(subparsers, name)
    _add_record_parser(subparsers)
    _add_prefer_parser(subparsers)
    _add_maintenance_parsers(subparsers)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        return args.handler(args, args.root.resolve())
    except records.LabelError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
