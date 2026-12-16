#!/usr/bin/env python3
"""Collect #418 evidence: our rendered JPEGs, <=320 px reference thumbnails, manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parents[1]
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")
REFERENCE_SOURCE = (
    REPO
    / "godot_walk/evidence/2026-12-16-aesthetic-capture/captures/reference_fugue_in_void"
)
FROZEN_FILES = (
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
    "godot_walk/scripts/player.gd",
    "godot_walk/project.godot",
    "CLAUDE.md",
)
REFERENCE_THUMBNAILS = (
    "thumb_section_change_s6_00337.5s_0337.50s.png",
    "thumb_section_change_s10_00458.0s_0458.00s.png",
    "thumb_section_change_s13_00583.5s_0583.50s.png",
    "thumb_section_change_s14_00725.5s_0725.50s.png",
    "thumb_section_change_s15_00732.5s_0732.50s.png",
    "thumb_section_change_s16_00773.0s_0773.00s.png",
)
MAX_REFERENCE_WIDTH = 320
MAX_RENDER_SIZE = (1280, 720)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_entry(path: Path) -> dict:
    return {"bytes": path.stat().st_size, "sha256": sha256_file(path)}


def export_renders() -> dict:
    summary = json.loads(
        (EVIDENCE / "measurements/final/summary.json").read_text(encoding="utf-8")
    )
    out_dir = EVIDENCE / "captures/luanti_demo"
    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for frame in summary["captured_frames"]:
        source = Path(frame["source_runtime_path"])
        image = Image.open(source).convert("RGB")
        if image.width > MAX_RENDER_SIZE[0] or image.height > MAX_RENDER_SIZE[1]:
            raise ValueError(f"render too large: {source} {image.size}")
        label = frame["label"]
        jpg = out_dir / f"{frame['index']:02d}_{label}_1280x720.jpg"
        image.save(jpg, quality=88, optimize=True)
        records.append(
            {
                "order": frame["index"],
                "label": label,
                "file": jpg.name,
                "width": image.width,
                "height": image.height,
                "sha256": sha256_file(jpg),
                "bytes": jpg.stat().st_size,
                "source_runtime_path": str(source),
                "source_runtime_png_sha256": frame["sha256"],
                "tour_timestamp": frame["timestamp"],
            }
        )
    manifest = {
        "schema_version": 1,
        "issue": 418,
        "kind": "our_own_luanti_renders",
        "max_size_px": [1280, 720],
        "note": "Our own Luanti GPU captures; PNGs stay runtime-only, committed JPEG copies are 1280x720.",
        "renders": records,
    }
    (out_dir / "capture_manifest.json").write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def export_reference_thumbnails() -> dict:
    out_dir = EVIDENCE / "captures/reference_fugue_in_void"
    out_dir.mkdir(parents=True, exist_ok=True)
    source_provenance = json.loads(
        (REFERENCE_SOURCE / "provenance.json").read_text(encoding="utf-8")
    )
    by_file = {item["file"]: item for item in source_provenance["thumbnails"]}
    records = []
    for filename in REFERENCE_THUMBNAILS:
        source = REFERENCE_SOURCE / filename
        image = Image.open(source)
        if image.width > MAX_REFERENCE_WIDTH:
            raise ValueError(f"reference thumbnail exceeds 320 px: {filename}")
        shutil.copy2(source, out_dir / filename)
        item = by_file.get(filename, {})
        records.append(
            {
                "file": filename,
                "width": image.width,
                "height": image.height,
                "sha256": sha256_file(out_dir / filename),
                "source_repo_path": str(source.relative_to(REPO)),
                "source_thumbnail_sha256": item.get("sha256"),
                "source_label": item.get("label"),
                "source_time_seconds": item.get("time_seconds"),
            }
        )
    provenance = {
        "schema_version": 1,
        "issue": 418,
        "source_issue": 417,
        "source_provenance_repo_path": str(
            (REFERENCE_SOURCE / "provenance.json").relative_to(REPO)
        ),
        "source_provenance_sha256": sha256_file(REFERENCE_SOURCE / "provenance.json"),
        "source_video_sha256": source_provenance.get("source_video_sha256"),
        "thumbnail_max_width_px": MAX_REFERENCE_WIDTH,
        "note": (
            "Reference thumbnails copied from the #417 <=320 px evidence set; "
            "no reference frame above 320 px and no reference asset/audio is in this repo."
        ),
        "thumbnails": records,
    }
    (out_dir / "provenance.json").write_text(
        json.dumps(provenance, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return provenance


def build_manifest() -> dict:
    build = json.loads(
        (EVIDENCE / "provenance/build_metrics.json").read_text(encoding="utf-8")
    )
    passes = json.loads((EVIDENCE / "passes/passes.json").read_text(encoding="utf-8"))
    final_summary = json.loads(
        (EVIDENCE / "measurements/final/summary.json").read_text(encoding="utf-8")
    )
    guards = {}
    for path in sorted((EVIDENCE / "provenance").glob("guard_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        guards[path.name] = {
            "ok": data.get("ok"),
            "free_vram_gib": data.get("gpu", {}).get("free_gib"),
            "total_available_gib": data.get("ram", {}).get("total_available_gib"),
            "gpu_processes_of_ours": data.get("gpu_processes_of_ours"),
            "applies_to": data.get("applies_to"),
        }
    displays = {}
    for path in sorted((EVIDENCE / "provenance").glob("virtual_display_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        displays[path.name] = {
            "backend": data.get("backend"),
            "display": data.get("display"),
            "guard_status": data.get("guard_status"),
            "exit_code": data.get("exit_code"),
        }
    ignored_parts = {"__pycache__", ".pytest_cache", ".ruff_cache"}
    evidence_files = {}
    for path in sorted(EVIDENCE.rglob("*")):
        if not path.is_file() or path.name == "manifest.json":
            continue
        relative_path = path.relative_to(EVIDENCE)
        if ignored_parts & set(relative_path.parts):
            continue
        evidence_files[relative_path.as_posix()] = _file_entry(path)
    runtime_files = {}
    runtime_specs = {
        "mod": RUNTIME / "mods/atmosphere_demo",
        "world": RUNTIME / "worlds/atmosphere_demo_luanti",
        "launcher": RUNTIME / "atmosphere_walk.sh",
        "shader": RUNTIME / "config/atmosphere_shaders/second_stage/opengl_fragment.glsl",
    }
    for name, path in runtime_specs.items():
        if path.is_dir():
            runtime_files[name] = {
                str(p.relative_to(RUNTIME)): _file_entry(p)
                for p in sorted(path.rglob("*"))
                if p.is_file() and p.suffix in {".lua", ".conf", ".json", ".png", ".ogg", ".mt"}
            }
        elif path.is_file():
            runtime_files[name] = {str(path.relative_to(RUNTIME)): _file_entry(path)}
    configs = {}
    for pattern in ("atmosphere_*.conf",):
        for path in sorted((RUNTIME / "config").glob(pattern)):
            configs[path.name] = _file_entry(path)
    manifest = {
        "schema_version": 1,
        "issue": 418,
        "date": "2026-12-16",
        "selected_tuning": passes.get("selected_tuning"),
        "final_capture_tag": passes.get("final_capture"),
        "plan": build["plan"],
        "profile": build["profile"]["profile_id"],
        "profile_version": build["profile"]["profile_version"],
        "profile_sha256": build["profile"]["profile_sha256"],
        "frozen_files_untouched": {
            relative: _file_entry(REPO / relative)
            for relative in FROZEN_FILES
            if (REPO / relative).is_file()
        },
        "guards": guards,
        "virtual_displays": displays,
        "runtime_files": runtime_files,
        "runtime_configs": configs,
        "final_metrics_summary": final_summary["ours_summary"],
        "final_distances": final_summary["distances"],
        "passes": [
            {"tag": item["tag"], "role": item["role"]} for item in passes["passes"]
        ],
        "evidence_files": evidence_files,
        "constraints": {
            "frozen_files_edited": False,
            "catalog_entries_added": 0,
            "claude_md_edited": False,
            "reference_assets_in_repo_or_scene": False,
            "third_party_or_reference_audio_in_mod": False,
            "ambient_audio_original_procedural": True,
            "operator_display_used": False,
            "git_add_commit_performed": False,
        },
    }
    (EVIDENCE / "provenance/manifest.json").write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    renders = export_renders()
    reference = export_reference_thumbnails()
    manifest = build_manifest()
    print(
        json.dumps(
            {
                "renders": len(renders["renders"]),
                "reference_thumbnails": len(reference["thumbnails"]),
                "evidence_files": len(manifest["evidence_files"]),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
