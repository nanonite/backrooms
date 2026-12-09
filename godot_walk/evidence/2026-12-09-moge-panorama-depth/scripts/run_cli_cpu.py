"""Call the official ``moge infer_panorama`` CLI with a CPU precision shim.

The task asks for one ``moge infer_panorama`` run.  The installed CLI always
calls ``MoGeModel.infer`` with its default ``use_fp16=True``.  On CPU, torch's
float16 autocast path is unsupported and was measured at 366 s per 512x512 view
against 4.1 s with fp32, so this shim patches only the default to
``use_fp16=False`` on CPU and then invokes the unmodified click command.  Every
other code path (view splitting, merge, EXR/PNG/PLY writers) is the CLI's own.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import resource
import time
from pathlib import Path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pretrained", default="Ruicheng/moge-vitl")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--resolution-level", type=int, default=9)
    parser.add_argument("--threshold", type=float, default=0.03)
    parser.add_argument("--threads", type=int, default=0)
    parser.add_argument("--label", default="moge-vitl")
    parser.add_argument("--record", type=Path, required=True)
    return parser.parse_args(argv)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    import torch
    from moge.model.v1 import MoGeModel
    from moge.scripts import infer_panorama

    if args.threads > 0:
        torch.set_num_threads(args.threads)
    use_fp16 = torch.device(args.device).type == "cuda"
    original_infer = MoGeModel.infer

    def infer_with_explicit_precision(self, *call_args, **call_kwargs):
        call_kwargs["use_fp16"] = use_fp16
        return original_infer(self, *call_args, **call_kwargs)

    cli_args = [
        "--input",
        str(args.input),
        "--output",
        str(args.output),
        "--pretrained",
        args.pretrained,
        "--device",
        args.device,
        "--batch_size",
        str(args.batch_size),
        "--resolution_level",
        str(args.resolution_level),
        "--threshold",
        str(args.threshold),
        "--maps",
        "--ply",
    ]
    started = time.time()
    error: str | None = None
    MoGeModel.infer = infer_with_explicit_precision
    try:
        infer_panorama.main(args=cli_args, standalone_mode=False)
    except SystemExit as exit_signal:
        if exit_signal.code not in (0, None):
            error = f"SystemExit({exit_signal.code})"
    except Exception as exception:  # noqa: BLE001 - recorded for the evidence report
        error = f"{type(exception).__name__}: {exception}"
    finally:
        MoGeModel.infer = original_infer
    elapsed = time.time() - started

    stem = args.input.stem
    produced = {}
    for name in (
        "image.jpg",
        "depth.exr",
        "points.exr",
        "depth_vis.png",
        "mask.png",
        "mesh.ply",
    ):
        path = args.output / stem / name
        if path.exists():
            produced[name] = {
                "path": str(path),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
    record = {
        "schema_version": 1,
        "label": args.label,
        "command": {
            "entrypoint": "python -c moge.scripts.infer_panorama (patched default)",
            "args": cli_args,
            "pretrained": args.pretrained,
            "device": args.device,
            "batch_size": args.batch_size,
            "resolution_level": args.resolution_level,
            "threshold": args.threshold,
            "threads": torch.get_num_threads(),
            "use_fp16": use_fp16,
            "precision_note": (
                "float32 on CPU; torch's CPU float16 autocast rejects the dtype and "
                "ran 366 s/view against 4.1 s/view at fp32"
            ),
        },
        "input": {
            "path": str(args.input),
            "bytes": args.input.stat().st_size,
            "sha256": sha256_file(args.input),
        },
        "elapsed_seconds": round(elapsed, 2),
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "error": error,
        "outputs": produced,
    }
    args.record.parent.mkdir(parents=True, exist_ok=True)
    args.record.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
