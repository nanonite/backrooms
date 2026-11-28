# Issue #317 chevron pair admission evidence

## Scope

This record covers one authored connection: `chevron_corridor_v2_north` to
`chevron_cross_v2_south`. The corridor origin is `(0, 0, 0)`, the cross
corridor origin is `(0, 0, -20)`, and both use yaw 0. Only the corridor north
socket and cross corridor south socket are tested. The other two sockets stay
untested.

## Runtime result

The headless Godot 4.6.3 pair test exercises socket centers and normals, floor
height, capsule aperture samples, floor support, and bidirectional traversal.
It includes a negative floor-offset control. The recorded traversal receipt is
`traversal.json`; the test is `test_chevron_pair.gd` and its scene is
`chevron_pair_scene.tscn`.

## Limits

This test does not establish visual approval, lighting continuity, arbitrary
socket placement, registration, or metric scale. No audio was rendered,
probed, or listened to for the traversal. Jumping, sprinting, oblique
approaches, and long dwell were not checked. The connection is authored and
does not establish adjacency in the source videos. Registration and scale
eligibility remain false.

## Admission

The exact tested pair is layout-eligible under catalog 0.15.0. This does not
make the untested sockets eligible for connection. Per the operator's explicit
request to make the two variants layout-eligible, the catalog records this
scoped pair admission; no appearance or audio approval is claimed.
