# Issue #338: internet picture sets / multi-view captures usable as room inputs

Date: 2026-12-04
Issue: #338 (related #315, #314, #246, #221)
Status: **research complete; no source registered, imported or ingested.**
Scope: web research only. This folder is the only change in the commit.

## 0. Result

All twelve videos in `data/videos` are registered (the index reports 13 sources:
those twelve plus the existing picture set, `register_video_sources.py validate`
below), so this task asked whether a public *picture set* can replace the next
video capture. The short answer:

- **No public multi-view capture of room interiors was found whose licence
  clearly permits a commercial game release.** Every large, high-quality indoor
  multi-view dataset that ships source photographs with camera poses is
  non-commercial (ScanNet++, DL3DV-10K, Replica, ARKitScenes, ZInD, OmniRooms,
  FUNES). That is a category-wide result, not a gap in the search.
- **Two exceptions are usable for a commercial release**, and neither is a
  walkable room capture: Wikimedia Commons / Flickr CC photographs (single
  images, no parallax) and Hypersim (synthetic rooms, 1024x768, CC BY-SA 3.0).
- **One real capture is an excellent space-type match but has no licence at
  all**: the COLMAP demo halls (South Building, Gerrard Hall, Person Hall,
  Graham Hall) — institutional corridors and halls, 419 MB to 1.6 GB each.
- **Tanks and Temples has the best real interiors and the worst licence
  problem**: its official licence page grants CC BY 4.0 in one section and
  forbids commercial use, naming "video games", in another.

Ranked shortlist (full detail in `candidates.json`):

| # | Candidate | Licence class | Multi-view? | Usable through today's intake |
|---|---|---|---|---|
| 1 | Wikimedia Commons corridor/empty-room sets | clear (CC0/CC BY/CC BY-SA) | no | yes — single-image seeds |
| 2 | Hypersim | clear (CC BY-SA 3.0) | yes, exact poses | yes — single-image seeds |
| 3 | COLMAP demo halls | **no licence** | yes, solved COLMAP | conditional on rights check |
| 4 | BlendedMVS | clear (CC BY 4.0) | yes | yes, but exteriors |
| 5 | Tanks and Temples advanced interiors | **contradictory** | yes, needs COLMAP | blocked pending written permission |

The single most important consequence for planning: **today's intake cannot
consume camera poses at all**, so every multi-view candidate above would still
only produce independent single-image seeds until #315 lands. Licence and
pose-consumption are two separate blockers, and this survey found that the
licence blocker is the harder one.

## 1. What "usable" means for this repo

Read from the code, not assumed:

| Constraint | Evidence |
|---|---|
| Drop folder is `data/pictures/<set>/`, gitignored, never edited in place | `godot_walk/source_library/README.md:200-205` |
| Accepted suffixes: `.jpg .jpeg .png .webp .tif .tiff` | `godot_walk/scripts/video_source_library.py:31` |
| Registration hashes and probes images, refuses to re-register a changed set at the same path | `godot_walk/scripts/register_picture_sources.py:208-219` |
| `import-images` copies byte-for-byte and records sha256 plus native dimensions; no resize, no re-encode | `godot_walk/scripts/picture_set_sources.py:50-82` |
| Approved seed must be >= 1024 px on the long side | `godot_walk/scripts/picture_seed_review_contract_v1.py:15` |
| Only the top 3 mechanically ranked images get model review | `godot_walk/scripts/picture_seed_review_contract_v1.py:14` |
| A picture entry is `{image_id, path, sha256, width, height, capture_index, captured_at_utc: null, camera_pose: null}`; the manifest note says import "never invents a frame timestamp" | `godot_walk/source_library/sources/picture-set-d160eaa3cc847d5c/source_manifest-v3.json` |
| Intake chain is `review-source -> prepare-picture-seed-review -> approve-picture-seed -> import-images -> select-image` | `godot_walk/source_library/README.md:213-221` |
| Source kind must be `picture_set`; `extract-frames` refuses it and `import-images` refuses video | `godot_walk/scripts/source_ingestion_runner.py:234-237, 276-279` |

So each candidate below answers two separate questions: *can it be registered*
(bytes, format, size, >= 1024 px for the seed) and *can its poses ever be used*
(they cannot, until #315).

## 2. Method

- Search and fetch only. No dataset archive was downloaded. Scratch work lived
  in `/tmp/opencode/research338/` and was deleted (see section 11).
- Official pages, repository README/LICENCE files, and binding terms PDFs were
  read directly and quoted verbatim. Where a term was behind an account or form,
  it was not accepted and the candidate is marked unverified.
- Download sizes are HTTP `HEAD` `content-length` values, not estimates.
- Two archive inspections used HTTP range requests against the tail of the zip
  (central-directory only, a few hundred kB) to establish what a 12.5 GB archive
  actually contains without downloading it.
- Counts that were not stated officially are marked `unverified` in
  `candidates.json` rather than guessed.

## 3. The landscape: the intersection is almost empty

A curated public catalogue of photogrammetry datasets
(`natowi/photogrammetry_datasets`, `datasets.csv`, 363 rows) was counted:

| Licence recorded | Rows |
|---|---|
| none / `?` | 213 |
| non-commercial | 103 |
| CC0 | 35 |
| CC BY | 10 |
| other | 2 |

Of the 33 rows whose own text mentions room / interior / indoor / corridor /
building, 18 have no licence recorded, 12 are non-commercial, and the 3 CC BY
rows are museum relief/panel scans of objects, not rooms.

This matches the per-dataset findings: the well-funded indoor capture efforts
are released under research terms, because they are built from commissioned
home tours and scanned buildings where the underlying photography cannot be
relicensed commercially.

Important project context: the repository already records that the generation
models are non-commercial ("the FLUX.1 [dev] / HunyuanWorld non-commercial terms
still apply to any use", `tools/hunyuan_runtime/README.md:178`). A non-commercial
dataset therefore does **not** add a new legal category today — but it does add a
second, independent dependency that must be cleared before any commercial
release. The table below separates "permitted for internal research now" from
"permitted to ship".

## 4. Candidate table

`MV` = multi-view capture with overlap; `poses` = camera poses or COLMAP model
included; `>=1024` = images clear the Hunyuan long-side gate; `size` = verified
download size where stated.

| Candidate | Bucket | Space type | Images | Res | Poses | MV | Size | Licence class |
|---|---|---|---|---|---|---|---|---|
| Mip-NeRF 360 | academic | real rooms (`room`, `counter`, `kitchen`, `bonsai`) | 311 (room scene) | 3114x2075 | yes (COLMAP bin) | yes | 12.5 GB | **none stated** |
| Tanks and Temples (advanced) | academic | institutional halls, courtrooms, museums | 263 (Ignatius example) | downsampled 4K | no (run COLMAP) | yes | 119-193 MB/scene | **self-contradictory** |
| ScanNet++ | academic | offices, apartments, retail | 1,006 scenes | 2 MP / 33 MP | yes (metric COLMAP) | yes | 371 GB - 9 TB | non-commercial |
| Replica | academic | 18 furnished rooms | mesh only | n/a | renderable | n/a | not stated | non-commercial |
| Hypersim | academic | 461 synthetic rooms | 74,619 | 1024x768 | yes (exact) | yes | ~1.9 TB | clear (CC BY-SA 3.0) |
| DL3DV-10K | academic | 10,510 indoor+outdoor | 51.2M frames | 4K | yes (COLMAP) | yes | multi-TB | non-commercial |
| Matterport3D | academic | 90 building interiors | 10,800 pano | not stated | yes | sparse | not stated | unread (signed form) |
| ARKitScenes | academic | 1,661 real rooms | 5,047 captures | not stated | yes (ARKit) | moderate | not stated | non-commercial |
| ZInD | academic | 1,575 unfurnished homes | 67,448 pano | not stated | yes | low | not stated | non-commercial |
| DTU MVS | academic | tabletop objects | 49/64 per scene | 1600x1200 | yes (robot) | yes | 6.3 GB+ | none stated |
| LLFF | academic | forward-facing corners | 20-30/scene | 1008x756* | yes (COLMAP) | low | not stated | code GPL-3.0, data unstated |
| COLMAP demo halls | academic | **institutional halls and corridors** | not stated | not stated | likely, unverified | yes | 419 MB - 1.6 GB | **none stated** |
| BlendedMVS | academic | buildings, sculptures, objects | 113 scenes / 17k | 1536x2048 | yes | yes | 167.6 GB | clear (CC BY 4.0) |
| Structured3D | academic | synthetic interiors | 3.5K designs | not stated | yes | yes | not stated | unread (Google Form) |
| OmniRooms | platform | synthetic indoor panoramas | 100K-1M | not stated | partial | no | not stated | non-commercial |
| FUNES architecture | platform | architectural exteriors | 10,594 | not stated | yes (COLMAP) | yes | not stated | non-commercial |
| Wikimedia Commons | photos | corridors, empty rooms, ruins | 406-1,332 per category | 2100-6000 px | no | no | per file | clear (CC0/CC BY/CC BY-SA) |
| Flickr CC | photos | any, by search | 3.7M-94M per licence | varies | no | no | per file | clear (CC0/CC BY/CC BY-SA) |
| Sketchfab CC | photos | photogrammetry meshes | 0 photo sets | n/a | no | n/a | tens-hundreds MB | clear (per model) |
| HF DL3DV sample | platform | 11 scenes | 11 videos | 4K | yes | yes | not stated | non-commercial |
| Kaggle MP360 mirrors | platform | reuploads | 9 scenes claimed | unknown | unknown | unknown | unknown | unknown |

\* LLFF resolution is commonly quoted, not stated in its README, so it is marked
unverified in `candidates.json`.

## 5. The five that matter

### 5.1 Wikimedia Commons corridor and empty-room categories — rank 1

- Counts via the MediaWiki API: `Category:Interiors` 1,332 files, `Corridors`
  406, `Abandoned buildings` 689, `Empty rooms` 282.
- Sample files verified per file, e.g. `1108 East Main Lobby Hallway.jpg`
  3024x4032 CC0; `20141220서울소방학교 본관 내부78.jpg` 5472x3648 CC BY-SA 4.0;
  `05 Station 31 BGKlinikLudwigshafen.jpg` 960x555 CC BY-SA 4.0 (this one fails
  the 1024 gate).
- Commons policy requires a licence that "specifically and irrevocably allows
  anyone to use the material for any purpose" and explicitly rejects
  "non-commercial" licences, so commercial use is allowed per file, with
  attribution (and share-alike for CC BY-SA files).
- Fit: exact match for the *current* pipeline, which wants one good image. No
  parallax, so it cannot be a multi-view source. The Hunt: 20-60 curated files
  is a human step, and the attribution list must live outside the tracked tree.
- Risk: CC BY-SA files force share-alike on derived assets. 960 px-wide
  candidates must be filtered out.

### 5.2 Hypersim — rank 2

- 74,619 released images, 461 scenes, 1024x768, complete camera information,
  CC BY-SA 3.0, ~1.9 TB in per-scene zips.
- The only multi-view indoor set found that permits commercial use. 1024 px is
  exactly the gate, so any crop breaks it.
- Fit: strong for bringing a room into Hunyuan; weak for matching the project's
  captured-video poetics because the renders are synthetic.

### 5.3 COLMAP demo halls — rank 3

- Four sets of real institutional interiors (South Building, Gerrard Hall, Person
  Hall, Graham Hall — the page gives building names but not the campus): South
  Building 419 MB, Gerrard Hall 1.0 GB, Person Hall 1.58 GB, Graham Hall 1.29 GB
  (all verified by HEAD).
- Best space-type match in the whole survey: long institutional corridors and
  halls with dense handheld overlap.
- Fatal caveat: the page states no licence, no terms, no copyright line. The
  photographs are of a real university building. Technically ideal, legally
  unknown — a human must clear rights before anything is registered.

### 5.4 BlendedMVS — rank 4

- 113 scenes, 17k images, 1536x2048, CC BY 4.0 — the only unambiguous
  commercial multi-view licence among real captures.
- The scenes are "cities, architectures, sculptures and small objects", so rooms
  are the exception. Release v1.0.3 is 167.6 GB in ~80 split volumes; all
  releases together total 388.8 GB.
- Fit: a licence-safe way to test the *multi-view* path once #315 exists, but it
  will not give a Backrooms room.

### 5.5 Tanks and Temples advanced set — rank 5

- Advanced scenes are Auditorium, Ballroom, Courtroom, Museum, Palace, Temple —
  exactly the institutional interiors this project wants. Image sets are small:
  Auditorium 119 MB, Courtroom 168 MB, Museum 193 MB.
- The licence page, read in full, says both:
  - "published under the Creative Commons Attribution 4.0 International
    (CC BY 4.0) License ... for any purpose, even commercially (adapt)"
  - "if the use of the Data is for the sole purpose of performing
    non-commercial scientific research. Any other use, in particular any use for
    commercial purposes, is prohibited. This includes ... production of other
    artefacts for commercial purposes including, for example, 3D models, movies,
    or video games."
- Only Intel VCL can resolve which clause governs. Until then: do not ingest.

## 6. Blocked, with the exact wording

| Candidate | Why blocked | Quote |
|---|---|---|
| ScanNet++ | commercial use forbidden | "Researcher shall use the Database only for non-commercial research and educational purposes. Commercial use is strictly prohibited." |
| DL3DV-10K | non-commercial | "Researcher shall use the Dataset only for non-commercial research and educational purposes." + CC BY-NC 4.0 |
| Replica | non-commercial, and mesh-only | "only in connection with a research or educational purpose that is non-commercial or not-for-profit in nature, and not for any other purpose" |
| ARKitScenes | Apple non-commercial | "Apple grants you a personal, non-commercial, non-exclusive license" |
| ZInD | explicitly not commercial | "Zillow licenses ZInD for academic use only. ZInD is **not** licensed for commercial purposes." |
| OmniRooms | CC BY-NC 4.0 | "Commercial use is not permitted without additional permission." |
| FUNES architecture | CC BY-NC 4.0 | dataset-card licence field `cc-by-nc-4.0` |
| Matterport3D | terms unread behind a signed agreement | access by "filled and signed Terms of Use agreement form" |
| Mip-NeRF 360 | no licence anywhere | project page silent; 12.5 GB archive contains no licence file |
| Tanks and Temples | contradictory terms | see 5.5 |
| Kaggle MP360 mirrors | unknown licence, cannot add rights | uploader-set licence |

Also noted as unusable for a different reason: **Sketchfab** CC models are
finished meshes with no source photographs, and **Replica** ships meshes and
textures rather than photographs. Neither fits a picture-set intake, regardless
of licence.

## 7. What this means for the plan

1. **For the immediate next ingest (single image, no #315):** use a curated
   Wikimedia Commons / Flickr CC0-CC BY set of corridor and empty-room
   photographs. That is the only path found that is licence-clean *and* works
   with the intake as it exists today. Expect independent seeds, not a
   reconstruction.
2. **For multi-view (#315):** the only multi-view data we can legally carry to a
   commercial release is Hypersim (synthetic) and BlendedMVS (wrong subject).
   If #315 is meant to produce a shipping asset, it needs either a
   CC-licensed original capture or an owned capture; public data will not
   supply it under a commercial licence.
3. **Mip-NeRF 360 is already on disk** (`/home/goya/datasets/mipnerf360/room`,
   311 images, COLMAP model, no licence text). It is the cheapest way to test
   the multi-view path internally, provided the project stays in its current
   non-commercial research posture. Do not treat it as shippable.
4. **Tanks and Temples** is worth one email to Intel VCL asking which licence
   clause governs the advanced set. If they confirm CC BY 4.0, it becomes the
   best real-interior option by a wide margin.
5. **COLMAP demo halls** are worth a rights check for the same reason: the
   space type is the closest thing to Backrooms found anywhere in the survey.

## 8. Verification log

| Claim | How it was checked |
|---|---|
| Mip-NeRF 360 `room` has 311 images, 3114x2075 / 1557x1038 / 779x519 | PIL probe of `/home/goya/datasets/mipnerf360/room/*` |
| Mip-NeRF 360 `room` ships a COLMAP model | `room/sparse/0/{cameras,images,points3D}.bin` present |
| `360_v2.zip` is 12.5 GB and contains no licence/readme | HTTP HEAD; zip central directory read via range requests (6,583 entries; top-level `bicycle, bonsai, counter, garden, kitchen, room, stump, flowers.txt, treehill.txt`) |
| Tanks and Temples licence contradiction | both clauses quoted from `tanksandtemples.org/license` |
| T&T image-set sizes | HTTP HEAD on `storage.googleapis.com/t2-downloads/image_sets/*.zip` |
| ScanNet++ 1,006 scenes, 371 GB / 1.5 TB / 9 TB, metric COLMAP | official documentation page |
| ScanNet++ non-commercial clause | official terms PDF, extracted with `pdftotext` |
| Hypersim 74,619 images / 461 scenes / 1.9 TB / CC BY-SA 3.0 | official README |
| Hypersim 1024x768 | Hypersim paper (arXiv:2011.02523), "single image ... at 1024x768 resolution" |
| DL3DV 51.2M frames / 10,510 videos; NC terms | official README, `License.md`, terms PDF, HF API |
| BlendedMVS CC BY 4.0, 113 scenes / 17k images, 1536x2048, release sizes | README, paper (arXiv:1911.10127), GitHub releases API |
| Replica / ARKitScenes / ZInD terms | their `LICENSE` and `README.md` files |
| Matterport3D counts and access procedure | project page |
| COLMAP demo sizes | HTTP HEAD on GitHub release redirects |
| Commons category counts, sample resolutions and licences | MediaWiki `categoryinfo` and `imageinfo` APIs |
| Commons free-licence policy | `Commons:Licensing` extract via the MediaWiki API |
| Flickr per-licence photo counts | counts printed on `flickr.com/creativecommons` |
| Sketchfab licence model | Sketchfab help article and download-API guidelines |
| Photogrammetry catalogue licence mix (363 / 213 / 103 / 35 / 10) | counted from `natowi/photogrammetry_datasets/datasets.csv` |

## 9. Recorded as unverified

Marked `unverified` in `candidates.json`; nothing below is relied on by the
recommendations:

- Per-scene image counts, pixel sizes and pose file layouts for Tanks and
  Temples, ScanNet++ DSLR, ARKitScenes, ZInD, Matterport3D, Structured3D,
  OmniRooms and FUNES.
- Total download sizes for Matterport3D, ZInD, ARKitScenes, Structured3D,
  OmniRooms, DL3DV full set and the Kaggle mirrors.
- LLFF image resolution and dataset licence.
- DTU licence (the page has no licence wording).
- Any rights to the COLMAP demo photographs.
- Whether any Commons or Sketchfab contributor uploaded a coherent multi-view
  series; the category APIs show breadth, not series.
- KT/TIB catalogue DOI for Mip-NeRF 360: the link found in search results now
  returns 404, so it was not used as a licence source.

## 10. Not done, by instruction

No dataset was downloaded, registered, imported or ingested. `catalog.json`,
events, receipts and hash-pinned files are untouched. No COLMAP, Hunyuan, GPU or
network job beyond the page fetches above. No credentials were sent, and no
`.env` was read. Nothing outside this folder was edited.

Reproduce the checks:

```bash
python3 godot_walk/scripts/register_video_sources.py validate
python3 -m pytest -q godot_walk/scripts
python3 -c "import json;json.load(open('godot_walk/evidence/2026-12-04-picture-set-research/candidates.json'))"
```

## 11. Scratch cleanup

All temporary artefacts (terms PDFs, the Hypersim and BlendedMVS papers, the
photogrammetry catalogue CSV) were held in `/tmp/opencode/research338/` outside
the repository and deleted at the end of the run. Total scratch transfer was
well under the 50 MB budget (two papers ≈ 8 MB and 2 MB, two terms PDFs ≈ 100 kB,
one 90 kB CSV). No image or dataset archive was fetched.
