# Operator walk package — #373 step 1

Package version **1.0.0**.
Review state: **operator decision pending**.

This package compares the saved splat passes `fv101` and `fv202` with the
library room that supplied the synthetic footage. It is a review hand-off,
not an admission record: no catalog entry, no `layout_eligible` change and
no repair was made.

## Launch

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101.tscn
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202.tscn
```

The staged `godot_walk/assets/splat_route_*` directories are local and
git-ignored. Check `hashes.json` before walking.

## Controls

- Move: W A S D (4.0 m/s)
- Look: mouse
- Release mouse: Esc
- Reset: no in-scene reset key: quit the process and relaunch to respawn at the traversal spawn marker

## Eye height and spawn

All captures use the production player eye, 1.10 m above the
supporting floor. Each route's exact spawn and eye are in `walk_package.json`.

## Review route

spawn, turn both ways, walk out and back along the lane, hug a wall, try the north opening, then compare against the library-room captures

## Captures

Matched A/B stills are under `../renders/960/` and `../renders/1080/`;
`../renders/analysis.json` measures black tiles at both resolutions.

## A-versus-B difference table

| View | Library room | fv101 | fv202 | Difference |
|---|---|---|---|---|
| `spawn` | continuous floor, ceiling grid, wallpaper and crisp light fittings; north opening visible | room shape and lighting recognisable; ceiling lines, wall/floor edges and one floor edge smear | same as fv101 with slightly more ceiling smear | shared edges are view-dependent rather than surfaces |
| `reverse` | south doorway and wall, lit and continuous | 100 % dark background | 100 % dark background | no reconstruction behind the first camera; the shell still has a surface there |
| `lateral_wall_approach` | wall filling the frame, wallpaper weave and trim visible | streaks and floaters, no coherent wall; 3.9 % dark | streaks and floaters; 1.8 % dark | the partition is not reconstructed as a surface |
| `corner` | two clean wall planes meeting at the floor | dense floaters, purple floater, dark gaps; no corner | same, slightly tighter | corner geometry and view coverage are missing |
| `doorway` | clear 2.0 x 2.1 m opening with the next corridor visible through it | smeared wall and bright blob; no doorframe or opening | same | the source doorway is not reproduced; the shell's only opening is off-axis |
| `spawn_player` | clean spawn view toward the north opening | heavy black holes and streaks across the first frame; 6.0 % dark | heavy black holes and streaks; 2.8 % dark | the staged identity yaw faces across the lane, where coverage is weakest |

## Receipts

`receipts/<route>/saved/` holds the #372 receipts the pass was accepted on;
`receipts/<route>/rerun_*` holds this package's fresh load and traversal
runs; `receipts/<route>/probes.json` extracts probe stops and skips.
