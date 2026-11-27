# Issue #313 — operator decision record: wooden-verdure socket variant and connector pair

Date: 2026-11-27
Issue: #313 (parent #265; related #171, #287)
Decision comment: issue 313, comment 733 (`kind: human`, 2026-11-27T10:23:23Z)
Operator text: "Operator review 2026-11-27: walked/reviewed the proposed
wooden-verdure socket variant and wooden-to-chevron connector-pair scenes and
said 'both scenes look great, I approve both'."

## What the operator approved

1. The exact **proposed socket variant** scene reviewed on 2026-11-27:
   `evidence/2026-11-27-issue-313-wooden-verdure-integration/socket_variant/room.tscn`.
   Geometry is unchanged from that scene. The promoted room only relocates the
   scene to
   `source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/`
   and updates the script path, the standalone test paths and the scene
   metadata strings that name the new admission.
2. The exact **wooden-to-chevron pair** scene reviewed on 2026-11-27:
   `evidence/2026-11-27-issue-313-wooden-verdure-integration/pair/pair_scene.tscn`,
   pairing wooden `north` with chevron v2 `north` at the recorded placement.

## What remains unapproved by this comment

- Audio, acoustics and footsteps: no reviewed scene played audio. The #266
  audition is still pending a scene that actually plays audio.
- Jumping: no reviewed scene implemented jump behaviour.
- Metric scale calibration: `scale_calibrated` stays false everywhere.
- Registration acceptance: `registration_accepted` stays false everywhere.
- Operator-authored module poetics (`form_role`, `rarity_tier`,
  `apollonian`, `dionysian`, style tags, surface salience, unique details):
  not supplied by comment 733, so `accept-module-metadata` has not run.
- Automatic layout eligibility: the accepted metadata record does not exist,
  so `layout_eligible_derived` is still false and no seeded map was generated.
- Any integration proposal (D6): not requested.

## Recorded test scope (mechanical evidence only)

`pair/mechanics/traversal.json` records: socket centre error 0.000001, floor
delta 0.000000, normal dot -1.000000, equal 2.0 x 2.1 clear sizes, 31/31
doorway capsule samples clear, floor continuity worst error 0.000000, aperture
open at centre and both sides with jambs and header blocking, 0.000000 Z
footprint overlap (rooms abut), 7/7 exterior probes closed, the chevron's far
socket still a declared unconnected opening, and traversal both ways on the
floor. Mismatched yaw and a 0.3 m floor offset are rejected as negative
controls.

Not measured: lighting continuity, the authored 4.42-to-3.8 ceiling step (the
chevron catalog ceiling is 3.6), metric scale, audio, jumping, every approach
angle and long dwell. Source-video connectivity is not established; this is an
authored game connection between two room adaptations.
