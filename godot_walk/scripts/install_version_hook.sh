#!/usr/bin/env bash
# Install the opt-in version-table pre-commit hook (issue #295, phase 7 #334).
#
# The hook is opt-in by design (Amendment 1, A1.5): .git/hooks is local and is
# not versioned. This script copies the hook only when the operator runs it.
#
# Usage:
#   godot_walk/scripts/install_version_hook.sh [--force]
#
# Without --force the installer refuses to replace an existing pre-commit hook,
# so a git-lfs hook or a local hook is never lost by accident.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$script_dir/../.." && pwd)"
source_hook="$script_dir/pre-commit-version-check.sh"
force=false

case "${1:-}" in
  "") ;;
  --force) force=true ;;
  *)
    echo "usage: $0 [--force]" >&2
    exit 2
    ;;
esac

hooks_dir="$(git -C "$repo_root" rev-parse --git-path hooks)"
if [[ "$hooks_dir" != /* ]]; then
  hooks_dir="$repo_root/$hooks_dir"
fi
target="$hooks_dir/pre-commit"

if [[ -e "$target" && "$force" != true ]]; then
  echo "refusing to overwrite $target; pass --force to replace it" >&2
  exit 1
fi

mkdir -p "$hooks_dir"
install -m 0755 "$source_hook" "$target"
echo "installed the version-table pre-commit hook at $target"
