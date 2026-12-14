#!/usr/bin/env bash
# Issue #410: measure each voxel world on the dedicated Luanti 5.18.1 server.
# Run inside the runtime flake dev shell:
#   cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
#   nix develop -c bash /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts/measure_voxel_scenes.sh
set -euo pipefail

RUNTIME="${RUNTIME:-/mnt/sharedOs/backrooms-track-a-runtime/luanti}"
SCENES="${SCENES:-cathedral_1m cathedral_05m cathedral_025m hall_v2_1m hall_v2_05m hall_v2_025m}"
cd "$RUNTIME"
mkdir -p logs

for scene in $SCENES; do
  world="worlds/voxel_$scene"
  log="logs/measure_${scene}.log"
  rm -f "$log" "logs/measure_${scene}_stdout.log" "$world/voxel_metrics.json"
  rm -f "$world/map.sqlite" "$world/force_loaded.txt" "$world/env_meta.txt" \
        "$world/map_meta.txt" "$world/mod_storage.sqlite" "$world/auth.sqlite" \
        "$world/players.sqlite"
  timeout 60 ./src/bin/luantiserver --config config/voxel_measure.conf --world "$world" \
    --gameid backroomtest --logfile "$log" < /dev/null \
    > "logs/measure_${scene}_stdout.log" 2>&1 || true
  if [[ ! -f "$world/voxel_metrics.json" ]]; then
    echo "FAILED: $scene produced no voxel_metrics.json" >&2
    tail -30 "$log" >&2 || true
    exit 1
  fi
  cp "$world/voxel_metrics.json" "logs/measure_${scene}.json"
  echo "== $scene"
  grep -E "\[voxel:emerge\]|\[voxel:build\]|\[voxel:report\]" "$log" | tail -4
done
