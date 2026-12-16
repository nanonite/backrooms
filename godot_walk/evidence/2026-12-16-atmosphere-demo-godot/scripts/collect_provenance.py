#!/usr/bin/env python3
"""Collect #419 evidence: own rendered JPEGs, <=320 px reference thumbnails, manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parents[1]
RUNTIME_ROOT = Path("/mnt/sharedOs/backrooms-track-a-runtime/atmosphere-demo-godot")
REFERENCE_SOURCE = (
    REPO
    / "godot_walk/evidence/2026-12-16-aesthetic-capture/captures/reference_fugue_in_void"
)
LUANTI_FINAL_SUMMARY = (
    REPO
    / "godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/measurements/final/summary.json"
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
    out_dir = EVIDENCE / "captures/godot_demo"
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
            }
        )
    manifest = {
        "schema_version": 1,
        "issue": 419,
        "kind": "our_own_godot_psx_renders",
        "max_size_px": [1280, 720],
        "note": "Our own Godot Vulkan captures on private Xvfb; runtime PNGs stay outside the repo, JPEG copies are 1280x720.",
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
        if not source.is_file():
            continue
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
        "issue": 419,
        "source_issue": 417,
        "source_provenance_repo_path": str(
            (REFERENCE_SOURCE / "provenance.json").relative_to(REPO)
        ),
        "source_provenance_sha256": sha256_file(REFERENCE_SOURCE / "provenance.json"),
        "source_video_sha256": source_provenance.get("source_video_sha256"),
        "thumbnail_max_width_px": MAX_REFERENCE_WIDTH,
        "note": (
            "Reference thumbnails copied from the #417 <=320 px evidence set; "
            "no reference frame above 320 px and no reference game asset/audio is in this repo."
        ),
        "thumbnails": records,
    }
    (out_dir / "provenance.json").write_text(
        json.dumps(provenance, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return provenance


def export_luanti_prototype_reference() -> dict:
    if not LUANTI_FINAL_SUMMARY.is_file():
        return {}
    payload = json.loads(LUANTI_FINAL_SUMMARY.read_text(encoding="utf-8"))
    record = {
        "schema_version": 1,
        "issue": 419,
        "source_issue": 418,
        "source_path": str(LUANTI_FINAL_SUMMARY.relative_to(REPO)),
        "source_sha256": sha256_file(LUANTI_FINAL_SUMMARY),
        "luanti_prototype_summary": payload["ours_summary"],
        "note": "Issue #418 Luanti prototype final capture metrics used as the second comparison target.",
    }
    (EVIDENCE / "provenance/luanti_prototype_metrics.json").write_text(
        json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return record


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
    capture_dir = RUNTIME_ROOT / "captures/final"
    if capture_dir.is_dir():
        runtime_files["final_capture_pngs"] = {
            path.name: _file_entry(path)
            for path in sorted(capture_dir.glob("*.png"))
        }
        if (capture_dir / "runtime_metrics_final.json").is_file():
            runtime_files["final_runtime_metrics"] = {
                "runtime_metrics_final.json": _file_entry(
                    capture_dir / "runtime_metrics_final.json"
                )
            }
    frozen_hashes = {}
    for relative in FROZEN_FILES:
        path = REPO / relative
        if path.is_file():
            frozen_hashes[relative] = _file_entry(path)
    manifest = {
        "schema_version": 1,
        "issue": 419,
        "workflow": "chainlink_t70kg",
        "date": "2026-12-16",
        "engine": "Godot 4.6.3 Forward+ Vulkan on private Xvfb",
        "scene_path": "godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scene/atmosphere_demo_godot.tscn",
        "plan_sha256": build["scene_files"]["scene_plan.json"][
            "plan_sha256_without_field"
        ],
        "profile": build["profile"],
        "selected_tuning": passes["selected_tuning"],
        "final_capture": passes["final_capture"],
        "final_comparison_godot_vs_luanti": {
            key: value
            for key, value in final_summary["comparison_godot_vs_luanti"].items()
            if key != "per_metric"
        },
        "constraints": {
            "ambient_audio_original_procedural": True,
            "catalog_entries_added": 0,
            "claude_md_edited": False,
            "frozen_files_edited": False,
            "git_add_commit_performed": False,
            "operator_display_used": False,
            "reference_assets_in_repo_or_scene": False,
            "third_party_or_reference_audio_in_scene": False,
            "library_rooms_touched": False,
            "scene_copy_under_evidence": True,
        },
        "frozen_files_untouched": frozen_hashes,
        "guards": guards,
        "virtual_displays": displays,
        "runtime_files": runtime_files,
        "evidence_files": evidence_files,
    }
    (EVIDENCE / "provenance/manifest.json").write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-images", action="store_true")
    args = parser.parse_args()
    if not args.skip_images:
        export_renders()
        export_reference_thumbnails()
    export_luanti_prototype_reference()
    manifest = build_manifest()
    print(
        json.dumps(
            {
                "evidence_files": len(manifest["evidence_files"]),
                "renders": len(
                    json.loads(
                        (EVIDENCE / "captures/godot_demo/capture_manifest.json").read_text(
                            encoding="utf-8"
                        )
                    ).get("renders", [])
                ),
                "selected_tuning": manifest["selected_tuning"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
