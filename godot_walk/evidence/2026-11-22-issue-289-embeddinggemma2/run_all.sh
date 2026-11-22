#!/usr/bin/env bash
# Reproduce the issue-289 spike. Set PYTHON to the environment described in
# requirements.txt (Python 3.12, CUDA torch, transformers 5.24).
set -euo pipefail
cd "$(dirname "$0")/scripts"
PYTHON="${PYTHON:-python3}"
"$PYTHON" test_spike.py
"$PYTHON" build_manifest.py
"$PYTHON" embed_all.py
"$PYTHON" contact_sheets.py
"$PYTHON" compute_metrics.py
"$PYTHON" embed_video_frames.py
"$PYTHON" video_metrics.py
"$PYTHON" audio_metrics.py
