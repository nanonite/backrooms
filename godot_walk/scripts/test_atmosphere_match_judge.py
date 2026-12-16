"""Tests for the atmosphere-match-judge project skill (#420)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / ".claude" / "skills" / "atmosphere-match-judge"
JUDGE = SKILL / "scripts" / "judge_atmosphere.py"
CAPTURE = SKILL / "scripts" / "capture_scene.sh"
TARGETS = SKILL / "references" / "targets.json"


def _write_display_record(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "backend": "xvfb",
                "display": ":90",
                "guard_status": "ok",
                "exit_code": 0,
                "command": "fake capture",
            }
        ),
        encoding="utf-8",
    )


def _write_guard_record(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "ok": True,
                "free_vram_gib": 9.4,
                "gpu_processes_of_ours": 0,
                "ram": {"total_available_gib": 40.0},
            }
        ),
        encoding="utf-8",
    )


def _metrics_payload() -> dict:
    targets = json.loads(TARGETS.read_text(encoding="utf-8"))["metrics"]
    summary = {
        "mean_luma": targets["mean_luma"]["target"],
        "mean_linear_luminance": targets["mean_linear_luminance"]["target"],
        "saturation_mean": targets["saturation_mean"]["target"],
        "oklab_chroma_mean": targets["oklab_chroma_mean"]["target"],
        "contrast_std": targets["contrast_std"]["target"],
        "contrast_p95_p5": targets["contrast_p95_p5"]["target"],
        "cct_kelvin_median": targets["cct_kelvin_median"]["target"],
        "warm_cool_index": targets["warm_cool_index"]["target"],
        "haze_rgb": targets["haze_rgb"]["target"],
        "vignette_index": targets["vignette_index"]["target"],
        "outer_to_center_ratio": targets["outer_to_center_ratio"]["target"],
        "grain_sigma": targets["grain_sigma"]["target"],
        "bloom_halo": targets["bloom_halo"]["target"],
        "bright_fraction": targets["bright_fraction"]["target"],
        "black_fraction": targets["black_fraction"]["target"],
        "white_clip_fraction": 0.0,
        "luminance_percentiles": {
            "p05": targets["luminance_p05"]["target"],
            "p25": targets["luminance_p25"]["target"],
            "p50": targets["luminance_p50"]["target"],
            "p75": targets["luminance_p75"]["target"],
            "p95": targets["luminance_p95"]["target"],
        },
    }
    frame = {"mean_linear_luminance": targets["mean_linear_luminance"]["target"]}
    return {
        "summary": summary,
        "frames": [frame],
        "source": {"kind": "synthetic_test"},
    }


def _checklist(status: str, note: str = "test evidence") -> dict:
    targets = json.loads(TARGETS.read_text(encoding="utf-8"))["qualitative_checks"]
    return {
        "axes": {
            axis: {
                "checks": {
                    check_id: {"status": status, "note": note}
                    for check_id in checks
                }
            }
            for axis, checks in targets.items()
        }
    }


def _run_judge(tmp_path: Path, metrics: dict, checklist: dict) -> dict:
    tmp_path.mkdir(parents=True, exist_ok=True)
    metrics_path = tmp_path / "metrics.json"
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
    checklist_path = tmp_path / "checklist.json"
    checklist_path.write_text(json.dumps(checklist), encoding="utf-8")
    display_path = tmp_path / "display.json"
    guard_path = tmp_path / "guard.json"
    _write_display_record(display_path)
    _write_guard_record(guard_path)
    out_dir = tmp_path / "out"
    completed = subprocess.run(
        [
            sys.executable,
            str(JUDGE),
            "judge",
            "--label",
            "synthetic",
            "--engine",
            "test",
            "--metrics-json",
            str(metrics_path),
            "--checklist",
            str(checklist_path),
            "--display-record",
            str(display_path),
            "--guard-record",
            str(guard_path),
            "--out-dir",
            str(out_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads((out_dir / "verdict.json").read_text(encoding="utf-8"))


def test_skill_has_no_assets_and_complete_rubric() -> None:
    allowed_suffixes = {".md", ".json", ".py", ".sh"}
    for path in SKILL.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            assert path.suffix in allowed_suffixes, f"unexpected asset in skill: {path}"
    targets = json.loads(TARGETS.read_text(encoding="utf-8"))
    assert len(targets["metrics"]) == 20
    assert set(targets["qualitative_checks"]) == set(targets["axes"])
    for axis, checks in targets["qualitative_checks"].items():
        assert checks, axis
        for spec in checks.values():
            assert "fix_hint" in spec and "question" in spec and "good" in spec
    assert len(targets["cannot_judge_without_operator_walk"]) >= 5


def test_judge_matched_partial_not_matched_and_unknown(tmp_path: Path) -> None:
    metrics = _metrics_payload()
    matched = _run_judge(tmp_path / "matched", metrics, _checklist("pass"))
    assert matched["verdict"] == "matched"
    assert matched["operator_walk_required"] is True
    assert matched["metrics"]["counts"]["fail"] == 0
    assert matched["top_3_fixes"] == []
    assert len(matched["cannot_judge_without_operator_walk"]) >= 5

    partial = _run_judge(tmp_path / "partial", metrics, _checklist("unknown"))
    assert partial["verdict"] == "partially_matched"
    assert partial["metrics"]["counts"]["pass"] == 20

    bad_metrics = json.loads(json.dumps(metrics))
    bad_metrics["summary"]["black_fraction"] = 0.0
    bad = _run_judge(tmp_path / "bad", bad_metrics, _checklist("fail"))
    assert bad["verdict"] in {"not_matched", "partially_matched"}
    assert any(fix["item"] == "black_fraction" for fix in bad["top_3_fixes"])


def test_judge_refuses_operator_display_record(tmp_path: Path) -> None:
    metrics_path = tmp_path / "metrics.json"
    metrics_path.write_text(json.dumps(_metrics_payload()), encoding="utf-8")
    checklist_path = tmp_path / "checklist.json"
    checklist_path.write_text(json.dumps(_checklist("pass")), encoding="utf-8")
    display_path = tmp_path / "display.json"
    guard_path = tmp_path / "guard.json"
    _write_display_record(display_path)
    record = json.loads(display_path.read_text(encoding="utf-8"))
    record["display"] = ":" + "1"
    display_path.write_text(json.dumps(record), encoding="utf-8")
    _write_guard_record(guard_path)
    completed = subprocess.run(
        [
            sys.executable,
            str(JUDGE),
            "judge",
            "--label",
            "synthetic",
            "--engine",
            "test",
            "--metrics-json",
            str(metrics_path),
            "--checklist",
            str(checklist_path),
            "--display-record",
            str(display_path),
            "--guard-record",
            str(guard_path),
            "--out-dir",
            str(tmp_path / "out"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode != 0
    assert "not a private" in completed.stderr


def test_capture_scene_uses_virtual_display_wrapper(tmp_path: Path) -> None:
    fake_helper = tmp_path / "fake_helper.sh"
    args_record = tmp_path / "args.txt"
    fake_helper.write_text(
        "#!/usr/bin/env bash\n"
        "printf '%s\\n' \"$@\" > \"$FAKE_ARGS_RECORD\"\n"
        "printf 'x' > \"$ATMOSPHERE_JUDGE_FRAMES_OUT/fake.png\"\n",
        encoding="utf-8",
    )
    fake_helper.chmod(0o755)
    frames = tmp_path / "frames"
    guard = tmp_path / "guard.json"
    record = tmp_path / "display.json"
    log_dir = tmp_path / "logs"
    env = {
        "PATH": "/usr/bin:/bin",
        "VIRTUAL_DISPLAY_HELPER": str(fake_helper),
        "FAKE_ARGS_RECORD": str(args_record),
    }
    completed = subprocess.run(
        [
            str(CAPTURE),
            "--backend",
            "xvfb",
            "--resolution",
            "1280x720",
            "--guard-out",
            str(guard),
            "--record",
            str(record),
            "--log-dir",
            str(log_dir),
            "--frames-out",
            str(frames),
            "--",
            "echo",
            "capture",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    received = args_record.read_text(encoding="utf-8").splitlines()
    assert "--backend" in received and "xvfb" in received
    assert "--guard-out" in received and str(guard) in received
    assert "--record" in received and str(record) in received
    assert "--" in received
    assert received[-2:] == ["echo", "capture"]
    assert (frames / "fake.png").is_file()


def test_capture_scene_refuses_operator_window_and_display_arg(tmp_path: Path) -> None:
    base = [
        str(CAPTURE),
        "--guard-out",
        str(tmp_path / "guard.json"),
        "--record",
        str(tmp_path / "display.json"),
        "--log-dir",
        str(tmp_path / "logs"),
        "--frames-out",
        str(tmp_path / "frames"),
        "--",
        "echo",
    ]
    env = {"PATH": "/usr/bin:/bin", "OPERATOR_WINDOW": "1"}
    refused_window = subprocess.run(
        base, env=env, capture_output=True, text=True, check=False
    )
    assert refused_window.returncode != 0
    assert "OPERATOR_WINDOW" in refused_window.stderr

    bad_arg = "DISPLAY" + "=:1"
    refused_display = subprocess.run(
        [*base, bad_arg], env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True, check=False
    )
    assert refused_display.returncode != 0
    assert "operator display" in refused_display.stderr
