#!/usr/bin/env python3
"""#411: build the evidence manifest (hashes of shipped evidence + runtime bins)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_entry(path: Path) -> dict:
    return {"bytes": path.stat().st_size, "sha256": sha256(path)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()

    runtime = args.runtime
    evidence = args.evidence
    evidence_files = {
        str(path.relative_to(evidence)): file_entry(path)
        for path in sorted(evidence.rglob("*"))
        if path.is_file() and path.name != "manifest.json"
    }
    runtime_files = {}
    for rel in [
        "src/bin/luanti",
        "src/bin/luantiserver",
        "artifacts/backroomtest-a25.zip",
        "flake.nix",
        "flake.lock",
        "gpu_capture.sh",
        "prepare_host_libs.sh",
        "guard_precheck.py",
        "config/pilot_serve.conf",
        "config/gpu_client.conf",
        "config/gpu_client_uncapped.conf",
        "config/llvmpipe_client.conf",
    ]:
        path = runtime / rel
        if path.is_file():
            runtime_files[rel] = file_entry(path)

    host_libs = {}
    for overlay in ["host-glvnd-libs", "host-x11-libs"]:
        folder = runtime / overlay
        if folder.is_dir():
            host_libs[overlay] = {
                link.name: os.readlink(link)
                for link in sorted(folder.iterdir())
                if link.is_symlink()
            }

    manifest = {
        "schema": "luanti-gpu-manifest/1",
        "issue": 411,
        "date": "2026-12-14",
        "note": (
            "Worlds, engine source/build, full-size raw screenshots and logs stay "
            "in the runtime dir; only small metrics, manifests, hashes, scripts, "
            "configs and JPEG captures/crops are under this evidence directory."
        ),
        "evidence_files": evidence_files,
        "runtime_files": runtime_files,
        "host_lib_overlay": host_libs,
    }
    out = evidence / "provenance" / "manifest.json"
    out.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"evidence_files": len(evidence_files), "runtime_files": len(runtime_files)}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
