# Operator walk package — #375 Blender splat cleanup

Walk each scene and compare the cleaned pass with the original and the
library room. The poses and the eye height are the #373 matched set.

Controls: **W A S D**, **mouse** look, **Esc** releases the mouse, click
recaptures. There is no reset key; quit and relaunch to respawn.

## Launch

```bash
# fv101_crop (crop)
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101_blender_crop/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101_blender_crop.tscn

# fv101_floater (floater)
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101_blender_floater/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101_blender_floater.tscn

# fv202_crop (crop)
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202_blender_crop/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202_blender_crop.tscn

# fv202_floater (floater)
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202_blender_floater/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202_blender_floater.tscn

# fv101 (original)
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101.tscn

# fv202 (original)
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202.tscn

# library (reference)
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://source_library/sources/video-61b91dbeb9026dc7/rooms/chevron-cross-corridor-v2-north-south-socket/room.tscn

```

## Scene identity

| Label | Variant | Splats | Splat SHA-256 | Node translation (m) |
|---|---|---:|---|---|
| `fv101_crop` | crop | 197224 | `6e7afa700867589e` | -2.272, -0.001, -0.374 |
| `fv101_floater` | floater | 186113 | `49f7448f05e0231c` | -2.485, -0.018, -0.433 |
| `fv202_crop` | crop | 194681 | `56925803552a0890` | -2.674, -0.030, -0.137 |
| `fv202_floater` | floater | 182992 | `b40352c16ca4f1f5` | -2.910, -0.052, -0.194 |
| `fv101` | original | 294041 | `96724ee8a6798175` | 0.000, 0.000, 0.000 |
| `fv202` | original | 282654 | `55bd05052fba4f48` | 0.000, 0.000, 0.000 |
| `library` | reference | — | `—` | 0.000, 0.000, 0.000 |

## Decision

Write the decision into `walk_package.json` under
`operator_decision.write_here` after walking. Nothing here decides for you.
