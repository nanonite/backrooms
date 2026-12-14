"""Tests for the #411 GPU client evidence parsers."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extract_gpu_metrics as metrics

EVIDENCE = Path(__file__).resolve().parents[1]


def test_parse_vram_line():
    parsed = metrics.parse_vram("NVIDIA GeForce RTX 4070 Ti, 12282, 2224, 9646\n")
    assert parsed == {
        "name": "NVIDIA GeForce RTX 4070 Ti",
        "total_mib": 12282,
        "used_mib": 2224,
        "free_mib": 9646,
    }


def test_parse_rss_lines():
    parsed = metrics.parse_rss(
        ["VmPeak:\t 1324184 kB", "VmHWM:\t  336428 kB", "VmRSS:\t  327412 kB"]
    )
    assert parsed == {"VmPeak": 1324184, "VmHWM": 336428, "VmRSS": 327412}


def test_parse_overlay_gpu_and_llvmpipe():
    gpu = metrics.parse_overlay_text(
        "Luanti 5.18.1 | FPS: 59 | drawtime: 0.0ms | dtime jitter: 573.9% | "
        "view range: 80 | RTT: 1.00ms"
    )
    assert gpu["fps"] == 59
    assert gpu["drawtime_ms"] == 0.0
    assert gpu["dtime_jitter_percent"] == 573.9

    cpu = metrics.parse_overlay_text(
        "Luanti 5.18.1 | FPS: 57 | drawtime: 16ms | dtime jitter: 622.0% | "
        "view range: 80"
    )
    assert cpu["fps"] == 57
    assert cpu["drawtime_ms"] == 16.0


def test_parse_overlay_missing_fields():
    parsed = metrics.parse_overlay_text("no debug overlay here")
    assert parsed["fps"] is None
    assert parsed["drawtime_ms"] is None
    assert parsed["raw_line"] == ""


def test_recorded_metrics_are_nvidia_and_guarded():
    data = json.loads(
        (EVIDENCE / "provenance" / "gpu_client_metrics.json").read_text(
            encoding="utf-8"
        )
    )
    assert data["guard"]["capped"]["ok"] is True
    assert data["guard"]["uncapped"]["ok"] is True
    capped = data["runs"]["gpu_capped"]
    assert capped["renderer"]["vendor_is_nvidia"] is True
    assert capped["renderer"]["software_llvmpipe"] is False
    assert capped["debug_overlay"]["fps"] == 59
    assert capped["vram"]["during_delta_mib"] == 202
    uncapped = data["runs"]["gpu_uncapped"]
    assert uncapped["debug_overlay"]["fps"] == 999
    llvmpipe = data["runs"]["llvmpipe_control"]
    assert llvmpipe["renderer"]["software_llvmpipe"] is True
    assert llvmpipe["debug_overlay"]["fps"] == 57
