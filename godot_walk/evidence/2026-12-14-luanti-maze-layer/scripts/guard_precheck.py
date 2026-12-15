#!/usr/bin/env python3
"""#346 resource guard precheck for the Luanti GPU client run (#411).

Reads the same quantities the repository uses for the GPU guard:

* free VRAM on the first NVIDIA device (`nvidia-smi`), floor 8 GiB;
* host RAM available including reclaimable ZFS ARC, floor 32 GiB;
* GPU processes of ours, at most 1 (operator processes are recorded, never touched);
* swap in use, recorded so a later run can prove it did not grow.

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
OWN_NAMES = {"luanti", "luantiserver", "glxinfo", "eglinfo", "vulkaninfo"}
OPERATOR_NAMES = {"solidcraft"}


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


def own_processes() -> list[dict]:
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        comm_path = entry / "comm"
        try:
            comm = comm_path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if comm in OWN_NAMES:
            found.append({"pid": int(entry.name), "name": comm})
    return found


def operator_processes() -> list[dict]:
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            comm = (entry / "comm").read_text(encoding="utf-8").strip()
            cmdline = (
                (entry / "cmdline")
                .read_bytes()
                .replace(b"\0", b" ")
                .decode("utf-8", "replace")
                .strip()
            )
        except OSError:
            continue
        if comm in OPERATOR_NAMES:
            found.append(
                {"pid": int(entry.name), "name": comm, "cmdline": cmdline[:160]}
            )
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--applies-to", default="Luanti GPU client #411")
    args = parser.parse_args()

    gpu = gpu_memory_mib()
    free_vram_gib = (gpu["total_mib"] - gpu["used_mib"]) / 1024.0
    memory = meminfo()
    arc = arc_stats()
    reclaimable_arc_bytes = max(0, arc.get("size", 0) - arc.get("c_min", 0))
    total_available_gib = (memory.get("MemAvailable", 0) + reclaimable_arc_bytes) / GIB
    swap_used_gib = (memory.get("SwapTotal", 0) - memory.get("SwapFree", 0)) / GIB
    processes = gpu_processes()
    ours = own_processes()
    operators = operator_processes()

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
        "own_gpu_processes": ours,
        "gpu_processes_of_ours": len(ours),
        "operator_processes_recorded_untouched": operators,
        "note": (
            "Operator processes (solidcraft) are recorded and never touched. "
            "At most one Luanti client process of ours is started per capture."
        ),
    }
    record["ok"] = (
        free_vram_gib >= VRAM_FLOOR_GIB
        and total_available_gib >= RAM_FLOOR_GIB
        and len(ours) <= 1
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
                "gpu_processes_of_ours": len(ours),
            }
        )
    )
    return 0 if record["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
