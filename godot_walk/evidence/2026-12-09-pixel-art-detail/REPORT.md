# #387 — Procedural pixel-art surface detail for the measured-loft rooms

Date: 2026-12-09. Attempt 1/20. Non-commercial research only.

Status: **experimental candidates, pending operator review.** Nothing was
registered, calibrated, admitted to the catalog, pushed or closed.
`registration_accepted=false`, `scale_calibrated=false` and
`operator_approved=false` everywhere. No library room, catalog entry or frozen
file was edited. Two NEW candidate rooms carry the new sheets; the #383 and #385
rooms they derive from are byte-unchanged.

## Verdict

**A deterministic seeded detail layer is now a module with a per-material spec,
and two candidate rooms carry its output. On screen it reads as a fine, blocky
material grain that follows the source's own strata and cavities — not as
decorative pixel-art motifs — and it does not hide the #385 UV stretch.** Three
things were measured rather than assumed:

1. **One-texel marks do not survive the PSX compositor.** Authored at sheet
   resolution (108.8 px/m on the canyon wall), a one-texel mark reaches the
   framebuffer at roughly one *compositor* pixel per texel at 2.3 m and is
   averaged away beyond that; the first iteration moved the frame's
   high-frequency energy by 0.1 %. Authoring the marks on a 3-texel block grid
   (the compositor's own `pixel_size`) and nearest-replicating them tripled the
   frame-level effect and is the setting that ships.
2. **Pre-snapping the composite to the 24-level palette is not worth it.** On
   the same detail, snapping the sheet to 24 levels with a 4x4 Bayer dither
   changes the sheet by **3.5/255** while the detail layer itself changes it by
   **1.4-2.3/255** — a 1.6x-2.6x ratio — and adds no information. The palette
   stage is therefore applied to the *detail tones*, and the composite stays
   continuous so the project compositor's own 24-level pass is the single
   quantisation. The measured trade-off is in
   [`provenance/palette_tradeoff.json`](provenance/palette_tradeoff.json).
3. **The canyon AO ladder belongs on the wall only.** The bake's per-height AO
   is meaningful when a surface's v axis is height; the floor sheet's v axis is
   lateral distance, so the ladder is not applied there (it was in an earlier
   iteration and is now explicitly refused and asserted against).

The honest answer to the stretch question: the added high-frequency energy is
isotropic (gradient isotropy 1.157 → 0.986 on the canyon wall, 1.423 → 1.408 on
the hall wall), but the **low-frequency** isotropy — where the 1.57x stretch
lives — moves only 1.918 → 1.714 (canyon) and 1.091 → 1.161 (hall). The smeared
strata are still smeared; the grain sits on top of them. Detail is not a
substitute for fixing a stretch directly.

## 1. What was built

A generator module plus a data spec, and a driver that applies it to NEW sheet
copies in NEW candidate rooms.

| Piece | Path | Role |
|---|---|---|
| Generator | `scripts/splat_pipeline/pixel_detail.py` | seeded detail layer: recipes, masks, motifs, palette stage, receipts |
| Recipe spec | `evidence/2026-12-09-pixel-art-detail/pixel_detail_spec.json` | one recipe per material family and surface; validated against the built-in registry |
| Driver | `evidence/…/scripts/generate_pixel_sheets.py` | reads the base sheets, writes the new sheets and their manifests, `--check` |
| Palette measurement | `evidence/…/scripts/measure_palette_tradeoff.py` | the numbers behind the palette decision |
| Module tests | `scripts/splat_pipeline/tests/test_pixel_detail.py` | 12 tests, including same-seed-same-bytes |
| Evidence tests | `evidence/…/scripts/test_pixel_detail_evidence.py` | 11 tests over the committed artifacts, rooms, frozen files |

The layer is zero-mean, so the source swatch keeps the low-frequency colour
field. Masks come from the source itself:

| Mask | Derivation | What it places |
|---|---|---|
| luminance band | gradient of the blurred row (or column) mean luminance, normalised to its 95th percentile | strata ticks and bedding seams on the band edges |
| band sign | sign of that gradient | the dark/light side of a band (a chiselled edge, not a flat line) |
| cavity | 9x9 blur minus luminance, clipped positive | grit and stains collect in crevices |
| height / AO | `1 - v` for height surfaces, blended with an AO ladder read from the bake's wall vertices | more wear low on the wall, where the bake is darkest |
| pixel block | a 3-texel authoring grid, nearest-replicated | each mark is one compositor pixel wide |

Motifs per recipe are metres-sized and converted with the sheet's own density:
strata ticks, cracks (1-texel walk with a chisel highlight), grit, panel/floor
seams, stains, run-off streaks, edge wear. A recipe switches a motif off by
giving it an amplitude of zero, so a surface only carries the marks that suit it
(the concrete walls already contain the real panel joints and the ceiling the real
roof trusses, so no synthetic seam is added there).

Seeds: canyon wall `387`, canyon floor `1387`, hall wall `2387`, hall floor
`3387`, hall ceiling `4387`.

## 2. Determinism

Every random value is a SplitMix64-style hash of `(seed, layer, x, y)` in
64-bit integer arithmetic. There is no RNG stream object, no transcendental call
on the numeric path and no draw-order dependence, so the same seed, base sheet
and grid reproduce the same RGB bytes and the same PNG bytes.

```
$ python3 …/generate_pixel_sheets.py --check
MATCH wall_section_sheet.png: e13f6ea45c0597f4f2210d16bfadbeed48cff22f8e470e897a8bfe9c6afbcb99
MATCH floor_sheet.png: f284faad76091c9c8efc3e9558ddcd9fc93634b62d4badfabc7d1f5c0743d25e
MATCH wall_section_sheet.png: a91e750ca9b3d05bf68456e34f433f0d102e151c4368a8fe06a99183271604cc
MATCH floor_sheet.png: e2d6901118072d9f62d62cf72b5dbf167ded40df19ccb1b4bc41c2054ad66964
MATCH ceiling_sheet.png: bc1f88ba281bc831450617471b3b12e43a03286be087f7aa92146ee769107a9a
```

(The sheet bytes shown here are from the final iteration; the current values are
in [`provenance/pixel_sheets.json`](provenance/pixel_sheets.json) and the pinned
ledger.) `tests/test_pixel_detail.py::test_same_seed_same_bytes` asserts that two
runs with the same seed are byte-identical and that a different seed is not.

## 3. Texel density per surface

This is the part the task asked for explicitly. The density is the sheet's, not
the source crop's; the source density is the #385/#383 receipt and is quoted for
comparison.

| Surface | Sheet px | u span | v span | px/m (u x v) | texel (mm) | source px/m | gap |
|---|---|---:|---:|---|---|---|---:|
| canyon wall | 2304 x 512 | 21.18 m | 4.8 m | **108.78 x 106.67** | 9.2 x 9.4 | 42.5 (h) / 66.7 (v) | 2.56x |
| canyon floor | 2048 x 448 | 20.18 m | 5.0 m | **101.49 x 89.60** | 9.9 x 11.2 | 102.0 / 108.0 | 1.0x |
| hall wall | 2048 x 448 | 25.09 m | 4.5 m | **81.63 x 99.56** | 12.3 x 10.0 | — | — |
| hall floor | 1536 x 192 | 25.09 m | 12.0 m | **61.22 x 16.00** | 16.3 x 62.5 | — | — |
| hall ceiling | 1536 x 160 | 25.09 m | 12.0 m | **61.22 x 13.33** | 16.3 x 75.0 | — | — |

Mark sizes in the shipped recipes (metres, then in that surface's texels):

| Surface | strata tick | crack | seam spacing | stain cell | mark block |
|---|---|---|---|---|---|
| canyon wall | 0.45 m (49 px) | 2.2 m (239 px) | — | 0.55 m (59 px) | 27.6 mm (3 px) |
| canyon floor | 0.8 m (81 px) | 1.8 m (183 px) | — | 0.8 m (72 px) | 29.6 mm |
| hall wall | 0.20 m (20 px) | 1.8 m (147 px) | — | 0.9 m (73 px) | 36.8 mm |
| hall floor | — | 2.6 m (159 px) | 6.0 m (367 px) | 1.6 m (26 px) | 49.0 mm |
| hall ceiling | — | 1.4 m (86 px) | — | 1.2 m (16 px) | 49.0 mm |

No motif is clamped to a single texel on any surface, but the hall floor and
ceiling v axes are 16.0 and 13.3 px/m: a 1.2 m stain cell is only 16 texels
there, and the v axis of those two sheets cannot carry marks finer than about
6 cm. The generator reports this (`detail_density`) instead of pretending
otherwise; the `clamped_motifs` list is empty only because the recipes keep
their motifs above one texel on the axes that matter.

**Why the 3-texel block.** At the compositor's `pixel_size 3` the sub-viewport
is 384 x 216 px over a 75° horizontal field, i.e. about `250/d` px per metre at
distance `d`. The canyon wall sheet's 108.8 px/m therefore equals one compositor
pixel at **2.3 m** (hall wall 3.1 m, hall floor lateral axis 15.6 m). A one-texel
mark is sub-compositor-pixel at normal walking distance and is averaged away; a
3-texel block is ~2.8 compositor pixels at 2.5 m and survives.

## 4. Detail statistics

Per sheet, from [`provenance/pixel_sheets.json`](provenance/pixel_sheets.json):

| Surface | detail σ | max abs | band corr | cavity corr | mean luminance | gradient isotropy (hf) | (lf) |
|---|---:|---:|---:|---:|---|---:|---:|
| canyon wall | 0.056 | 0.337 | **0.353** | 0.020 | 0.2114 → 0.2113 | 1.157 → 0.986 | 1.918 → 1.714 |
| canyon floor | 0.038 | 0.239 | 0.327 | 0.032 | 0.2470 → 0.2471 | 0.664 → 0.650 | 0.938 → 0.901 |
| hall wall | 0.036 | 0.253 | **0.323** | 0.058 | 0.4240 → 0.4240 | 1.423 → 1.408 | 1.091 → 1.161 |
| hall floor | 0.028 | 0.224 | 0.104 | 0.060 | 0.3950 → 0.3950 | 1.216 → 1.143 | 1.256 → 1.259 |
| hall ceiling | 0.025 | 0.171 | 0.110 | 0.034 | 0.3943 → 0.3943 | 0.690 → 0.728 | 0.790 → 0.798 |

The band correlation is the evidence that the detail is keyed to real structure
rather than sprayed uniformly: on both walls a third of the local detail energy
tracks the source's luminance-band edges. The mean luminance moves by at most
1.2/255, and the detail field itself is zero-mean before quantisation.

The canyon wall's AO ladder (mean AO per 0.4 m height bin, from the #385 bake's
969 wall-ish vertices) runs 0.052-0.121 at 0.2-1.0 m, 0.070 at 2.2 m, 0.397 at
2.6 m, 0.553 at 4.2 m — i.e. the bake is darkest at the lower wall and open at
the rim, and the detail weight follows it. The per-height detail deciles for the
canyon wall are
`[0.037, 0.032, 0.027, 0.032, 0.047, 0.033, 0.049, 0.039, 0.024, 0.024]`
(bottom to top), which is not monotone: the band mask dominates wherever a strong
strata edge sits, and the canvas has a mid-height band at 1.4-2.6 m.

## 5. Palette stage: the measurement behind the decision

`measure_palette_tradeoff.py` renders each sheet twice with the same detail — once
continuous, once snapped to 24 levels with a 4x4 Bayer dither — and reports the
mean absolute 8-bit difference:

| Surface | snap vs continuous | after 3x3 block | detail vs base | snap : detail |
|---|---:|---:|---:|---:|
| canyon wall | 3.53/255 | 0.85/255 | 1.77/255 | 1.99 |
| canyon floor | 3.62/255 | 0.84/255 | 1.40/255 | 2.58 |
| hall wall | 3.56/255 | 0.84/255 | 2.25/255 | 1.58 |
| hall floor | 3.50/255 | 0.84/255 | 1.35/255 | 2.59 |
| hall ceiling | 3.56/255 | 0.92/255 | 1.70/255 | 2.10 |

The dither is doing its job — the 3x3 block average (what `pixel_size 3` does to
neighbouring texels) leaves 0.84/255 — but on a sheet that the compositor will
quantise anyway it is a second, redundant quantisation that costs twice the
detail change. Earlier renders with the composite snap looked like a screen-door
overlay on the bright hall panels; the final setting applies the palette and
ordered dither to the **detail tones** (6 steps each side, 4x4 Bayer) and leaves
the composite continuous. `SurfaceRecipe.final_levels` keeps the composite snap
available and is exercised by
`test_pixel_detail.py::test_compositor_palette_dither_survives_a_three_pixel_block`
(block-averaged error < 2/255), so a future run can re-enable it.

## 6. Matched captures: identical poses, through the PSX compositor

Nine fixed poses per room at the 1.10 m eye height, the pinned camera and the
project compositor (`pixel_size 3`, `color_levels 24`). The pose list is read
from each room's own spec; each candidate spec copies the base room's
`matched_poses` verbatim, and `capture_comparison.py` refuses to compare if the
manifests differ by one pose or one camera field.

| Scene | Room | Output |
|---|---|---|
| Canyon before | `slot-canyon-loft-v2` | `evidence/…/captures/canyon_before/` (local, ignore rule) |
| Canyon after | `slot-canyon-pixel-v1` | `rooms/slot-canyon-pixel-v1/captures/` (tracked) |
| Hall before | `industrial-hall-loft-v1` | `evidence/…/captures/hall_before/` (local, ignore rule) |
| Hall after | `industrial-hall-pixel-v1` | `rooms/industrial-hall-pixel-v1/captures/` (tracked) |

| Pose (canyon) | mean abs RGB diff | changed px | detail before → after | mean lum | near-black |
|---|---:|---:|---|---:|---:|
| `spawn_up_corridor` | 1.75 | 30.6 % | 23.044 → 23.216 | 54.10 → 54.38 | 2 518 → 3 587 |
| `walk_01_forward` | 1.58 | 30.1 % | 22.804 → 23.039 | 51.97 → 52.10 | 2 162 → 2 959 |
| `west_wall_strata` | 1.49 | 29.4 % | 22.437 → 22.531 | 47.58 → 47.50 | 463 → 839 |
| `open_sky_slot` | 1.63 | 29.6 % | 22.278 → 22.701 | 77.16 → 77.59 | 36 → 40 |
| `bend_exit` | 1.48 | 27.2 % | 22.968 → 23.097 | 62.65 → 62.83 | 807 → 828 |
| `walk_00_entry` | 1.50 | 28.6 % | 22.867 → 22.877 | 50.89 → 50.93 | 4 232 → 4 170 |
| `walk_01_mid` | 1.49 | 28.6 % | 22.737 → 23.017 | 54.57 → 54.58 | 611 → 997 |
| `walk_02_turn` | 1.48 | 27.7 % | 22.480 → 22.653 | 61.00 → 61.15 | 529 → 718 |
| `walk_03_exit` | 1.67 | 30.8 % | 22.930 → 23.085 | 51.67 → 51.90 | 190 → 280 |
| **mean** | **1.56** | ~29 % | **22.727 → 22.913 (+0.8 %)** | — | 11 548 → 14 418 |

| Pose (hall) | mean abs RGB diff | changed px | detail before → after | mean lum | near-black |
|---|---:|---:|---|---:|---:|
| `spawn_up_hall` | 1.75 | 25.7 % | 23.953 → 24.250 | 104.64 → 104.48 | 0 → 0 |
| `walk_01_forward` | 1.85 | 26.6 % | 23.506 → 24.334 | 103.44 → 103.43 | 0 → 0 |
| `east_wall_detail` | 1.91 | 26.3 % | 22.914 → 23.295 | 105.76 → 105.61 | 0 → 0 |
| `roof_and_skylight` | 1.78 | 33.1 % | 23.279 → 23.481 | 97.92 → 97.87 | 0 → 0 |
| `hall_exit` | 1.91 | 27.9 % | 23.966 → 24.357 | 104.22 → 104.50 | 0 → 0 |
| `walk_00_entry` | 1.83 | 26.6 % | 24.078 → 24.502 | 104.83 → 104.52 | 0 → 0 |
| `walk_01_mid` | 1.75 | 26.4 % | 23.985 → 24.289 | 104.66 → 104.43 | 0 → 0 |
| `walk_02_turn` | 2.09 | 29.4 % | 23.865 → 24.289 | 105.88 → 105.81 | 0 → 0 |
| `walk_03_exit` | 2.54 | 36.3 % | 23.547 → 24.122 | 100.23 → 100.93 | 0 → 0 |
| **mean** | **1.93** | ~29 % | **23.677 → 24.102 (+1.8 %)** | — | 0 → 0 |

`detail` is the mean absolute 3x3 Laplacian of the luminance in 8-bit units: a
frame-level high-frequency energy measure. It is dominated by the base texture
and the compositor's own dither, which is why a locally obvious change moves it
by only 1-2 %. The honestly weak number is stated rather than smoothed over: at
this amplitude the layer is a subtle grain in the frame, not a visible redraw.
The first iteration (one-texel marks) moved the same measure by 0.1 %, so the
3-texel authoring grid is what made the layer measurable at all.

The canyon near-black count (max channel < 24) rises 11 548 → 14 418 over 6.7 M
pixels (0.17 % → 0.21 %): the deepest texels of the dark lower band cross the
counting threshold under the negative marks. No sheet texel is pure black (the
wall's darkest channel is 14, the floor's 21), so this is a threshold artefact of
a darker shadow, not the #385 wedge regression.

## 7. Candid: generic or source-faithful?

**Source-faithful grain, not decorative pixel art.** The marks follow the
source's strata (band correlation 0.32-0.35 on the walls), its cavities, and on
the canyon wall the bake's height AO. Nothing is copied from an unrelated texture,
nothing is generated by a model, and no motif is placed on a uniform grid except
the floor expansion joints (a real industrial feature). The look in the captures
is "more weathered rock / dirtier concrete", not "a pixel-art wallpaper".

The cost of that choice is visibility. A source-faithful layer at these
amplitudes changes the frame by 1.6-1.9/255 on average; a stronger layer would
read as generic noise because the source has no high-frequency structure to key
it to. If the operator wants a louder PSX look, the dial is the recipe amplitudes
in `pixel_detail_spec.json` (`tick_amplitude`, `crack_amplitude`,
`stain_amplitude`, `edge_wear_amplitude`), and the report's numbers say what each
step buys: the current amplitude is the largest that kept the sheet's mean
luminance within 1.2/255 and did not visibly brighten or flatten the frame.

Two specific honest complaints a reviewer may have:

* On the bright hall wall the blocky grain can read as a compression artefact at
  close range, because a 3-texel block of a ±3 % change is a visible square.
* On the canyon's dark lower band the marks are hard to see at all: a
  multiplicative mark on a 0.10-luminance texel is worth 0.005, i.e. one 8-bit
  step.

## 8. Does the detail hide the UV stretch?

**No, and the measurement says why.** The #385 stretch is a property of the
source crop stretched over 2.35 m — a low-frequency smear of the strata. The
detail layer is zero-mean and high-frequency; it cannot move a low-frequency
gradient. High-frequency gradient isotropy moves from 1.157 to 0.986 (canyon
wall) and 1.423 to 1.408 (hall wall) because the added grain is isotropic, but
the low-frequency isotropy — the blurred image's own horizontal/vertical gradient
ratio — moves only 1.918 → 1.714 and 1.091 → 1.161. The smeared bands are still
there; if anything the added grain makes them easier to see by contrast.

So the #385 conclusion stands: the wall stretch (2.94x → 1.57x, not removed)
needs a wider source crop or a different source, not a detail layer. Rendering
the detail *over* a stretched base would be exactly the "hide it instead of
fixing it" failure the task warned about.

## 9. Geometry, collision and walkability are unchanged

| Quantity | Canyon | Hall |
|---|---|---|
| Triangles | 2 882 | 2 400 |
| Ring vertices / rings | 25 / 60 | 20 / 60 |
| Stations | byte-identical to the base room (asserted) | same |
| Loft block (`subdivision`, `strata`, `vertex_ao`, `profile`) | identical to the base room | identical |
| Mesh vertex hash | unchanged from `slot-canyon-loft-v2` | unchanged from `industrial-hall-loft-v1` |
| Vertex-AO bake | reissued against the new spec, **vertices byte-identical** to the base bake (asserted) | no bake exists |
| Same mesh as collider | yes | yes |
| Capsule sweep / station walk / forward walk / reset | pass | pass |

The canyon bake was reissued only because its receipt records the spec hash; the
spec differs from `slot-canyon-loft-v2` in `candidate_id` and the added
`pixel_detail` block, and `test_room.gd` proves the vertices are identical to the
base bake's.

## 10. Checks

Run on 2026-12-09.

| Check | Command | Result |
|---|---|---|
| Canyon room test | `godot4 --headless --path godot_walk --script res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/test_room.gd` | `SLOT_CANYON_PIXEL_V1_TESTS_PASSED`, exit 0 |
| Hall room test | `godot4 --headless --path godot_walk --script res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/test_room.gd` | `INDUSTRIAL_HALL_PIXEL_V1_TESTS_PASSED`, exit 0 |
| Sheet determinism | `python …/generate_pixel_sheets.py --check` | 5 `MATCH`, exit 0 |
| Palette measurement | `python …/measure_palette_tradeoff.py --check` | `MATCH`, exit 0 |
| Capture comparison | `python …/capture_comparison.py --check` | `MATCH`, exit 0 |
| Pinned ledger | `python …/generate_pinned_hashes.py --check` | `MATCH`, exit 0 |
| Module tests | `python -m pytest -q scripts/splat_pipeline/tests/test_pixel_detail.py` | **12 passed** |
| Evidence tests | `python -m pytest -q godot_walk/evidence/2026-12-09-pixel-art-detail/scripts` | **11 passed** |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite | `nerfstudio python -m pytest -q scripts/splat_pipeline/tests` | **949 passed** (937 baseline + 12 new) |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0 |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| Ruff | `ruff check` / `ruff format --check` on every new Python file | clean |

The room tests additionally assert the manifest is the #387 receipt, that each
committed PNG is the manifest's output, that the seeds are the declared ones,
that the detail is quantised to six tones per side on a 3-texel block, that the
sheet has no pure black, that the wall's detail follows the source bands, that
the AO ladder is used on the wall and refused on the floor, that the reported
texel densities are the measured ones, and that the stations/loft/bake are the
base room's.

## 11. Pinned identities

The full ledger is [`provenance/pinned_hashes.json`](provenance/pinned_hashes.json)
(21 candidate, 8 base-room, 11 evidence and 5 frozen files). Key SHA-256 values:

| Artifact | SHA-256 |
|---|---|
| `slot-canyon-pixel-v1/geometry_spec.json` | `bc6646ea7a5ed5fd12afc5be88daf3623c370ed5c63f9b07f821a5131d5ec009` |
| `slot-canyon-pixel-v1/ao_bake.json` | `b474eb3a4c4dc58365e7fb23f6112e66eb5558cd8deea3d59b311696b8717a09` |
| `slot-canyon-pixel-v1/textures/wall_section_sheet.png` | `e13f6ea45c0597f4f2210d16bfadbeed48cff22f8e470e897a8bfe9c6afbcb99` |
| `slot-canyon-pixel-v1/textures/floor_sheet.png` | `f284faad76091c9c8efc3e9558ddcd9fc93634b62d4badfabc7d1f5c0743d25e` |
| `slot-canyon-pixel-v1/textures/pixel_detail_manifest.json` | `ee3699cb01dff9aad922445464c5a603e08106c903227c3c8d51b83e86982d70` |
| `industrial-hall-pixel-v1/geometry_spec.json` | `19c9fa3847c340eb558752e602ca8e41150ba28d719c25e6da7b34442156b7ba` |
| `industrial-hall-pixel-v1/textures/wall_section_sheet.png` | `a91e750ca9b3d05bf68456e34f433f0d102e151c4368a8fe06a99183271604cc` |
| `industrial-hall-pixel-v1/textures/floor_sheet.png` | `e2d6901118072d9f62d62cf72b5dbf167ded40df19ccb1b4bc41c2054ad66964` |
| `industrial-hall-pixel-v1/textures/ceiling_sheet.png` | `bc1f88ba281bc831450617471b3b12e43a03286be087f7aa92146ee769107a9a` |
| `industrial-hall-pixel-v1/textures/pixel_detail_manifest.json` | `4e94b7544e7d541c0a9f1a92b6f477ff73ff830c1980c7ea305bec9dbc4802f2` |
| `scripts/splat_pipeline/pixel_detail.py` | `0c7e86fdcf3c7735bd569f5e234342f0c95c329e273bd87d62f70c18c1df6194` |
| `pixel_detail_spec.json` | `eebcc8d8233cf412adb0b550cbe96148252ad20ae0d4d1774b6c08d525d14a26` |
| frozen `catalog.json` | `fffa4e49157e0364986aa5…` |
| frozen `scripts/player.gd` | `67746b987e8db645…` |
| frozen `project.godot` | `a84e5567df657859…` |
| frozen `scenes/player.tscn` | `2fc7064e58713029…` |
| frozen `MATERIAL_LANGUAGE.md` | `0e479479da8069ec…` |

## 12. Limitations

* The layer is synthetic: no source frame, no model, no new photograph. It
  cannot add detail that was never in the source; it only redistributes tone.
* The frame-level effect is small (1.6-1.9/255 mean, +0.8/+1.8 % high-frequency
  energy). The captures are pose-reproducible, not bit-reproducible: the PSX
  ordered dither differs on about 1 % of pixels between runs.
* The detail is authored on a 3-texel grid, so it is blocky by construction; on
  the bright hall wall that can read as a compression artefact at close range.
* The hall floor and ceiling sheets are 16.0 and 13.3 px/m on their v axis, so
  fine lateral detail cannot exist there at all; the layer is strongly
  anisotropic on those two surfaces by necessity.
* The canyon AO ladder is a per-height mean of 969 wall vertices; its bins vary
  from 0.05 to 0.98 and are therefore smoothed by linear interpolation, which is
  a coarse (0.4 m) occlusion model, not a per-texel bake.
* The recipes are hand-tuned to these two sources. A third source would need its
  own recipe; the spec-validation test would refuse a silently drifted recipe.
* The shared capture guard blocked (unrelated qemu VMs plus another OpenCode
  worker); the operator direction for this task permits renders on the GPU at
  `DISPLAY=:1`, and the four renders ran directly. This is a guard block, not a
  clean guard receipt.
* Agents cannot judge appearance. The numbers, the pose-identical comparison and
  the before/after captures are not approval.

## 13. #386 (third arm) — not available

The task asks for a comparison against the #386 recovery methods (Lanczos,
super-resolution, inpainting). #386 is still open with a plan and an asset
authorization comment and **no results**, so the third arm is skipped. When #386
lands, the comparison is mechanical: take the same source crop, produce a
recovered sheet at the same texel density, and run the same
`capture_comparison.py` against the same nine poses per room; the numbers to
compare are in sections 5 and 6 (mean absolute sheet difference, block-averaged
residual, frame-level high-frequency energy, near-black count).

## 14. Reproduce and walk

```bash
cd /mnt/sharedOs/backrooms-workspace

# Operator walk (GPU; DISPLAY=:1 if needed)
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn
godot4 --path godot_walk res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/room.tscn

# Spec, sheets and their deterministic check
python3 godot_walk/evidence/2026-12-09-pixel-art-detail/scripts/generate_pixel_sheets.py --emit-spec
python3 godot_walk/evidence/2026-12-09-pixel-art-detail/scripts/generate_pixel_sheets.py
python3 godot_walk/evidence/2026-12-09-pixel-art-detail/scripts/generate_pixel_sheets.py --check

# Palette trade-off, pinned ledger
python3 godot_walk/evidence/2026-12-09-pixel-art-detail/scripts/measure_palette_tradeoff.py
python3 godot_walk/evidence/2026-12-09-pixel-art-detail/scripts/generate_pinned_hashes.py

# Room mechanical tests
godot4 --headless --path godot_walk --script \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/test_room.gd
godot4 --headless --path godot_walk --script \
  res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/test_room.gd

# Matched renders, then the comparison
python3 godot_walk/evidence/2026-12-09-pixel-art-detail/scripts/render_before_after.py
python3 godot_walk/evidence/2026-12-09-pixel-art-detail/scripts/capture_comparison.py

# Tests and the required suites
python3 -m pytest -q scripts/splat_pipeline/tests/test_pixel_detail.py
python3 -m pytest -q godot_walk/evidence/2026-12-09-pixel-art-detail/scripts
python3 -m pytest -q godot_walk/scripts
/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Exact capture launch commands (also in `provenance/render_runs.json`):

```bash
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-09-pixel-art-detail/fixture/pixel_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/geometry_spec.json \
  --out=res://evidence/2026-12-09-pixel-art-detail/captures/canyon_before

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-09-pixel-art-detail/fixture/pixel_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/geometry_spec.json \
  --out=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/captures

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-09-pixel-art-detail/fixture/pixel_capture.gd -- \
  --scene=res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/room.tscn \
  --spec=res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/geometry_spec.json \
  --out=res://evidence/2026-12-09-pixel-art-detail/captures/hall_before

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-09-pixel-art-detail/fixture/pixel_capture.gd -- \
  --scene=res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/room.tscn \
  --spec=res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/geometry_spec.json \
  --out=res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/captures
```

## 15. Files

| File | Purpose |
|---|---|
| `scripts/splat_pipeline/pixel_detail.py` | The generator: recipes, integer-hash noise, structure masks, motifs, palette stage, receipts |
| `scripts/splat_pipeline/tests/test_pixel_detail.py` | 12 tests: determinism, structure keying, palette, spec drift |
| `evidence/2026-12-09-pixel-art-detail/pixel_detail_spec.json` | Per-material recipe spec |
| `evidence/…/scripts/generate_pixel_sheets.py` | Applies the spec to the base sheets, writes the new sheets and manifests, `--check` |
| `evidence/…/scripts/measure_palette_tradeoff.py` | The palette decision's numbers |
| `evidence/…/scripts/render_before_after.py` | Four matched renders with the guard block recorded |
| `evidence/…/fixture/pixel_capture.gd` | Matched-capture harness for both spec dialects |
| `evidence/…/scripts/capture_comparison.py` | Pose match, image difference, detail energy, near-black |
| `evidence/…/scripts/generate_pinned_hashes.py` | Candidate / base / evidence / frozen ledger |
| `evidence/…/scripts/test_pixel_detail_evidence.py` | 11 tests over the committed artifacts |
| `evidence/…/provenance/pixel_sheets.json` | Per-sheet seeds, densities, masks, AO ladder, statistics |
| `evidence/…/provenance/palette_tradeoff.json` | Snap-vs-continuous measurement |
| `evidence/…/provenance/render_runs.json` | Render commands, guard block, GPU snapshots |
| `evidence/…/provenance/capture_comparison.json` | Pose-identical before/after numbers |
| `evidence/…/provenance/pinned_hashes.json` | The 45-file ledger |
| `rooms/slot-canyon-pixel-v1/**` | New canyon candidate: spec, bake, room, mesh, shader, new sheets, manifest, 9 captures |
| `rooms/industrial-hall-pixel-v1/**` | New hall candidate: spec, room, mesh, new sheets, manifest, 9 captures |
