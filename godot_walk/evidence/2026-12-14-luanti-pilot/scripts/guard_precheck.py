#!/usr/bin/env python3
"""#346 resource guard precheck for the Luanti pilot (#409).

Reads the same quantities the repository uses for the GPU guard:

* free VRAM on the first NVIDIA device (`nvidia-smi`), floor 8 GiB;
* host RAM available including reclaimable ZFS ARC, floor 32 GiB;
* swap in use, recorded so a later run can prove it did not grow.

The pilot only renders on the CPU (Xvfb + llvmpipe), but the guard is recorded
because #346 covers every pipeline run and the operator asked for it explicitly.

Writes a JSON record and exits non-zero when a floor is missed, so the caller
stops instead of overriding.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

VRAM_FLOOR_GIB = 8.0
RAM_FLOOR_GIB = 32.0
GIB = 1024**3


def read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def arc_stats() -> dict:
    stats = {}
    try:
        for line in read_text("/proc/spl/kstat/zfs/arcstats").splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[0] in {"size", "c_min", "c_max"}:
                stats[parts[0]] = int(parts[2])
    except FileNotFoundError:
        stats = {}
    return stats


def meminfo() -> dict:
    values = {}
    for line in read_text("/proc/meminfo").splitlines():
        name, _, rest = line.partition(":")
        if name in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
            values[name] = int(rest.strip().split()[0]) * 1024
    return values


def gpu_memory_mib() -> dict:
    output = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.used",
            "--format=csv,noheader,nounits",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    name, total, used = [part.strip() for part in output.split(",")]
    return {"name": name, "total_mib": int(total), "used_mib": int(used)}


def gpu_processes() -> list[str]:
    output = subprocess.run(
        [
            "nvidia-smi",
            "--query-compute-apps=pid,process_name,used_memory",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return [line for line in output.splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--applies-to", default="Luanti pilot #409")
    args = parser.parse_args()

    gpu = gpu_memory_mib()
    free_vram_gib = (gpu["total_mib"] - gpu["used_mib"]) / 1024.0
    memory = meminfo()
    arc = arc_stats()
    reclaimable_arc_bytes = max(0, arc.get("size", 0) - arc.get("c_min", 0))
    total_available_gib = (memory.get("MemAvailable", 0) + reclaimable_arc_bytes) / GIB
    swap_used_gib = (memory.get("SwapTotal", 0) - memory.get("SwapFree", 0)) / GIB
    processes = gpu_processes()

    record = {
        "applies_to": args.applies_to,
        "required_vram_gib": VRAM_FLOOR_GIB,
        "required_ram_gib": RAM_FLOOR_GIB,
        "gpu": {
            "name": gpu["name"],
            "total_gib": round(gpu["total_mib"] / 1024.0, 3),
            "used_gib": round(gpu["used_mib"] / 1024.0, 3),
            "free_gib": round(free_vram_gib, 3),
            "compute_processes": processes,
        },
        "ram": {
            "mem_total_gib": round(memory.get("MemTotal", 0) / GIB, 3),
            "mem_available_gib": round(memory.get("MemAvailable", 0) / GIB, 3),
            "zfs_arc_size_gib": round(arc.get("size", 0) / GIB, 3),
            "zfs_arc_min_gib": round(arc.get("c_min", 0) / GIB, 3),
            "zfs_arc_reclaimable_gib": round(reclaimable_arc_bytes / GIB, 3),
            "total_available_gib": round(total_available_gib, 3),
            "swap_used_gib": round(swap_used_gib, 3),
        },
        "gpu_processes_of_ours": 0,
        "note": (
            "The pilot renders on the CPU (Xvfb + llvmpipe) so this guard is "
            "recorded, not consumed: no GPU process is started by this run, and "
            "the processes listed above are the operator's, not ours."
        ),
    }
    record["ok"] = (
        free_vram_gib >= VRAM_FLOOR_GIB and total_available_gib >= RAM_FLOOR_GIB
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "ok": record["ok"],
                "free_vram_gib": record["gpu"]["free_gib"],
                "total_available_gib": record["ram"]["total_available_gib"],
            }
        )
    )
    return 0 if record["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
