"""Build the #417 evidence provenance manifest (committed files, runtime refs)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

FROZEN_FILES = (
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
    "godot_walk/scripts/player.gd",
    "godot_walk/project.godot",
)

RUNTIME_ROOTS = {
    "fugue_in_void_run01": "/mnt/sharedOs/backrooms-track-a-runtime/aesthetic-capture/fugue-in-void/run01",
    "brutalism_run01": "/mnt/sharedOs/backrooms-track-a-runtime/aesthetic-capture/brutalism-prelude-on-stone/run01",
    "godot_prototype_raw": "/mnt/sharedOs/backrooms-track-a-runtime/aesthetic-capture/godot-prototype-raw",
    "luanti_work": "/mnt/sharedOs/backrooms-track-a-runtime/aesthetic-capture/luanti-work",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_entry(path: Path) -> dict:
    return {"sha256": _sha256(path), "bytes": path.stat().st_size}


def _runtime_entry(root: Path) -> dict:
    if not root.exists():
        return {"exists": False}
    files = sorted(path for path in root.rglob("*") if path.is_file())
    entry = {
        "exists": True,
        "path": str(root),
        "file_count": len(files),
        "total_bytes": sum(path.stat().st_size for path in files),
    }
    for name in ("session.mp4", "video_probe.json", "capture_meta.txt", "game.log"):
        candidate = root / name
        if candidate.is_file() and candidate.stat().st_size <= 200 * 1024 * 1024:
            entry[name] = _file_entry(candidate)
    return entry


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[4])
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    evidence = args.evidence.resolve()
    payload = {
        "issue": 417,
        "date": "2026-12-16",
        "frozen_files_untouched": {
            relative: _file_entry(repo / relative)
            for relative in FROZEN_FILES if (repo / relative).is_file()
        },
        "evidence_files": {},
        "runtime_artifacts": {
            name: _runtime_entry(Path(path)) for name, path in RUNTIME_ROOTS.items()
        },
        "guards": {},
    }
    for path in sorted(evidence.rglob("*")):
        if not path.is_file() or path == args.out.resolve():
            continue
        relative = path.relative_to(evidence).as_posix()
        payload["evidence_files"][relative] = _file_entry(path)
    guard_dir = evidence / "provenance"
    for path in sorted(guard_dir.glob("guard_*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        ram = data.get("ram", {})
        gpu = data.get("gpu", {})
        payload["guards"][path.name] = {
            "ok": data.get("ok"),
            "free_vram_gib": gpu.get("free_gib"),
            "total_available_gib": ram.get("total_available_gib"),
            "gpu_processes_of_ours": data.get("gpu_processes_of_ours"),
            "applies_to": data.get("applies_to"),
        }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"manifest {args.out} evidence_files={len(payload['evidence_files'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
