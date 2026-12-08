# Blender Gaussian-splat exporter add-ons — verification and port notes

Date: 2026-12-09. Issue: #375. Non-commercial research; no paid product was
bought. Environment: `/snap/bin/blender` **5.3.1** (build date 2026-12-08),
headless (`--background`). Inputs: the #373 saved passes
`splat_route_chevron_cross_corridor_z_vggt_freeview_seed101/scene.ply` (294,041
splats) and `..._seed202/scene.ply` (282,654 splats), both canonical 3DGS PLY
with `comment Vertical Axis: z`.

## What was asked

Confirm whether the Blender 5.2-era exporter add-ons exist and run on 5.3.1;
if not, port them; check every licence before copying anything. The operator
named "MAD Gaussian Splat Exporter" and "PointCloud & Splat Exporter" and the
search had found Splat Prep (paid), SplatPort (free), SplatGen Pro and
Splatlight.

## Candidates

| Candidate | Version | Licence | Source | Obtained | Runs on 5.3.1 |
|---|---|---|---|---|---|
| Splat Rig (`blender-splat-rig`) | 0.1.1 | GPL-3.0-or-later | https://github.com/LemiSt24/blender-splat-rig, tag `v0.1.1`, commit `a3976e2` | release zip 48,920 B, SHA-256 `a692b2700cae5623128f0fd991a032d7122088f7563f41d5cd1953aee9f19b49` | **yes** |
| 3DGS Render by KIRI Engine | 5.1.0 | GPL-2.0-or-later (`blender_manifest.toml`) | https://github.com/Kiri-Innovation/3dgs-render-blender-addon, commit `0a1030f` | git source clone; release zip is 771 MB and was not needed | **registers, but its PLY import fails** |
| SplatPort | 1.x (listing) | GPL-3.0-or-later | https://superhivemarket.com/products/splatport | **not obtained** — Superhive listing is paid ($1) with an account checkout; no public repository found on GitHub on 2026-12-09 | untested |
| Splatlight | listing | GPL | https://superhivemarket.com/products/splatlight, $0 Gumroad `3813161402759.gumroad.com/l/splatlight` | **not obtained** — Gumroad checkout requires an email/account; listing states Blender 4.2–5.2 | untested |
| SplatGen Pro | listing | paid | Superhive / blendkit | **not obtained** — paid, and the operator said do not buy | untested |
| "MAD Gaussian Splat Exporter", "PointCloud & Splat Exporter" | — | — | — | **no artefact found**; web search returns nothing under either name | unconfirmed |
| Blender Extensions platform | — | — | https://extensions.blender.org | searched 2026-12-09: the only splat add-on is *Splats* 1.0.1 (GPL-3.0-or-later), which builds training data for Gaussian splatting; there is no splat exporter | n/a |

## Results

### Splat Rig 0.1.1 — works, no port needed

Installed with `blender --command extension install-file -r user_default --enable
splat_rig-0.1.1.zip` (path `~/.config/blender/5.3/extensions/user_default/splat_rig`).
It declares `blender_version_min = "5.1.0"` and an explicit native-splat path for
Blender 5.3 (README: "Rigging and PLY export work for Blender's native splats
(5.3+)").

Test on `fv101`'s `scene.ply`, import without an axis change and export with
`space="LOCAL"`, `splat_convention=False`:

| Check | Result |
|---|---|
| Import | 294,041 splats, `POINTCLOUD` of type `GAUSSIAN_SPLAT`, 0.12 s |
| Export | 294,041 splats, 72,923,699 B, canonical 62 properties, 45 `f_rest_*` |
| Positions, `f_dc_*`, `f_rest_*` | bit-identical |
| `scale_*` (log) | max abs delta 6e-8 |
| `opacity` | alpha max abs delta 9.5e-7; 4.2 % of source splats are saturated and are clamped to 1−1e-6 by the logit |
| `rot_*` | source quaternions are not unit length (norms 0.575–2.576); Blender normalises them and the exported orientation differs by at most 1.1e-5° |

So the "third-party exporter closes the Blender→Godot loop" premise is
**confirmed for a free, GPL, open-source add-on**. The paid add-ons are not
needed for PLY export, and copying them is unnecessary. Splat Rig has no
cleanup stage and no SOG export; that is why the repository ships its own small
companion add-on (below).

### 3DGS Render by KIRI 5.1.0 — registers, import broken on 5.3

The source tree registers on 5.3.1 (`kiri_addon.register()` returns; its
`sna.*` operators appear). Its importer calls `bpy.ops.wm.ply_import` and then
expects a *mesh* with `f_dc_*` attributes. Blender 5.3 imports a 3DGS PLY as a
Gaussian-splat point cloud instead, so the operator fails immediately:

```
RuntimeError: Error: Imported object from scene.ply is not a mesh.
```

Its exporter additionally requires the object to carry KIRI's own
`KIRI_3DGS_Write F_DC_And_Merge` and render modifiers, which only its importer
creates. Porting KIRI to 5.3 therefore means rewriting its import path to read
the native `radiance:base` / `radiance:sh_*` attributes (and deciding whether to
rebuild its mesh representation). Not done: a working native exporter already
exists, so a port would add maintenance without adding capability.

### The repository add-on: GDGS Splat Cleanup 0.1.0

Source: `scripts/blender_splat_cleanup_addon`, GPL-3.0-or-later, manifest
`blender_version_min = "5.3.0"`, built with `blender --command extension build`
and installed from disk for the test (zip SHA-256
`cda7419725f36f5605c26ce9a0a02b73744ca4aed9349c715b10e62e5b893008`).
It is an independent implementation from the public 3DGS layout and Blender's
own importer documentation; no paid or restrictive code was copied and Splat
Prep was not downloaded.

What it adds over Splat Rig:

* the pipeline's crop, extent and optional opacity stages, plus a deterministic
  voxel-density floater filter (`0.20 m`, at least 3 splats per voxel);
* a Geometry Nodes `Delete Geometry` modifier, so cleanup is live and the
  exporter reads the evaluated cloud ("modifiers applied");
* a headless driver and a JSON report that records the per-stage counts and the
  node translation the Godot scene needs.

Its PLY writer was cross-checked against Splat Rig on the same evaluated object:
both produce the same 62-property canonical layout, and the repository add-on's
export is byte-identical across reruns (see the #375 evidence report).

## Licences and copying

* Splat Rig: GPL-3.0-or-later. Read and tested; no code copied into this
  repository.
* KIRI: GPL-2.0-or-later. Read and tested; no code copied.
* SplatPort: GPL-3.0-or-later per its listing, but the distributable is behind a
  paid store; not obtained, not copied.
* Splatlight: GPL per its listing; not obtained (4.2–5.2 only), not copied.
* Splat Prep / SplatGen Pro: paid; behaviour replicated from public
  documentation only (canonical 3DGS PLY, world space, modifiers applied).
  Nothing was downloaded or bought.

## Recommendation

1. Use **GDGS Splat Cleanup 0.1.0** (this repository) for headless crop/floater
   cleanup and canonical PLY export on Blender 5.3.1.
2. Keep **Splat Rig 0.1.1** as the independent reference exporter when a
   second opinion on a file is needed.
3. Do not pursue SplatPort, Splatlight, SplatGen Pro or Splat Prep for this
   workflow: the free route already exports canonical PLY, and the paid route
   adds SOG/SPZ/.splat formats that the Godot GDGS importer does not need for
   this test (GDGS reads `.ply`, compressed `.ply`, `.splat` and `.sog`; only
   `.ply` was produced here).
4. The export is no longer the blocker. As #373 and #374 showed, the blocker is
   source coverage; the #375 evidence quantifies how much cleanup makes that
   worse on the saved passes.
