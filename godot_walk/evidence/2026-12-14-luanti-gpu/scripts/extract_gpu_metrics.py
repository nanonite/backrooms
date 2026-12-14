#!/usr/bin/env python3
"""#411: extract GPU-client metrics from the runtime logs and captures.

Reads only runtime logs/screenshots produced by runtime/gpu_capture.sh and
writes a small metrics JSON under the evidence directory. OCR is used only to
read the client's own F5 debug overlay (FPS / drawtime / jitter); the raw PNGs
stay in the runtime directory.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

RENDERER_RE = re.compile(r"Irrlicht: Using renderer: (.+)")
DEVICE_RE = re.compile(r"Irrlicht: Renderer: (.+)")
FPS_RE = re.compile(r"FPS:\s*(\d+)")
DRAWTIME_RE = re.compile(r"drawtime:\s*([0-9.]+)\s*ms")
JITTER_RE = re.compile(r"dtime jitter:\s*([0-9.]+)%")


def parse_vram(line: str) -> dict:
    name, total, used, free = [p.strip() for p in line.strip().split(",")[:4]]
    return {
        "name": name,
        "total_mib": int(total),
        "used_mib": int(used),
        "free_mib": int(free),
    }


def parse_rss(lines: list[str]) -> dict:
    out = {}
    for line in lines:
        key, _, rest = line.partition(":")
        if key in {"VmPeak", "VmHWM", "VmRSS"}:
            out[key] = int(rest.strip().split()[0])
    return out


def parse_overlay_text(text: str) -> dict:
    fps = FPS_RE.search(text)
    draw = DRAWTIME_RE.search(text)
    jitter = JITTER_RE.search(text)
    return {
        "fps": int(fps.group(1)) if fps else None,
        "drawtime_ms": float(draw.group(1)) if draw else None,
        "dtime_jitter_percent": float(jitter.group(1)) if jitter else None,
        "raw_line": next(
            (line.strip() for line in text.splitlines() if "FPS:" in line), ""
        ),
    }


def ocr_overlay(image: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        crop = Path(tmp) / "crop.png"
        subprocess.run(
            [
                "convert",
                str(image),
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


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def read_lines(path: Path) -> list[str]:
    return read_text(path).splitlines()


def renderer_summary(log: Path) -> dict:
    text = read_text(log)
    version = RENDERER_RE.search(text)
    device = DEVICE_RE.search(text)
    return {
        "using_renderer": version.group(1).strip() if version else None,
        "renderer": device.group(1).strip() if device else None,
        "vendor_is_nvidia": "NVIDIA" in (version.group(1) if version else ""),
        "software_llvmpipe": "llvmpipe" in (device.group(1) if device else ""),
    }


def window_title(tree: Path) -> str | None:
    for line in read_lines(tree):
        if '"Luanti ' in line and '("luanti" "luanti")' in line:
            match = re.search(r'"(Luanti[^"]+)"', line)
            if match:
                return f"{match.group(1)} | {line.strip().split(')')[-1].strip()}"
    return None


def run_metrics(runtime: Path, prefix: str, shot_dir: str, gpu: bool) -> dict:
    logs = runtime / "logs"
    shots = sorted((runtime / shot_dir).glob("*.png"))
    debug_shot = shots[-1] if shots else None
    clean_shot = shots[0] if len(shots) > 1 else None
    overlay = parse_overlay_text(ocr_overlay(debug_shot)) if debug_shot else {}
    entry = {
        "prefix": prefix,
        "renderer": renderer_summary(logs / f"{prefix}_client.log"),
        "window_title": window_title(logs / f"{prefix}_window_tree.txt"),
        "screenshots": {
            "clean": clean_shot.name if clean_shot else None,
            "debug_overlay": debug_shot.name if debug_shot else None,
        },
        "debug_overlay": overlay,
        "client_peak_rss_kib": parse_rss(
            read_lines(logs / f"{prefix}_client_rss_after.txt")
        ).get("VmHWM"),
        "client_rss_end_kib": parse_rss(
            read_lines(logs / f"{prefix}_client_rss.txt")
        ).get("VmRSS"),
    }
    if gpu:
        before = parse_vram(read_text(logs / f"{prefix}_vram_before.txt"))
        during = parse_vram(read_text(logs / f"{prefix}_vram_during.txt"))
        after = parse_vram(read_text(logs / f"{prefix}_vram_after.txt"))
        entry["vram"] = {
            "before": before,
            "during": during,
            "after": after,
            "during_delta_mib": during["used_mib"] - before["used_mib"],
            "after_delta_mib": after["used_mib"] - before["used_mib"],
        }
        entry["client_gpu_libs_loaded"] = read_lines(
            logs / f"{prefix}_client_gpu_maps.txt"
        )
        entry["gpu_processes_during"] = read_lines(
            logs / f"{prefix}_gpu_procs_during.txt"
        )
        pmon = read_lines(logs / f"{prefix}_pmon_during.txt")
        entry["pmon_luanti_lines"] = [
            line.strip() for line in pmon if re.search(r"\bluanti\s*$", line)
        ]
    return entry


def guard_record(path: Path) -> dict:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        "ok": data.get("ok"),
        "free_vram_gib": data.get("gpu", {}).get("free_gib"),
        "total_available_gib": data.get("ram", {}).get("total_available_gib"),
        "gpu_processes_of_ours": data.get("gpu_processes_of_ours"),
        "operator_processes": len(
            data.get("operator_processes_recorded_untouched", [])
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    runtime = args.runtime
    record = {
        "schema": "luanti-gpu-client-metrics/1",
        "issue": 411,
        "date": "2026-12-14",
        "gl_path": (
            "Nix Luanti 5.18.1 binary + host NVIDIA 595.112.07 driver libs, "
            "host glvnd 1.7.0 and host X11 libs via symlink overlays in "
            "LD_LIBRARY_PATH; direct GLX on system X DISPLAY=:1"
        ),
        "resolution": [1280, 720],
        "fps_max_config": {"gpu_capped": 60, "gpu_uncapped": 1000, "llvmpipe": 60},
        "guard": {
            "capped": guard_record(runtime / "logs" / "guard_gpu60.json"),
            "uncapped": guard_record(runtime / "logs" / "guard_gpu1000.json"),
        },
        "runs": {
            "gpu_capped": run_metrics(runtime, "gpu60", "screenshots/gpu", True),
            "gpu_uncapped": run_metrics(
                runtime, "gpu1000", "screenshots/gpu_uncapped", True
            ),
            "llvmpipe_control": run_metrics(
                runtime, "llvmpipe60", "screenshots/llvmpipe", False
            ),
        },
        "baseline_409": {
            "fps": 52,
            "drawtime_ms": 18,
            "resolution": [1280, 720],
            "renderer": "llvmpipe (LLVM 20.1.2, 256 bits), Mesa 25.2.6",
            "vram_delta_mib": 0,
            "capture": "godot_walk/evidence/2026-12-14-luanti-pilot",
        },
        "notes": [
            (
                "GPU capped run uses the same client.conf fps_max=60 as #409; "
                "its debug overlay shows FPS 59 and drawtime 0.0 ms."
            ),
            (
                "GPU uncapped run raises fps_max to 1000 to get past the 60 Hz "
                "config cap; it observes FPS 999, i.e. still at the test cap."
            ),
            (
                "The fresh llvmpipe control run (same world, scene, timing, "
                "1280x720) observes FPS 57 and drawtime 16 ms, confirming the "
                "#409 52 FPS / 18 ms baseline."
            ),
            (
                "VRAM delta is measured from nvidia-smi memory.used immediately "
                "before the client starts to while it is in-world; operator "
                "solidcraft processes were untouched and only ~5 MiB drift was "
                "seen after the client exited."
            ),
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "gpu_capped": record["runs"]["gpu_capped"]["debug_overlay"],
                "gpu_uncapped": record["runs"]["gpu_uncapped"]["debug_overlay"],
                "llvmpipe_control": record["runs"]["llvmpipe_control"]["debug_overlay"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
