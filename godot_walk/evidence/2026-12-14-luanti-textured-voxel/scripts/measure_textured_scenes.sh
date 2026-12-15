#!/usr/bin/env bash
# Issue #413: measure the textured 0.5 m voxel worlds on the Luanti 5.18.1 server.
# Run inside the runtime flake dev shell:
#   cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
#   nix develop -c bash <evidence>/scripts/measure_textured_scenes.sh
set -euo pipefail

RUNTIME="${RUNTIME:-/mnt/sharedOs/backrooms-track-a-runtime/luanti}"
SCENES="${SCENES:-cathedral_05m hall_v2_05m}"
cd "$RUNTIME"
mkdir -p logs

for scene in $SCENES; do
  world="worlds/voxel_textured_$scene"
  log="logs/measure_textured_${scene}.log"
  rm -f "$log" "logs/measure_textured_${scene}_stdout.log" \
    "$world/textured_metrics.json"
  rm -f "$world/map.sqlite" "$world/force_loaded.txt" "$world/env_meta.txt" \
    "$world/map_meta.txt" "$world/mod_storage.sqlite" "$world/auth.sqlite" \
    "$world/players.sqlite"
  timeout 60 ./src/bin/luantiserver --config config/textured_measure.conf \
    --world "$world" --gameid backroomtest --logfile "$log" < /dev/null \
    > "logs/measure_textured_${scene}_stdout.log" 2>&1 || true
  if [[ ! -f "$world/textured_metrics.json" ]]; then
    echo "FAILED: $scene produced no textured_metrics.json" >&2
    tail -30 "$log" >&2 || true
    exit 1
  fi
  cp "$world/textured_metrics.json" "logs/measure_textured_${scene}.json"
  echo "== $scene"
  grep -E "\[textured:emerge\]|\[textured:build\]|\[textured:report\]" "$log" | tail -4
done
