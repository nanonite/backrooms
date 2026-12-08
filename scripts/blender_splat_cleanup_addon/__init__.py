# SPDX-License-Identifier: GPL-3.0-or-later
"""GDGS Splat Cleanup: crop, de-floater and export native Blender splats.

Blender 5.3 can import and edit 3D Gaussians but has no splat exporter. This
add-on adds the missing export path and the cleanup stages the repository's
pipeline already uses (bounded crop, extent limit, optional opacity floor) plus a
deterministic voxel-density floater filter. The output is the canonical 3DGS PLY
that ``godot_walk/addons/gdgs`` reads.

Licence: GPL-3.0-or-later. The format knowledge comes from the public 3DGS
layout (graphdeco-inria/gaussian-splatting) and from Blender's own importer, not
from any paid add-on.
"""

from __future__ import annotations

import bpy

from . import operators


def register() -> None:
    for cls in operators.CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(operators.CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
