#!/usr/bin/env bash
# Opt-in pre-commit hook for the global version table (issue #295, phase 7 #334).
#
# Install it with godot_walk/scripts/install_version_hook.sh. The installer
# never writes into .git/hooks on its own.
set -euo pipefail

repo_root="$(git rev-parse --show-toplevel)"
exec "$repo_root/godot_walk/scripts/check_versions.sh" --staged
