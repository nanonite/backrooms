#!/usr/bin/env python3
"""Build the deterministic input manifest for the issue-289 spike."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spike_common import (
    EVIDENCE_DIR,
    MODEL_ID,
    REPO_ROOT,
    image_metadata,
    rel,
    save_json,
    sha256_file,
    utc_now,
)

ROOMS_GLOB = "godot_walk/source_library/sources/*/rooms/*"
TASK_DESIGNATED_ACCEPTED = {"slot-canyon-courtyard-v2"}
AUDIO_GLOB = (
    "godot_walk/evidence/2026-11-19-issue-276-movie-maker-audio/captures/**/*.wav"
)
SPECTROGRAM_GLOB = "godot_walk/evidence/2026-11-19-issue-276-movie-maker-audio/measurements/*_spectrogram.png"
VIDEO_CLIPS = [
    {
        "id": "antelope-000s",
        "source": "data/videos/Antelope Canyon in 4K - World's Most Iconic Slot Canyon - UHD 4K.mp4",
        "start": 0,
        "duration": 4,
    },
    {
        "id": "antelope-020s",
        "source": "data/videos/Antelope Canyon in 4K - World's Most Iconic Slot Canyon - UHD 4K.mp4",
        "start": 20,
        "duration": 4,
    },
    {
        "id": "verdure-300s",
        "source": "data/videos/Backrooms - Found Footage #55 (Hills of Synthetic Verdure).mp4",
        "start": 300,
        "duration": 4,
    },
    {
        "id": "bill-viola-000s",
        "source": "data/videos/Bill Viola 'The Sleep of Reason' 1988.mp4",
        "start": 0,
        "duration": 4,
    },
]


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def acceptance_of(room_dir: Path) -> tuple[str, str | None]:
    candidates = [room_dir / "operator_review.json", *room_dir.glob("*accepted*.json")]
    for path in candidates:
        if not path.is_file():
            continue
        data = load_json(path)
        decision = data.get("decision") or (data.get("operator_decision") or {}).get(
            "status"
        )
        if decision == "accepted" or data.get("status") == "accepted_reference":
            return "operator_accepted", rel(path)
    if room_dir.name in TASK_DESIGNATED_ACCEPTED:
        return (
            "task_designated_accepted",
            "operator direction for issue 289 (no operator receipt file)",
        )
    return "pending_review", None


def unique(items: list[str]) -> list[str]:
    seen: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.append(item)
    return seen


def module_text(room_dir: Path) -> tuple[str, dict]:
    candidate_path = room_dir / "adaptation_candidate.json"
    if not candidate_path.is_file():
        return room_dir.name.replace("-", " "), {}
    data = load_json(candidate_path)
    source = (data.get("source_observations") or {}).get("video") or {}
    suitability = (data.get("source_observations") or {}).get("suitability") or {}
    frames = (data.get("source_observations") or {}).get("frames") or []
    roles = unique(
        [crop.get("role", "") for frame in frames for crop in frame.get("crops", [])]
    )
    source_name = Path(source.get("path", "")).stem.replace("_", " ").replace("-", " ")
    rationale = " ".join(suitability.get("rationale", [])[:3])
    pieces = [
        f"Module {data.get('adaptation_id', room_dir.name)}.",
        f"Adapted from video source {source_name}." if source_name else "",
        f"Direct crops: {', '.join(roles)}." if roles else "",
        rationale,
    ]
    text = " ".join(piece for piece in pieces if piece).strip()
    return text, {
        "candidate_path": rel(candidate_path),
        "candidate_sha256": sha256_file(candidate_path),
        "source_video": source.get("path"),
        "source_sha256": source.get("sha256"),
        "crop_roles": roles,
    }


def module_records() -> list[dict]:
    modules = []
    for room_path in sorted(REPO_ROOT.glob(ROOMS_GLOB)):
        captures = sorted(room_path.glob("captures/*.png"))
        if not captures:
            continue
        label, evidence = acceptance_of(room_path)
        text, provenance = module_text(room_path)
        source_id = room_path.parents[1].name
        modules.append(
            {
                "module_id": f"{source_id}__{room_path.name}",
                "source_id": source_id,
                "room": room_path.name,
                "label": label,
                "acceptance_evidence": evidence,
                "module_text": text,
                "provenance": provenance,
                "captures": [
                    {
                        "path": rel(path),
                        "sha256": sha256_file(path),
                        **image_metadata(path),
                    }
                    for path in captures
                ],
            }
        )
    return modules


def audio_records() -> list[dict]:
    records, seen = [], set()
    for path in sorted(REPO_ROOT.glob(AUDIO_GLOB)):
        relative = path.relative_to(
            REPO_ROOT
            / "godot_walk/evidence/2026-11-19-issue-276-movie-maker-audio/captures"
        )
        capture_id = relative.parts[0] if len(relative.parts) > 1 else relative.stem
        item_id = capture_id if capture_id not in seen else f"{capture_id}__{path.stem}"
        seen.add(item_id)
        measurement = (
            REPO_ROOT
            / "godot_walk/evidence/2026-11-19-issue-276-movie-maker-audio/measurements"
            / f"{capture_id}_measurement.json"
        )
        records.append(
            {
                "id": item_id,
                "path": rel(path),
                "sha256": sha256_file(path),
                "kind": audio_kind(capture_id),
                "measurement_path": rel(measurement) if measurement.is_file() else None,
                "measurement": load_json(measurement)
                if measurement.is_file()
                else None,
            }
        )
    return records


def audio_kind(capture_id: str) -> str:
    if "reverb-on" in capture_id:
        return "reverb_on"
    if "reverb-off" in capture_id:
        return "reverb_off"
    if "spectrogram" in capture_id or "synthetic" in capture_id:
        return "synthetic_tone_clip"
    if "spatial3d" in capture_id:
        return "spatial3d"
    if "walk" in capture_id:
        return "footsteps_walk"
    return "other"


def ensure_video_clips() -> list[dict]:
    output_dir = EVIDENCE_DIR / "captures" / "video_clips"
    output_dir.mkdir(parents=True, exist_ok=True)
    clips = []
    for spec in VIDEO_CLIPS:
        clip = output_dir / f"{spec['id']}.mp4"
        source = REPO_ROOT / spec["source"]
        if not clip.is_file():
            command = [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-ss",
                str(spec["start"]),
                "-i",
                str(source),
                "-t",
                str(spec["duration"]),
                "-vf",
                "scale=640:-2",
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                str(clip),
            ]
            subprocess.run(command, check=True)
        clips.append({**spec, "clip_path": rel(clip), "sha256": sha256_file(clip)})
    for path in sorted(REPO_ROOT.glob("data/videos/*.mp4")):
        if path.name.startswith("corridor_") or path.name == "dead_end.mp4":
            clips.append(
                {
                    "id": path.stem,
                    "source": rel(path),
                    "start": 0,
                    "duration": 4,
                    "clip_path": rel(path),
                    "sha256": sha256_file(path),
                }
            )
    return clips


def spectrogram_records() -> list[dict]:
    return [
        {"path": rel(path), "sha256": sha256_file(path), **image_metadata(path)}
        for path in sorted(REPO_ROOT.glob(SPECTROGRAM_GLOB))
    ]


def main() -> None:
    modules = module_records()
    manifest = {
        "schema_version": 1,
        "created_at_utc": utc_now(),
        "issue": 289,
        "model_id": MODEL_ID,
        "label_policy": {
            "operator_accepted": "room has an operator_review.json or *accepted*.json with an accepted decision",
            "task_designated_accepted": "issue-289 operator direction names the room accepted; no receipt file found",
            "pending_review": "no operator acceptance record was found",
        },
        "modules": modules,
        "audio": audio_records(),
        "videos": ensure_video_clips(),
        "spectrograms": spectrogram_records(),
        "frozen_files": [
            "godot_walk/scripts/player.gd",
            "godot_walk/project.godot",
            "godot_walk/scenes/library",
            "godot_walk/room_catalog/catalog.json",
            "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
            "godot_walk/room_catalog/PALETTES.md",
        ],
    }
    save_json(EVIDENCE_DIR / "manifest.json", manifest)
    counts = {}
    for module in modules:
        counts[module["label"]] = counts.get(module["label"], 0) + len(
            module["captures"]
        )
    print(
        json.dumps(
            {
                "modules": len(modules),
                "images": counts,
                "audio": len(manifest["audio"]),
                "videos": len(manifest["videos"]),
                "spectrograms": len(manifest["spectrograms"]),
            }
        )
    )


if __name__ == "__main__":
    main()
