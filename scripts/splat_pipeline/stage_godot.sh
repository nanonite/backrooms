#!/usr/bin/env bash
# stage_godot.sh — Copy pipeline outputs into the Godot project assets tree.
#
# Copies scene.ply + collision.collision.glb + alignment_manifest.json +
# traversal_manifest.json from a completed scene_dir into
# godot_walk/assets/<scene_name>/, generates the .tscn scene
# file from a template, writes a scene manifest with provenance hashes, and
# updates godot_walk/current_scene.txt so the runtime picks up the new scene.
#
# Usage:
#   scripts/splat_pipeline/stage_godot.sh <scene_dir>
#
#   scene_dir    Path to the per-scene working directory (same as run_pipeline.sh).
#                Must contain scene.ply, collision.collision.glb,
#                alignment_manifest.json, and traversal_manifest.json.
#
# Environment:
#   GODOT_ASSETS_ROOT    Destination root (default: ../../godot_walk/assets).
#   GODOT_SCENE_TEMPLATE  Path to the .tscn template (default: scene_template.tscn
#                        in the same directory as this script).
#
# The scene manifest (scene_manifest.json) records:
#   - scene name, source video path, video SHA-256
#   - SHA-256 of the splat, collision, alignment/traversal manifests, benchmark
#   - the selected COLMAP model and its registered-image count
#   - tool versions (splat-transform, COLMAP, GLOMAP, nerfstudio, gsplat)
#   - the nerfstudio config/dataparser identity
#   - stage timestamps and hashes from pipeline_state.json
#
# Idempotent: rerun replaces assets but preserves nothing by default —
# a re-staged scene is a new scene, not a patch on the old one.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Allow override for testing (defaults to resolution relative to script location).
# Computed without `cd` so --help and usage errors still work when the assets
# directory does not exist yet.
GODOT_ASSETS_ROOT="${GODOT_ASSETS_ROOT:-$SCRIPT_DIR/../../godot_walk/assets}"
GODOT_SCENE_TEMPLATE="${GODOT_SCENE_TEMPLATE:-$SCRIPT_DIR/scene_template.tscn}"

usage() {
    cat <<'EOF'
Usage: stage_godot.sh <scene_dir> [--allow-missing-traversal]

  scene_dir    Path to the per-scene working directory.
               Must contain scene.ply, collision.collision.glb,
               alignment_manifest.json, and traversal_manifest.json.

  --allow-missing-traversal  Stage a visual-only scene when the collision has no
               derivable route (#352). scene_manifest.json records the gap.

Copies final assets into godot_walk/assets/<scene_name>/, generates the .tscn
scene file, writes scene_manifest.json, and updates current_scene.txt.
EOF
    exit 0
}

if [[ "${1:-}" == "--help" ]] || [[ "${1:-}" == "-h" ]]; then
    usage
fi

if [[ $# -lt 1 ]]; then
    echo "ERROR: scene_dir argument required." >&2
    echo "Use --help for usage." >&2
    exit 1
fi

# A route whose collision fails #84's walkway check has no derivable traversal
# plan (`traversal_plan.py` refuses to invent a route through solid collision).
# Its visual scene can still be staged and loaded for render evidence, so the
# requirement is relaxed only when the caller says so, and the gap is recorded
# in `scene_manifest.json` instead of being papered over.
ALLOW_MISSING_TRAVERSAL=0
SCENE_DIR_ARG=""
for argument in "$@"; do
    case "$argument" in
        --allow-missing-traversal) ALLOW_MISSING_TRAVERSAL=1 ;;
        --*) echo "ERROR: unknown option '$argument'." >&2; exit 1 ;;
        *) SCENE_DIR_ARG="$argument" ;;
    esac
done
if [[ -z "$SCENE_DIR_ARG" ]]; then
    echo "ERROR: scene_dir argument required." >&2
    echo "Use --help for usage." >&2
    exit 1
fi

SCENE_DIR="$(realpath "$SCENE_DIR_ARG")"
SCENE_NAME="$(basename "$SCENE_DIR")"

DEST_DIR="$GODOT_ASSETS_ROOT/$SCENE_NAME"
COLLISION_DIR="$DEST_DIR/collision"
CURRENT_SCENE="$GODOT_ASSETS_ROOT/current_scene.txt"

echo "=== Stage Godot ==="
echo "Scene:     $SCENE_NAME"
echo "Scene dir: $SCENE_DIR"
echo "Dest:      $DEST_DIR"
echo

# ---------------------------------------------------------------------------
# Validate inputs
# ---------------------------------------------------------------------------

if [[ ! -f "$SCENE_DIR/scene.ply" ]]; then
    echo "FAIL: scene.ply not found at '$SCENE_DIR/scene.ply'." >&2
    echo "Run Stages A–C first (run_pipeline.sh)." >&2
    exit 1
fi

if [[ ! -f "$SCENE_DIR/alignment_manifest.json" ]]; then
    echo "FAIL: alignment_manifest.json not found at '$SCENE_DIR/alignment_manifest.json'." >&2
    echo "Run Stage D first (run_pipeline.sh)." >&2
    exit 1
fi

if [[ ! -f "$SCENE_DIR/collision.collision.glb" ]]; then
    echo "FAIL: collision.glb not found at '$SCENE_DIR/collision.collision.glb'." >&2
    echo "Run Stage E first (run_pipeline.sh)." >&2
    exit 1
fi

if [[ ! -f "$SCENE_DIR/traversal_manifest.json" ]]; then
    if [[ "$ALLOW_MISSING_TRAVERSAL" -eq 0 ]]; then
        echo "FAIL: traversal_manifest.json not found at '$SCENE_DIR/traversal_manifest.json'." >&2
        echo "Run Stage E first (run_pipeline.sh), or pass --allow-missing-traversal" >&2
        echo "when the collision has no derivable route and only render evidence is wanted." >&2
        exit 1
    fi
    echo "WARN: no traversal_manifest.json; staging a visual-only scene (--allow-missing-traversal)." >&2
fi

if [[ ! -f "$GODOT_SCENE_TEMPLATE" ]]; then
    echo "FAIL: scene template not found at '$GODOT_SCENE_TEMPLATE'." >&2
    exit 1
fi

# ---------------------------------------------------------------------------
# Copy assets
# ---------------------------------------------------------------------------

mkdir -p "$COLLISION_DIR"

cp "$SCENE_DIR/scene.ply" "$DEST_DIR/scene.ply"
echo "Copied scene.ply -> $DEST_DIR/scene.ply"

cp "$SCENE_DIR/collision.collision.glb" "$COLLISION_DIR/$SCENE_NAME.collision.glb"
echo "Copied collision.glb -> $COLLISION_DIR/$SCENE_NAME.collision.glb"

cp "$SCENE_DIR/alignment_manifest.json" "$DEST_DIR/alignment_manifest.json"
echo "Copied alignment_manifest.json -> $DEST_DIR/alignment_manifest.json"

if [[ -f "$SCENE_DIR/traversal_manifest.json" ]]; then
    cp "$SCENE_DIR/traversal_manifest.json" "$DEST_DIR/traversal_manifest.json"
    echo "Copied traversal_manifest.json -> $DEST_DIR/traversal_manifest.json"
else
    rm -f "$DEST_DIR/traversal_manifest.json"
    echo "No traversal_manifest.json copied (visual-only stage)."
fi

if [[ -f "$SCENE_DIR/collision_benchmark.json" ]]; then
    cp "$SCENE_DIR/collision_benchmark.json" "$DEST_DIR/collision_benchmark.json"
    echo "Copied collision_benchmark.json -> $DEST_DIR/collision_benchmark.json"
else
    echo "WARN: collision_benchmark.json not found; skipping." >&2
fi

# ---------------------------------------------------------------------------
# Generate scene file from template
# ---------------------------------------------------------------------------

# Read the contract values from the manifest using Python (the manifest is JSON,
# and the values we need are nested — doing this in bash would be fragile).
# One value per line: a Transform3D() argument list contains spaces, so `read`
# with the default IFS would split a single transform across several variables.
mapfile -t CONTRACT < <(python3 - "$SCENE_DIR/alignment_manifest.json" "$SCENE_NAME" "$SCENE_DIR/collision.collision.glb" "$SCRIPT_DIR" <<'PYEOF'
import json
import sys

manifest_path, scene_name, glb_path, pipeline_dir = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
with open(manifest_path) as f:
    m = json.load(f)

# Splat node transform: rotation × uniform scale, zero translation.
# From emit_scene_contract.py: the contract's node_transform_matrix() rows.
import numpy as np

basis = m["ply_to_world"]["basis_columns"]
mpu = m["ply_to_world"]["metres_per_unit"]
# Transform3D(row0, row1, row2, translation) — row-major 3x3 + translation.
# The basis_columns are the columns of the rotation matrix.
# Transform3D takes rows, so we transpose.
rot = np.array(basis).T  # now rot[i][j] = basis[j][i] = row i, col j
values = []
for row in range(3):
    for col in range(3):
        values.append(float(rot[row][col]) * mpu)
values.extend([0.0, 0.0, 0.0])  # translation
splat_tf = "Transform3D(%s)" % ", ".join("%.7g" % v for v in values)

# Collision node transform: from collision_params.collision_node_transform.
# basis = contract.rotation @ ENGINE_FRAME_ROTATION.T
# translation = -(contract.rotation @ origin_ply_units) * metres_per_unit
engine_rot = np.array([[-1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, 1.0]])
# basis_columns are the *columns* of the rotation, so transpose before using
# the list as a row-major matrix -- exactly as the splat node above does.  Using
# it untransposed writes the transpose of the correct transform: a valid
# rotation that still loads and renders, but lays the room on its side and puts
# the floor out by the room's width (measured: #355 FreeView's spawn ray landed
# 1.88 m below the contract floor).  The parity check in
# `scripts/splat_pipeline/collider_parity.py` compared this branch against
# `collision_params.collision_node_transform` and caught it.
rot_full = np.array(basis).T  # now rot_full[i][j] = basis[j][i] = row i, col j
collision_basis = rot_full @ engine_rot.T
origin = m["ply_to_world"]["origin_ply_units"]
translation = -(rot_full @ np.array(origin)) * mpu
values = []
for row in range(3):
    for col in range(3):
        values.append(float(collision_basis[row][col]))
values.extend([float(translation[0]), float(translation[1]), float(translation[2])])
collision_tf = "Transform3D(%s)" % ", ".join("%.7g" % v for v in values)

# Safety net: 1.3 m below the lowest surface, 3.0 m margin.
floor_y = m["collider"]["floor_height"]
net_y = floor_y - 1.3
room = m["collider"]
size_x = room["max_corner"][0] - room["min_corner"][0] + 6.0
size_z = room["max_corner"][2] - room["min_corner"][2] + 6.0
centre_x = (room["max_corner"][0] + room["min_corner"][0]) / 2.0
centre_z = (room["max_corner"][2] + room["min_corner"][2]) / 2.0
safety_tf = "Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, %.7g, %.7g, %.7g)" % (centre_x, net_y, centre_z)

# Player spawn: the contract's spawn marker.
spawn = m["spawn"]
spawn_tf = "Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, %.7g, %.7g, %.7g)" % (spawn[0], spawn[1], spawn[2])

# Player: on the generated collision's floor surface under the marker.  The
# backend decides where that surface is -- splat-transform's mesh sits a few
# centimetres from the contract's sheet, the authored shell one voxel above it --
# so the capsule's feet follow the collision rather than the contract.  Placing
# them on the contract plane instead starts the capsule inside an authored floor,
# which the Godot verifier reports as `spawn_capsule_clear` failing by exactly the
# authored offset.  The capsule is 1.2 m tall, so its centre is 0.6 m above the
# floor.  When the GLB cannot be read the contract floor is used and the raycast
# in `verify_staged_scene.gd` is left to report the truth.
player_floor = floor_y
try:
    sys.path.insert(0, pipeline_dir)
    from collision_mesh_world import load_world_mesh
    from splat_frame import FrameContract

    mesh = load_world_mesh(glb_path, FrameContract.load(manifest_path))
    surfaces = mesh.surfaces_under(spawn[0], spawn[2])
    near = surfaces[(surfaces >= floor_y - 0.5) & (surfaces <= floor_y + 0.5)]
    if len(near):
        player_floor = float(near[np.argmin(np.abs(near - floor_y))])
except Exception as error:  # noqa: BLE001 - an optional measurement must not stop staging
    print("WARN: could not measure the collision floor (%s); using the contract floor" % error, file=sys.stderr)
player_y = player_floor + 0.6
player_tf = "Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, %.7g, %.7g, %.7g)" % (spawn[0], player_y, spawn[2])

ply_path = "res://assets/%s/scene.ply" % scene_name
collision_glb_path = "res://assets/%s/collision/%s.collision.glb" % (scene_name, scene_name)

print(splat_tf)
print(collision_tf)
print(safety_tf)
print(spawn_tf)
print(player_tf)
print(ply_path)
print(collision_glb_path)
PYEOF
)

if [[ "${#CONTRACT[@]}" -ne 7 ]]; then
    echo "FAIL: expected 7 contract values, got ${#CONTRACT[@]}." >&2
    exit 1
fi
SPLAT_TRANSFORM="${CONTRACT[0]}"
COLLISION_TRANSFORM="${CONTRACT[1]}"
SAFETY_NET_TRANSFORM="${CONTRACT[2]}"
PLAYER_SPAWN_TRANSFORM="${CONTRACT[3]}"
PLAYER_TRANSFORM="${CONTRACT[4]}"
PLY_PATH="${CONTRACT[5]}"
COLLISION_GLB_PATH="${CONTRACT[6]}"

# Generate the .tscn from the template.
SCENE_FILE="$DEST_DIR/$SCENE_NAME.tscn"
python3 - "$GODOT_SCENE_TEMPLATE" "$SCENE_FILE" "$SPLAT_TRANSFORM" "$COLLISION_TRANSFORM" "$SAFETY_NET_TRANSFORM" "$PLAYER_SPAWN_TRANSFORM" "$PLAYER_TRANSFORM" "$PLY_PATH" "$COLLISION_GLB_PATH" "$SCENE_NAME" <<'PYEOF'
import sys

template_path, out_path = sys.argv[1], sys.argv[2]
splat_tf, collision_tf, safety_tf, spawn_tf, player_tf, ply_path, collision_glb_path, scene_name = sys.argv[3:]

with open(template_path) as f:
    content = f.read()

replacements = {
    "@SCENE_NAME@": scene_name,
    "@SPLAT_TRANSFORM@": splat_tf,
    "@COLLISION_TRANSFORM@": collision_tf,
    "@SAFETY_NET_TRANSFORM@": safety_tf,
    "@PLAYER_SPAWN_TRANSFORM@": spawn_tf,
    "@PLAYER_TRANSFORM@": player_tf,
    "@PLY_PATH@": ply_path,
    "@COLLISION_GLB_PATH@": collision_glb_path,
}
for key, value in replacements.items():
    content = content.replace(key, value)

with open(out_path, "w") as f:
    f.write(content)
PYEOF

echo "Generated $SCENE_FILE"

# ---------------------------------------------------------------------------
# Write scene manifest
# ---------------------------------------------------------------------------

python3 - "$SCENE_DIR" "$DEST_DIR" "$SCENE_NAME" <<'PYEOF'
import hashlib
import json
import sys
from pathlib import Path

scene_dir = Path(sys.argv[1])
dest_dir = Path(sys.argv[2])
scene_name = sys.argv[3]


def sha256(path):
    if not path.is_file():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# Load pipeline state for stage timestamps.
state_path = scene_dir / "pipeline_state.json"
state = {}
if state_path.is_file():
    try:
        state = json.loads(state_path.read_text())
    except (json.JSONDecodeError, OSError):
        pass

# Load alignment manifest for tool versions.
manifest_path = dest_dir / "alignment_manifest.json"
manifest = {}
if manifest_path.is_file():
    try:
        manifest = json.loads(manifest_path.read_text())
    except (json.JSONDecodeError, OSError):
        pass

# Load the selected COLMAP model record (written by run_pipeline.sh after Stage B).
sparse_selection = {}
selection_path = scene_dir / "sparse_model.json"
if selection_path.is_file():
    try:
        sparse_selection = json.loads(selection_path.read_text())
    except (json.JSONDecodeError, OSError):
        sparse_selection = {}


def _tool_versions(scene_dir):
    """Collect tool, model, and checkpoint identity for provenance."""
    versions = {}
    tool_versions_path = scene_dir / "tool_versions.json"
    if tool_versions_path.is_file():
        try:
            versions = json.loads(tool_versions_path.read_text())
        except (json.JSONDecodeError, OSError):
            versions = {}
    # splat_transform is recorded by generate_collision.py in collision_benchmark.json.
    benchmark_path = scene_dir / "collision_benchmark.json"
    if benchmark_path.is_file():
        try:
            benchmark = json.loads(benchmark_path.read_text())
            installed = benchmark.get("tool", {}).get("installed_version")
            if installed:
                versions["splat_transform"] = installed
        except (json.JSONDecodeError, OSError):
            pass
    return {
        "splat_transform": versions.get("splat_transform", "unknown"),
        "colmap": versions.get("colmap", "unknown"),
        "glomap": versions.get("glomap", "unknown"),
        "nerfstudio": versions.get("nerfstudio", "unknown"),
        "gsplat": versions.get("gsplat", "unknown"),
        "pinned_nerfstudio": versions.get("pinned_nerfstudio", "unknown"),
        "pinned_gsplat": versions.get("pinned_gsplat", "unknown"),
        "sparse_model": versions.get("sparse_model", {}),
        "checkpoint": versions.get("checkpoint", {}),
    }

scene_manifest = {
    "scene_name": scene_name,
    "hash_algorithm": "sha256",
    "source_video": str(scene_dir / "video.mp4"),
    "source_video_sha256": sha256(scene_dir / "video.mp4"),
    "sparse_model": sparse_selection,
    "assets": {
        "splat": {
            "path": "res://assets/%s/scene.ply" % scene_name,
            "sha256": sha256(dest_dir / "scene.ply"),
            "splat_count": manifest.get("asset", {}).get("splat_count", 0),
        },
        "collision": {
            "path": "res://assets/%s/collision/%s.collision.glb" % (scene_name, scene_name),
            "sha256": sha256(dest_dir / "collision" / ("%s.collision.glb" % scene_name)),
        },
        "alignment_manifest": {
            "path": "res://assets/%s/alignment_manifest.json" % scene_name,
            "sha256": sha256(dest_dir / "alignment_manifest.json"),
        },
        "traversal_manifest": {
            "path": "res://assets/%s/traversal_manifest.json" % scene_name,
            "sha256": sha256(dest_dir / "traversal_manifest.json"),
            "present": (dest_dir / "traversal_manifest.json").is_file(),
        },
        "collision_benchmark": {
            "path": "res://assets/%s/collision_benchmark.json" % scene_name,
            "sha256": sha256(dest_dir / "collision_benchmark.json"),
        },
    },
    "tools": _tool_versions(scene_dir),
    "stages": {
        name: {
            "status": record.get("status", "unknown"),
            "timestamp": record.get("timestamp", ""),
            "input_hash": record.get("input_hash", ""),
            "output_hash": record.get("output_hash", ""),
        }
        for name, record in state.items()
    },
    "scene_id": manifest.get("scene_id", scene_name),
    "footage_kind": manifest.get("capture", {}).get("footage_kind", "unknown"),
    "walls_measured": manifest.get("capture", {}).get("walls_measured", False),
}

out_path = dest_dir / "scene_manifest.json"
out_path.write_text(json.dumps(scene_manifest, indent=2) + "\n")
print("Wrote %s" % out_path)
PYEOF

# ---------------------------------------------------------------------------
# Update current_scene.txt
# ---------------------------------------------------------------------------

echo "$SCENE_NAME" > "$CURRENT_SCENE"
echo "Updated current_scene.txt -> '$SCENE_NAME'"

echo
echo "=== Godot staging complete ==="
echo "Assets staged at: $DEST_DIR"
echo "Next: cd godot_walk && godot4 --headless --script res://scripts/verify_scene.gd"
