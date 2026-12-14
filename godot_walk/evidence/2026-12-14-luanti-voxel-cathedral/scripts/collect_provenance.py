#!/usr/bin/env python3
"""Merge issue #410 Python, Luanti-server and client-capture metrics.

Reads only the runtime logs/screenshots and the evidence JSON, then writes:
  provenance/voxel_metrics.json     (merged per-scene numbers)
  provenance/manifest.json          (sha256 ledger of inputs/outputs)
  captures/*.jpg                    (1280x720 small JPEG copies)
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = REPO_ROOT / "godot_walk/evidence/2026-12-14-luanti-voxel-cathedral"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")
PROVENANCE = EVIDENCE / "provenance"
CAPTURES = EVIDENCE / "captures"

SCENES = [
    "cathedral_1m",
    "cathedral_05m",
    "cathedral_025m",
    "hall_v2_1m",
    "hall_v2_05m",
    "hall_v2_025m",
]

# Values read from the in-client debug overlay (top line) in each
# screenshots/voxel/<scene>_debug_fps.png capture at 1280x720.
CAPTURE_OBSERVED = {
    "cathedral_1m": {"fps": 58, "drawtime_ms": 8.8},
    "cathedral_05m": {"fps": 59, "drawtime_ms": 9.3},
    "cathedral_025m": {"fps": 51, "drawtime_ms": 16},
    "hall_v2_1m": {"fps": 59, "drawtime_ms": 8.8},
    "hall_v2_05m": {"fps": 55, "drawtime_ms": 15},
    "hall_v2_025m": {"fps": 36, "drawtime_ms": 25},
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_vec(text: str) -> list[float]:
    return [float(value) for value in text.split(",")]


def parse_walk_log(log_text: str) -> dict:
    start_match = re.search(
        r"\[voxel:walk\] start pos=\(([-0-9.]+),([-0-9.]+),([-0-9.]+)\) collision_height=([0-9.]+)",
        log_text,
    )
    if not start_match:
        return {"found": False}
    start = [
        float(start_match.group(1)),
        float(start_match.group(2)),
        float(start_match.group(3)),
    ]
    samples = []
    for match in re.finditer(
        r"\[voxel:walk\] t=([0-9.]+) pos=\(([-0-9.]+),([-0-9.]+),([-0-9.]+)\)", log_text
    ):
        samples.append(
            {
                "t_s": float(match.group(1)),
                "pos": [
                    float(match.group(2)),
                    float(match.group(3)),
                    float(match.group(4)),
                ],
            }
        )
    if not samples:
        return {"found": True, "start": start, "samples": 0}
    end = samples[-1]["pos"]
    horizontal_displacement = (
        (end[0] - start[0]) ** 2 + (end[2] - start[2]) ** 2
    ) ** 0.5
    max_abs_y = max(abs(sample["pos"][1] - start[1]) for sample in samples)
    moving_samples = [
        sample
        for sample in samples
        if ((sample["pos"][0] - start[0]) ** 2 + (sample["pos"][2] - start[2]) ** 2)
        ** 0.5
        > 0.05
    ]
    return {
        "found": True,
        "start": [round(value, 4) for value in start],
        "collision_height_m": float(start_match.group(4)),
        "end": [round(value, 4) for value in end],
        "horizontal_displacement_m": round(horizontal_displacement, 4),
        "max_abs_vertical_change_m": round(max_abs_y, 4),
        "samples": len(samples),
        "first_moving_t_s": moving_samples[0]["t_s"] if moving_samples else None,
        "stayed_on_floor": max_abs_y < 0.05,
        "moved": horizontal_displacement > 0.5,
    }


def parse_view_log(log_text: str) -> list[dict]:
    views = []
    for match in re.finditer(
        r"\[voxel:view\] start id=(\S+) index=(\d+) pos=\(([-0-9.]+),([-0-9.]+),([-0-9.]+)\)",
        log_text,
    ):
        views.append(
            {
                "id": match.group(1),
                "index": int(match.group(2)),
                "pos": [
                    float(match.group(3)),
                    float(match.group(4)),
                    float(match.group(5)),
                ],
            }
        )
    return views


def count_errors(path: Path) -> int:
    if not path.exists():
        return 0
    text = path.read_text(encoding="utf-8", errors="replace")
    return len(re.findall(r"(?m)^\S+ \S+: ERROR", text)) + text.count("ERROR[")


def copy_captures() -> dict:
    CAPTURES.mkdir(parents=True, exist_ok=True)
    copied = {}
    for scene in SCENES:
        for suffix, out_suffix in (
            ("view1", "view1_1280x720.jpg"),
            ("view2", "view2_1280x720.jpg"),
            ("debug_fps", "debug_fps_1280x720.jpg"),
        ):
            source = RUNTIME / "screenshots/voxel" / f"{scene}_{suffix}.png"
            target = CAPTURES / f"{scene}_{out_suffix}"
            with Image.open(source) as image:
                rgb = image.convert("RGB")
                if rgb.size != (1280, 720):
                    raise ValueError(f"{source} is {rgb.size}, expected 1280x720")
                rgb.save(target, "JPEG", quality=82, optimize=True)
            copied[str(target.relative_to(EVIDENCE))] = {
                "path": str(target),
                "source_runtime_png": str(source),
                "source_sha256": sha256_file(source),
                "sha256": sha256_file(target),
                "bytes": target.stat().st_size,
                "resolution": [1280, 720],
            }
    return copied


def main() -> int:
    metrics_path = PROVENANCE / "voxel_metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    capture_files = copy_captures()
    for scene in SCENES:
        scene_metrics = metrics["scenes"][scene]
        server_path = RUNTIME / "logs" / f"measure_{scene}.json"
        server = json.loads(server_path.read_text(encoding="utf-8"))
        scene_metrics["server_measure"] = server
        serve_log = RUNTIME / "logs" / f"serve_{scene}.log"
        serve_text = serve_log.read_text(encoding="utf-8", errors="replace")
        scene_metrics["serve_capture"] = {
            "views": parse_view_log(serve_text),
            "walk": parse_walk_log(serve_text),
            "serve_log_errors": count_errors(serve_log),
            "client_log_errors": count_errors(
                RUNTIME / "logs" / f"client_{scene}_stdout.log"
            ),
        }
        scene_metrics["capture"] = {
            **CAPTURE_OBSERVED[scene],
            "fps_source": f"captures/{scene}_debug_fps_1280x720.jpg (client F5 overlay)",
            "resolution": [1280, 720],
            "gpu_used": False,
            "gl_path": "Xvfb + Mesa llvmpipe (SDL_VIDEO_X11_FORCE_EGL=1)",
            "vram_before_mib": int(
                (RUNTIME / "logs/voxel_vram_before.txt")
                .read_text()
                .strip()
                .splitlines()[-1]
            ),
            "vram_after_mib": int(
                (RUNTIME / "logs/voxel_vram_after.txt")
                .read_text()
                .strip()
                .splitlines()[-1]
            ),
        }
        scene_metrics["captures"] = {
            key: value
            for key, value in capture_files.items()
            if Path(key).name.startswith(scene + "_")
        }
        scene_metrics["captures"]["walk_end_runtime_png"] = str(
            RUNTIME / "screenshots/voxel" / f"{scene}_walk_end.png"
        )
    metrics["guard_precheck"] = json.loads(
        (PROVENANCE / "guard_precheck.json").read_text(encoding="utf-8")
    )
    metrics["capture_environment"] = {
        "display": "Xvfb :158 1280x720x24, no window manager",
        "gl_path": "Mesa llvmpipe via EGL (SDL_VIDEO_X11_FORCE_EGL=1)",
        "gpu_used": False,
        "vram_unchanged": (
            (RUNTIME / "logs/voxel_vram_before.txt").read_text().strip()
            == (RUNTIME / "logs/voxel_vram_after.txt").read_text().strip()
        ),
        "vram_before_mib": int(
            (RUNTIME / "logs/voxel_vram_before.txt")
            .read_text()
            .strip()
            .splitlines()[-1]
        ),
        "vram_after_mib": int(
            (RUNTIME / "logs/voxel_vram_after.txt").read_text().strip().splitlines()[-1]
        ),
        "client_view_range_nodes": 80,
        "display_gamma": 1.6,
        "eye_height_m": 1.1,
        "luanti_player_collision_height_m": 2.21,
        "note": "Same capture path as #409: CPU llvmpipe, no GPU process started.",
    }
    metrics_path.write_text(
        json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    manifest = {
        "schema": "luanti-voxel-manifest/1",
        "issue": 410,
        "inputs": {
            "cathedral_obj": {
                "path": str(RUNTIME / "assets/cathedral_loft_aligned.obj"),
                "sha256": sha256_file(RUNTIME / "assets/cathedral_loft_aligned.obj"),
            },
            "hall_v2_obj": {
                "path": str(RUNTIME / "assets/hall_v2.obj"),
                "sha256": sha256_file(RUNTIME / "assets/hall_v2.obj"),
            },
            "hall_v2_export_report": {
                "path": str(RUNTIME / "assets/hall_v2_export_report.json"),
                "sha256": sha256_file(RUNTIME / "assets/hall_v2_export_report.json"),
            },
        },
        "evidence": {},
        "runtime": {},
    }
    for path in sorted(EVIDENCE.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            manifest["evidence"][str(path.relative_to(EVIDENCE))] = {
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
    runtime_patterns = [
        "worlds/voxel_*/worldmods/luanti_voxel/init.lua",
        "worlds/voxel_*/worldmods/luanti_voxel/scene.json",
        "worlds/voxel_*/worldmods/luanti_voxel/mod.conf",
        "worlds/voxel_*/worldmods/luanti_voxel/textures/*.png",
        "config/voxel_*.conf",
        "logs/measure_*.json",
        "logs/serve_*.log",
        "logs/client_*_stdout.log",
        "screenshots/voxel/*.png",
    ]
    for pattern in runtime_patterns:
        for path in sorted(RUNTIME.glob(pattern)):
            manifest["runtime"][str(path.relative_to(RUNTIME))] = {
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
    (PROVENANCE / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"merged {len(SCENES)} scenes; manifest entries {len(manifest['evidence'])} evidence, {len(manifest['runtime'])} runtime"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
