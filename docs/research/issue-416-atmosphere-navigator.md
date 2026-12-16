# #416 — Atmosphere navigator design: light, sound and space as the guide

2026-12-15 · Non-commercial research · **Docs only; proposal for operator review**

This note designs an **atmosphere navigator** for the Backrooms work: a walk in
which light, sound and spatial mood quietly pull the player through a sequence,
with **no hard one-way gates**. The reference feel is Fugue in Void as the
operator described it on 2026-12-15: a big world with a direction “but like
not”. The design answer is a **convergent funnel**: inside a section the player
sees and can take several exits, and every one of them reaches the same next
place.

Scope of this note: research and design only. No schema, loader, generator,
catalog entry, frozen file, library room, `scripts/player.gd`, `project.godot`
or `room_catalog/MATERIAL_LANGUAGE.md` was edited. No software was installed or
downloaded, no asset was copied, and no game folder content is reproduced here.
The only numbers taken from the reference soundtrack are aggregate audio
measurements; the WAVs remain runtime-only and are not committed.

---

## Verdict

**Go for a two-issue, CPU-first pilot of the metadata + convergent-funnel graph
and one cross-engine section slice.** Keep the full catalog untouched until the
operator reviews the schema proposal.

**No-go for reviewing the reference’s palette/light-over-time from captured
frames during this run.** The local reference game is present under
`/mnt/sharedOs/backrooms-track-a-runtime/reference-games/fugue-in-void/`, but
the run-direction stop condition applied: other GPU jobs were active at the
same time as the guard check. No game process was launched, no window was
opened and no frames were captured. Details and the exact readings are under
[Blocked on operator](#blocked-on-operator). The soundtrack study and public
description review below were completed CPU-only.

---

## 1. Reference study

### 1.1 What the public descriptions and interviews say

The public material is consistent on the feel this project is aiming for. The
following is a synthesis in my own words, not quoted copy.

- **Length and commitment.** The piece is advertised as a one-sitting walk of
  roughly 45 minutes with no save system. Reviews agree on the length (one
  reviewer took longer because of deliberate lingering), and the creator
  describes it as an “ambient” or “slow” game that asks the player to leave the
  usual information flow. Reviews note that the opening is a long, largely
  non-interactive sequence; different reviewers give about 8–10 minutes before
  control, then about 30–45 minutes of walking. The walk is not a score chase:
  the player is expected to stop, look and stay.
- **What guides the player.** Reviews repeatedly identify the same tools:
  concrete volumes and sightlines, high-contrast light and shadow, huge scale
  that makes the walker small, and placed sound cues. One review specifically
  notes that the walker could easily get lost in the minimalist spaces, and
  credits the light sources and positional audio cues with gently steering the
  player without breaking immersion. Another says the main interaction is
  pressing switches to open doors or walls, but that route-finding is
  effectively linear; the player is not asked to solve an opaque maze.
- **Space as a palette.** The creator’s interview describes brutalism as
  stripping away ornament so that light, shadow and basic volumes guide the
  player; changes of narrow, immense, oppressive and open become a painter’s
  palette. The same interview stresses almost no text and no conventional
  plot, leaving interpretation to the walker. That is the same target the
  operator named: apparent freedom with a gentle arc.
- **Light and colour.** The visual language is largely greyscale concrete with
  restrained colour accents. Reviews mention cold blue washes on some
  sequences and sandy/warm tones in the final desert-like sequence, with
  pulsing or flashing ceiling light, animated sculptural light pieces, film
  grain, particles and bloom. Reviews also describe the end sequence as a
  surprising, understated knot of moods rather than a conventional climax.
- **Sound and acoustics.** A detailed review singles out drones and
  environmental samples moving through scenes with stereo treatment, Doppler
  and reverb, footfalls whose timbre follows the surface and whose reverb
  follows the surrounding space, and a later shift from drones toward
  percussion/tabla-like material under heavy reverb. A Steam review snippet
  notes the importance of headphones and complains that the audio can sound
  compressed or tinny in places. The useful lesson is the *structural* one:
  continuous beds, spatialised cues, surface-dependent footsteps and reverb
  changing with the room do more guidance work than a melody or a HUD.
- **What we should not copy.** The reference uses long passive intro
  sequences and deliberately removes control at points (reverse-only movement,
  scripted perspective cuts, abrupt scene changes). Those are its choices, not
  requirements for our navigator. Our brief explicitly rejects one-way gates
  and designer pushing. We should keep the *implied direction* and
  *apparent freedom*, not the removal of agency.

Sources are listed at the end. The itch.io page itself returned HTTP 429 during
this run; its description was read through search-result snippets, while the
interview and several review pages were fetched directly.

### 1.2 Soundtrack WAV analysis (CPU only)

Six WAVs from the runtime-only soundtrack copy were analysed with Python,
NumPy and SciPy on the CPU. I measured file properties, whole-track RMS and
peak, ITU-R BS.1770-style K-weighted integrated loudness with gating, 1-second
and 3-second RMS, five equal time-bin RMS envelopes, Welch spectral centroid,
spectral band shares, spectral flatness/rolloff, stereo side-energy fraction
and correlation, and a log-spectral-flux onset density. The integrated LUFS
figure for tracks with long digital silence is the gated programme loudness of
the active part; always read it next to the silence fraction. The “flux peaks”
column is a rough activity indicator, not a tempo claim: slow modulation and
noise can raise it.

All six files are stereo 44.1 kHz, 16-bit PCM. None has meaningful energy above
6 kHz; each is a low or low-mid bed. Total duration is **707.2 s (11.8 min)**,
not 45 min, so the soundtrack is a set of moods/themes rather than a
minute-by-minute score.

#### Whole-track metrics

| Track | Duration s | RMS dBFS | Peak dBFS | Integrated LUFS | 1 s median dBFS | Silence < −60 dBFS | Centroid Hz | Bands <120 / 120–500 / 500–2k Hz | Stereo width / corr | Flux peaks / min |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| `epilog` | 192.00 | −19.19 | 0.00 | −14.37 | −27.08 | 31.8% | 283.9 | 5% / 82% / 13% | 0.478 / +0.045 | 96.2 |
| `bowls` | 48.09 | −32.69 | −16.52 | −30.22 | −34.74 | 2.1% | 179.8 | 75% / 24% / 1% | 0.511 / −0.028 | 101.1 |
| `endless golden dunes` | 92.02 | −22.71 | −7.03 | −20.31 | −24.03 | 3.3% | 161.5 | 43% / 57% / 0.04% | 0.437 / +0.126 | 181.9 |
| `light finding a way` | 36.02 | −12.05 | −0.22 | −6.62 | −25.67 | 36.1% | 310.2 | 0.01% / 97% / 3% | 0.248 / +0.504 | 146.6 |
| `change the system` | 240.00 | −31.88 | −13.18 | −30.62 | −37.81 | 0.0% | 82.2 | 94% / 4% / 3% | 0.083 / +0.838 | 135.2 |
| `rim extinction` | 99.06 | −16.58 | 0.00 | −12.55 | −17.28 | 12.1% | 367.5 | 0.3% / 82% / 18% | 0.622 / −0.248 | 42.4 |

Notable peaks (dominant spectral components) are low resonances, not bright
melody: `bowls` centres on about 113, 258, 280, 296 and 393 Hz; `change the
system` on 22, 54, 75, 102 and 334 Hz; `endless golden dunes` on 97, 118, 156,
194 and 312 Hz; `epilog` on 194, 232, 312, 463 and 522 Hz; `light finding a
way` on 140, 183, 248, 328 and 415 Hz; `rim extinction` on 248, 291, 323, 388
and 517 Hz. These form related low-mid harmonic clouds. The practical lesson
is that a strong atmospheric bed can be built from **slow low-frequency
drones, modal resonances and filtering**, without broadband high-frequency
content.

#### Time arc (five equal time bins, stereo RMS dBFS)

| Track | 0–20% | 20–40% | 40–60% | 60–80% | 80–100% | Loudest 10 s | Shape |
|---|---:|---:|---:|---:|---:|---|---|
| `epilog` | −25.9 | −21.2 | −13.1 | −30.6 | −139.6 | −10.3 @ 103 s | longest build, sharp climax around 100–120 s, long fade to digital silence (last ~60 s silent) |
| `bowls` | −32.0 | −29.2 | −34.5 | −33.7 | −41.8 | −28.6 @ 7 s | short rise and bloom, slow taper, quiet end |
| `endless golden dunes` | −27.9 | −21.9 | −21.2 | −21.6 | −23.8 | −19.8 @ 37 s | short swell then broad plateau; last ~7 s falls away |
| `light finding a way` | −11.8 | −8.5 | −9.9 | −41.8 | −88.6 | −8.4 @ 7 s | immediate loud tonal statement, active for ~24 s, abrupt drop and long silent/decayed tail |
| `change the system` | −31.9 | −31.9 | −31.9 | −31.9 | −31.9 | −29.9 @ 138 s | completely steady bed, almost mono, sub-heavy, no build or release |
| `rim extinction` | −18.1 | −15.0 | −13.3 | −17.9 | −48.6 | −12.4 @ 52 s | gradual rise to ~50–62 s, wide/stereo, fall to near silence after ~75 s |

#### How the tracks can inform our sections (without copying them)

The reference titles suggest a progression from low steady beds through an
expansive warm plateau and a brighter/insistent tonal push to a long
aftermath. I would use those as **structural profiles for original beds**
(procedurally synthesised or newly licensed, never copied from the reference):

1. **`change the system` profile — continuous foundation.** Almost constant
   level, extremely low centroid, almost mono, no silence. Good for the first
   section and for connective corridors: it gives a floor without demanding
   attention.
2. **`bowls` profile — modal punctuation.** A short, quiet low-resonance bloom
   that can be placed as a landmark/arrival cue or a looping sub-room bed; its
   low flatness and respiration-like swell make it less “musical” and more
   architectural than a melody.
3. **`endless golden dunes` profile — broad plateau.** Low-mid, wide-ish,
   swelling in and fading out, with a long middle. Good for the longest
   exploratory section, where the sound should support lingering rather than
   count down a clock.
4. **`rim extinction` profile — wide pressure build.** Decorrelated stereo and
   a slow rise to a late peak, then decay. Good for the middle-to-late section
   where the funnel should start to feel narrower in mood while remaining
   physically open.
5. **`light finding a way` profile — short bright arrival.** Much louder than
   the other beds, low-mid harmonic stack, active for only ~24 s and then
   gone. Use sparingly as a **transition stinger or beacon reveal**, not a
   continuous loop; its full-scale peak and roughly 6–8 dB louder integrated
   loudness than the other full-programme beds mean it needs gain staging and
   a limiter in our mix.
6. **`epilog` profile — slow build and long release.** The only piece with a
   full 100-second crescendo followed by a long printed silence; use its
   *shape* for the final section and exit, with our own original material.

The spreadsheet-level conclusion is that the reference soundtrack already
encodes a 30–45 minute arc in miniature: a quiet steady foundation, a long
low-mid plateau, a short high-contrast arrival, and a slow release. Our
navigator should mirror that shape in **dynamics and spectrum**, not in
sampled audio.

### 1.3 Palette and light over time

**Not measured in this run.** Frame capture was gated on the #346 guard and
the run-direction condition about other GPU jobs; the condition stopped the
run. No screenshots or game audio were captured, and no image metrics are
claimed. This remains a useful next study once the operator confirms the GPU is
free: sample frames at a fixed interval, measure mean luminance, luminance
histogram, black-pixel fraction, dominant colour clusters, warm/cool balance
and flicker period, and correlate them with scene/level changes. See
[Blocked on operator](#blocked-on-operator).

---

## 2. Atmosphere metadata schema (proposal only)

### 2.1 Where it belongs

The live module aggregate is `module-metadata-1.2.0`, whose schema is
`godot_walk/room_catalog/schemas/module_metadata-1.2.0.schema.json` (alias
`module_metadata.schema.json`). The current catalog is `0.16.0` with chain
release `chain-5` (`metadata_file_version: v5`,
`metadata_version: module-metadata-1.2.0`). Existing records are immutable and
hash-pinned.

**Proposal:** add an **optional** top-level `atmosphere` block as a minor
schema revision, `module-metadata-1.3.0`. No existing field changes meaning.
All existing records remain valid because `atmosphere` is optional; new
records that include it must carry explicit keys (nullable where unknown)
rather than silently omitting facts. This note does not create that schema or
any record.

Why a block on the aggregate rather than a new top-level sidecar?

- The aggregate proposal (`docs/MODULE_METADATA_CONSOLIDATION_PROPOSAL.md`) is
  the intended single record for module facts; adding light/sound/funnel
  presentation facts there keeps one module identity and one hash pin.
- Existing `profile.lighting`, `profile.acoustics` and `profile.mood` remain
  the source of measured/authored facts. The `atmosphere` block is a
  **runtime-facing projection with explicit defaults and provenance**, not a
  second source of truth for lux, colour temperature, probe values or mood
  scores. Where a value is a projection, record the source path.
- `section_id` and `funnel_role` are sequence-level facts but modules need a
  default placement hint and a valid-role vocabulary; the authoritative
  placement stays in the deterministic funnel graph (§3), which can override
  a module’s default with a pinned graph assignment.

### 2.2 Proposed `atmosphere` block

Conceptual schema (not committed; illustrative example uses only placeholder
values and must not be read as approved art direction):

```jsonc
"atmosphere": {
  "schema_version": 1,
  "review_status": "proposed",           // proposed | operator_confirmed | rejected
  "section_id": "s2_drift",              // null until placed; default hint
  "funnel_role": "branch",               // entry | corridor | branch | merge | landmark | rest | exit
  "mood_tag": "curiosity",               // calm | unease | dread | curiosity | awe | safety | release
  "provenance": {
    "kind": "agent-proposed",
    "source": "issue-416 proposal; not measured",
    "evidence": []
  },
  "light": {
    "level_tier": "normal",              // dark | dim | normal | bright | blown
    "intensity_0_1": 0.6,                // authored scalar; not lux
    "color_temp_k": 4200,                // nullable; project to colour_hex
    "color_hex": "#ffe6bd",              // nullable; explicit override
    "ambient_0_1": 0.2,                  // ambient floor
    "flicker": {
      "mode": "seed_flicker",            // steady | seed_flicker | stutter | pulse | none
      "rate_hz": 8.0,
      "depth_0_1": 0.08,
      "duty_0_1": 0.28,
      "seed_id": "lamps:s2:c07"          // stable keyed seed, not frame RNG
    },
    "fixtures": [
      {"fixture_id": "c07_lamp_00", "role": "guide", "pos_xz": [3.0, 4.0], "height_m": 2.4, "state": "on"}
    ],
    "flashlight": "optional"             // none | optional | expected; never a hard key/gate
  },
  "particles": {
    "kind": "dust_motes",                // none | dust_motes | haze_sprites
    "density_0_1": 0.15,
    "velocity_mps": 0.05
  },
  "sound": {
    "ambient_bed": {
      "bed_id": "bed_low_mid_plateau_01", // null for silent room
      "gain_db": -8.0,
      "loop_seconds": 60.0,
      "profile": {
        "loudness_lufs": -20.0,
        "centroid_hz": 180,
        "band_hint": "low_mid",          // sub | low | low_mid | mid
        "stereo_width_0_1": 0.4,
        "arc": "plateau"                 // steady | plateau | swell | cue | climax_fade
      }
    },
    "reverb": {
      "enabled": true,                   // default; map cell reverb flag may override
      "wet": 0.55,                       // 0..0.75, from probe if available
      "room_size": 0.7,
      "damping": 0.6,
      "predelay_msec": 20.0,
      "source": "probe",                 // probe | authored | profile_default
      "absorption_status": "unknown",    // reserved for #213; do not fabricate
      "absorption_source": "#213"
    },
    "cues": [
      {
        "cue_id": "c07_to_merge_hum",
        "cue": "hum_rise",               // bowl | hum_rise | stinger | low_pass
        "socket_id": "north",
        "direction": "toward",           // toward | away | neutral
        "gain_db": -14.0,
        "max_hear_distance_m": 20.0
      }
    ],
    "occlusion": {
      "mode": "wall_muffle",             // none | wall_muffle | door
      "lowpass_hz": 1600
    }
  }
}
```

Field rules:

| Field | Type / range | Required when block present | Meaning / source |
|---|---|---|---|
| `schema_version` | `1` | yes | Block schema version; bump with metadata revision rules. |
| `review_status` | `proposed`, `operator_confirmed`, `rejected` | yes | Never infer approval from a mechanical check. |
| `section_id` | non-empty string or `null` | yes | Default section hint; graph placement is authoritative if pinned. |
| `funnel_role` | `entry`, `corridor`, `branch`, `merge`, `landmark`, `rest`, `exit` | yes | Maps to existing `profile.roles` and `exits`; does not create a locked gate role. |
| `mood_tag` | `calm`, `unease`, `dread`, `curiosity`, `awe`, `safety`, `release` | yes | Single primary tag; numeric `profile.mood` scores stay in `profile.mood`. |
| `light.level_tier` | `dark`, `dim`, `normal`, `bright`, `blown` | yes | Coarse runtime tier; existing `profile.lighting.tier` remains the source fact if present. |
| `light.intensity_0_1` | `0..1` | yes | Authored scalar for engine adapters; not lux. |
| `light.color_temp_k` | Kelvin or `null` | yes | Project from `profile.lighting.color_temp_k`; `color_hex` is the direct override. |
| `light.flicker` | object | yes | `mode`, `rate_hz`, `depth_0_1`, `duty_0_1`, `seed_id`; `rate_hz` 0 when steady. |
| `light.fixtures` | array | yes (may be empty) | Placement/role/state for generated fixtures; existing `profile.lighting.fixtures` stays source. |
| `light.flashlight` | `none`, `optional`, `expected` | yes | Player light policy; never a gate or required key. |
| `particles` | object or `null` | optional | Optional PSX haze/dust; no asset provenance invented. |
| `sound.ambient_bed` | object or `null` | yes | `null` = intentional silence. `bed_id` is a lookup key, not a copied reference track name. |
| `sound.reverb` | object | yes | Projection of `profile.acoustics.probe` when present; map cell flag and runtime override take precedence. `absorption_status` stays `unknown` until #213. |
| `sound.cues` | array | yes (may be empty) | Spatial/landmark audio hints; each names a socket/position and direction. |
| `sound.occlusion` | object | yes | Low-pass/muffle approximation; exact DSP depends on engine (see §4). |
| `provenance` | object | yes | `kind`, `source`, `evidence`; unknown fields stay explicit. |

Ordering/precedence rules (important for avoiding two truths):

1. `profile.lighting` and `profile.acoustics` own measured/authored facts;
   `atmosphere` projects them and adds runtime defaults. If they disagree, the
   existing profile value wins and the atmosphere draft is flagged stale.
2. A generated map cell’s `reverb` flag/runtime overlay (§3, #204/#209) wins
   over `atmosphere.sound.reverb.enabled` for the runtime wet/dry decision.
3. A funnel-graph node assignment wins over the module default `section_id`
   and `funnel_role`, and is pinned by graph + metadata hashes.
4. Missing data is `null` or `unknown`; never invent absorption coefficients,
   measured lux or approval.

### 2.3 Versioned bump rules respected

This proposal is written against the live version table (`table_version` 4)
and touches none of its rows.

- **Metadata schema minor bump:** `module-metadata-1.2.0` → `1.3.0` (optional
  field addition is minor; semantic corrections are patch, incompatible shape
  or meaning changes are major). New schema path
  `godot_walk/room_catalog/schemas/module_metadata-1.3.0.schema.json`; old
  schema remains byte-identical and is kept in `known_versions`.
- **Immutable records:** each module gets a new
  `module_metadata/<id>-v6.json` (or source-room equivalent in a new version
  file) rather than editing `-v5.json` or its `.sha256` pin. Old records remain
  resolvable for old maps; hashes pin the exact bytes.
- **Chain and catalog:** a future operator-approved adoption adds a new
  `chain_releases[]` row (proposed `chain-6` on a future catalog version) with
  the new metadata version and file version; `catalog.json` and its library
  index/snapshot bump only through the existing versioned process. Existing
  `chain-5`, catalog `0.16.0`, snapshots, `module_acoustics_v*.json` and hash
  pins are not rewritten.
- **No in-place edits:** no edits to frozen files (`catalog.json`, library
  rooms, `scripts/player.gd`, `project.godot`,
  `room_catalog/MATERIAL_LANGUAGE.md`), no catalog entries, no removal of
  old records. This research issue writes only this document.

---

## 3. Convergent funnel graph design

### 3.1 Principle

The operator’s rule is stronger than “make the level linear”: **designer
intent must not read as a gate**. The player should experience choosing among
real alternatives, while every alternative in a section still converges on the
same next place. The graph therefore has:

- a macro sequence of **sections** (`s1`…`s4`, or three sections);
- inside each section, a **bounded branch width** and **merge points**;
- **portals/doors that read as free choices**, not as permission checks;
- **deterministic seed draws** so the same seed, metadata hashes and generator
  version produce byte-identical graphs.

This is deliberately compatible with the existing generative-map direction:
the funnel graph is a higher-level layer that constrains cell graphs/maps; it
does not require editing `catalog.json` or library rooms.

### 3.2 Graph record (proposal, separate from frozen gmap schemas)

A new versioned draft schema, `funnel-graph-0.1.0`, can live alongside the
atmosphere proposal and pin metadata hashes:

```jsonc
{
  "schema_version": 1,
  "graph_id": "funnel-<seed>-funnel-0.1.0",
  "generator_version": "funnel-0.1.0",
  "seed": 416,
  "attempt": 0,
  "metadata_pins": [{"module_id": "...", "version": 6, "path": "...", "sha256": "..."}],
  "atmosphere_plan_ref": {"path": "...", "sha256": "..."},
  "sections": [
    {
      "section_id": "s1_threshold",
      "order": 1,
      "target_minutes": [6, 8],
      "entry_merge": "m0",
      "exit_merge": "m1",
      "branch_width": {"min": 2, "max": 3, "chosen": 3},
      "max_steps_to_merge": 8,
      "loop_budget": {"min": 1, "max": 2, "chosen": 1},
      "portal_policy": "shortcuts_and_crosslinks_only",
      "atmosphere": {"light_tier": "dim", "mood_tag": "liminal_calm", "bed_profile": "steady"}
    }
  ],
  "nodes": [
    {"node_id": "s1_entry", "section_id": "s1_threshold", "funnel_role": "entry",
     "cell_ref": "c00", "atmosphere_ref": "..."},
    {"node_id": "s1_lane_a", "section_id": "s1_threshold", "funnel_role": "branch",
     "cell_ref": "c01", "atmosphere_ref": "..."},
    {"node_id": "m1", "section_id": "s1_threshold", "funnel_role": "merge",
     "cell_ref": "c05", "atmosphere_ref": "..."}
  ],
  "edges": [
    {"from": "s1_entry", "to": "s1_lane_a", "kind": "walk", "port_id": "east", "one_way": false},
    {"from": "s1_lane_a", "to": "m1", "kind": "walk", "port_id": "north", "one_way": false},
    {"from": "s1_entry", "to": "s1_lane_b", "kind": "portal", "portal_id": "p0",
     "destination_basin": "s1_threshold", "reads_as": "shortcut", "one_way": true}
  ],
  "merge_points": [
    {"merge_id": "m1", "section_id": "s1_threshold", "incoming": ["s1_lane_a", "s1_lane_b", "s1_lane_c"],
     "next_section": "s2_drift", "next_section_entry": "s2_entry"}
  ]
}
```

The concrete JSON schema is a pilot deliverable, not created here. The
invariants below are the contract it must encode.

### 3.3 Seeded and deterministic construction

Use independent keyed streams rather than one sequential RNG so a change to one
section cannot reroll unrelated sections, mirroring the existing `gmap_reverb`
pattern:

```text
draw(seed, attempt, stream, id) =
    int(sha256(f"{seed}:{attempt}:{stream}:{id}")[:16]) / 2**64
```

Recommended streams:

- `funnel:graph-0.1.0:section:<section_id>` — branch width, loop budget;
- `funnel:graph-0.1.0:lane:<section_id>:<lane_index>` — lane length/props;
- `funnel:graph-0.1.0:merge:<section_id>:<merge_id>` — merge room choice;
- `funnel:graph-0.1.0:portal:<section_id>:<portal_id>` — portal role/basin
  choice (not random free teleport);
- `funnel:graph-0.1.0:landmark:<section_id>` — landmark placement.

Construction skeleton per section:

1. Start at the previous merge (or spawn for section 1); draw
   `branch_width` in `[min, max]` from the section stream.
2. Create `branch_width` internally distinct lanes from the entry; each lane
   has a target length in graph steps and an atmosphere signature drawn from
   the section palette (light level, bed, landmark cue). At least one lane
   carries the section landmark or a view of it.
3. Add optional cross-links between lanes (same `section_id`, bidirectional)
   so that exploring one lane can spill into another without dead-ending.
4. Draw `loop_budget` return loops (a branch pocket returns to its lane or to
   another pre-merge node), so a curious detour is never a one-way trap.
5. Place portal shortcuts as **alternative edges inside the same basin**;
   portals may be one-way teleports but their destination basin is always the
   same section or its exit merge, and the destination is also reachable by a
   walk path (except for deliberate visual-only threshold effects, which are
   not navigation edges).
6. Merge all lanes at `exit_merge`; the merge room is the only place that
   connects forward to the next section’s `entry_merge`. If multiple portals
   are visible in the hub, all their destinations belong to the same funnel
   basin or the same next merge.
7. Verify invariants (below) with a validator; if a draw fails a constraint
   (for example a lane has no legal placement), increment `attempt` and
   regenerate the whole section keyed by the new attempt. Record `attempt` in
   the graph id/output; never silently mutate a committed graph.

Determinism checks: canonical JSON with sorted keys; sorted option arrays before
indexing with keyed draws; no `time`, frame count or hash-map iteration order
in the generator; generate twice and compare SHA-256; check that changing a
module’s atmosphere metadata does not change another module’s draw unless the
pinned metadata set changes (a graph version bump updates the plan/hash).

### 3.4 Graph invariants (machine-checkable)

| Rule | Check |
|---|---|
| **Reachability** | Every non-void node is reachable from its section entry, and can reach the section exit merge. |
| **Convergence** | For every walkable node in a section, the set of reachable next-section entry nodes equals the one designated `next_section_entry` (or designated equivalent merge set). Every port path from a branch eventually merges. |
| **Bounded choice** | Chosen `branch_width` is within the section `[min,max]`; each decision node has at least 2 and at most `branch_width` outgoing choices. |
| **No one-way traps** | Every walk edge is bidirectional unless marked `portal`; a one-way portal must land in the same section basin or the designated next merge, and its destination must also be reachable by a walk edge from the portal’s source basin. No edge requires a key/flag/switch to progress. |
| **Dead-end rule** | A graph dead end is permitted only as a `rest`/`landmark` alcove with a return edge to the same basin; there is no terminal dead end before the final exit. |
| **Merge spacing** | Every branch can reach a merge within `max_steps_to_merge` graph steps; no merge is reachable only by backtracking through a previous section. |
| **Portal semantics** | Every portal has `destination_basin`, `reads_as` in `shortcut`/`crosslink`/`return` (never `gate`), and a `visible_cue` tying it to the section’s light/sound language. |
| **Determinism** | Same `(seed, attempt, generator_version, metadata_pins, atmosphere_plan_ref)` produces byte-identical canonical graph output; no unseeded randomness. |
| **Mutation safety** | In atmosphere-navigator mode, #209 door re-roll/follower edits must not remove the last edge from any reachable node to the section exit merge; for the pilot they are disabled/pinned (see §4.3). |
| **Atmosphere consistency** | Every node/edge references a valid atmosphere record/section; section arc tags match §5; no node has a `funnel_role` absent from the proposal vocabulary. |

### 3.5 How portals read as free choice

The experience problem with a portal is that a player can read it as a trick or
a gate. The graph rule is therefore not just topology; it is presentation:

- **All visible exits are real.** At a decision point, every visible doorway
  or portal has a valid destination in the same funnel basin. No decorative
  door is locked to force one route.
- **Different path, same destination.** Lane A may be a short dark corridor,
  lane B a brighter loop with a landmark, lane C a portal shortcut. All three
  end at `m1` or are guaranteed a walk/portal path to `m1`; the player is not
  being graded on choosing correctly.
- **Portals are shortcuts/crosslinks, not punishments.** A portal is one-way
  only when it carries the player forward or sideways inside the same basin;
  it never returns them to an earlier section or removes visited progress.
  Arriving through a portal shows the same next-merge landmarks and sound bed,
  so the choice reads as “another way through”, not “wrong door”.
- **No UI arrows or objective markers.** Direction comes from light contrast,
  the ambient bed/stinger, sightlines to landmarks, and subtle cue placement
  (for example a low resonance in the same direction as the next merge). If the
  player wants to explore a side lane, the reward is atmosphere and a loop,
  not a key that unlocks the only exit.
- **Backtracking stays open.** Walk edges are bidirectional; the player can
  always retrace and choose another lane, and can still reach the same merge.
- **Portals overlay maps, not replace them.** A portal edge is an additional
  route in the graph; the walk route remains. This avoids the #408 finding
  that Luanti portals are teleporters with random destinations and no
  reachability guarantee.

### 3.6 Relationship to #209 and #204

The #204 reverb layer already uses per-cell keyed draws and keeps map metadata
separate from runtime state. The #209 proposal (mutating maze) adds runtime
overlay edits (lamp/flicker, reverb, wear, surface variants) and door re-roll
with a fixed cap (`MAX_REROLLS_PER_RUN = 3` in the proposal’s decided scope),
content-pinned islands, static exit and default-off breadcrumbs. For the
atmosphere navigator, the funnel graph is the committed base; in pilot mode the
#209 mutations are **disabled or pinned to content that preserves the funnel
basin**. If later enabled, an edit must pass the same reachability/convergence
validator: a door re-roll may change the shape of the path inside the section
but must not create a one-way trap or move the section’s designated merge.
This is a design constraint for #209 integration, not an implementation claim.

---

## 4. Cross-engine expression: one metadata file, two adapters

### 4.1 Shared rules

One authored metadata record drives both implementations through a tiny,
versioned **atmosphere plan** (derived from module metadata + funnel graph +
seed) that contains, per section/node/portal: light tier/colour/flicker seed,
ambient bed id/gain/profile, reverb target, mood tag, section id, funnel role,
cues and optional particles. Engine adapters only translate units/lookups; they
do not decide art direction or random values. A deterministic plan hash is
logged by both engines.

The two engines have real capability differences (documented in #408 and
#414). The mapping table states them plainly rather than promising parity.

### 4.2 Luanti expression (5.18.1 / `backroomtest` a25 runtime context)

Luanti is the cheap feel prototype, not a PSX shader parity target.

- **Light level.** Node definitions carry `light_source` (`0..14`, maximum
  `core.LIGHT_MAX = 14`). Map tiers to integers, for example `dark=3`,
  `dim=6`, `normal=10`, `bright=14` (or existing fluorescent `14` for main
  lamps). Use `paramtype = "light"`, `sunlight_propagates = false` for interior
  rooms, and `player:set_lighting(...)` (saturation, exposure/bloom controls
  that depend on the client’s post-processing settings) or fog for a coarse
  ambient floor. Node light is quantised and propagates through nodes; it is not a
  continuous point-light energy. A handheld flashlight is not a built-in
  wielded-item light in this API version: implement it as a mod-managed
  air-like, non-pointable node (`light_source` 10–14) moved in front of the
  player along the look vector or at the player’s feet, or as an approved
  dynamic-light mod. The metadata `light.flashlight` only selects whether that
  helper exists, never a gate.
- **Light colour.** Luanti has no per-node RGB light colour in the documented
  Lua API. Approximate with lamp texture/emissive tile colour, coloured-glass
  facades, `player:set_lighting({saturation=...})` and fog colour; record
  `color_temp_k` in the plan so the Godot version and operator comparison use
  the same target. Do not claim colour parity.
- **Flicker.** Node `light_source` is fixed per definition; implement the
  seeded 8 Hz pattern by swapping between lit/dim/dead node variants in a
  globalstep or `core.after` scheduler, driven by elapsed time and the keyed
  `seed_id` (for example 32 steps at 0.125 s = 8 Hz, dim factor 0.08, same
  pattern as Godot). Avoid `math.random` at runtime; derive from the seed in
  metadata.
- **Ambient sound bed.** `core.sound_play(SimpleSoundSpec, parameters)` with
  `loop = true`, `to_player = name`, `gain` and `fade`; sound groups use
  `name.ogg` files. Crossfade beds with `core.sound_fade(handle, step, gain)`
  (or stop/start at a section merge with a short fade). Luanti has no
  documented reverb/low-pass bus graph in the Lua API. Approximate reverb by
  baking wet tails into the loop, or shipping dry+wet stems and crossfading
  them; approximate occlusion with `max_hear_distance` and pre-filtered stems.
- **Positional cues/footsteps.** `core.sound_play` with `pos`, `object`,
  `max_hear_distance`, `gain`, `pitch`; node `sounds = {footstep=...}` for
  surface-dependent footfalls. Map `sound.cues` to short-lived positional
  sounds at named sockets/objects. `core.sound_stop`/`core.sound_fade` manage
  transition tails.
- **Fog/sky.** `player:set_sky({type="plain", base_color=..., clouds=false,
  auto_dim_skybox=false, fog={fog_distance=..., fog_start=..., fog_color=...}})`
  is the documented 5.18.1 shape. Use `"plain"` interiors with fog color from
  the section palette; hide clouds in enclosed rooms. This is a per-player
  client view setting, not world geometry.
- **Particles.** `core.add_particlespawner(definition)` with `amount`, `time`,
  `minpos`/`maxpos`, `minvel`/`maxvel`, `minacc`/`maxacc`, `minexptime`/
  `maxexptime`, `minsize`/`maxsize`, `texture`, collision flags. Use low-count,
  nearest-filtered sprites for dust/haze; delete with
  `core.delete_particlespawner(id, player)` on section exit.
- **Shader/look.** Luanti offers low-resolution nearest textures, fog,
  palette limits and optional client shaders, but no per-node shader graph.
  `mip_map=false`, `anisotropic_filter=false`, low `fsaa` and 16 px textures
  are the coarse feel control; never claim PSX shader parity.

### 4.3 Godot PSX expression (`godot_walk`, Godot 4.6.3)

- **Lights.** Generated lit rooms already use `OmniLight3D` per fixture, range
  `6.0 m`, shadows disabled, `light_cull_mask` per room layer so light does not
  bleed through thin walls; tier energies are `dim=0.45`, `normal=0.9`,
  `bright=1.35` (`shape_room_lighting.gd`). `temperature_color(kelvin)` maps
  `color_temp_k` to light colour and emissive lamp material. `MazeLightController`
  (#232/M2) can swap a lamp between `on`, `flicker` and `dead` in place without
  rebuilding the map; `MazeExitThreshold` shows the established bright
  landmark precedent (threshold light energy 2.4, fill 1.5, lifted emissive
  surfaces).
- **Flicker.** `shape_room_lamp_flicker.gd` is a seeded 8 Hz, 32-step pattern with
  `STEP_SECONDS = 0.125`, `DIM_FACTOR = 0.08`, 28% dim probability, driven by
  elapsed time so frame rate does not alter it. Use the metadata `seed_id`
  (keyed stream) to produce the RNG seed; both engines can use the same 32-bit
  pattern.
- **Ambient/room tone and buses.** `project.godot` is frozen, so create buses
  in code as existing scripts do: `Footsteps` owns the #205 stock
  `AudioEffectReverb`; `Follower` owns a 1600 Hz low-pass and pooled
  `AudioStreamPlayer3D` cues; #82’s ambient/room-tone track is still open and
  explicitly must stay separate from `Footsteps`. The atmosphere pilot should
  add an `Ambient` bus in code (loop beds, `AudioStreamPlayer` or 3D emitters),
  with per-section crossfade and an optional `AudioEffectReverb` or low-pass
  driven by the same acoustic mapping. Keep `Master` default route untouched.
- **Acoustics.** `RoomAcousticProbe` casts 12 horizontal rays (20 m) plus one up
  ray at about 4 Hz and maps enclosure metrics to `room_size`, `damping`,
  `wet`, `predelay_msec`; `RoomReverbBus` eases those into one stock
  `AudioEffectReverb` on `Footsteps`, with per-cell `reverb_enabled` metadata
  from gmap `reverb` (spawn cell dry; keyed per-cell draw). The ambient bus
  should reuse the same probe/mapping rather than inventing a second acoustic
  truth. #209 can flip a room’s reverb flag at runtime via
  `set_room_reverb(cell_id, enabled)`; the pilot pins or disables mutations.
- **#213 placeholders.** Wall-material absorption is still an open research
  issue; every profile/metadata absorption field must remain `status:
  "unknown"`, `source: "#213"` until measured. The #213 options under
  consideration (ray-hit material tags feeding per-band absorption, offline
  baked impulse responses, or deferring material absorption) are not selected
  or implemented here. Do not fabricate coefficients in `atmosphere` records.
- **PSX shader and lighting limits.** Library-room shaders use the pinned URSC
  1.5 subset (`8cd971d`): `library_psx_vertex.gdshader` and
  `library_psx_textured.gdshader` define `UNSHADED` and `FOG_DISABLED`;
  globals default nearest filtering, affine off in `project.godot`, vertex snap
  1. Generated lit rooms use `SHADING_MODE_PER_VERTEX` and real OmniLights.
  The compute post-pass `PsxPostEffect` (pixel grid, colour quantisation, Bayer
  dither; assembly uses `pixel_size=3`, `color_levels=24`, `dither_strength=1`;
  presentation scene uses `4/16/1`) runs after the scene. Consequence: on
  unmodified library rooms, dynamic lights and Environment fog do **not** shade
  the URSC meshes. The navigator must either use generated per-vertex rooms for
  light/fog-driven sections, or introduce an operator-approved opt-in lit PSX
  material variant in a separate issue (see #263). Do not silently replace the
  frozen material language.

### 4.4 Mapping table: one metadata field → Luanti → Godot PSX

| Metadata field | Luanti expression | Godot PSX expression | Limit / acceptance note |
|---|---|---|---|
| `atmosphere.section_id` | Section lookup in Lua; chooses schematic/biome set, sky/fog, bed handles | Section lookup in assembly; chooses cells, environment, beds, cues | Graph assignment is authoritative; both log plan hash + section id. |
| `atmosphere.funnel_role` | Node/tag in mapgen placement and cue schedule; no locked-gate behavior | Cell role/meta and cue/light defaults; merge/exit handling via assembly/exit code | Validate with graph invariants; never map to a key/flag requirement. |
| `atmosphere.mood_tag` | Lookup table to palette/light tier/fog/bed/profile | Lookup table to palette/ambient/light/bed/profile | Authoring tag only; not measured. Existing `profile.mood` numbers stay separate. |
| `light.level_tier`, `intensity_0_1` | `light_source` int 0–14 (dark 3 / dim 6 / normal 10 / bright 14), `paramtype="light"`, `sunlight_propagates=false`; `player:set_lighting(...)` only for client-side saturation/exposure/bloom (client settings permitting) | `OmniLight3D.light_energy` tier (`dim 0.45`, `normal 0.9`, `bright 1.35`), `omni_range=6`, shadows off, `ambient_light_energy` (`0.2` lit / `0.8` unlit) | Coarse parity only; Luanti quantised propagation vs Godot continuous point lights. Library URSC rooms are unshaded until an opt-in lit variant exists. |
| `light.color_temp_k`, `color_hex` | Approximate via emissive tile/lamps texture tint, coloured glass, `player:set_lighting` saturation/exposure where enabled, fog color | `ShapeRoomLighting.temperature_color(k)` sets `OmniLight3D.light_color` + lamp emission | No native per-node RGB light in Luanti 5.18.1 API; record same target, compare outcome not exact RGB. |
| `light.flicker` | Node variant swaps lit/dim/dead on elapsed-time schedule from keyed `seed_id` | `shape_room_lamp_flicker.gd`: 8 Hz, 32 steps, dim 0.08, seeded RNG; `MazeLightController` on/flicker/dead | Use elapsed time, not frames; same seed stream; node swap cost in Luanti to measure. |
| `light.fixtures` | Lamp node positions/roles; light node itself is the fixture | Lamp mesh + `OmniLamp_%02d` OmniLight; fixture state/role | Fixture coordinates differ by module scale/placement; plan uses cell-local coordinates. |
| `light.flashlight` | Mod-managed air-like light node moved with player/look; `player:set_lighting`; no built-in wielded light | Optional `SpotLight3D`/`OmniLight3D` attached to player head (new script; `player.gd` frozen) | Not needed for gates; any flashlight behavior is extra, not a navigation requirement. |
| `particles` | `core.add_particlespawner` definition; `core.delete_particlespawner(id, player)` | `GPUParticles3D`/`CPUParticles3D` or authored haze quads; nearest texture/additive | Keep low count for PSX and CPU fallback; not tested in this research. |
| `fog/sky` | `player:set_sky({type="plain", base_color=..., clouds=false, auto_dim_skybox=false, fog={fog_distance, fog_start, fog_color}})` | `WorldEnvironment` `Environment`: `background_mode=BG_COLOR`, `background_color`, `fog_enabled`, `fog_light_color`, `fog_density`, `fog_sky_affect` | `FOG_DISABLED` in library URSC shaders; use generated/lit variant for visible fog; no claim on unshaded modules. |
| `sound.ambient_bed.bed_id`, `gain_db`, `loop_seconds` | `core.sound_play({name=bed, gain=...}, {loop=true, to_player=name, fade=...})`; `core.sound_fade(handle, step, gain)` for crossfades | New `Ambient` bus in code; looped `AudioStreamPlayer`/players; `volume_db`/`fade` crossfade; keep separate from `Footsteps`, `Follower` | #82 open; original/licensed beds only. Luanti OGG sound groups vs Godot stream resources; do not copy reference audio. |
| `sound.ambient_bed.profile` (`loudness_lufs`, `centroid_hz`, `band_hint`, `stereo_width_0_1`, `arc`) | Asset authoring/selection constraint only; same loudness target and arc baked into loop or scripted envelope | Asset authoring/selection constraint only; same target enforced by playback gain/volume automation | Profile is data, not a filename; no audio file content in metadata. |
| `sound.reverb` (`wet`, `room_size`, `damping`, `predelay_msec`, `enabled`, `source`, `absorption_status`) | No reverb bus API; approximate with baked wet tails or dry/wet stems crossfaded (`sound_fade`); #213 absorption not implemented | `RoomAcousticProbe` + `RoomReverbBus` on `Footsteps`; reuse mapping on `Ambient`; per-cell `reverb_enabled` wins; #213 absorption placeholder | No exact RT60 parity. Absorptions stay `unknown` (#213). |
| `sound.cues` (`cue`, `socket_id`, `direction`, `gain_db`, `max_hear_distance_m`) | `core.sound_play({name=..., gain=..., pitch=...}, {pos=..., max_hear_distance=...})`; node `sounds.footstep` for surface steps | `AudioStreamPlayer3D` pool (`Follower` low-pass example) or `AudioStreamPlayer`; attach to socket/fixture; ray/room routing by section | Spatial falloff differs by engine; compare cue audibility/localization in operator walk. |
| `sound.occlusion` (`mode`, `lowpass_hz`) | No DSP filter API; approximate with `max_hear_distance` and pre-filtered stems | `AudioEffectLowPassFilter` bus (Follower uses 1600 Hz) or player-side filter; wall material absorption awaits #213 | Pilot starts with `none`/`wall_muffle` asset approximation; no measured claim. |
| `section_id` + `funnel_role` in graph | Lua reads generated funnel plan; places schematics/cells; portals restricted to same basin; assigns biome/sky/light/cues | `GenerativeMapAssembly`/map generator reads same plan; cells/modules and portals assigned; section merge/exit handling | One plan file drives both; graph invariants tested before either engine loads it. |
| PSX look controls (not a metadata field; shared const) | Low-res nearest textures, no mipmap/anisotropic, low fsaa, fog; client shader override only | URSC PSX shaders (`UNSHADED`, `FOG_DISABLED`), globals nearest/affine-off/vertex-snap, per-vertex lit materials, `PsxPostEffect` 3/24/1 or 4/16/1 | Different budgets; Luanti is feel control; no shader parity claim. |

**Acceptance for “one metadata drives both”:** a readback script in each
engine dumps the effective runtime values at spawn and at section/merge
checkpoints (section id, funnel role, light tier/colour/seed, bed id/gain,
reverb targets/enabled, cue ids, portal destination basin). The dumps are
compared against the derived atmosphere plan; differences are explained by
the documented engine limits above, not hidden by ad hoc overrides.

---

## 5. Pacing and arc across 3–4 sections (~30–45 min)

The reference takes about 45 minutes one-sitting. Our target is a single
continuous walk, **typically 37 min, accepted range 30–45 min**, with four
sections and a 3-section fallback (merge S1 into S2, or fold S4 into S3). Times
include lingering/looking; at the existing 4 m/s walk speed, pure traversal is
much shorter, so the budget assumes exploration, backtracking loops and dwell.

### 5.1 Four-section arc

| Section | Time (min) | Share | Space / scale | Light & colour | Sound bed / cues (original profiles) | Reverb / acoustics | Mood tags | Funnel shape |
|---|---:|---:|---|---|---|---|---|---|
| **S1 — Threshold / Arrival** | 6–8 (typ. 7) | ~18% | Small-to-mid rooms, low ceilings (2.4–3.2 m), close walls, first glimpse of a lit landmark; 120–180 m path | Dim warm yellow, 0.45–0.6 tier, sparse 8 Hz flicker (12–15% lamps), sealed dark gaps; one warm guide lamp visible from spawn | Steady sub/low drone (`change the system`-like: 0–120 Hz heavy, −30 LUFS, almost mono, no silence) with rare short bowl-resonance punctuation (`bowls`-like); one directional hum cue toward first merge | Dry-to-mid: `wet` 0.25–0.4, `room_size` 0.4–0.55, spawn dry | `liminal_calm`, `unease` | Entry `m0`, branch width 2–3, 1 loop, 1 landmark, merge `m1`; 2–3 visible exits all reach `m1` |
| **S2 — Drift / Golden Expanse** | 10–14 (typ. 12) | ~32% | Scale opens up: tall rooms 4–6 m, longer sightlines, broad repeating bays, first strong landmark silhouette; 250–400 m path plus loops | Brighter warm/amber, 0.6–0.75 tier, colour temperature 3800–4500 K, a few dead lamps, gentle pulsing/steady fixtures; wide fog depth in open bays | Long low-mid plateau (`endless golden dunes`-like: 43/57% sub/low-mid, centroid ~160 Hz, wide-ish stereo, 10 s swell/plateau/fade loop); bowl cues at branch landmarks; low ambient particle dust | Wetter and larger: `wet` 0.45–0.65, `room_size` 0.65–0.8, `damping` 0.5–0.65; probe maps rooms as you walk | `curiosity`, `awe` | Branch width 3–4, 2 crosslinks, 2 loops, merge `m2`; landmark view visible from at least two lanes; all exits reach `m2` |
| **S3 — Pressure / Light Finding a Way** | 9–13 (typ. 11) | ~30% | Contraction and contrast: narrow/dark connectors alternate with tall lit voids; stair/ramp or floor-level change optional; 200–350 m path; strongest sightline landmark is a bright shaft/ring | Higher contrast, mix of dim and bright local pools, more 8 Hz flicker and dead lamps, occasional cold blue-white accent against warm ambient; fog cuts long views in connectors | Shorter, louder, mid-low tonal pressure: `light finding a way`-like stinger (140–520 Hz stack, ~−7 LUFS gated, 20–25 s active, then cut) at section entry/landmark; `rim extinction`-like wide decorrelated swell (−12.5 LUFS, 99 s, slow rise to ~52 s) under mid-section; rhythmic flux cues guide merges | Variable: dry narrow connectors (`wet` 0.2–0.3) vs wide wet voids (`wet` 0.55–0.7, `room_size` 0.75–0.85); transition crossfade 0.5 s | `dread`, `awe` | Branch width 3–4, portal shortcuts inside same basin, 1–2 loops, merge `m3`; portal visible as equal choice, no locked doors; all paths reach `m3` |
| **S4 — Release / Epilog** | 5–9 (typ. 7) | ~19% | Scale releases: descending ceiling or long exit corridor toward the static exit threshold; 100–180 m path; final merge is calm and legible | Stable warm light rising slowly to a bright threshold then falling slightly toward exit; fewer flickers, more steady fixtures; final bright exit landmark (reuse #233 exit treatment in pilot) | `epilog`-like slow build to one peak around 55–65% of section then long fade/silence; sparse low bowls; quiet after the peak so footsteps and room tone return | Large soft tail in first half (`wet` 0.5–0.65, `room_size` 0.8), easing dry/bright near exit | `release`, `safety` | Branch width 2–3, no new forks after final merge `m4`, single static exit; 1 optional rest alcove with return edge; all routes end at exit |

**Cumulative shape:** quiet steady entry → long open plateau → tighter, louder,
wider-stereo pressure with portals → slow decrescendo and bright exit. Light
and sound are anti-correlated at the section transitions (S2 bright/warm, S3
contrasty/cooler; S3 loud, S4 releases) so the player feels arrival without a
sign or a gate. The four-section total is **37 min typical (range 30–45)**:
`7 + 12 + 11 + 7 = 37`; minimum `6 + 10 + 9 + 5 = 30`; maximum
`8 + 14 + 13 + 9 = 44` (cap at 45).

### 5.2 Three-section fallback

If the pilot budget is tighter, use **S1 + S2 merged as “Arrival & Drift”**
(14–18 min, branch width 3, 2 merges) → **S3 “Pressure”** (10–14 min) →
**S4 “Epilog”** (6–9 min), total 30–41 min. This preserves the same quiet →
open → pressure → release arc, but loses the clean first threshold lesson.
Prefer four sections for the first operator walk because it gives four clear
dwell-time and transition measurements instead of three.

### 5.3 Pacing rules

- **No passive intro longer than ~90 s.** Unlike the reference’s long opening
  sequence, the pilot spawns the player in a small interactive vestibule with
  a slowly revealed guide light/sound; the player can move immediately.
- **No hard one-way gates.** Every section transition is a merge room with at
  least two visible prior routes; forward progress never depends on a switch,
  key, or locked door.
- **Dwell-friendly.** Each section has at least one landmark or rest alcove
  with a return edge; operators are expected to stop and listen. Time budgets
  count dwell, not just shortest path.
- **Transitions are crossfades, not cuts.** Keep light/fog/bed continuous over
  ~0.5–1.5 s through the merge room; avoid abrupt scene cuts unless a section
  boundary is explicitly a new map load (pilot should use one contiguous
  graph if possible).
- **One-sitting feel.** The reference has no save; the pilot can keep a single
  walk session in mind (the existing Godot `R` restart is a debug convenience,
  not a save system). Do not add mid-run saves that weaken the arc.

---

## 6. What to measure in operator walks (not just FPS)

FPS/frame time is one row, not the acceptance. Record a timestamped walk log
(JSONL at ≥10 Hz or on each move step) with `position`, `yaw`, `cell_id`,
`section_id`, `funnel_basin`, `funnel_role`, chosen `port_id`/`portal_id`,
merge arrival, stall events, and the effective light/bed/reverb state. Pair it
with a short structured debrief.

### 6.1 Mechanical / navigation metrics

| Metric | Why it matters | How to compute |
|---|---|---|
| Section dwell time and total walk time | Pacing vs 30–45 min target | First/last timestamp per `section_id`; compare to §5 ranges |
| Path length vs straight-line displacement | Looping vs progress; detects maze thrash | Sum horizontal step distances; ratio to spawn/merge displacement; per-section |
| Choice distribution at decision hubs | Are branches real or ignored? | Count entries per outgoing edge at each hub; branch entropy; % of hubs with ≥2 used choices |
| Time to first merge / merge-to-merge travel | Is the funnel readable? | Timestamp of first passage through each `merge_id`; alert if a branch takes > `max_steps_to_merge` equivalent or > section budget |
| Backtracking / loop usage | Free exploration without traps | Count edge reversals and visits to loop/rest alcoves; distinguish deliberate backtrack from thrash (repeated crossings without new nodes) |
| Portal usage vs walk usage | Portals read as free choice, not forced | Count `portal_id` traversals, entry-side decision, and whether destination basin equals plan; compare portal vs walk path time |
| Stuck / rescue events | Geometry or guidance failure | Steps with near-zero displacement for >5 s pressed against a boundary; collision/nav resets; operator-reported dead ends |
| Plan adherence | Did the runtime match the graph? | Compare logged `section_id`/`funnel_role`/`portal destination` and plan hash to atmosphere plan |

### 6.2 Frame and resource metrics

- Frame-time distribution: median, p95, p99, 1% low/0.1% low, and worst hitch,
  not only average FPS. Include memory (RSS), GPU VRAM peak/after, load times
  at section transitions, shader compile hitches, and audio underrun count.
- Run the same seed on the same hardware for Luanti vs Godot as a paired
  control, and during the operator walk capture only a lightweight metrics log
  (not a full profiler causing its own hitch).

### 6.3 Audio metrics

- Per-section integrated LUFS and short-term loudness, peak dBFS and clipping
  count, plus measured bed gain at section entry and during crossfade.
- Bed crossfade continuity (no drop/click/gap), reverb tail decay time/level
  relative to the dry room, `Footsteps`/`Ambient`/`Follower` bus separation
  (no accidental doubling), cue audibility/localisation (can the operator point
  toward the next merge with eyes closed or in the dark?), and footstep
  surface-timbre match. Compare against the target profiles in §1.2 without
  claiming exact loudness parity between engines.
- Record whether the operator uses headphones (recommended) and any reported
  harshness/compression/fatigue. Keep volume controls functional; no clipping.

### 6.4 Light, colour and visibility metrics

- Capture the route at fixed intervals/checkpoints after an operator-approved
  run: mean luminance, luminance percentiles, black-pixel fraction, overexposed
  fraction, dominant colour clusters (warm/cool balance), and palette change
  over time/section.
- Measure flicker rate/duty from the actual capture or runtime log (verify the
  8 Hz seed pattern matches the plan, and check for photosensitivity/harsh
  strobing; keep duty low and avoid full-screen flashes).
- Landmark visibility: at each decision hub, can a fresh observer see/name the
  landmark or directional cue? Sightline distance through fog, whether a
  branch is readable before entering, and whether the exit merge is discoverable
  without UI.
- Affordance audit: every visible doorway/portal has a real destination; no
  locked-looking door reads as a gate; no route depends on a hidden switch.

### 6.5 Operator experience measures

Ask the operator after a **blind first walk** (no route briefing), then compare
with a second walk or another seed:

- Confidence in direction at each decision (1–5) and whether the choice felt
  free or forced (1–5).
- Where did you turn, and why (light, sound, sightline, scale, landmark,
  curiosity, fatigue)? Ask for a short free-recall map of the sections.
- Mood ratings per section (`calm`, `unease`, `dread`, `curiosity`, `awe`,
  `safety`, `release`, 1–5) and overall “did this feel like one arc?”
- Comfort: motion sickness, flicker discomfort, loudness/fatigue, desire to
  stop or hurry; perceived length vs actual 30–45 min.
- One concrete comparison: same seed in Luanti prototype and Godot PSX slice;
  which guidance cues survived the coarse-to-PSX translation, which broke?

Acceptance for the pilot is not a single score. It is a readable report with
per-section timings, branch usage, stuck events, frame-time tails, LUFS/reverb
measurements, landmark recall, and the operator’s free-vs-forced judgment.

---

## 7. Pilot plan (fits one or two loop issues)

The pilot uses the existing Luanti runtime at
`/mnt/sharedOs/backrooms-track-a-runtime/luanti/` and the existing Godot
project; it requires **no new installs/downloads**, no catalog edits and no
frozen-file edits. All new files are separate proposal/pilot artifacts, never
adopted into the catalog without a later operator bump. Any reference or
engine capture uses `godot_walk/scripts/virtual_display.sh` on a private
display, records `--guard-out`/`--record`, and stops if the #346 guard fails or
other jobs hold the GPU. Never set `OPERATOR_WINDOW=1`; never target `:1`.

### Issue A — metadata + deterministic funnel planner (one loop issue, CPU only)

**Scope:** add a standalone proposal folder (for example
`godot_walk/experiments/atmosphere_navigator/` with no changes under frozen
paths) containing:

1. The `module-metadata-1.3.0` schema proposal (or a standalone
   `atmosphere.schema.json` draft) and a validator for a fixture module record;
   no writes to `godot_walk/room_catalog/`.
2. `funnel_graph.py` (or equivalent) implementing §3 keyed streams, section
   generation, 4-section and 3-section presets, canonical JSON, and the §3.4
   invariant validator (unit tests for seeds, branch width, convergence, no
   one-way traps, portal basin rule, byte determinism, mutation-safety checks).
3. An `atmosphere_plan.json` derived from the graph plus a small fixture set of
   existing module metadata hashes (pinned read-only; no catalog mutation) and
   a human-readable graph/SVG or markdown table for review.
4. A short README with exact test commands and results.

**Acceptance:** schema fixture validates; all invariant/unit tests pass; two
runs of the same seed produce identical bytes; a different seed changes the
graph while preserving all invariants; `check_versions.sh` (three checks) and
the full `pytest godot_walk/scripts -q` suite pass; no frozen/catalog file
changed. **Stop:** any need to edit catalog/chain/version table or adopt code
requires a separate operator-approved bump and is not in this issue.

### Issue B — cross-engine Section-1 vertical slice + operator walk (one loop issue)

**Scope:** implement one small section (prefer **S1 Threshold**, 6–8 min or a
shortened 3–4 min smoke slice for the first pass) from the Issue A plan in
both engines:

1. **Luanti:** a read-only test mod/world under the runtime directory (not
   committed), parsing the same `atmosphere_plan.json` with `core.parse_json`;
   mapgen/room placement for S1 with `light_source` tiers/flicker variant
   swaps, one steady original bed loop, bowl cue, fog/sky per section, optional
   dust particles, and mod-managed flashlight off/optional. Dedicated-server
   headless emerge check: nodes/light levels/cue metadata/portal destinations
   match the plan; no GPU needed for this check.
2. **Godot PSX:** a separate pilot scene/script (new paths; no library room or
   `player.gd`/`project.godot` edits) using generated per-vertex lit rooms or
   the existing assembly, reading the same plan for S1: lamp tier/colour/flicker
   seeds, ambient bed on a code-created `Ambient` bus, room reverb via the
   existing probe pattern, exit threshold treatment optional, PSX post pass.
   Headless state check (no window) and, only if guard permits, a private
   display capture through `virtual_display.sh --backend xvfb --guard-out ...
   --record ...`.
3. **One short operator walk** on the operator’s own desktop using the
   existing operator path; capture the §6 metrics log and debrief; if the
   operator wants the full 4-section walk, schedule it after the slice passes.

**Acceptance:** all three engine checks (Luanti headless plan readback, Godot
headless readback, guarded visual/audio capture if allowed) pass; operator
walk report covers timing, branch usage, stuck events, frame-time tails,
loudness/reverb/cue checks and free-vs-forced judgment; three version checks and
full suite pass; no frozen/catalog/asset copy. **Stop/blocker:** if the #346
guard fails or other jobs hold the GPU, skip the capture and record it under
Blocked on operator; do not override. Do not claim completion of the full
4-section experience from a section smoke slice; no catalog admission.

**Effort/fit:** Issue A is one CPU-only loop; Issue B is one bounded loop with
Luanti + Godot smoke slice and one operator walk. Full 4-section production
mapping, catalog metadata adoption, #213 absorption implementation and #209
mutation integration remain separate future issues after operator review.

---

## Blocked on operator

### 1. Reference game frame/palette capture (stopped by run direction)

- **Path:** `/mnt/sharedOs/backrooms-track-a-runtime/reference-games/fugue-in-void/`
  is present with the Linux build and soundtrack; nothing was installed or
  downloaded during this run.
- **Guard check:** `python3 /mnt/sharedOs/backrooms-track-a-runtime/luanti/guard_precheck.py
  --out /tmp/issue416-guard.json --applies-to "issue 416 reference capture check"`
  exited 0 with numeric values: free VRAM **9.761 GiB** (floor 8),
  total available RAM including reclaimable ZFS ARC **43.135 GiB** (floor 32),
  own GPU processes **0**. However, the same reading showed **2 active
  `solidcraft` GPU compute processes** (494 MiB and 200 MiB; total GPU used
  2.233 GiB), and 25 `solidcraft` processes were recorded by the guard. That
  matches the run-direction condition “other jobs currently hold the GPU”,
  and is at least ambiguous with respect to a clean capture run.
- **Action taken:** I did **not** launch the game, did not call
  `virtual_display.sh` to start a display, and captured no frames or game
  audio. No window was opened on `DISPLAY=:1`. Analysis in §1.2 is CPU-only
  soundtrack analysis.
- **Needed to unblock:** confirm the GPU is clear (no active compute jobs,
  guard still reports ≥8 GiB free VRAM / ≥32 GiB available RAM), then run the
  reference game only through
  `godot_walk/scripts/virtual_display.sh --backend xvfb --guard-out <record>
  --record <record> -- <game command>` on the private display; capture at a
  fixed interval and measure palette/luminance/flicker over time. If the
  operator decides the `solidcraft` processes are acceptable, that is an
  explicit operator decision, not an agent override.

### 2. Proposal decisions needed before adoption or pilot

1. **Schema/chain/catalog bump:** approve or revise
   `module-metadata-1.3.0` optional `atmosphere` block and the future minor
   schema/chain/catalog bump path (`chain-6`, new immutable metadata records).
   Nothing is changed in this issue.
2. **Pilot authorisation:** choose the one- or two-issue pilot scope (§7),
   including whether Luanti runtime files/worlds may be created under
   `/mnt/sharedOs/backrooms-track-a-runtime/luanti/` and whether the operator
   wants a full S1 walk or a shorter smoke slice first.
3. **Audio provenance:** #82 ambient beds are still unimplemented and no
   ambient audio is committed. Decide whether pilot beds are original
   procedurally synthesised loops (recommended; no third-party audio copied) or
   licensed assets from another source. The reference soundtrack is study-only
   and must not be copied into the repo or rooms.
4. **#213 absorption:** remains open and unknown. Confirm the pilot carries
   `absorption_status: "unknown"` and uses the existing #205 probe/reverb
   mapping, rather than inventing material coefficients.
5. **#209 mutations in the pilot:** confirm the pilot disables/pins door
   re-roll and follower edits, or defines the allowed runtime override set, so
   the convergent-funnel invariants stay intact.
6. **Lit PSX/fog variant:** library URSC shaders are `UNSHADED` and
   `FOG_DISABLED`; confirm whether the pilot uses generated per-vertex rooms
   only or also authorises an opt-in lit material variant (#263 direction) for
   library rooms. Do not silently change frozen materials.

### 3. Reference page access limitation

`https://moshelinke.itch.io/fugue-in-void` returned HTTP 429 to direct
fetches during this run. Public description facts were taken from indexed
search snippets and directly fetched interview/review pages; no devlog/asset
download was attempted.

---

## Sources (accessed 2026-12-15)

Public study, no assets copied:

- Fugue in Void itch page: <https://moshelinke.itch.io/fugue-in-void>
  (search snippets; direct fetch returned HTTP 429).
- Point’n Think interview with Moshe Linke:
  <https://www.pointnthink.fr/en/moshe-linke>.
- Save or Quit review:
  <https://saveorquit.com/2018/06/15/review-fugue-in-void>.
- Rock Paper Shotgun feature:
  <https://www.rockpapershotgun.com/fugue-in-void-i-am-afraid-of-brutalism-now>.
- Big Boss Battle review: <https://bigbossbattle.com/fugue-in-void-review>.
- Steam Community reviews search page (search snippets):
  <https://steamcommunity.com/app/883220/reviews?browsefilter=toprated>.
- Luanti 5.18.1 Lua API reference (public docs, read via raw GitHub):
  <https://raw.githubusercontent.com/luanti-org/luanti/5.18.1/doc/lua_api.md>.

Repository references read for compatibility (no edits):

- `godot_walk/room_catalog/module_metadata.schema.json`,
  `schemas/module_metadata-1.2.0.schema.json`,
  `version_table.json`, `catalog.json`, `catalog_snapshots/`.
- `docs/MODULE_METADATA_CONSOLIDATION_PROPOSAL.md`,
  `docs/GENERATIVE_MAP_METADATA_PROPOSAL.md`,
  `docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md`,
  `docs/MAZE_DYNAMICS_PROPOSAL.md`, `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`.
- `docs/research/issue-408-luanti-discovery-space.md`,
  `docs/research/issue-263-psx-lighting.md`.
- `godot_walk/room_catalog/LIGHT_LANGUAGE.md`,
  `MATERIAL_LANGUAGE.md`, `module_acoustics_v0.8.0.json`.
- `godot_walk/scripts/gmap_reverb.py`, `room_acoustic_probe.gd`,
  `room_reverb_bus.gd`, `maze_follower_audio.gd`,
  `maze_light_controller.gd`, `shape_room_lighting.gd`,
  `shape_room_lamp_flicker.gd`, `shape_room_materials.gd`,
  `library_psx_preset.gd`, `psx/psx_post_effect.gd`,
  `generative_map_assembly.gd`, `walk_player.gd`.
- `godot_walk/shaders/library_psx_vertex.gdshader`,
  `library_psx_textured.gdshader`.
- `godot_walk/scripts/virtual_display.sh` and the runtime guard
  `/mnt/sharedOs/backrooms-track-a-runtime/luanti/guard_precheck.py`.
- Local runtime-only reference soundtrack WAVs and `MANIFEST.txt` (read/analysed
  only; no files copied into the repository).
