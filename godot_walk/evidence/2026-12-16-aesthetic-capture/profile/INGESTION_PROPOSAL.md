# Ingestion-time aesthetic filter proposal (#417)

Status: **proposal only; not adopted, not in any catalog record.** No frozen
schema, catalog, library room, `project.godot`, `scripts/player.gd` or
`room_catalog/MATERIAL_LANGUAGE.md` is changed by this document or by the
prototype beside it.

## Goal

When a new location is ingested from the map/source video into the library,
apply the measured reference aesthetic as a **post-ingest material pass** and
record it in the optional #416 `atmosphere` block. The source room, its
measured geometry and its collision remain unchanged; the aesthetic pass is a
versioned, reversible presentation layer in a copy/worktree candidate until the
operator approves it.

## Inputs

1. **Ingested location record** — the normal per-video source record and room
   module candidate (`room.gd`/`room.tscn`, textures, measured material facts,
   validation receipts). Ingestion stays source-scoped and resumable (#167).
2. **Aesthetic profile** — versioned JSON proposal such as
   `aesthetic_profile_v0.1.0.json`: OKLab palette swatches, 9^3 sRGB LUT,
   tone-curve anchors, fog colour+density, grain sigma, vignette, and
   per-section palette/light overrides measured from a reference game.
3. **Section assignment** — the funnel/atmosphere plan's `section_id` and
   `funnel_role` (#416 §2–3), which override module defaults.

## Post-ingest material pass

Run after geometry/material validation and before operator visual review:

1. **Copy the candidate** into a versioned candidate folder (never edit a
   frozen room or catalog entry in place). Record SHA-256 of every input room
   file, the profile JSON and the LUT.
2. **Apply the palette LUT / tone curve** to the candidate's material
   textures or shader uniforms in the copy. For the current URSC library
   subset, a screen-space post process after the native PSX compositor (the
   prototype's `aesthetic_filter.gdshader`) is the smallest reversible pass;
   an opt-in lit/fog material variant (#263) is still a separate operator
   decision because the frozen library shaders define `UNSHADED` and
   `FOG_DISABLED`.
3. **Apply fog, grain and vignette** from the profile. In Godot the prototype
   sets screen-space fog haze/vignette/grain from the fitted parameters and
   leaves the room's `Environment` and shaders untouched; true depth fog is
   deferred to the opt-in lit variant.
4. **Luanti node-tile palette**: map a copy of the world's 16x16
   `voxel_palette.png` through the same LUT (the prototype tool writes a new
   palette PNG and an old-to-new JSON mapping) so `paramtype2 = "color"`
   tiles inherit the palette without changing geometry or node colours as
   facts. Luanti sky/fog can be set from the profile via `set_sky`; grain and
   vignette are client/presentation approximations, not native parity.
5. **Measure the result** with the same measurement tool as the baseline and
   store before/after metrics and captures. Do not use a numeric difference as
   a taste score; the operator decides acceptance.

## Per-section override via #416 `atmosphere`

The #416 `module-metadata-1.3.0` optional `atmosphere` block is the intended
carrier. This proposal adds no schema file and no catalog entry; it sketches
the fields that a future approved minor revision would carry:

```jsonc
"atmosphere": {
  "aesthetic": {
    "profile_id": "aesthetic_profile_v0_1_0",
    "profile_version": "0.1.0",
    "profile_ref": {"path": ".../aesthetic_profile_v0.1.0.json", "sha256": "<pinned>"},
    "lut_ref": "lut",                       // inside the profile JSON
    "section_overrides": {
      "s2_drift": {
        "palette_shift": "measured section palette / warm-cool index",
        "light_intensity_0_1": 0.4,
        "fog_color_hex": "#5c646b",
        "fog_density": 0.03,
        "grain_sigma": 0.012,
        "vignette_0_1": 0.22
      }
    }
  }
}
```

Precedence stays as #416 §2.2:

1. `profile.lighting` and `profile.acoustics` measured/authored facts remain
   the source of truth; `atmosphere` projects them.
2. A graph/section assignment overrides a module's default `section_id`;
   the matching `section_overrides` entry replaces only the presentation
   parameters listed there, inheriting the rest from the profile.
3. A cell's reverb flag/runtime override still wins for wet/dry.
4. Unknown facts stay `null`/`unknown`; `review_status` stays `proposed`
   until the operator confirms it. No game frame or game asset is copied into
   the library; the profile contains only measured numbers/LUT data and the
   prototyped palette PNG is generated at runtime from our own runtime copy.

## Rollback and review gates

- Revert by dropping the aesthetic overlay/palette copy and the proposed
  `atmosphere.aesthetic` fragment; source room files and hashes are untouched.
- Operator gates: approve profile proposal, approve LUT/fog/grain/vignette
  strength, approve per-section overrides, and approve catalog/schema bump
  through the normal version-table process. None of those approvals is
  implied by this prototype.
