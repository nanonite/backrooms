# #408 — Luanti as a parallel discovery space for the Backrooms

2026-12-14 · Non-commercial research · Docs only

**Go for a bounded, operator-approved pilot of Luanti + `backroomtest` a25.
No-go for replacing the Godot measured-mesh track, for treating a 1 m node grid
as a substitute for 0.05 m registration, or for claiming PSX shader parity.**

The useful experiment is narrow: run the pinned game in isolation, read the
catalogue and generative-map contracts from Lua, place one measured mesh, and
measure what the engine can and cannot verify. No software was installed, no
game archive or binary was downloaded, no world was created, and no runtime
claim below was executed. The install and download steps are listed under
[Blocked on operator](#blocked-on-operator).

## Verdict and decision boundary

Luanti is a genuinely different discovery space, not a cheaper Godot. It
already ships a working Backrooms game with fifteen levels, a 20-node schematic
grid, portal transitions, animated doors, fluorescent lighting, 16×16 textures
and 268,885 ContentDB downloads. Its map lattice is **1 m**, the same unit as
the catalogue proposal's `lattice.unit_m`, so the layer above measured meshes
maps cleanly. That makes it a good second opinion on topology, repetition,
lighting and metadata, at low cost.

It is a poor fit for the measured-mesh layer. Node meshes are static and locked
to integer nodes with four-way rotation; entities can float and rotate freely
but have an axis-aligned collision box, not a triangle mesh. Luanti has no
per-node shader API and no trimesh collision. A room shell can be drawn as a
mesh, but a 0.05 m-accurate measured surface cannot be walked as measured; it
needs an approximate collider. That is a display test, not a registration test.

The coarse-grid result is therefore a **feel control**, not a fidelity proof.
The node game gets a recognisable Backrooms at 1 m geometry and 16 source
pixels per metre. The measured-loft sheet in this repository is at 108.8 px/m,
and #404's dense wall is still 3.4× the 0.05 m floor. Those are different
budgets: topology and atmosphere can be coarse; source agreement cannot.

## 1. Install in isolation (Q1)

No Luanti or Minetest binary is present. Ubuntu Noble offers only
`minetest 5.6.1`; the current upstream release is **Luanti 5.18.1**
(2026-12-01). The upstream release publishes only Windows, macOS and Android
builds — no Linux binary. Linux options are therefore a pinned source build,
the official Flatpak, a distribution package, or a third-party AppImage.

The package HTML at `content.luanti.org` is behind an Anubis bot check, so the
facts below come from the ContentDB JSON API on the same host plus the Codeberg
repository. The a25 release metadata matches the issue: 2,909,213 bytes,
`sha256 14cc260faf453a1287d5b150c31f7aef52ce72cde07438a274c1307a305b3787`,
release artifact `https://cdn.content.luanti.org/uploads/75abac35c7.zip`
(not fetched), released 2026-10-18, commit
[`a61f27a3`](https://codeberg.org/SumianVoice/backroomtest/commit/a61f27a3b0b3174b8fcf6c4cf3e840b217885e6d).
The `master` branch has one later commit,
[`009d089d`](https://codeberg.org/SumianVoice/backroomtest/commit/009d089dd46c35a4b0688b418ba64964f3f810ed)
("fix keys not unlocking doors", 2026-10-19), which is **not** in the release.
Pin the release commit, not `master`. The a25 notes fix keyed doors when loot is
off, a Level 180 floor broken by the new Luanti water shader, and a HUD warning
through the compatibility layer — evidence that this release targets a recent
engine, not the 5.6.1 distribution package.

| Route | Version | Isolation and system change | Cost / risk | Recommendation |
|---|---|---|---|---|
| Pinned source build | 5.18.1 | Best: everything under `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`; no system install | Host lacks SDL2, libzip, SQLite, LuaJIT, JsonCpp, OpenAL and Ogg/Vorbis development files; the flake's devShell names SQLite and curl but not the rest | Preferred, after dependency approval |
| Official Flatpak | current | Adds a Flatpak remote and runtime outside the target directory; needs `--filesystem` access to the assets | Largest system footprint; sandbox paths are an extra failure mode | Acceptable fallback |
| Ubuntu package | 5.6.1 | System-wide; old | a25 is a 2026 release and mentions a new Luanti water shader; 5.6.1 is not a credible compatibility test | Do not use for the pilot |
| Third-party AppImage | 5.18.1 | Self-contained file, but no official build; no published hash in the release metadata | Trust and reproducibility cost; must record our own hash | Only with explicit approval |

Proposed isolated layout (not created):

```
/mnt/sharedOs/backrooms-track-a-runtime/luanti/
  src/                 # engine source, tag 5.18.1, commit recorded
  bin/                 # luanti, luantiserver
  games/backroomtest/  # a25 release, LICENSE kept
  worlds/pilot/        # fixed seed, disposable
  config/luanti.conf   # explicit paths and settings
  artifacts/           # the a25 zip, kept for hash audit
  logs/
```

Proposed commands, not run:

```sh
# after approval
git clone --depth 1 --branch 5.18.1 https://github.com/luanti-org/luanti.git src
(cd src && cmake . -DCMAKE_BUILD_TYPE=Release \
  -DRUN_IN_PLACE=TRUE -DBUILD_CLIENT=TRUE -DBUILD_SERVER=TRUE \
  -DBUILD_UNITTESTS=TRUE)
cmake --build src -j"$(nproc)"
src/bin/luanti --version
src/bin/luanti --run-unittests

# after approval, in artifacts/
sha256sum backroomtest-a25.zip
# expect 14cc260faf453a1287d5b150c31f7aef52ce72cde07438a274c1307a305b3787
unzip -q backroomtest-a25.zip -d ../games/backroomtest
```

`RUN_IN_PLACE=TRUE` keeps user data beside the binary; `--config`, `--world` and
`--logfile` should still name every path explicitly. Engine code is
LGPL-2.1-or-later; the engine's own media are CC-BY-SA, and the game's media are
CC-BY-4.0. A local research build is not a distribution, but any shared binary or
asset bundle inherits those obligations.

Preflight on this host, read only: 62 GiB RAM total, **9.9 GiB available** and
19 GiB swap already used; 1.3 TiB free on `/mnt/sharedOs`; RTX 4070 Ti with
12 GiB, 2.4 GiB used. A dedicated server is small; a client under Xvfb/llvmpipe
is CPU-heavy. Recheck at run time and abort on sustained swap growth or less
than 2 GiB available host memory. No install or launch was attempted.

## 2. How `backroomtest` builds levels, portals, doors and transitions (Q2)

### Levels and mapgen

The game stacks fifteen levels in vertical bands: `level_height = 160`,
`offset = 32`, `chunk_width = 80` (`mods/packs/backrooms/init.lua`). A level index
is `floor((y + 32) / 160)`. Every level registers `segsize` (20 for Level 0,
16 for Levels 84/96/167), `base_height`, a biome list and optional sky/fog.
Level 0 uses a 20-node cell with six biomes: columns, main, main-with-doors,
concrete, no-light, and dark. The room kit is therefore assembled from
pre-authored `.mts` schematics whose walls, doorways and thresholds are designed
to meet at cell boundaries.

Placement is in
[`mg_main.lua`](https://codeberg.org/SumianVoice/backroomtest/raw/commit/a61f27a3b0b3174b8fcf6c4cf3e840b217885e6d/mods/packs/backrooms/mapgen/mg_main.lua):
for each 80-node map chunk it derives four 20-node cells per axis, samples two
Perlin maps seeded from the map seed, chooses a biome by weight and a schematic
variant by noise, applies one of four 90° rotations, and calls
`core.place_schematic_on_vmanip`. A `can_generate` predicate can veto a variant;
`prevalence` duplicates entries to weight them; `after_generated` and a
per-node `on_generate_node` hook post-process doors and portals. Some levels use
`on_generate(self, pos, perlin)` to impose an explicit grid (level 84 places
canal intersections every 20 nodes), which is the natural insertion point for a
ported generative map.

This is **independent tile sampling with hand-authored seams**, not a room graph.
There are no sockets, no global reachability proof, no tested connector pairs and
no loop/dead-end budget. Tiles are expected to be locally compatible; the world
is allowed to be an endless mess.

### Portals

`nodes/core.lua` registers `br_core:portal_0`, `portal_1`, `portal_1_invis` and
`portal_2` as non-walkable, non-pointable nodes in the `backrooms_portal` group
with values 1, 2 and 3. A globalstep tests the node at `player:get_pos() + (0,1,0)`
and, outside creative mode, teleports:

| Group | Behaviour |
|---|---|
| 1 (`portal_0`) | next level in the sorted level list |
| 2 (`portal_1`) | same level, random floor position |
| 3 (`portal_2`) | random level |

A short-lived "rift" record (`br_core.relocator_add_rift`) remembers the last
source/destination pair for 30 s so a following player can arrive at the same
place. Destination search scans down up to ten nodes for a walkable floor,
applies a random horizontal offset, and clamps to ±32,000 nodes. Creative mode
disables the whole portal path — the same mode also forces fullbright and a
developer HUD, so a pilot must not use creative.

Portals here are **teleporters**, not doorway connectors. Physical connections
are normal schematic openings; a door node is a separate mechanism.

### Doors

`nodes/doors.lua` stores the state in `param2` as a bitfield: low two bits are
the four-way direction, bit 2 is “unlocked”, bits 3–7 are a lock id. Each door
is a left/right pair of closed and open node variants. Closed and open variants
are `drawtype = "mesh"` nodes using `.b3d` and `.obj` models; opening swaps the
node to `air`, spawns a temporary entity with the animated `.b3d` mesh, plays a
20-frame animation, then writes the final node back. `multinode` adds invisible
blockers around the door leaves. Keys are items; `br_core.door.activate_door`
checks the player's side of the door, the lock id and key metadata, and emits
lock/unlock sounds. This is a directly reusable pattern for keyed thresholds.

### Level transitions and tracking

The only intentional level transition is a portal node. `spawn.lua` also tracks
the current band on every globalstep and raises `br_core.on_changed_level` if a
player crosses a band boundary, so a fall or teleport is recorded. `level_tracker.lua`
persists `visited` and `completed` per player through `world_storage`. There is
no door-to-level link, no paired portal destination and no guarantee that a
portal is reachable; the game treats that as acceptable.

### Licences and what is reusable

The root [LICENSE](https://codeberg.org/SumianVoice/backroomtest/raw/commit/a61f27a3b0b3174b8fcf6c4cf3e840b217885e6d/LICENSE)
is MIT for code plus “Media contained within is under CC-BY-4.0”. The
[backrooms LICENSE](https://codeberg.org/SumianVoice/backroomtest/raw/commit/a61f27a3b0b3174b8fcf6c4cf3e840b217885e6d/mods/packs/backrooms/LICENSE)
enumerates every media file: textures, `.mts` schematics, sounds, `.obj`/`.b3d`
models and the portal strip are CC-BY-4.0; two sounds are CC0 with named authors.
Several support modules carry a 0BSD-like grant or their own MIT notice
(`COMPAT`, `aom_util`, `itemextensions`, `playerphysics`, `br_154`).

For our non-commercial project, code patterns are reusable with the MIT/0BSD
notice retained. Media is reusable with attribution, a licence link and an
indication of changes; CC-BY is neither share-alike nor non-commercial. The
provenance cost is the real constraint: their textures, `.mts` rooms and models
are **not** video-derived, so mixing them into a room would break the source
library's provenance-by-sign rule. Reuse code and structure; keep media out of
measured rooms unless the operator explicitly opens a third-party-asset
provenance record.

## 3. Which of our modifications port to Lua mods (Q3)

| Our artefact | Portability | Lua mechanism | Main cost or limit |
|---|---|---|---|
| Room catalogue (`catalog.json`) | Data model: yes; Godot scenes: no | `core.parse_json` reads a derived `module_map.json`; a mod registers nodes/schematics from it | No consumer exists; scene paths and mesh formats are Godot-specific |
| Generative map (L0) | Partly | A level's `on_generate` hook or a replacement `mg_main` can consume a precomputed cell plan and call `place_schematic_on_vmanip` | `mg_main` is independent tile sampling; our sockets, roles, rarity tiers, loops and reachability rules need a new generator, not a config edit |
| Module metadata JSON | Yes | JSON parse at load; map envelope, ports, role, tier, poetics to node/biome names | Fields are proposals; no schema-to-schematic compiler; 6–20 m footprints do not fit a fixed 20 m tile without padding or adapters |
| Portal logic | Yes, but semantics differ | Existing portal node groups plus a globalstep; add a connector node type for physical sockets | Portals teleport; sockets are openings. Do not conflate them |
| Lighting language | Partly | `paramtype="light"`, `light_source` 0–14, `sunlight_propagates`, `post_effect_color`, `set_sky` fog; node groups for roles | No documented per-material unshaded/affine path; lighting is node-propagated and can be baked into textures; shadows are optional and client-side |
| Material language | Partly | Node `tiles` with texture modifiers, palettes, per-face textures, groups | One texture per mesh material; no shader graph; `MATERIAL_LANGUAGE` roles become node names, not a renderer contract |
| PSX look | Partly | Low-resolution textures, nearest-ish defaults (`mip_map=false`, `anisotropic_filter=false`), `fsaa`, scene fog, 4-way mesh props | No per-node shader, no affine mapping, no vertex snap; `shader_path` is a client/launcher override, not mod content |
| Measured meshes | Display only | `drawtype="mesh"` node with `.obj`/`.b3d`; or `visual="mesh"` entity with `.glb`/`.obj` | Integer-node placement and four-way rotation for nodes; AABB collision for entities; no trimesh physics |

The catalogue proposal's lattice is already `unit_m = 1.0`, so the L0 map
concept and Luanti's node grid agree. The mismatch is the **tile contract**:
`backroomtest` places self-contained 20 m schematics; our catalogue has rooms
and sockets of 6–20 m that must fit an envelope and connect through tested
ports. A Lua port would need a small planner that emits one placement per
module plus adapters, not a `prevalence` list of schematics.

A useful first port is therefore the **metadata**, not the rooms: emit a
`pilot_map.json` from `catalog.json` (module id, footprint, sockets, role,
floor/ceiling) and let a read-only test mod parse it and log the fit against a
20 m cell. That proves the contract is machine-readable in Lua without claiming
scene conversion.

## 4. Coarse-resolution lesson (Q4)

The node representation is a real existence proof for the feel, and a bad
substitute for measured registration.

| Quantity | `backroomtest` | Our measured track |
|---|---|---|
| Geometric resolution | 1 node = 1 m; 20-node cells; 2-node doors | Dense surface at 0.05 m target; #404 absolute median 0.169 m, p95 0.462 m |
| Texture density | 16×16 textures per 1 m node → 16 px/m | 108.8 px/m output sheet; source crops 42.5/66.7 px/m (#391) |
| Wall detail | Texture and 16-node-scale props; sub-node door/window meshes | Measured relief, 0.05 m registration work |
| Atmosphere | Repetition, fog, fluorescent `light_source=14`, hum, portals | PSX profile, source-derived materials, measured camera |

The node game is recognisable at **6.8× lower texel density** and **20× coarser
geometry** than our output sheet. That does not prove 16 px/m or 1 m is enough
for our source: their rooms are authored, not reconstructions, and their
268,885 downloads are popularity, not fidelity. It does show that the Backrooms
read is carried by topology, repetition, limited palette, fluorescent light,
fog and sound, and that sub-0.1 m geometric detail is not where the genre
lives.

The practical lesson is to keep three budgets separate:

1. **Feel / topology** — can be tested at 1 m, and Luanti is a cheap harness.
2. **Collision** — our early W2 used a 0.15 m voxel collider; the node engine
   uses 1 m boxes. Coarse collision is a design choice, not a registration claim.
3. **Source registration** — the 0.05 m target. It answers “does this surface
   agree with the video?”, not “does this feel like the Backrooms?”.

A minimum-fidelity experiment should therefore compare 1.0, 0.5 and 0.2 m
controls for *recognition and preference* while reporting registration
separately. Do not lower the 0.05 m target because a coarse control looks
convincing. Do not call a coarse control “source-accurate” even if the operator
prefers it.

## 5. Measured meshes and agent verification (Q5)

### Mesh support and cost

Luanti accepts `.obj`, `.b3d`, `.x`, and since 5.10 `.gltf`/`.glb` (static
meshes; basic textured materials and normals). The relevant limits are in
[`doc/lua_api.md`](https://github.com/luanti-org/luanti/blob/master/doc/lua_api.md):

- media files over ~16 MB are not handled; textures are `.png/.jpg/.tga`;
- image dimensions are capped at 23,000 px by the engine and by the driver's
  `MaxTextureSize` (commonly 16,384);
- a node `drawtype="mesh"` uses one node per mesh, OBJ 1 unit = 1 node, and
  only static meshes; `collision_box` and `selection_box` are independent boxes;
- an entity `visual="mesh"` uses 10 units = 1 node, supports one animation for
  `.x`/`.b3d` or multiple for glTF, and has an AABB `collisionbox`;
- a mesh material/buffer takes one texture; there is no documented per-vertex
  colour attribute or per-node shader path in the Lua API.

#404's dense surface is 141,729 triangles. A per-face ASCII OBJ at roughly
100 bytes per triangle is about **14 MB before textures**, at the engine's
~16 MB media-file ceiling; a binary `.glb` is smaller but still needs material
splitting and an atlas. A 4096×4096 RGBA atlas is 64 MiB uncompressed in VRAM
before mipmaps, and every client must receive the media. This is a per-room
cost, not a per-level one. One 141k-triangle room is plausible as a single
entity; a hundred of them are not, without decimation and culling.

The harder limit is placement and physics:

- A node mesh sits on an integer node and can only be rotated in 90° steps;
  arbitrary 0.05 m placement must be baked into model vertices and collision
  boxes. This is workable for a fixed room but hostile to a tiled catalogue.
- An entity mesh can sit at a float position and arbitrary yaw, but its
  collision is an AABB; players cannot walk on the measured triangles. Use the
  entity as the visual and a coarse invisible nodebox collider as the walkable
  proxy. That preserves the look, not the measured surface.
- Mesh-node lighting uses the engine's node lighting, not the Godot
  material/lighting model; a large room shell will not get the same sub-node
  falloff. For a baked PSX albedo that may be acceptable, but it is not our
  shader path.
- No level-of-detail path is documented for room meshes; each room entity is a
  separate object, so draw calls and triangles scale with the number of rooms.

A minimal mesh probe should use one wall section or one small room, test
`.obj` and `.glb`, 256 and 1024 textures, and record load time, FPS, triangle
count, media size and VRAM. It should not start with the 141k Cathedral surface
unless the probe passes at 3k–10k triangles.

### Headless and agent verification

| Capability | Available | Limits |
|---|---|---|
| Dedicated server | `luanti --server`, `luantiserver`, `--world`, `--gameid`, `--config`, `--logfile` | Server-side Lua and mapgen only; no rendering |
| Engine tests | `--run-unittests`, `--run-tests` (Catch2), `--run-benchmarks` | Engine correctness, not game logic |
| Game tests | devtest's `unittests` mod and `/unittests` command | Requires devtest and a running world; backroomtest has no test suite |
| Lua injection | `--x-lua` (experimental) | Not a test framework; validate sandbox and exit codes before relying on it |
| Map inspection | `core.emerge_area`, `core.get_node`, `core.find_nodes_in_area`, JSON output from a test mod | Asynchronous emerge needs a wait; no built-in map hash |
| Screenshots | Client under `xvfb-run`; F12 writes `screenshots/`; `xdotool` can send the key | Software GL only; no headless renderer; pixel comparisons need a fixed window and camera |

A workable agent loop is: launch a server with a fixed seed, emerge a bounded
area, dump node counts and selected positions to JSON, run a second identical
world, and compare. That verifies mapgen and Lua, not appearance. Appearance
needs a client, Xvfb and a fixed camera; the operator still judges the result.

## 6. Gaps versus Godot (Q6)

| Dimension | Godot track | Luanti | Gap for this project |
|---|---|---|---|
| Engine pin | `project.godot`, Godot 4.6.3, pinned shaders | Version is external; a binary or source build | Must record engine tag/commit and game zip hash ourselves |
| Content pin | Catalog snapshots, SHA-256 manifests, frozen contracts | ContentDB sha256 and git commit; no runtime verification | No equivalent of `contract_freeze`; a vendored tree hash is the only lock |
| Map determinism | Seed plus explicit generator, validators | Perlin and schematics are deterministic for a fixed engine/game seed | Runtime uses `math.random` for portals, loot and sounds, and `pairs` order unless keys are sorted; no replay guarantee |
| Test harness | Headless verify scripts, node/scene assertions, hashes | Catch2 and devtest unittests; no game CI | A test mod must be written; no visual regression harness |
| Geometry | Arbitrary meshes, `ConcavePolygonShape3D`, shaders | Integer node meshes, AABB collision, no trimesh | Cannot preserve measured geometry as collision |
| Rendering | PSX shaders, affine mapping, vertex snap, material control | Nearest/low-res textures, fog, baked light, optional shadows | No per-node shader, affine mapping or vertex snap |
| Asset pipeline | GLB/OBJ import with materials and import cache | Media folders, ~16 MB files, driver texture limits | Large mesh/atlas budgets and media transfer differ |
| Tooling | Editor, scene inspector, headless scripts | Server console, logs, world DB, `--x-lua` | No scene inspector; debugging is log- and data-driven |

None of these gaps blocks a discovery pilot. They do block any claim that
Luanti can inherit the Godot track's registration, catalogue or test evidence.

## 7. Minimal pilot design

**P0 — approvals.** No step below may run until the operator approves the
engine route and the a25 download. The pilot must not touch `catalog.json`,
library rooms, `scripts/player.gd`, `project.godot`, `MATERIAL_LANGUAGE.md` or
any frozen hash manifest.

**P1 — isolated smoke test (0.5 day).** Build or install the pinned engine,
verify the a25 sha256, extract the game, create a disposable world with a fixed
seed, run `--run-unittests`, start a dedicated server, and capture one client
screenshot under Xvfb. Record version strings, commit, zip hash, startup time,
peak RSS, log errors, and the screenshot path.

*Pass:* engine reports 5.18.1; sha256 matches; server loads a25 with no errors;
a 3×3 mapblock emerge completes; one 1280×720 screenshot exists. *Stop:* any
hash mismatch, missing dependency, or unexplained error.

**P2 — metadata bridge, no rendering (1 day).** Write a small Python validator
that reads `godot_walk/room_catalog/catalog.json`, projects each module onto a
20 m cell (or a 16 m cell for Levels 84/96/167), reports footprint overflow and
socket mismatch, and emits `pilot_map.json`. A read-only Lua mod parses it with
`core.parse_json`, logs the chosen module per cell, and optionally maps roles to
existing `backroomtest` biomes. Do not edit the catalogue or generate a new
catalogue entry.

*Pass:* all eight layout-eligible modules are classified (fit, overflow,
missing socket); with sorted keys the same seed produces the same Lua plan; the
log names every module and cell. *Stop:* if the projection cannot represent a
module without changing its footprint.

**P3 — one measured mesh probe (1 day).** Convert one small surface or one room
to `.obj` and `.glb` at 3k, 10k and 30k triangles; load each as an entity visual
at a known transform and as a node mesh at an integer node; give it a coarse
invisible collider; record load time, FPS, triangles, media size, texture size,
VRAM and a matched screenshot. Compare the model-space transform with the
measured transform and report the residual.

*Pass:* scale and orientation are correct to the recorded transform; the mesh
renders; the collider supports a walk; no media file exceeds the engine limit.
*Stop:* if texture memory or draw cost exceeds the agreed budget, or if the
node-grid quantization cannot be baked without breaking collision.

**P4 — optional feel control (0.5 day).** Build the same short corridor at
1.0 m, 0.5 m and 0.2 m approximations with 16, 32 and 64 px/m textures; capture
matched views; ask the operator for a binary “reads as Backrooms” judgement and
a preference. Report registration separately and do not treat the result as a
new 0.05 m threshold.

*Non-goals:* no production migration, no catalogue admission, no change to
`registration_accepted` or `scale_calibrated`, no reuse of third-party media in
measured rooms, no claim of visual or source fidelity from a mechanical pass.

## Blocked on operator

No install, game-archive download, world creation or runtime test was performed.
The runtime directory `/mnt/sharedOs/backrooms-track-a-runtime/luanti/` does not
exist.

The following decisions are required before P1:

1. **Engine route:** approve a pinned source build (preferred for isolation),
   the official Flatpak, or the third-party AppImage. The host currently lacks
   SDL2, libzip, SQLite, LuaJIT, JsonCpp, OpenAL and Ogg/Vorbis development
   files; the flake's devShell names SQLite and curl but not the rest.
   Installing those, or using the Nix store/Flatpak runtime, is a system change
   and needs explicit approval.
2. **Game archive:** approve downloading `backroomtest` a25 (2,909,213 bytes,
   sha256 above) and extracting it into the runtime directory.
3. **Engine version:** confirm 5.18.1 as the test target. The ContentDB release
   declares no minimum or maximum engine version; a25's notes mention a Luanti
   water-shader fix, but compatibility with 5.18.1 is unverified.
4. **Pilot world and mod:** approve creating a disposable world and a read-only
   test mod under the runtime directory. No frozen repository file will change.
5. **Capture:** approve Xvfb/llvmpipe client runs and F12/xdotool screenshots;
   confirm whether GPU use is allowed or whether the pilot is CPU-only.
6. **Media provenance:** confirm that code patterns may be reused with notices,
   and that no CC-BY media will enter a measured room. Reusing media would need
   its own provenance record and attribution block.

The package page was not readable as HTML because of its bot challenge; release
facts above are from the ContentDB API and Codeberg. No claim in this note is a
runtime result.

## Sources (accessed 2026-12-14 UTC)

- ContentDB package and API:
  <https://content.luanti.org/packages/Sumianvoice/backroomtest/>,
  <https://content.luanti.org/api/packages/Sumianvoice/backroomtest/>,
  <https://content.luanti.org/api/packages/Sumianvoice/backroomtest/releases/39513/>.
- Source repository and release commit:
  <https://codeberg.org/SumianVoice/backroomtest>,
  <https://codeberg.org/SumianVoice/backroomtest/commit/a61f27a3b0b3174b8fcf6c4cf3e840b217885e6d>.
  Specific files: `mods/packs/backrooms/init.lua`, `mapgen/mg_main.lua`,
  `mapgen/levels/0.lua`, `mapgen/levels/1.lua`, `mapgen/levels/84.lua`,
  `mapgen/biome_register.lua`, `nodes/core.lua`, `nodes/doors.lua`,
  `nodes/lights.lua`, `core/spawn.lua`, `LICENSE`.
- Luanti API and build docs:
  <https://github.com/luanti-org/luanti/blob/master/doc/lua_api.md>,
  <https://github.com/luanti-org/luanti/blob/master/doc/compiling/linux.md>,
  <https://github.com/luanti-org/luanti/blob/master/doc/compiling/README.md>,
  <https://github.com/luanti-org/luanti/blob/master/doc/texture_packs.md>.
- Engine limits and shader path:
  <https://github.com/luanti-org/luanti/blob/master/src/client/shader.cpp>,
  <https://github.com/luanti-org/luanti/blob/master/src/client/imagesource.h>,
  <https://github.com/luanti-org/luanti/blob/master/src/defaultsettings.cpp>,
  <https://github.com/luanti-org/luanti/issues/2937>.
- Release metadata:
  <https://api.github.com/repos/luanti-org/luanti/releases/latest>,
  <https://api.github.com/repos/rollerozxa/luanti-appimage/releases/latest>,
  <https://flathub.org/apps/org.luanti.luanti>.
