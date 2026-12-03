#!/usr/bin/env bash
# Run the version-table checks (issue #295, phase 7 #334).
#
# Usage:
#   godot_walk/scripts/check_versions.sh
#   godot_walk/scripts/check_versions.sh --staged
#
# The default run checks the table against the tree, checks every admitted
# module against the current chain, and scans live scripts for retired version
# literals. --staged adds the pre-commit guard: a staged edit to a versioned
# file must be part of a bump receipt or a pending bump.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$script_dir/../.." && pwd)"
cd "$repo_root"

case "${1:-}" in
  ""|--staged) ;;
  *)
    echo "usage: $0 [--staged]" >&2
    exit 2
    ;;
esac

status=0
log_dir="$(mktemp -d)"
trap 'rm -rf "$log_dir"' EXIT

run_check() {
  local label="$1"
  shift
  if "$@" >"$log_dir/output" 2>&1; then
    printf '%s: ok\n' "$label"
  else
    printf '%s: FAILED\n' "$label"
    cat "$log_dir/output"
    status=1
  fi
}

run_check "version table" python3 "$script_dir/version_table.py" check
run_check "module chain" python3 "$script_dir/module_chain_versions.py" check
run_check "retired literals" python3 "$script_dir/version_table.py" literals

if [[ "${1:-}" == "--staged" ]]; then
  run_check "staged versioned edits" python3 "$script_dir/version_table.py" staged
fi

exit "$status"
