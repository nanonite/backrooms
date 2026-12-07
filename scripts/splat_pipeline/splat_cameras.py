#!/usr/bin/env python3
"""Load the reconstruction's cameras in Godot world metres.

One function, kept apart from the collision generator because two callers now
need it and neither should import the other: the collision stage scores the
walked route against the collision, and the shell author derives a footprint
from the same route.  The paths come from the contract's structured ``capture``
block -- prose in ``cameras.source`` names the same files but is not parsed --
and every failure returns ``None`` so the acceptance checks report "unmeasured"
rather than pass silently.
"""

from __future__ import annotations

import numpy as np

from splat_frame import FrameContract


def camera_positions(contract: FrameContract):
    """Return the reconstruction cameras in world metres, or ``None`` if unreachable."""
    capture = contract.capture
    model = str(capture.get("colmap_model", ""))
    dataparser = str(capture.get("nerfstudio_dataparser_transforms", ""))
    if not (model and dataparser):
        return None
    try:
        from colmap_model import read_images
        from measure_splat_frame import cameras_in_ply_frame, load_dataparser
    except ImportError:
        return None
    try:
        images = read_images(model)
        centres = cameras_in_ply_frame(images, load_dataparser(dataparser))
    except (OSError, ValueError, KeyError):
        return None
    if len(centres) != contract.cameras.count:
        return None
    return np.stack([contract.ply_to_world.world_point(row) for row in centres])
