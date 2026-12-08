# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply a keep mask to a native Blender splat without touching the source data.

The mask is stored as a boolean point attribute and consumed by a Geometry
Nodes ``Delete Geometry`` modifier. The modifier is what "modifiers applied"
means for the export: the canonical writer reads the evaluated point cloud, so
the crop and floater stages run inside Blender exactly as a user would see them
in the viewport.
"""

from __future__ import annotations

import bpy
import numpy as np

NODE_GROUP_NAME = "GDGS Splat Cleanup Mask"
MODIFIER_NAME = "GDGS Splat Cleanup"
DELETE_ATTRIBUTE = "gdgs_delete"


def _ensure_node_group() -> bpy.types.NodeTree:
    group = bpy.data.node_groups.get(NODE_GROUP_NAME)
    if group is not None:
        return group
    group = bpy.data.node_groups.new(NODE_GROUP_NAME, "GeometryNodeTree")
    group.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    source = group.nodes.new("NodeGroupInput")
    sink = group.nodes.new("NodeGroupOutput")
    named = group.nodes.new("GeometryNodeInputNamedAttribute")
    named.data_type = "BOOLEAN"
    named.inputs["Name"].default_value = DELETE_ATTRIBUTE
    delete = group.nodes.new("GeometryNodeDeleteGeometry")
    delete.domain = "POINT"
    delete.mode = "ALL"
    group.links.new(source.outputs["Geometry"], delete.inputs["Geometry"])
    group.links.new(named.outputs["Attribute"], delete.inputs["Selection"])
    group.links.new(delete.outputs["Geometry"], sink.inputs["Geometry"])
    return group


def apply_keep_mask(obj: bpy.types.Object, keep: np.ndarray) -> bpy.types.Modifier:
    """Delete every point whose ``keep`` is false via a GN modifier."""
    if obj.type != "POINTCLOUD" or obj.data.type != "GAUSSIAN_SPLAT":
        raise TypeError("%r is not a native Gaussian splat point cloud" % obj.name)
    keep = np.asarray(keep, dtype=bool)
    delete = ~keep
    attribute = obj.data.attributes.get(DELETE_ATTRIBUTE)
    if attribute is None:
        attribute = obj.data.attributes.new(name=DELETE_ATTRIBUTE, type="BOOLEAN", domain="POINT")
    if len(attribute.data) != delete.size:
        raise ValueError("mask length %d does not match %d points" % (delete.size, len(attribute.data)))
    attribute.data.foreach_set("value", delete)
    modifier = obj.modifiers.get(MODIFIER_NAME)
    if modifier is None:
        modifier = obj.modifiers.new(MODIFIER_NAME, "NODES")
    modifier.node_group = _ensure_node_group()
    obj.update_tag()
    bpy.context.view_layer.update()
    return modifier


def remove_cleanup(obj: bpy.types.Object) -> None:
    """Remove the cleanup modifier and its attribute so a rerun starts clean."""
    modifier = obj.modifiers.get(MODIFIER_NAME)
    if modifier is not None:
        obj.modifiers.remove(modifier)
    attribute = obj.data.attributes.get(DELETE_ATTRIBUTE)
    if attribute is not None:
        obj.data.attributes.remove(attribute)
    obj.update_tag()
    bpy.context.view_layer.update()
