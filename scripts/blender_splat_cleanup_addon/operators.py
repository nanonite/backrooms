# SPDX-License-Identifier: GPL-3.0-or-later
"""Operators: import a 3DGS PLY, clean it, export a canonical 3DGS PLY."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy_extras.io_utils import ImportHelper

from . import cleanup, decision, splat_io


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _active_splat() -> bpy.types.Object | None:
    obj = bpy.context.view_layer.objects.active
    if obj is not None and obj.type == "POINTCLOUD" and obj.data.type == "GAUSSIAN_SPLAT":
        return obj
    for candidate in bpy.context.selected_objects:
        if candidate.type == "POINTCLOUD" and candidate.data.type == "GAUSSIAN_SPLAT":
            return candidate
    return None


def import_splat(path: str) -> bpy.types.Object:
    """Import through Blender's native PLY importer and return the splat object."""
    bpy.ops.wm.ply_import(filepath=path)
    obj = _active_splat()
    if obj is None:
        raise splat_io.SplatFormatError(
            "%s did not import as a native Gaussian splat point cloud" % os.path.basename(path)
        )
    obj.name = os.path.splitext(os.path.basename(path))[0]
    return obj


def _write_json(path: str, payload: dict) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=False)
        handle.write("\n")


def clean_and_export(
    *,
    input_ply: str,
    manifest: str,
    output_ply: str,
    report: str,
    settings: dict,
    remove_after: bool = False,
) -> dict:
    """Import, mask, export and write the report. Returns the report dict."""
    contract = json.loads(Path(manifest).read_text(encoding="utf-8"))
    mapping = contract["ply_to_world"]
    basis = np.column_stack(
        [np.asarray(column, dtype=np.float64) for column in mapping["basis_columns"]]
    )
    metres_per_unit = float(mapping["metres_per_unit"])
    origin = np.asarray(mapping["origin_ply_units"], dtype=np.float64)
    bounds = contract["splat_bounds"]
    cleanup_settings = decision.CleanupSettings(**settings)

    obj = import_splat(input_ply)
    source = splat_io.read_native(obj.data)
    world = metres_per_unit * ((source["position"] - origin) @ basis.T)
    alpha = source["alpha"]
    extent = source["scale"].max(axis=1) * metres_per_unit

    mask = decision.compute_cleanup_mask(
        world, alpha, extent, bounds["observed_min"], bounds["observed_max"], cleanup_settings
    )
    summary = mask.summary()
    cleanup.apply_keep_mask(obj, mask.keep)
    splats = splat_io.read_native(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
    if splats["position"].shape[0] != mask.kept_count:
        raise RuntimeError(
            "evaluated splat count %d != mask kept %d"
            % (splats["position"].shape[0], mask.kept_count)
        )
    written = splat_io.write_canonical_ply(output_ply, splats)
    kept_centroid = np.asarray(splats["position"], dtype=np.float64).mean(axis=0)
    translation = decision.node_translation_world(
        basis, metres_per_unit, kept_centroid, origin
    )
    kept_world = metres_per_unit * ((splats["position"] - origin) @ basis.T)

    report_payload = {
        "schema": "blender_splat_cleanup_v1",
        "blender_version": bpy.app.version_string,
        "input": {
            "path": os.path.abspath(input_ply),
            "sha256": _sha256(input_ply),
            "splat_count": mask.source_count,
        },
        "output": {
            "path": os.path.abspath(output_ply),
            "sha256": _sha256(output_ply),
            "splat_count": written,
            "properties": len(splat_io.canonical_property_names(splats["f_rest"].shape[1])),
            "sh_coefficients": int(splats["f_rest"].shape[1]),
        },
        "manifest": {
            "path": os.path.abspath(manifest),
            "scene_id": contract.get("scene_id", ""),
            "metres_per_unit": metres_per_unit,
            "origin_ply_units": origin.tolist(),
        },
        "settings": cleanup_settings.to_json(),
        "removed": summary["removed"],
        "removed_total": summary["removed_total"],
        "kept_centroid_ply": kept_centroid.tolist(),
        "node_translation_world": translation.tolist(),
        "kept_bounds_world": {
            "min": kept_world.min(axis=0).tolist(),
            "max": kept_world.max(axis=0).tolist(),
        },
        "note": (
            "GDGS subtracts the mean of the loaded PLY, so the Godot node must "
            "add node_translation_world to keep the world fixed."
        ),
    }
    _write_json(report, report_payload)
    if remove_after:
        cleanup.remove_cleanup(obj)
    return report_payload


class GDGS_OT_import_ply(bpy.types.Operator, ImportHelper):
    """Import a Gaussian splat PLY with Blender's native importer"""

    bl_idname = "gdgs_splat_cleanup.import_ply"
    bl_label = "Import Gaussian Splat"
    bl_options = {"REGISTER", "UNDO"}

    filename_ext = ".ply"
    filter_glob: StringProperty(default="*.ply", options={"HIDDEN"})
    vertical_axis: EnumProperty(
        name="Vertical Axis",
        items=(("Z", "Z", "PLY vertex data is z-up (the repository's splats)"),
               ("Y", "Y", "PLY vertex data is y-up (Brush exports)")),
        default="Z",
    )

    def execute(self, context):
        bpy.ops.wm.ply_import(filepath=self.filepath, up_axis=self.vertical_axis)
        obj = _active_splat()
        if obj is None:
            self.report({"ERROR"}, "PLY did not import as a Gaussian splat point cloud")
            return {"CANCELLED"}
        obj.name = os.path.splitext(os.path.basename(self.filepath))[0]
        self.report({"INFO"}, "%d splats" % len(obj.data.points))
        return {"FINISHED"}


class GDGS_OT_clean_export(bpy.types.Operator):
    """Crop the active splat and drop floaters with a live modifier"""

    bl_idname = "gdgs_splat_cleanup.clean_export"
    bl_label = "Clean Splat"
    bl_options = {"REGISTER", "UNDO"}

    manifest: StringProperty(name="Alignment Manifest", subtype="FILE_PATH")
    output_ply: StringProperty(name="Output PLY", subtype="FILE_PATH")
    report_path: StringProperty(name="Report", subtype="FILE_PATH")
    margin_m: FloatProperty(name="Crop Margin (m)", default=0.5, min=0.0)
    max_extent_m: FloatProperty(name="Max Extent (m)", default=0.30, min=0.0)
    min_opacity: FloatProperty(name="Min Alpha", default=0.0, min=0.0, max=0.999)
    drop_floaters: BoolProperty(name="Drop Isolated Floaters", default=True)
    floater_cell_m: FloatProperty(name="Floater Voxel (m)", default=0.20, min=0.001)
    floater_min_splats: IntProperty(name="Min Splats per Voxel", default=3, min=1)

    @classmethod
    def poll(cls, context):
        return _active_splat() is not None

    def execute(self, context):
        obj = _active_splat()
        contract = json.loads(Path(self.manifest).read_text(encoding="utf-8"))
        mapping = contract["ply_to_world"]
        bounds = contract["splat_bounds"]
        basis = np.column_stack(
            [np.asarray(column, dtype=np.float64) for column in mapping["basis_columns"]]
        )
        metres_per_unit = float(mapping["metres_per_unit"])
        origin = np.asarray(mapping["origin_ply_units"], dtype=np.float64)
        settings = decision.CleanupSettings(
            margin_m=self.margin_m,
            max_extent_m=self.max_extent_m,
            min_opacity=self.min_opacity,
            drop_floaters=self.drop_floaters,
            floater_cell_m=self.floater_cell_m,
            floater_min_splats=self.floater_min_splats,
        )
        source = splat_io.read_native(obj.data)
        world = metres_per_unit * ((source["position"] - origin) @ basis.T)
        extent = source["scale"].max(axis=1) * metres_per_unit
        mask = decision.compute_cleanup_mask(
            world, source["alpha"], extent, bounds["observed_min"], bounds["observed_max"], settings
        )
        cleanup.apply_keep_mask(obj, mask.keep)
        self.report(
            {"INFO"},
            "kept %d of %d splats" % (mask.kept_count, mask.source_count),
        )
        return {"FINISHED"}


class GDGS_OT_export_ply(bpy.types.Operator):
    """Export the active splat, with modifiers applied, as a canonical 3DGS PLY"""

    bl_idname = "gdgs_splat_cleanup.export_ply"
    bl_label = "Export Gaussian Splat"
    bl_options = {"REGISTER", "UNDO"}

    filepath: StringProperty(name="Output PLY", subtype="FILE_PATH")
    report_path: StringProperty(name="Report (optional)", subtype="FILE_PATH", default="")

    @classmethod
    def poll(cls, context):
        return _active_splat() is not None

    def execute(self, context):
        obj = _active_splat()
        splats = splat_io.read_native(obj.evaluated_get(context.evaluated_depsgraph_get()).data)
        count = splat_io.write_canonical_ply(self.filepath, splats)
        if self.report_path:
            _write_json(
                self.report_path,
                {
                    "schema": "blender_splat_cleanup_export_v1",
                    "output": os.path.abspath(self.filepath),
                    "sha256": _sha256(self.filepath),
                    "splat_count": count,
                },
            )
        self.report({"INFO"}, "exported %d splats" % count)
        return {"FINISHED"}


CLASSES = (GDGS_OT_import_ply, GDGS_OT_clean_export, GDGS_OT_export_ply)
