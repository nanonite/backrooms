# Metadata acceptance: wooden-verdure-hall v2

Date: 2026-11-27 (chainlink task 313, attempt 1)
Operator authorization: #313 comment 742 (automate classification, accept metadata)
Supporting direction: #169 comment "human 2026-11-27" (automate poetics with documented
evidence), scene approval #313 comment 733.

This page records the metadata acceptance performed under the sanctioned
`accept-module-metadata` workflow. It does not claim registration, metric scale,
audio, jumping or source-video connectivity.

## 1. Accepted values

| Field | Value | Why |
|---|---|---|
| `form_role` | `figure` | Operator-approved (comment 742). The room is one bounded, individually authored landmark, not repeated ground. |
| `rarity_tier` | `2` | Operator-approved (comment 742); same tier as the other source-video figures (`chevron-cross`, `industrial-hall`, `debris-rock`). |
| `apollonian` | `0.75` | High order: 14x18 m box footprint, convexity 1.0, D2 symmetry, 252 m2, repeated horizontal plank courses, regular window cadence, ribbed slat ceiling. |
| `dionysian` | `0.25` | Low-to-moderate disorder: no debris, occlusion or unresolved openings, but the ceiling planks run diagonally off the wall grid, the visible window pair is offset from the room centre, the two chairs are not mirror-symmetric, and the planks carry irregular stains. |
| `style_tags` | `ceiling_slats`, `red_carpet`, `sash_windows`, `synthetic_verdure`, `wood_panelled_walls`, `wooden_chairs` | Each tag names a feature directly visible in `frame_3357` and/or `frame_2974`; see section 2. |
| `surface_salience` | "A red-carpeted wooden hall under a dark slatted ceiling; two six-pane sash windows glow with a flat synthetic green hillside." | First read of the seed frame: red floor and the bright windows dominate; plank walls and dark ceiling frame them. |
| `unique_details` | 4 frame-cited entries | Section 2. All citations are direct-source frames, never panoramas or renders. |

The two scores are separate axes, per `docs/GENERATIVE_MAP_METADATA_PROPOSAL.md`
§3.1; they are not opposites and are not summed.

## 2. Direct-source evidence

| Frame | SHA-256 | What it shows |
|---|---|---|
| `frames/issue171-16s-a/frame_3357.png` | `b1846b7a…e96b2b8` | Interior: two white six-pane sash windows in the far plank wall, green hills through the lower lights, two empty wooden chairs at the right, dark diagonal ceiling planks, deep red carpet. This is the operator-selected seed frame for the source. |
| `frames/issue171-16s-a/frame_2974.png` | `219c9171…af5a83f` | Interior corner: the same six-pane sash window repeats on an adjacent wall, so two walls carry windows. |

The accepted crops (`crop_plan.json`) cover `carpet_floor` (420,600–940,685),
`wood_wall` (930,330–1090,520), `sash_window` (390,330–545,525),
`ceiling_slats` (330,60–850,210) and `chair_reference` (765,500–855,610), all
from `frame_3357`.

Unique details recorded, in order:

1. `frame_3357` — two white six-pane double-hung sash windows in the far
   horizontal-plank wall, lower lights filled by a flat vivid green hillside.
2. `frame_2974` — the sash-window pattern repeats around the corner on an
   adjacent plank wall.
3. `frame_3357` — two empty wooden chairs stand close together against the far
   wall to the right of the window pair.
4. `frame_3357` — dark ceiling planks cross the room diagonally above the red
   carpet, contrasting with the horizontal wall boards.

No detail claims a doorway, an outer building, a gravestone or the later
outdoor frames as part of this room; those frames show a different part of the
source and are not used.

## 3. Sanctioned write

Command (flags exactly as accepted):

```bash
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata \
  video-c9115d943f6c3fe4 \
  --room-id wooden-verdure-hall-v2-north-south-socket \
  --form-role figure --rarity-tier 2 \
  --apollonian 0.75 --dionysian 0.25 \
  --style-tag ceiling_slats --style-tag red_carpet --style-tag sash_windows \
  --style-tag synthetic_verdure --style-tag wood_panelled_walls --style-tag wooden_chairs \
  --surface-salience '…' --unique-detail '…' --unique-detail '…' --unique-detail '…' --unique-detail '…' \
  --reason '…'
```

Result: ledger sequence 24, `module_metadata_accepted`, writing
`module_poetics_v2.json` (SHA-256 `a03086f7…9a5375`). The record has
`metadata_status: operator_accepted`, `poetics_status: operator_confirmed`,
`supersedes` the mechanical `module_poetics_v1.json`
(`400655ec…c52623`) and sets `layout_eligible_derived: true` because the north
socket has the tested pair `wooden_verdure_north__chevron_v2_north_v1`. The
south socket remains `untested`.

The acceptance is bound to catalog `0.14.0`
(snapshot `9e0724d1…f9d04`, index `1a7b73b0…e4257`). No catalog byte, snapshot,
index, frozen accepted v1 record or earlier evidence file was edited.

## 4. What this does not approve

- `registration_accepted` and `scale_calibrated` stay `false`.
- Audio and jumping were absent from every reviewed scene and remain
  unreviewed and unapproved.
- Lighting continuity and metric scale are not measured.
- No source-video connectivity is claimed; only the authored north socket pair
  is tested, and the south socket stays untested.
- The catalog entry's `catalog_layout_eligible` flag stays `false`; layout
  eligibility is derived at load time from this accepted record, per #285.
