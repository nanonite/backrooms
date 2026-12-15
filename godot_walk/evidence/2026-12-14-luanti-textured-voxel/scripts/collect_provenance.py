#!/usr/bin/env python3
"""Merge #413 textured voxel metrics, captures and hashes into the evidence dir.

Reads the runtime logs/screenshots produced by run_textured_pipeline.py,
measure_textured_scenes.sh and capture_textured_gpu.sh, then writes:
  provenance/textured_metrics.json
  provenance/guard_textured_<tag>.json
  provenance/virtual_display_textured_<tag>.json
  captures/textured_<tag>_<scene>_<label>_1280x720.jpg
  captures/fps_overlay_<tag>_<scene>_crop.jpg
  captures/compare_<scene>_<pose>_baseline_textured_godot.jpg
  provenance/manifest.json
Raw PNGs, worlds, full logs and the engine stay in the runtime directory.
"""

from __future__ import annotations

import hashlib
import json
import re
import statistics
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = REPO_ROOT / "godot_walk/evidence/2026-12-14-luanti-textured-voxel"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")
PROVENANCE = EVIDENCE / "provenance"
CAPTURES = EVIDENCE / "captures"
BASELINE_EVIDENCE = REPO_ROOT / "godot_walk/evidence/2026-12-14-luanti-voxel-cathedral"

SCENES = ["cathedral_05m", "hall_v2_05m"]
TAG_CANDIDATES = ["gpu", "gpu_uncapped", "llvmpipe"]
SCENE_VIEWS = {
    "cathedral_05m": [
        "spawn_up_corridor",
        "west_wall_strata",
        "bend_mid",
        "bend_exit",
    ],
    "hall_v2_05m": [
        "spawn_up_hall",
        "walk_01_forward",
        "east_wall_detail",
        "hall_exit",
    ],
}
GODOT_REFERENCE = {
    "cathedral_05m": {
        "spawn_up_corridor": Path(
            "/mnt/sharedOs/backrooms-track-a-runtime/fusion-followup/derived/"
            "captures/cathedral_matched/spawn_up_corridor.png"
        ),
        "bend_mid": Path(
            "/mnt/sharedOs/backrooms-track-a-runtime/fusion-followup/derived/"
            "captures/cathedral_matched/bend_mid.png"
        ),
    },
    "hall_v2_05m": {
        "spawn_up_hall": Path(
            "/mnt/sharedOs/backrooms-track-a-runtime/planar-fusion/derived/"
            "captures/hall_matched/spawn_up_hall.png"
        ),
        "walk_01_forward": Path(
            "/mnt/sharedOs/backrooms-track-a-runtime/planar-fusion/derived/"
            "captures/hall_matched/walk_01_forward.png"
        ),
    },
}
BASELINE_REFERENCE = {
    "cathedral_05m": {
        "spawn_up_corridor": BASELINE_EVIDENCE
        / "captures/cathedral_05m_view1_1280x720.jpg",
        "bend_mid": BASELINE_EVIDENCE / "captures/cathedral_05m_view2_1280x720.jpg",
    },
    "hall_v2_05m": {
        "spawn_up_hall": BASELINE_EVIDENCE / "captures/hall_v2_05m_view1_1280x720.jpg",
        "walk_01_forward": BASELINE_EVIDENCE
        / "captures/hall_v2_05m_view2_1280x720.jpg",
    },
}
FPS_RE = re.compile(
    r"Game::updateFrame\(\): update frame \[ms\]\s*_+\s*(\d+)x\s+([0-9.]+)"
)
RENDERER_RE = re.compile(r"Irrlicht: Using renderer: (.+)")
DEVICE_RE = re.compile(r"Irrlicht: Renderer: (.+)")
FPS_OCR_RE = re.compile(r"FPS:?\s*(\d+)")
DRAWTIME_OCR_RE = re.compile(r"drawtime[.:]?\s*([0-9.]+)\s*ms")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def read_lines(path: Path) -> list[str]:
    return read_text(path).splitlines()


def count_errors(path: Path) -> int:
    text = read_text(path)
    return len(re.findall(r"(?m)^\S+ \S+: ERROR", text)) + text.count("ERROR[")


def parse_vram(line: str) -> dict:
    name, total, used, free = [part.strip() for part in line.strip().split(",")[:4]]
    return {
        "name": name,
        "total_mib": int(total),
        "used_mib": int(used),
        "free_mib": int(free),
    }


def parse_rss(lines: list[str]) -> dict:
    parsed = {}
    for line in lines:
        key, _, rest = line.partition(":")
        if key in {"VmPeak", "VmHWM", "VmRSS"}:
            parsed[key] = int(rest.strip().split()[0])
    return parsed


def renderer_summary(log_path: Path) -> dict:
    text = read_text(log_path)
    using = RENDERER_RE.search(text)
    device = DEVICE_RE.search(text)
    using_text = using.group(1).strip() if using else ""
    device_text = device.group(1).strip() if device else ""
    return {
        "using_renderer": using_text or None,
        "renderer": device_text or None,
        "vendor_is_nvidia": "NVIDIA" in using_text or "NVIDIA" in device_text,
        "software_llvmpipe": "llvmpipe" in device_text.lower(),
    }


def parse_fps(log_path: Path) -> dict:
    samples = []
    for line in read_lines(log_path):
        match = FPS_RE.search(line)
        if match:
            samples.append(
                {"fps": int(match.group(1)), "frame_ms": float(match.group(2))}
            )
    if not samples:
        return {"samples": 0}
    fps_values = [sample["fps"] for sample in samples]
    frame_values = [sample["frame_ms"] for sample in samples]
    tail = fps_values[-10:]
    return {
        "samples": len(samples),
        "fps_median": statistics.median(fps_values),
        "fps_mean": round(statistics.mean(fps_values), 2),
        "fps_min": min(fps_values),
        "fps_max": max(fps_values),
        "fps_last10_median": statistics.median(tail),
        "frame_ms_median": round(statistics.median(frame_values), 4),
        "fps_series": fps_values,
    }


def parse_view_log(log_text: str) -> list[dict]:
    views = []
    for match in re.finditer(
        r"\[textured:view\] start id=(\S+) index=(\d+) "
        r"pos=\(([-0-9.]+),([-0-9.]+),([-0-9.]+)\)",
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


def parse_walk_log(log_text: str) -> dict:
    start_match = re.search(
        r"\[textured:walk\] start pos=\(([-0-9.]+),([-0-9.]+),([-0-9.]+)\) "
        r"collision_height=([0-9.]+)",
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
        r"\[textured:walk\] t=([0-9.]+) pos=\(([-0-9.]+),([-0-9.]+),([-0-9.]+)\)",
        log_text,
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
    horizontal = ((end[0] - start[0]) ** 2 + (end[2] - start[2]) ** 2) ** 0.5
    max_abs_y = max(abs(sample["pos"][1] - start[1]) for sample in samples)
    moving = [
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
        "horizontal_displacement_m": round(horizontal, 4),
        "max_abs_vertical_change_m": round(max_abs_y, 4),
        "samples": len(samples),
        "first_moving_t_s": moving[0]["t_s"] if moving else None,
        "stayed_on_floor": max_abs_y < 0.05,
        "moved": horizontal > 0.5,
    }


def parse_views_tsv(path: Path) -> list[dict]:
    records = []
    for line in read_lines(path):
        parts = line.rstrip("\n").split("\t")
        if len(parts) != 3:
            continue
        records.append({"label": parts[0], "path": parts[1], "timestamp": parts[2]})
    return records


def ocr_overlay_text(image: Image.Image) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        crop = Path(tmp) / "crop.png"
        top = image.crop((0, 0, image.width, min(62, image.height)))
        top.save(crop)
        scaled = Path(tmp) / "scaled.png"
        subprocess.run(
            [
                "convert",
                str(crop),
                "-resize",
                "300%",
                "-colorspace",
                "Gray",
                "-threshold",
                "75%",
                str(scaled),
            ],
            check=True,
            capture_output=True,
        )
        result = subprocess.run(
            ["tesseract", str(scaled), "stdout", "--psm", "6"],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout


def parse_overlay_text(text: str) -> dict:
    fps = FPS_OCR_RE.search(text)
    draw = DRAWTIME_OCR_RE.search(text)
    return {
        "fps": int(fps.group(1)) if fps else None,
        "drawtime_ms": float(draw.group(1)) if draw else None,
        "raw_line": next(
            (line.strip() for line in text.splitlines() if "FPS" in line), ""
        ),
    }


def save_jpeg(
    source: Path, target: Path, crop: tuple[int, int, int, int] | None
) -> dict:
    with Image.open(source) as image:
        rgb = image.convert("RGB")
        if crop is not None:
            rgb = rgb.crop(crop)
        if rgb.size != (1280, 720) and crop is None:
            raise ValueError(f"{source} is {rgb.size}, expected 1280x720")
        target.parent.mkdir(parents=True, exist_ok=True)
        rgb.save(target, "JPEG", quality=82, optimize=True)
        size = list(rgb.size)
    return {
        "path": str(target),
        "source_runtime_png": str(source),
        "source_sha256": sha256_file(source),
        "sha256": sha256_file(target),
        "bytes": target.stat().st_size,
        "resolution": size,
    }


def write_comparison(
    scene: str,
    pose: str,
    textured_jpg: Path | None,
    tag: str,
) -> dict | None:
    baseline = BASELINE_REFERENCE[scene].get(pose)
    godot = GODOT_REFERENCE[scene].get(pose)
    if baseline is None or godot is None or not baseline.exists() or not godot.exists():
        return None
    panel_w, panel_h = 426, 240
    panels: list[Image.Image] = []
    sources = []
    paths = [baseline, godot]
    if textured_jpg is not None and textured_jpg.exists():
        paths.insert(1, textured_jpg)
        labels = ["baseline_410_untextured", "textured_413", "godot_fused_loft"]
    else:
        labels = ["baseline_410_untextured", "godot_fused_loft"]
    for label, path in zip(labels, paths):
        with Image.open(path) as image:
            panel = image.convert("RGB").resize(
                (panel_w, panel_h), Image.Resampling.LANCZOS
            )
        panels.append(panel)
        sources.append(
            {
                "label": label,
                "path": str(path),
                "sha256": sha256_file(path),
            }
        )
    canvas = Image.new("RGB", (panel_w * len(panels), panel_h), (0, 0, 0))
    for index, panel in enumerate(panels):
        canvas.paste(panel, (index * panel_w, 0))
    target = CAPTURES / f"compare_{scene}_{pose}_{tag}_baseline_textured_godot.jpg"
    canvas.save(target, "JPEG", quality=84, optimize=True)
    return {
        "path": str(target),
        "sha256": sha256_file(target),
        "bytes": target.stat().st_size,
        "resolution": list(canvas.size),
        "panels": sources,
    }


def collect_runs() -> dict:
    runs: dict[str, dict] = {}
    for tag in TAG_CANDIDATES:
        log_check = RUNTIME / "logs" / f"textured_{tag}_cathedral_05m_client.log"
        if not log_check.exists():
            continue
        tag_record: dict = {"scenes": {}}
        record_path = RUNTIME / "logs" / f"virtual_display_textured_{tag}.json"
        guard_path = RUNTIME / "logs" / f"guard_textured_{tag}.json"
        if record_path.exists():
            tag_record["virtual_display"] = json.loads(
                record_path.read_text(encoding="utf-8")
            )
            PROVENANCE.mkdir(parents=True, exist_ok=True)
            target = PROVENANCE / f"virtual_display_textured_{tag}.json"
            target.write_text(record_path.read_text(encoding="utf-8"), encoding="utf-8")
        if guard_path.exists():
            tag_record["guard"] = json.loads(guard_path.read_text(encoding="utf-8"))
            target = PROVENANCE / f"guard_textured_{tag}.json"
            target.write_text(guard_path.read_text(encoding="utf-8"), encoding="utf-8")
        for scene in SCENES:
            client_log = RUNTIME / "logs" / f"textured_{tag}_{scene}_client.log"
            if not client_log.exists():
                continue
            server_log = RUNTIME / "logs" / f"textured_{tag}_{scene}_server.log"
            tsv_path = RUNTIME / "logs" / f"textured_{tag}_{scene}_views.tsv"
            capture_records = {}
            overlay = None
            for record in parse_views_tsv(tsv_path):
                label = record["label"]
                source = Path(record["path"])
                if not source.is_absolute():
                    source = RUNTIME / source
                if not source.exists():
                    continue
                target = CAPTURES / f"textured_{tag}_{scene}_{label}_1280x720.jpg"
                info = save_jpeg(source, target, None)
                capture_records[label] = info
                if label.endswith("_debug_fps"):
                    with Image.open(source) as image:
                        rgb = image.convert("RGB")
                        crop_target = CAPTURES / f"fps_overlay_{tag}_{scene}_crop.jpg"
                        top = rgb.crop((0, 0, rgb.width, 62))
                        top.save(crop_target, "JPEG", quality=86, optimize=True)
                        text = ocr_overlay_text(rgb)
                        overlay = {
                            **parse_overlay_text(text),
                            "raw_text": text.strip(),
                            "crop_path": str(crop_target),
                            "crop_sha256": sha256_file(crop_target),
                            "crop_bytes": crop_target.stat().st_size,
                        }
            server_text = read_text(server_log)
            vram_before_path = (
                RUNTIME / "logs" / f"textured_{tag}_{scene}_vram_before.txt"
            )
            vram_during_path = (
                RUNTIME / "logs" / f"textured_{tag}_{scene}_vram_during.txt"
            )
            vram_after_path = (
                RUNTIME / "logs" / f"textured_{tag}_{scene}_vram_after.txt"
            )
            vram = {}
            if vram_before_path.exists() and vram_before_path.read_text().strip():
                vram["before"] = parse_vram(vram_before_path.read_text())
            if vram_during_path.exists() and vram_during_path.read_text().strip():
                vram["during"] = parse_vram(vram_during_path.read_text())
            if vram_after_path.exists() and vram_after_path.read_text().strip():
                vram["after"] = parse_vram(vram_after_path.read_text())
            if "before" in vram and "during" in vram:
                vram["delta_during_mib"] = (
                    vram["during"]["used_mib"] - vram["before"]["used_mib"]
                )
            maps_path = RUNTIME / "logs" / f"textured_{tag}_{scene}_client_gpu_maps.txt"
            gpu_maps = (
                [line.strip() for line in read_lines(maps_path) if line.strip()]
                if maps_path.exists()
                else []
            )
            rss_path = RUNTIME / "logs" / f"textured_{tag}_{scene}_client_rss_after.txt"
            scene_record = {
                "renderer": renderer_summary(client_log),
                "fps": parse_fps(client_log),
                "fps_overlay_ocr": overlay,
                "vram": vram,
                "client_gpu_maps": gpu_maps,
                "client_rss": parse_rss(read_lines(rss_path))
                if rss_path.exists()
                else {},
                "server_errors": count_errors(server_log),
                "client_errors": count_errors(client_log),
                "views": parse_view_log(server_text),
                "walk": parse_walk_log(server_text),
                "captures": capture_records,
            }
            tag_record["scenes"][scene] = scene_record
        runs[tag] = tag_record
    return runs


def main() -> int:
    PROVENANCE.mkdir(parents=True, exist_ok=True)
    CAPTURES.mkdir(parents=True, exist_ok=True)
    python_metrics = json.loads(
        (PROVENANCE / "textured_python_metrics.json").read_text(encoding="utf-8")
    )
    runs = collect_runs()
    merged = {
        "schema": "luanti-textured-evidence-metrics/1",
        "issue": 413,
        "date": "2026-12-15",
        "non_commercial_research_only": True,
        "captured_modes": sorted(runs),
        "scenes": {},
        "comparisons": {},
    }
    for scene in SCENES:
        python_scene = python_metrics["scenes"][scene]
        measure_path = RUNTIME / "logs" / f"measure_textured_{scene}.json"
        server_measure = (
            json.loads(measure_path.read_text(encoding="utf-8"))
            if measure_path.exists()
            else None
        )
        scene_record = {
            "python": python_scene,
            "server_measure": server_measure,
            "runs": {
                tag: runs[tag]["scenes"][scene]
                for tag in runs
                if scene in runs[tag]["scenes"]
            },
        }
        merged["scenes"][scene] = scene_record
        for pose in (
            "spawn_up_corridor",
            "spawn_up_hall",
            "bend_mid",
            "walk_01_forward",
        ):
            if pose not in SCENE_VIEWS[scene]:
                continue
            textured_jpg = None
            tag_for_name = "gpu"
            for tag in ("gpu", "llvmpipe", "gpu_uncapped"):
                candidate = CAPTURES / f"textured_{tag}_{scene}_{pose}_1280x720.jpg"
                if candidate.exists():
                    textured_jpg = candidate
                    tag_for_name = tag
                    break
            comparison = write_comparison(scene, pose, textured_jpg, tag_for_name)
            if comparison is not None:
                merged["comparisons"].setdefault(scene, {})[pose] = comparison

    merged["guards"] = {
        tag: runs[tag].get("guard") for tag in runs if runs[tag].get("guard")
    }
    merged["virtual_displays"] = {
        tag: runs[tag].get("virtual_display")
        for tag in runs
        if runs[tag].get("virtual_display")
    }
    (PROVENANCE / "textured_metrics.json").write_text(
        json.dumps(merged, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    manifest = {
        "schema": "luanti-textured-manifest/1",
        "issue": 413,
        "inputs": {},
        "evidence": {},
        "runtime": {},
    }
    for scene in SCENES:
        inputs = python_metrics["scenes"][scene]["inputs"]
        manifest["inputs"][f"{scene}_obj"] = {
            "path": inputs["obj"],
            "sha256": inputs["obj_sha256"],
        }
        manifest["inputs"][f"{scene}_spec"] = {
            "path": inputs["spec"],
            "sha256": inputs["spec_sha256"],
        }
        for sid, texture in inputs["textures"].items():
            manifest["inputs"][f"{scene}_texture_{sid}"] = {
                "path": texture["path"],
                "sha256": texture["sha256"],
            }
        manifest["inputs"][f"{scene}_baseline_410"] = {
            pose: {
                "path": str(path),
                "sha256": sha256_file(path),
            }
            for pose, path in BASELINE_REFERENCE[scene].items()
            if path.exists()
        }
        manifest["inputs"][f"{scene}_godot_fused_reference"] = {
            pose: {
                "path": str(path),
                "sha256": sha256_file(path),
            }
            for pose, path in GODOT_REFERENCE[scene].items()
            if path.exists()
        }
    ignored_parts = {"__pycache__", ".pytest_cache", ".ruff_cache"}
    for path in sorted(EVIDENCE.rglob("*")):
        relative = path.relative_to(EVIDENCE)
        if ignored_parts & set(relative.parts):
            continue
        if path.is_file() and path.name != "manifest.json":
            manifest["evidence"][str(relative)] = {
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
    runtime_patterns = [
        "mods/textured_*/init.lua",
        "mods/textured_*/mod.conf",
        "mods/textured_*/scene.json",
        "mods/textured_*/textures/*.png",
        "config/textured_*.conf",
        "textured_walk.sh",
        "logs/measure_textured_*.json",
        "logs/measure_textured_*.log",
        "logs/serve_textured_*.log",
        "logs/textured_*_*_server.log",
        "logs/textured_*_*_client.log",
        "logs/textured_*_*_views.tsv",
        "logs/textured_*_*_client_rss*.txt",
        "logs/textured_*_*_client_gpu_maps.txt",
        "logs/textured_*_*_gpu_procs_*.txt",
        "logs/textured_*_*_pmon_*.txt",
        "logs/textured_*_*_renderer.txt",
        "logs/textured_*_*_fps_samples.txt",
        "logs/textured_*_*_vram_*.txt",
        "logs/guard_textured_*.json",
        "logs/virtual_display_textured_*.json",
        "screenshots/textured_*/*/*.png",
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
        f"merged {len(SCENES)} scenes; modes={sorted(runs)}; "
        f"manifest entries {len(manifest['evidence'])} evidence, "
        f"{len(manifest['runtime'])} runtime"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
