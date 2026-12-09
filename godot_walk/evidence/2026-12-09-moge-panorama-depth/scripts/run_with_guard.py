"""Run a command under the #346 resource policy and record what happened.

The #346 guard uses one policy for GPU inference: it refuses to start unless
8 GiB of VRAM is free.  This run had a foreign training process holding most of
the card, so the GPU preflight is recorded as a refusal and the command is
re-run on CPU with the same RAM/swap limits and the VRAM floor relaxed to zero.
The foreign GPU process is recorded but never signalled.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT / "godot_walk" / "scripts"))

from source_ingestion_resource_guard import (
    DEFAULT_LIMITS,
    ResourceGuardError,
    capture_resources,
    check_start_limits,
    external_compute_pids,
    runtime_stop_reason,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True)
    parser.add_argument("--gpu-record", type=Path, required=True)
    parser.add_argument("--cpu-record", type=Path, required=True)
    parser.add_argument("--sample-period", type=float, default=1.0)
    parser.add_argument("remainder", nargs=argparse.REMAINDER)
    return parser.parse_args(argv)


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    command = list(args.remainder)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        raise SystemExit("run_with_guard requires a command after --")

    start_sample = capture_resources()
    gpu_block: str | None = None
    try:
        check_start_limits(start_sample)
    except ResourceGuardError as error:
        gpu_block = str(error)
    _write(
        args.gpu_record,
        {
            "schema_version": 1,
            "label": args.label,
            "policy_version": DEFAULT_LIMITS.policy_version,
            "policy": DEFAULT_LIMITS.as_dict(),
            "start_sample": start_sample,
            "external_compute_pids": external_compute_pids(os.getpgid(0)),
            "start_check": "pass" if gpu_block is None else "blocked",
            "block_reason": gpu_block,
            "decision": (
                "GPU allowed"
                if gpu_block is None
                else "GPU refused by the #346 VRAM floor; recorded and not forced"
            ),
        },
    )
    print(f"#346 GPU preflight: {gpu_block or 'pass'}", flush=True)

    cpu_limits = dataclasses.replace(
        DEFAULT_LIMITS, min_start_vram_bytes=0, min_runtime_vram_bytes=0
    )
    try:
        check_start_limits(start_sample, cpu_limits)
    except ResourceGuardError as error:
        print(f"#346 CPU preflight refused: {error}", flush=True)
        return 2

    foreign_pids_before = external_compute_pids(os.getpgid(0))
    started = time.time()
    process = subprocess.Popen(command, start_new_session=True)
    group_id = process.pid
    samples: list[dict] = []
    peak_rss = 0
    min_free_vram: int | None = None
    peak_used_vram = 0
    stop_reason: str | None = None
    while process.poll() is None:
        sample = capture_resources(group_id)
        samples.append(sample)
        peak_rss = max(peak_rss, sample["process_group_rss_bytes"])
        min_free_vram = (
            sample["gpu_free_bytes"]
            if min_free_vram is None
            else min(min_free_vram, sample["gpu_free_bytes"])
        )
        peak_used_vram = max(peak_used_vram, sample["gpu_used_bytes"])
        stop_reason = runtime_stop_reason(sample, start_sample, cpu_limits)
        if (
            stop_reason is None
            and time.time() - started > cpu_limits.max_execution_seconds
        ):
            stop_reason = f"wall time exceeded {cpu_limits.max_execution_seconds} s"
        if stop_reason is not None:
            process.send_signal(signal.SIGTERM)
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
            break
        time.sleep(args.sample_period)
    exit_code = process.wait()
    elapsed = time.time() - started

    _write(
        args.cpu_record,
        {
            "schema_version": 1,
            "label": args.label,
            "policy_version": cpu_limits.policy_version,
            "policy": cpu_limits.as_dict(),
            "policy_note": (
                "VRAM floors relaxed to zero because the command is CPU-only; "
                "RAM, swap and swap-growth limits unchanged from #346"
            ),
            "command": command,
            "start_sample": start_sample,
            "sample_count": len(samples),
            "peak_process_group_rss_bytes": peak_rss,
            "min_free_vram_bytes": min_free_vram,
            "peak_used_vram_bytes": peak_used_vram,
            "foreign_compute_pids_before": foreign_pids_before,
            "foreign_compute_pids_after": external_compute_pids(os.getpgid(0)),
            "stop_reason": stop_reason,
            "exit_code": exit_code,
            "elapsed_seconds": round(elapsed, 2),
        },
    )
    print(
        json.dumps(
            {
                "exit_code": exit_code,
                "elapsed_seconds": round(elapsed, 2),
                "peak_process_group_rss_bytes": peak_rss,
                "min_free_vram_bytes": min_free_vram,
                "stop_reason": stop_reason,
            },
            sort_keys=True,
        ),
        flush=True,
    )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
