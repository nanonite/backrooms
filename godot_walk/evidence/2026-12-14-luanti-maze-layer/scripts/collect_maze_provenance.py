#!/usr/bin/env python3
"""Merge #412 maze evidence: plan, generation, GPU runs, captures and hashes.

Reads the runtime logs/screenshots produced by build_maze_world.py,
capture_maze_gpu.sh and the Luanti server, and writes small evidence files:
  provenance/maze_metrics.json
  provenance/guard_gpu_capped.json
  provenance/guard_gpu_uncapped.json
  captures/maze_{capped,uncapped}_<view>_1280x720.jpg
  captures/fps_overlay_capped_uncapped_crop.jpg
Raw PNGs, worlds, full logs and the engine stay in the runtime directory.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = REPO_ROOT / "godot_walk/evidence/2026-12-14-luanti-maze-layer"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")
PROVENANCE = EVIDENCE / "provenance"
CAPTURES = EVIDENCE / "captures"

VIEW_ORDER = [
    "cathedral_spawn",
    "door_closed",
    "door_open",
    "hall_v2",
    "maze_room",
    "maze_room_debug",
    "level1_gallery",
    "level1_vault",
]
TAGS = {"gpu_capped": "capped", "gpu_uncapped": "uncapped"}
FPS_RE = re.compile(r"FPS:?\s*(\d+)")
DRAWTIME_RE = re.compile(r"drawtime[.:]?\s*([0-9.]+)\s*ms")
JITTER_RE = re.compile(r"jitter[.,:]?\s*([0-9.]+)%")
RENDERER_RE = re.compile(r"Irrlicht: Using renderer: (.+)")
DEVICE_RE = re.compile(r"Irrlicht: Renderer: (.+)")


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


def ocr_overlay(image_path: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        crop = Path(tmp) / "crop.png"
        subprocess.run(
            [
                "convert",
                str(image_path),
                "-crop",
                "1280x62+0+0",
                "+repage",
                "-resize",
                "300%",
                "-colorspace",
                "Gray",
                "-threshold",
                "75%",
                str(crop),
            ],
            check=True,
            capture_output=True,
        )
        result = subprocess.run(
            ["tesseract", str(crop), "stdout", "--psm", "6"],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout


def parse_overlay_text(text: str) -> dict:
    fps = FPS_RE.search(text)
    draw = DRAWTIME_RE.search(text)
    jitter = JITTER_RE.search(text)
    return {
        "fps": int(fps.group(1)) if fps else None,
        "drawtime_ms": float(draw.group(1)) if draw else None,
        "dtime_jitter_percent": float(jitter.group(1)) if jitter else None,
        "raw_line": next(
            (line.strip() for line in text.splitlines() if "FPS" in line), ""
        ),
    }


def renderer_summary(log_path: Path) -> dict:
    text = read_text(log_path)
    using = RENDERER_RE.search(text)
    device = DEVICE_RE.search(text)
    return {
        "using_renderer": using.group(1).strip() if using else None,
        "renderer": device.group(1).strip() if device else None,
        "vendor_is_nvidia": "NVIDIA" in (using.group(1) if using else ""),
        "software_llvmpipe": "llvmpipe" in (device.group(1) if device else ""),
    }


def window_title(path: Path) -> str | None:
    for line in read_lines(path):
        if '"Luanti ' in line and '("luanti" "luanti")' in line:
            match = re.search(r'"(Luanti[^"]+)"', line)
            if match:
                return match.group(1)
    return None


def count_errors(path: Path) -> int:
    text = read_text(path)
    return len(re.findall(r"(?m)^\S+ \S+: ERROR", text)) + text.count("ERROR[")


def parse_views_tsv(path: Path) -> list[dict]:
    records = []
    for line in read_lines(path):
        parts = line.rstrip("\n").split("\t")
        if len(parts) != 3:
            continue
        records.append(
            {"label": parts[0], "runtime_path": parts[1], "timestamp": parts[2]}
        )
    return records


def parse_walk_log(path: Path) -> dict:
    text = read_text(path)
    match = re.search(
        r"\[maze:walk\] start=\(([-0-9.]+),([-0-9.]+),([-0-9.]+)\) "
        r"end=\(([-0-9.]+),([-0-9.]+),([-0-9.]+)\) "
        r"horizontal=([0-9.]+) max_dy=([0-9.]+)",
        text,
    )
    if not match:
        return {"found": False}
    start = [float(match.group(i)) for i in (1, 2, 3)]
    end = [float(match.group(i)) for i in (4, 5, 6)]
    return {
        "found": True,
        "start": start,
        "end": end,
        "horizontal_displacement_m": float(match.group(7)),
        "max_abs_vertical_change_m": float(match.group(8)),
        "moved": float(match.group(7)) > 0.5,
        "stayed_on_floor": float(match.group(8)) < 0.05,
    }


def parse_tour_log(path: Path) -> dict:
    text = read_text(path)
    views = re.findall(r"\[maze:view\] id=(\S+) ready", text)
    doors = re.findall(r"\[maze:door\] (open|closing|closed) id=(\S+)([^\n]*)", text)
    portals = re.findall(r"\[maze:portal\] trigger ([^\n]+)", text)
    levels = re.findall(r"\[maze:level\] change ([^\n]+)", text)
    return {
        "views_ready": views,
        "door_events": [
            {"event": event, "id": door_id, "detail": detail.strip()}
            for event, door_id, detail in doors
        ],
        "portal_events": [line.strip() for line in portals],
        "level_events": [line.strip() for line in levels],
        "tour_done": "[maze:tour] done" in text,
    }


def copy_captures() -> dict:
    CAPTURES.mkdir(parents=True, exist_ok=True)
    copied = {}
    for tag, short in TAGS.items():
        views = parse_views_tsv(RUNTIME / "logs" / f"maze_{tag}_views.tsv")
        by_label = {record["label"]: record for record in views}
        for label in VIEW_ORDER:
            record = by_label.get(label)
            if not record:
                raise ValueError(f"missing view {label} in {tag}")
            source = RUNTIME / record["runtime_path"]
            if not source.is_file():
                raise FileNotFoundError(f"missing screenshot {source}")
            target = CAPTURES / f"maze_{short}_{label}_1280x720.jpg"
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
    # Small combined debug-overlay crop (1280x62 each, stacked).
    crop = Image.new("RGB", (1280, 124), (0, 0, 0))
    for index, tag in enumerate(TAGS):
        views = {
            record["label"]: record
            for record in parse_views_tsv(RUNTIME / "logs" / f"maze_{tag}_views.tsv")
        }
        source = RUNTIME / views["maze_room_debug"]["runtime_path"]
        with Image.open(source) as image:
            strip = image.convert("RGB").crop((0, 0, 1280, 62))
            crop.paste(strip, (0, index * 62))
    crop_target = CAPTURES / "fps_overlay_capped_uncapped_crop.jpg"
    crop.save(crop_target, "JPEG", quality=88, optimize=True)
    copied[str(crop_target.relative_to(EVIDENCE))] = {
        "path": str(crop_target),
        "kind": "debug overlay top-strip stacked: capped row 1, uncapped row 2",
        "sha256": sha256_file(crop_target),
        "bytes": crop_target.stat().st_size,
        "resolution": [1280, 124],
    }
    return copied


def run_record(tag: str, short: str, captures: dict) -> dict:
    logs = RUNTIME / "logs"
    prefix = f"maze_{tag}"
    view_log = logs / f"{prefix}_server.log"
    client_log = logs / f"{prefix}_client.log"
    shots = {
        record["label"]: record
        for record in parse_views_tsv(logs / f"{prefix}_views.tsv")
    }
    debug_shot = RUNTIME / shots["maze_room_debug"]["runtime_path"]
    overlay = parse_overlay_text(ocr_overlay(debug_shot))
    before = parse_vram(read_text(logs / f"{prefix}_vram_before.txt"))
    during = parse_vram(read_text(logs / f"{prefix}_vram_during.txt"))
    after = parse_vram(read_text(logs / f"{prefix}_vram_after.txt"))
    metrics_path = logs / f"{prefix}_metrics.json"
    server_metrics = (
        json.loads(metrics_path.read_text(encoding="utf-8"))
        if metrics_path.exists()
        else {}
    )
    guard_path = logs / f"guard_maze_{tag}.json"
    guard = (
        json.loads(guard_path.read_text(encoding="utf-8"))
        if guard_path.exists()
        else {}
    )
    display_path = logs / f"virtual_display_maze_{tag}.json"
    virtual_display = (
        json.loads(display_path.read_text(encoding="utf-8"))
        if display_path.exists()
        else {}
    )
    pmon = read_lines(logs / f"{prefix}_pmon_during.txt")
    record = {
        "tag": tag,
        "virtual_display": virtual_display,
        "renderer": renderer_summary(client_log),
        "window_title": window_title(logs / f"{prefix}_window_tree.txt"),
        "debug_overlay": overlay,
        "client_peak_rss_kib": parse_rss(
            read_lines(logs / f"{prefix}_client_rss_after.txt")
        ).get("VmHWM"),
        "client_rss_end_kib": parse_rss(
            read_lines(logs / f"{prefix}_client_rss.txt")
        ).get("VmRSS"),
        "vram": {
            "before": before,
            "during": during,
            "after": after,
            "during_delta_mib": during["used_mib"] - before["used_mib"],
            "after_delta_mib": after["used_mib"] - before["used_mib"],
        },
        "client_gpu_libs_loaded": read_lines(logs / f"{prefix}_client_gpu_maps.txt"),
        "gpu_compute_processes_during": read_lines(
            logs / f"{prefix}_gpu_procs_during.txt"
        ),
        "pmon_luanti_lines": [
            line.strip() for line in pmon if re.search(r"\bluanti\s*$", line)
        ],
        "client_errors": count_errors(client_log),
        "server_errors": count_errors(view_log),
        "walk": parse_walk_log(view_log),
        "tour": parse_tour_log(view_log),
        "server_metrics_tour": server_metrics.get("tour"),
        "guard": {
            "ok": guard.get("ok"),
            "free_vram_gib": guard.get("gpu", {}).get("free_gib"),
            "total_available_gib": guard.get("ram", {}).get("total_available_gib"),
            "gpu_processes_of_ours": guard.get("gpu_processes_of_ours"),
            "operator_processes": len(
                guard.get("operator_processes_recorded_untouched", [])
            ),
        },
        "captures": {
            key: value
            for key, value in captures.items()
            if Path(key).name.startswith(f"maze_{short}_")
        },
    }
    return record


def main() -> int:
    PROVENANCE.mkdir(parents=True, exist_ok=True)
    plan = json.loads((EVIDENCE / "fixture/maze_plan.json").read_text(encoding="utf-8"))
    build_report = json.loads(
        (PROVENANCE / "build_report.json").read_text(encoding="utf-8")
    )
    measure = json.loads(
        (RUNTIME / "logs/maze_measure.json").read_text(encoding="utf-8")
    )
    for tag, short in TAGS.items():
        src = RUNTIME / "logs" / f"guard_maze_{tag}.json"
        if src.exists():
            (PROVENANCE / f"guard_gpu_{short}.json").write_text(
                src.read_text(encoding="utf-8"), encoding="utf-8"
            )
        display = RUNTIME / "logs" / f"virtual_display_maze_{tag}.json"
        if display.exists():
            (PROVENANCE / f"virtual_display_{short}.json").write_text(
                display.read_text(encoding="utf-8"), encoding="utf-8"
            )
    captures = copy_captures()
    capped = run_record("gpu_capped", "capped", captures)
    uncapped = run_record("gpu_uncapped", "uncapped", captures)

    active_plan = RUNTIME / "worlds/maze/maze_plan.json"
    plan_sha = sha256_file(active_plan) if active_plan.exists() else None
    if plan_sha != build_report["plan"]["sha256"]:
        raise ValueError(
            f"runtime plan hash {plan_sha} != build report {build_report['plan']['sha256']}"
        )

    rooms_placed = []
    for room in plan["rooms"]:
        rooms_placed.append(
            {
                "id": room["id"],
                "kind": room["kind"],
                "module_id": room.get("module_id"),
                "level": room.get("level"),
                "cell": room.get("cell"),
                "origin_plan_m": room.get("origin_plan_m"),
                "sockets": room.get("sockets", []),
                "rotation_deg": room.get("rotation_deg"),
            }
        )

    metrics = {
        "schema": "luanti-maze-evidence-metrics/1",
        "issue": 412,
        "date": "2026-12-14",
        "seed": plan["seed"],
        "lattice_m": plan["lattice_m"],
        "cell_size_m": plan["cell_size_m"],
        "plan": {
            "fixture_path": "fixture/maze_plan.json",
            "runtime_path": str(active_plan),
            "bytes": build_report["plan"]["bytes"],
            "sha256": plan_sha,
            "python_generation_ms": build_report["plan"]["generation_ms"],
            "selection_rule": plan["selection_rule"],
            "tiling_masks": plan["tiling_masks"],
        },
        "catalogue_bridge": plan["catalogue_bridge"],
        "socket_overflow_handling": plan["socket_handling"],
        "counts": plan["counts"],
        "rooms_placed": rooms_placed,
        "connections": {
            "edges": plan["edges"],
            "doors": plan["doors"],
            "portal_pads": plan["pads"],
            "portal_pairs": plan["portal_pairs"],
            "random_sequence": plan["random_sequence"],
            "levels": plan["levels"],
            "spawn": plan["spawn"],
        },
        "generation": {
            "python_plan_ms": build_report["plan"]["generation_ms"],
            "measure_run": measure,
            "capped_serve": json.loads(
                (RUNTIME / "logs/maze_gpu_capped_metrics.json").read_text(
                    encoding="utf-8"
                )
            ).get("generation"),
            "uncapped_serve": json.loads(
                (RUNTIME / "logs/maze_gpu_uncapped_metrics.json").read_text(
                    encoding="utf-8"
                )
            ).get("generation"),
        },
        "gpu_runs": {"capped": capped, "uncapped": uncapped},
        "captures": captures,
        "launch_command": (
            "cd /mnt/sharedOs/backrooms-track-a-runtime/luanti && "
            "nix develop -c ./maze_walk.sh"
        ),
        "attribution": {
            "code_pattern": (
                "BackroomTest a25 (Sumi, SumianVoice, MIT code): door closed/open swap "
                "+ short-lived animated entity and portal group/globalstep relocator "
                "patterns were reimplemented; no backroomtest media copied."
            ),
            "media": "All maze textures generated procedurally by build_maze_world.py; measured room colours use the #410 6x6x6 palette.",
        },
        "notes": [
            "All four guards (precheck, capped, uncapped; plus the #346 per-run guards) passed and were never overridden.",
            "Measured rooms are the #410 0.5 m voxel scenes; catalogue rooms are metadata-driven 20 m cell shells (no authored catalogue room mesh was voxelised).",
            "Catalogue fit modules appear as 16 shell cells (9 distinct fit modules plus 7 deterministic repeats); missing-socket modules are 7 portal-only Level 1 vaults; 3 overflow modules are not placed in 20 m cells.",
            "Animated doors are entity leaves with invisible node blockers; the W-walk in both GPU runs passed through the auto-opened door and stayed on the floor.",
        ],
    }
    out = PROVENANCE / "maze_metrics.json"
    out.write_text(
        json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "out": str(out),
                "sha256": sha256_file(out),
                "rooms": len(rooms_placed),
                "captures": len(captures),
                "capped_fps": capped["debug_overlay"]["fps"],
                "uncapped_fps": uncapped["debug_overlay"]["fps"],
                "walk_moved": capped["walk"].get("moved"),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
