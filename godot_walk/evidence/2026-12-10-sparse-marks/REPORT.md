# #393 — Sparse connected strata/pore marks vs base swatch vs #387 grain

Date: 2026-12-10. Attempt 1/20. **EXPERIMENT ON A BRANCH ONLY.** Non-commercial
research only.

Branch: `exp/pixel-sparse-marks`, cut from `main` at `818eff0`. Nothing here is
merged to `main`, pushed, registered, calibrated, admitted to the catalog or
closed. `registration_accepted=false`, `scale_calibrated=false` and
`operator_approved=false` everywhere. No library room, catalog entry, frozen file
or #387 artifact was edited; the #385 base room and the #387 grain room are
byte-unchanged. The operator decides whether any of this merges.

Read first for this run: `docs/research/issue-389-psx-pixel-art-techniques.md`
(the recommended smallest experiment), `godot_walk/evidence/2026-12-09-pixel-art-detail/REPORT.md`
(#387) and `godot_walk/evidence/2026-12-10-resolution-ladder/REPORT.md` (#386).

## Verdict

**Sparse connected strata clusters are a different look from #387's grain, and
the comparison measures exactly what the research predicted: fewer changed
pixels, stronger marks, better band alignment, and a real near-black cost.**

At #387's mean absolute sheet change (1.744 vs 1.749 of 255) the sparse arm
changes **10.8 %** of the frame where #387's grain changes **28.4 %**; the marks
are individually far stronger, so the same energy arrives in fewer, larger
places. In the frames the sparse arm is the *less* contrasty arm on the wall
crop (1.40 vs 1.60/255) even though its sheet budget is equal, which is the
expected signature of sparse strong marks instead of distributed weak grain.

Three measured findings, each of which the operator should weigh:

1. **The band alignment is real and measurable.** The marks cover 6.05 % of the
   wall sheet and the mean band-mask value under them is **0.705 against a sheet
   mean of 0.299 — a 2.35x enrichment** (the #387 grain covered 48 % of the
   sheet at 0.353 band correlation). Marks also push the sheet's gradient
   isotropy from 1.157 to 0.874, i.e. they add *horizontal* band structure; #387
   moved it to 0.986.
2. **At the matched budget the marks are near-black lenses.** 11 377 of
   1 179 648 wall-sheet texels (0.96 %) fall below the near-black threshold
   (max channel < 24) against 324 for #387 and 299 for the base. In the three
   captured frames that is 32 870 near-black pixels (1.47 %) against 2 678
   (0.12 %) for #387. The lower dark band is where the cost lands: a 0.85
   multiplicative dark mark on a 0.10-luminance texel hits the 14/255 headroom
   floor and goes flat. This is the "lost shadow detail" risk the task named,
   and it is the main reason not to merge arm C as-is.
3. **Half the budget fixes most of the cost.** The same marks at half of #387's
   change (0.873/255, amplitude 0.415) drop the near-black count to 425 sheet
   texels and 8 541 frame pixels (0.38 %), and still change 10.7 % of the frame
   with the same 2.35x band enrichment. If the operator likes the sparse read at
   all, `sparse-marks-half-v1` is the arm to walk; the full arm is the contrast
   ceiling.

The optional toggles are measured separately: a **16-entry per-surface palette**
is a large, independent change (5.69/255 against arm C, 70.7 % of pixels) that
removes the near-black entirely (darkest channel 26) but flattens the sheet; the
**RGB555 framebuffer approximation** is a 1.96/255 change concentrated in the
dither and does not fix the near-black (34 501 → 32 870). The **vertex-light
weight** toggle was *not* tested: it needs a material/shader variant, not a sheet
variant, and `room.gd`'s `StandardMaterial3D` with `vertex_color_use_as_albedo`
does not expose a weight. That is a separate experiment (see Limitations).

The honest answer to "does C read as strata rather than compression grain": the
numbers say the placement follows source bands much more strongly than #387 and
the shape is a lens, not a free speckle field. Whether that reads better at
walking distance is an appearance judgement the numbers cannot make. The
contact sheets are the evidence for that decision.

## 1. What was built

| Piece | Path | Role |
|---|---|---|
| Generator | `scripts/splat_pipeline/sparse_marks.py` | seeded sparse placement, connected strokes, tones, ordered ramp, budget matcher, palette and RGB555 toggles, receipts |
| Spec | `godot_walk/evidence/2026-12-10-sparse-marks/sparse_marks_spec.json` | the fixed config and the compositor settings, validated against the built-in registry |
| Sheet driver | `evidence/…/scripts/generate_sparse_sheets.py` | writes the four NEW sheets (C, C-half, C+palette16, C+rgb555), `--check` |
| Room builder | `evidence/…/scripts/build_candidate_rooms.py` | four NEW candidate rooms copied from `slot-canyon-loft-v2`, `--check` |
| Capture harness | `evidence/…/fixture/sparse_capture.gd` | three-pose matched capture (`--poses=`), same camera from `player.tscn` |
| Renderer | `evidence/…/scripts/render_captures.py` | guard receipt, seven runs, exact commands |
| Comparison | `evidence/…/scripts/capture_comparison.py` | pose-identical diffs, wall crop, detail energy, near-black, contact sheets |
| Pinned ledger | `evidence/…/scripts/generate_pinned_hashes.py` | candidate rooms, base rooms, evidence, generator, frozen |
| Module tests | `scripts/splat_pipeline/tests/test_sparse_marks.py` | 15 tests |
| Evidence tests | `evidence/…/scripts/test_sparse_marks_evidence.py` | 24 tests over the committed artifacts |

### The algorithm

The masks are #387's, reused unchanged (`pixel_detail._structure_masks`): the
luminance-band gradient and its sign from the blurred row profile, the cavity
mask (9×9 blur minus luminance), the height weight and the #385 bake's per-height
AO ladder. Marks are authored on the compositor's own 3-texel grid.

1. **Sparse centres.** Every cell is visited in a deterministic hash order.
   A cell is eligible when `band >= 0.60 AND weight > 0.15` (or
   `cavity >= 0.70` for a cavity mark) and a second hash falls below the centre
   chance. Accepted centres block a radius-11-cell disc (a greedy Poisson-disk
   rule, periodic in u) so the marks cannot clump.
2. **Connected strokes.** From each centre a stroke runs 8–20 cells along u
   with a seeded ±1 v step, but only when the neighbouring row is also a strong
   band row; the corner cell is filled so the stroke is four-connected. One
   authoring cell is 3 sheet texels; 55 % of the strokes add a second row for a
   lens shape (mean thickness 1.59 cells). Two or three discrete tone levels are
   chosen per stroke from the band sign, with a rare chisel highlight on the
   other side; a few isolated glints are reserved.
3. **Ordered ramp.** The whole field is ordered-dithered (4×4 Bayer) into
   `2*6+1` tones, exactly #387's six-steps-per-side detail ramp. The composite
   stays continuous; the project compositor is the single 24-level pass.
4. **Budget match.** The amplitude is scaled by fixed point until the composited
   sheet's mean absolute RGB change equals #387's (measured 1.749/255). Arm C
   lands at 1.744/255 (99.7 %).
5. **Headroom.** `min_channel = 14/255`, the #385 wall's own darkest channel, so
   no marked texel goes darker than the base already did; the darkest C texel is
   exactly 14.

Config (full arm): seed 393, band 0.60, cavity 0.70, min distance 11 cells,
length 8–20 cells, thickness 1 + 55 % thick, amplitude 0.853, 6 detail levels,
3-texel block, tint (1.00, 0.90, 0.74).

## 2. Mark size at the compositor

| Quantity | Value |
|---|---:|
| Wall sheet | 2304 × 512 over 21.18 × 4.8 m = 108.8 × 106.7 px/m |
| Authoring grid | 36.26 × 35.56 cells/m (28 mm cells) |
| Stroke length | 0.221–0.552 m (22–55 compositor px at 2.5 m) |
| Stroke thickness | 0.028 m per cell (2.8 compositor px at 2.5 m); mean 1.59 cells |
| Minimum centre spacing | 0.303 m |
| Cluster count | 500 (411 band, 89 cavity) |
| Sheet coverage | 6.05 % (7 942 of 131 328 authoring cells) |

The research note's trial minimum was 2–3 sheet texels (one 3-texel cell). One
cell is what the strokes are authored at; pure one-cell strokes were **rejected**
because the budget then needs an amplitude above 1.0 (measured 1.39 at 4.1 %
coverage), which clips every mark to the floor. The shipped arm adds a second
row on 55 % of strokes to stay under clipping at the matched budget. That is a
measured design finding, not a preference.

## 3. Sheet-level comparison

From [`provenance/sparse_sheets.json`](provenance/sparse_sheets.json).

| Sheet | Mean abs RGB vs base | Near-black texels | Darkest ch. | Amplitude |
|---|---:|---:|---:|---:|
| A base #385 | — | 299 | 15 | — |
| B #387 grain | 1.749 | 324 | 14 | — |
| **C sparse (matched)** | **1.744** | **11 377** | **14** | **0.853** |
| C-half (half budget) | 0.873 | 425 | 14 | 0.415 |
| C + palette16 | 8.348 (from base) | 0 | 26 | — |
| C + rgb555 | 4.206 (from base) | 11 816 | 12 | — |

Structure statistics of arm C:

| Statistic | C |
|---|---:|
| detail σ | 0.1538 |
| detail max | 0.8526 |
| detail mean | +0.0081 |
| covered band mean (sheet mean) | 0.705 (0.299) |
| covered cavity mean (sheet mean) | 0.242 (0.219) |
| band correlation over the sheet | 0.304 |
| mean luminance | 0.2114 → 0.2130 |
| gradient isotropy (hf) | 1.157 → 0.874 |
| low-frequency isotropy | 1.918 → 1.421 |
| per-height detail deciles (bottom→top) | 0.050, 0.042, 0.005, 0.034, 0.058, 0.037, 0.062, 0.052, 0.004, 0.007 |

Two of the ten height deciles are essentially empty: the bands are only marked
where the source gradient survives #385's crop. That is intended ("band-aligned"),
but it means sparse marks cannot be a uniform surface treatment; some heights get
nothing. The cavity enrichment is small (1.11x), so the cavity marks are a
minority accent, not a second pattern.

## 4. Matched captures — identical poses, through the PSX compositor

Seven runs at `pixel_size 3`, `color_levels 24`, 1152 × 648, 1.10 m eye height,
three poses from #389 (`west_wall_strata`, `walk_01_mid`, `bend_exit`). Every
candidate spec copies the base room's `matched_poses` verbatim and the harness
refuses to compare if a pose or camera field differs. Arm B's *floor* sheet is
held inside arm C, so `c_vs_b` isolates the wall.

| Pair | Mean abs RGB | Wall crop | Changed px | Frame detail | Near-black |
|---|---:|---:|---:|---|---:|
| B vs A | 1.490 | 1.597 | 28.4 % | 22.876 → 22.717 (0.993) | 2 678 → 1 880 |
| **C vs A** | **1.558** | **1.399** | **10.8 %** | 23.032 → 22.717 (0.986) | 32 870 → 1 880 |
| C vs B | 2.355 | 2.488 | 26.7 % | 23.032 → 22.876 (0.993) | 32 870 → 2 678 |
| C-half vs A | 0.934 | 0.811 | 10.7 % | 22.888 → 22.717 (0.993) | 8 541 → 1 880 |
| C-half vs C | 0.705 | 0.681 | 6.1 % | 22.888 → 23.032 (1.006) | 8 541 → 32 870 |
| C+palette16 vs C | 5.690 | 6.571 | 70.7 % | 22.684 → 23.032 (1.015) | 0 → 32 870 |
| C+rgb555 vs C | 1.961 | 2.200 | 41.4 % | 23.783 → 23.032 (0.968) | 34 501 → 32 870 |
| C repeat vs C | 0.079 | 0.089 | 1.3 % | 23.055 → 23.032 (0.999) | 32 844 → 32 870 |

Per-pose `C vs A`:

| Pose | Mean abs RGB | Wall crop | Changed px | Near-black |
|---|---:|---:|---:|---:|
| `west_wall_strata` | 1.587 | 0.915 | 8.8 % | 11 596 → 471 |
| `walk_01_mid` | 1.503 | 1.759 | 12.0 % | 11 408 → 621 |
| `bend_exit` | 1.585 | 1.523 | 11.8 % | 9 866 → 788 |

`detail` is the mean absolute 3×3 Laplacian of luminance in 8-bit units. It falls
by ~1.4 % because the near-black flattening removes local contrast; #387's grain
fell by 0.7 %. A frame-level Laplacian is dominated by the compositor's own
dither and the geometry edges, so it is a weak discriminator here — the
changed-pixel fraction and the near-black count are the useful frame numbers.

Contact sheets (A|B|C, C|palette|rgb555, C|C-half) and the four authored
sheets are committed in [`crops/`](crops/) and [`sheets/`](sheets/). The raw
capture PNGs follow the repository's evidence policy
(`godot_walk/evidence/**/captures/` is ignored) and stay local; every capture
and manifest hash is committed in
[`provenance/capture_comparison.json`](provenance/capture_comparison.json)
(`capture_files`), and the launch commands are reproducible on the branch.

## 5. Optional toggles

| Toggle | What it does | Measured | Verdict |
|---|---|---|---|
| Per-surface palette, 16 entries | deterministic median-cut palette over the C composite, 4×4 Bayer perturbation, nearest entry | 16 distinct output colours; 5.69/255 against C; near-black 0; darkest 26 | A real second quantisation, but it flattens the sandstone: not a free improvement |
| RGB555 framebuffer | `floor((v + PS1 signed dither)/8)*8+4` per channel, pattern anchored to the 3-texel grid | 32 levels/channel; 1.96/255 against C; 41 % of pixels change; near-black stays | Sheet-space approximation only; it changes the dither, not the mark readability |
| Vertex-light weight | `mix(white, vertex_colour, w)` in a material | **not tested** | Needs a material/shader variant; `StandardMaterial3D` with `vertex_color_use_as_albedo` has no weight. Separate experiment |

Neither sheet toggle changes the geometry, the UVs or the vertex bake.

## 6. Determinism

* **Sheet bytes.** Every random value is `pixel_detail`'s SplitMix64 hash of
  `(seed, layer, x, y)`; there is no RNG stream and no transcendental call on the
  numeric path. `generate_sparse_sheets.py --check` reproduces all four PNGs
  byte-for-byte; `test_same_seed_same_bytes` asserts it and that seed 394
  differs.
* **Repeated render.** The same room and seed rendered twice differs by
  **0.079/255 mean, 1.3 % of pixels** — the PSX ordered dither, not the sheet.
  This is the noise floor for every frame number above; differences under
  ~0.1/255 are not meaningful.
* **Room copies.** `build_candidate_rooms.py --check` reproduces all four rooms'
  bytes; the bake vertices are byte-identical to the #385 bake (asserted).
* Receipts are written with `sort_keys=True`; `--check` compares parsed JSON for
  the comparison and bytes elsewhere.

## 7. Geometry, collision and walkability

| Quantity | Result |
|---|---|
| Triangles | 2 882 (base room's) |
| Stations / profile / loft block | byte-identical to `slot-canyon-loft-v2` (spec fields asserted) |
| Mesh vertex hash | unchanged from the base room |
| Vertex-AO bake | vertices, `geometry_sha256` and stats byte-identical; only `geometry_spec_sha256` reissued |
| Same mesh as collider | yes |
| Room mechanical test | passes for all four rooms |

Pass strings:

```
SLOT_CANYON_SPARSE_MARKS_V1_TESTS_PASSED
SLOT_CANYON_SPARSE_MARKS_HALF_V1_TESTS_PASSED
SLOT_CANYON_SPARSE_PALETTE_V1_TESTS_PASSED
SLOT_CANYON_SPARSE_RGB555_V1_TESTS_PASSED
```

## 8. Checks

Run on 2026-12-10 (branch `exp/pixel-sparse-marks`).

| Check | Command | Result |
|---|---|---|
| Sheet determinism | `python3 …/generate_sparse_sheets.py --check` | 4 `MATCH` |
| Room rebuild | `python3 …/build_candidate_rooms.py --check` | `MATCH 4 candidate rooms` |
| Comparison receipt | `python3 …/capture_comparison.py --check` | `MATCH` |
| Pinned ledger | `python3 …/generate_pinned_hashes.py --check` | `MATCH` |
| Module tests | `nerfstudio python -m pytest -q scripts/splat_pipeline/tests/test_sparse_marks.py` | **15 passed** |
| Evidence tests | `python3 -m pytest -q godot_walk/evidence/2026-12-10-sparse-marks/scripts` | **24 passed** |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite | `nerfstudio python -m pytest -q scripts/splat_pipeline/tests` | **964 passed** (949 baseline + 15 new) |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0 |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| Room tests | four `godot4 --headless --script …/test_room.gd` | all pass |
| Ruff | `ruff check` / `ruff format --check` on every new Python file | clean |

## 9. Pinned identities

Full ledger: [`provenance/pinned_hashes.json`](provenance/pinned_hashes.json)
(4 candidate rooms, 18 base-room files, all evidence artifacts, the generator
and its tests, 5 frozen files).

| Artifact | SHA-256 |
|---|---|
| base `slot-canyon-loft-v2/textures/wall_section_sheet.png` | `0eecf139385f29f1c4a5691d4dc63d0bcf443f026e626a23b5d6b1bca6942acb` |
| grain `slot-canyon-pixel-v1/textures/wall_section_sheet.png` | `e13f6ea45c0597f4f2210d16bfadbeed48cff22f8e470e897a8bfe9c6afbcb99` |
| C `sheets/wall_section_sheet.png` | `180eb9cd9909bb6f15049934e9ddb8e25ebb269bcbefc2bc13497b0487d6f837` |
| C-half `sheets/wall_section_sheet_half.png` | `ec5a1e61477e5cba2b519a65f7d71617f056a7d3d3819ff302c1643019d4e009` |
| C+palette16 `sheets/wall_section_sheet_palette16.png` | `dd348983b4043f332a8da1da815dd4455353b5711b35adcdf17e48cca5e1d892` |
| C+rgb555 `sheets/wall_section_sheet_rgb555.png` | `88260d371891719044b6e3bfd630b3beca2e73f4cc87de30e3e1fcf9f1f56087` |
| `sparse_marks_spec.json` | `6c104772948dbd7c313924ed0394e3011d7ca84351fe7e794fbb8f4af236d8c9` |
| `scripts/splat_pipeline/sparse_marks.py` | `7b27f62b02636683c93999cffe17f808b64f3706df17452c08cd6d5c72b492f1` |
| `provenance/sparse_sheets.json` | `d05f0fab5fcdfc267747ab8245a1a89e04174114f24d51d2255999adcdd9edfc` |
| `provenance/capture_comparison.json` | `46fefb3441f44c472bab47aebf3de68dd15fd4564eb41d307d8f119b488f1fcf` |
| frozen `catalog.json` | `fffa4e49157e0364986aa5…` |
| frozen `scripts/player.gd` | `67746b987e8db645…` |
| frozen `project.godot` | `a84e5567df657859…` |
| frozen `scenes/player.tscn` | `2fc7064e58713029…` |
| frozen `MATERIAL_LANGUAGE.md` | `0e479479da8069ec…` |

## 10. Candid: what this does and does not show

* **It is source-keyed.** The marks sit on the source's own band rows (2.35x
  band enrichment) and use only the base sheet, the bake and a seed. Nothing is
  copied from another texture and no model ran.
* **It is not a recovery.** Like #387, the layer is invented high-frequency
  energy; #386's explained-fraction result (1.9 % at the 204 px rung) applies.
  Do not present these marks as recovered rock detail.
* **The full-budget arm is harsh.** 0.96 % of wall-sheet texels and 1.47 % of
  frame pixels go near-black. On the dark lower band the marks stop being tone
  and become flat floor-coloured patches. That is the cost of matching #387's
  energy with 6 % coverage instead of 48 %. If the sparse read is wanted, walk
  `sparse-marks-half-v1`.
* **The frame Laplacian does not prove much.** It falls slightly for both B and
  C; the compositor and geometry dominate it. Judge appearance from the contact
  sheets and a walk, not from that number.
* **Two height deciles are unmarked.** The band threshold is deliberately high,
  so sparse marks are not uniform. If the operator wants coverage everywhere,
  lower the threshold — at the cost of band alignment.
* **The palette toggle is not a free win.** 16 entries cost 5.69/255 against C
  and flatten the mid-tones; its only clear benefit is removing the near-black.
* **Vertex-light weight is untested.** It needs a material variant; the canyon
  bake is already multiplied into albedo, so a weight would also change the
  existing shading, not just the marks.
* **Capture noise floor.** 0.079/255 between identical runs. All frame numbers
  above are one render each.
* **Agents cannot judge appearance.** The numbers, contact sheets and
  pose-identical captures are evidence, not approval.

## 11. Reproduce and walk

The branch must be checked out; these rooms and evidence do not exist on `main`.

```bash
cd /mnt/sharedOs/backrooms-workspace
git switch exp/pixel-sparse-marks

# Sheets and rooms
python3 godot_walk/evidence/2026-12-10-sparse-marks/scripts/generate_sparse_sheets.py --check
python3 godot_walk/evidence/2026-12-10-sparse-marks/scripts/build_candidate_rooms.py --check

# Renders (GPU; DISPLAY :1 if needed) and the comparison
python3 godot_walk/evidence/2026-12-10-sparse-marks/scripts/render_captures.py
python3 godot_walk/evidence/2026-12-10-sparse-marks/scripts/capture_comparison.py

# Operator walk
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-marks-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-marks-half-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-palette-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-rgb555-v1/room.tscn

# Tests and version checks
python3 -m pytest -q godot_walk/evidence/2026-12-10-sparse-marks/scripts
python3 -m pytest -q godot_walk/scripts
/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Exact capture launch commands (also in
[`provenance/render_runs.json`](provenance/render_runs.json)):

```bash
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-sparse-marks/fixture/sparse_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/geometry_spec.json \
  --out=res://evidence/2026-12-10-sparse-marks/captures/arm_a_base \
  --poses=west_wall_strata,walk_01_mid,bend_exit \
  --tag=A base #385 swatch

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-sparse-marks/fixture/sparse_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/geometry_spec.json \
  --out=res://evidence/2026-12-10-sparse-marks/captures/arm_b_grain \
  --poses=west_wall_strata,walk_01_mid,bend_exit \
  --tag=B #387 grain

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-sparse-marks/fixture/sparse_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-marks-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-marks-v1/geometry_spec.json \
  --out=res://evidence/2026-12-10-sparse-marks/captures/arm_c_sparse \
  --poses=west_wall_strata,walk_01_mid,bend_exit \
  --tag=C sparse connected strata clusters

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-sparse-marks/fixture/sparse_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-marks-half-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-marks-half-v1/geometry_spec.json \
  --out=res://evidence/2026-12-10-sparse-marks/captures/arm_c_half \
  --poses=west_wall_strata,walk_01_mid,bend_exit \
  --tag=C-half sparse marks at half the budget

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-sparse-marks/fixture/sparse_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-palette-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-palette-v1/geometry_spec.json \
  --out=res://evidence/2026-12-10-sparse-marks/captures/arm_c_palette16 \
  --poses=west_wall_strata,walk_01_mid,bend_exit \
  --tag=C + 16-entry per-surface palette

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-sparse-marks/fixture/sparse_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-rgb555-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-sparse-rgb555-v1/geometry_spec.json \
  --out=res://evidence/2026-12-10-sparse-marks/captures/arm_c_rgb555 \
  --poses=west_wall_strata,walk_01_mid,bend_exit \
  --tag=C + RGB555 framebuffer approximation
```

## 12. Limitations

* Synthetic detail only: no source frame, no model, no new photograph. It cannot
  add detail that was never in the source.
* The full-budget arm costs near-black headroom on the lower band (section 10);
  the half-budget arm is the gentler dial.
* Two of ten height deciles are unmarked because the band threshold is high.
* The RGB555 and palette toggles are sheet-space approximations. The real PS1
  dither is per output pixel and per primitive; the project compositor still
  applies its own 24-level pass afterwards.
* The vertex-light weight toggle was not tested (needs a material variant).
* Captures are pose-reproducible, not bit-reproducible (0.079/255). The raw
  capture PNGs stay local under the evidence ignore rule; the committed
  contact sheets, sheet files and capture hash list are the reviewable set.
* Agents cannot judge appearance; the operator decides.

## 13. Files

| File | Purpose |
|---|---|
| `scripts/splat_pipeline/sparse_marks.py` | generator: placement, strokes, tones, ramp, budget matcher, toggles |
| `scripts/splat_pipeline/tests/test_sparse_marks.py` | 15 module tests |
| `sparse_marks_spec.json` | fixed config and compositor settings |
| `scripts/generate_sparse_sheets.py` | four sheets + receipt, `--check` |
| `scripts/build_candidate_rooms.py` | four candidate rooms, `--check` |
| `fixture/sparse_capture.gd` | three-pose matched capture harness |
| `scripts/render_captures.py` | guard receipt, seven runs, exact commands |
| `scripts/capture_comparison.py` | pose-identical diffs, contact sheets |
| `scripts/generate_pinned_hashes.py` | the ledger |
| `scripts/test_sparse_marks_evidence.py` | 24 evidence tests |
| `sheets/*.png` | C, C-half, C+palette16, C+rgb555 (tracked authored sheets) |
| `captures/arm_*/` | seven captures of three poses (local; hashes in the comparison receipt) |
| `crops/contact_*.jpg` | A\|B\|C, C\|palette\|rgb555 and C\|C-half strips |
| `provenance/sparse_sheets.json` | budget, config, density, stats, cluster list |
| `provenance/candidate_rooms.json` | room ids and file hashes |
| `provenance/render_runs.json` | guard, GPU snapshots, exact commands |
| `provenance/capture_comparison.json` | per-pose and per-pair frame numbers |
| `provenance/pinned_hashes.json` | the complete ledger |
| `rooms/slot-canyon-sparse-marks-v1/**` | arm C candidate |
| `rooms/slot-canyon-sparse-marks-half-v1/**` | half-budget sensitivity arm |
| `rooms/slot-canyon-sparse-palette-v1/**` | C + palette16 toggle |
| `rooms/slot-canyon-sparse-rgb555-v1/**` | C + RGB555 toggle |
