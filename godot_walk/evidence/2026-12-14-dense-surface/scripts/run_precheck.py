#!/usr/bin/env python3
"""Record the #346 guard inputs for this CPU-only #407 study."""

from __future__ import annotations

import dense_common as common


def main() -> int:
    receipt = common.resource_precheck()
    common.write_json(common.PROVENANCE / "resource_precheck.json", receipt)
    print(
        "RESOURCE_PRECHECK "
        f"ok={receipt['ok']} "
        f"free_vram_gib={receipt['gpu']['free_gib']} "
        f"ram_gib={receipt['ram']['total_available_gib']} "
        f"inference_used={receipt['inference_used']}"
    )
    return 0 if receipt["ok"] else 7


if __name__ == "__main__":
    raise SystemExit(main())
