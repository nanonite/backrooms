# Issue #341 — picture-set curation batch (2026-12-05)

Status: **curated, downloaded, registered and imported; stopped before `select-image`.**
No seed was selected, no seed review was prepared, no model was called and no
Hunyuan attempt was authorised.

## Result

38 original photographs across three coherent batches:

| Batch | Images | Source mix | Intake source |
|---|---:|---|---|
| `commons_institutional_corridors_v1` | 12 | Wikimedia Commons | `picture-set-3f7997fe558284d3` |
| `commons_abandoned_interiors_v1` | 8 | Wikimedia Commons | `picture-set-a4effead88352b11` |
| `flickr_institutional_corridors_v1` | 18 | Flickr CC | `picture-set-56ec8976ecfc3a22` |

The images are in `data/pictures/<batch>/` (gitignored, one folder per batch,
original filenames kept). The tracked catalogue is
[`provenance.json`](provenance.json): per image URL, title, author, licence,
licence URL, sha256, decoded width x height, byte size and the reason it was
chosen.

## Why these images

The target is Backrooms-adjacent space, not generic architecture: long
institutional corridors, empty offices, drop-ceiling rooms with fluorescent
panels, carpeted halls, abandoned interiors and empty rooms. The selected set
covers those motifs directly:

- **Institutional corridors (Commons):** hotel and hospital corridors, CERN
  service corridors, a library hallway, a tiled service corridor, a yellow
  school-style hallway and long concrete circulation spaces.
- **Abandoned interiors (Commons):** a stripped office with a suspended
  fluorescent ceiling, a closed retail shell with a drop ceiling, a self-storage
  corridor, an apartment hallway before renovation, a derelict school corridor
  and an empty room with daylight.
- **Flickr CC interiors:** school and office corridors, empty locker halls, a
  storage-cluttered hallway, an abandoned nurse's office, an abandoned front
  office, an empty office with a suspended ceiling grid, and raw concrete
  corridors.

Selection was visual as well as metadata-driven. Contact sheets were reviewed
for people, watermarks, text overlays, compression artefacts, coherent single
spaces and Backrooms adjacency before a file was downloaded.

## Curation gates

Every image passes the gates in the issue:

| Gate | How it was checked |
|---|---|
| width >= 1024 px | decoded width from PIL after download; minimum in the batch is 1218 px |
| native original, not a thumbnail or resized copy | Commons `imageinfo` original URL; Flickr `photo_download.gne?size=o`, with decoded dimensions matched to the advertised original dimensions |
| licence permits non-commercial research use | exact per-file licence from Commons `extmetadata` / Flickr page JSON; CC0, public domain, CC BY, CC BY-SA and CC BY-NC variants only |
| no identifiable people as the subject | full-size visual review of every candidate; none selected |
| no watermark or heavy text overlay | full-size visual review; the only in-scene text is an ordinary room sign in `X105C CORRIDOR` |
| sharp | full-size visual review; no blurred, motion-smeared or upscaled file selected |
| one coherent space per image | each file is a single corridor, room or locker bay; `Hallway lines 2` is one corridor seen through a glass partition |

`Darkened Storage Units.jpg` decodes as `MPO` (a JPEG container with an extra
embedded picture); the first frame is the selected image, and the registered
sha256 is the exact downloaded byte stream. No re-encode was performed.

## Licence position

This project is non-commercial, so the operator direction of 2026-12-04 permits
CC BY-NC variants. The exact licence is recorded per file in
`provenance.json`; nothing is inferred at the batch level.

| Licence | Files | Note |
|---|---:|---|
| CC0 | 8 | no attribution required; attribution still recorded |
| Public domain | 1 | Commons file page carries the PD statement; no CC licence URL published |
| CC BY 2.0 | 11 | attribution required |
| CC BY 3.0 | 1 | attribution required |
| CC BY 4.0 | 1 | attribution required |
| CC BY-SA 2.0 | 4 | attribution + share-alike |
| CC BY-SA 4.0 | 4 | attribution + share-alike |
| CC BY-NC 2.0 | 5 | non-commercial only |
| CC BY-NC-SA 2.0 | 3 | non-commercial + share-alike |

**8 of 38 files are non-commercial only** (5 CC BY-NC 2.0 and 3 CC BY-NC-SA
2.0); **8 files are share-alike** (4 CC BY-SA 2.0 and 4 CC BY-SA 4.0). Any later
use outside this project's non-commercial research posture needs a fresh rights
decision, and derived assets from the share-alike files inherit the share-alike
obligation.

## Fetching method

- Wikimedia Commons: MediaWiki API `categorymembers` for `Category:Corridors`,
  `Category:Empty rooms`, `Category:Abandoned buildings` and
  `Category:Interiors`, then `imageinfo` for original URL, dimensions, MIME and
  `extmetadata` (licence, artist, description). 2,070 files survived the
  metadata filters; 20 were selected by relevance score and visual review.
- Flickr: public search pages filtered to the allowed licence IDs, then each
  selected photo page for licence, owner and original size. Flickr's static
  `_o` URL served a 1024-px preview for some photos, so the public
  `photo_download.gne?size=o` route was used and every decoded dimension was
  checked against the advertised original. Files that did not match were
  rejected rather than registered.
- A descriptive generic `User-Agent` naming this project was sent on every
  request. Requests were spaced (1-3 s for metadata/thumbnails, 30 s between
  Commons originals). Wikimedia returned HTTP 429 under load; the downloader
  backed off 300 s and resumed, and the final 38 files were all fetched as
  originals.
- Total downloaded originals: 145.0 MB, well under the 2 GB budget. No
  credentials, tokens or `.env` contents were sent; no authenticated endpoint
  was used.

## Registration and import

Each batch was registered through the existing picture-set path, reviewed for
source suitability only, and imported with `import-images`:

```bash
python3 godot_walk/scripts/register_picture_sources.py register \
  data/pictures/commons_institutional_corridors_v1
python3 godot_walk/scripts/source_ingestion_runner.py review-source \
  picture-set-3f7997fe558284d3 --decision proceed_with_limitations \
  --reason "Curated Commons corridor batch; originals >=1024 px, licences recorded, no people or watermarks."
python3 godot_walk/scripts/source_ingestion_runner.py import-images \
  picture-set-3f7997fe558284d3 --run-id seed-candidates-001

# the same three commands for the abandoned-interiors and Flickr batches
```

`review-source` here is the existing source-suitability checkpoint that
`import-images` requires. It records a factual batch rationale; it is not a
seed approval and it does not call a model. `import-images` copied each file
byte-for-byte into the source record and wrote `import_manifest.json` with the
image-set hash and per-image sha256 plus dimensions. No frame timestamp, camera
pose, connectivity or scale was invented.

Deliberately **not** run: `select-image`, `approve-picture-seed`,
`prepare-picture-seed-review`, any `authorize-*` command, Hunyuan, Panogen or
any model/API call.

## What changed in the repo

- New tracked evidence folder `godot_walk/evidence/2026-12-05-picture-set-batch/`
  with this README and `provenance.json`.
- Three new `picture_set` sources under `godot_walk/source_library/sources/`
  (append-only `source_registered`, `source_reviewed` and
  `direct_image_batch_imported` events bound to the current manifests).
- Appended entries in `godot_walk/source_library/index.json`.
- Imported image batches under each new source's `images/seed-candidates-001/`.

No existing source's manifest, events, receipts, adaptations or frozen files
were edited. `catalog.json` was not touched. `registration_accepted` and
`scale_calibrated` remain `false` for all three new sources.

## Reproduce the checks

```bash
python3 godot_walk/scripts/register_video_sources.py validate
python3 -m pytest -q godot_walk/scripts
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```
