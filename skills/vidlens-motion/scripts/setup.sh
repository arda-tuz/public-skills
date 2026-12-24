#!/usr/bin/env bash
# Installs the `vidlens-motion` command, once per computer; run it again after an update of the skill.
#
#   setup.sh            install what is missing into ${VIDLENS_MOTION_HOME:-~/.local/share/vidlens-motion}
#   setup.sh --check    only say what is there and what is missing
#
# Installed: a Python environment (about 6 GB, most of it GPU libraries), the models for following objects (SAM 2.1 tiny)
# and for joints (ViTPose+ large), and a link to the command in ~/.local/bin. Expected from the system: ffmpeg and uv.
# An NVIDIA GPU with about 1 GB of free memory makes `track` fast; without one it runs on the processor, many times
# slower. The rest needs no GPU. What is said in a clip is read with the skill vidlens-study, if it is installed.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
home="${VIDLENS_MOTION_HOME:-$HOME/.local/share/vidlens-motion}"
bin="$HOME/.local/bin"
missing=0
say() { printf '%-16s %s\n' "$1" "$2"; }

need() { # command, where to get it
  if command -v "$1" >/dev/null 2>&1; then say "$1" "found"; else say "$1" "MISSING: $2"; missing=1; fi
}
need ffmpeg "install it with the package manager of the system"
need ffprobe "it comes with ffmpeg"
if command -v vidlens >/dev/null 2>&1; then say "speech" "found"; else say "speech" "optional: install the skill vidlens-study"; fi
need uv "https://docs.astral.sh/uv/getting-started/installation/"

if [ "${1:-}" = "--check" ]; then
  if [ -x "$home/venv/bin/vidlens-motion" ]; then say "environment" "$home/venv"; else say "environment" "MISSING: run setup.sh"; missing=1; fi
  exit "$missing"
fi
[ "$missing" = 0 ] || exit 1

UV_PROJECT_ENVIRONMENT="$home/venv" uv sync --frozen --project "$here"
"$home/venv/bin/vidlens-motion" setup
mkdir -p "$bin"
ln -sfn "$home/venv/bin/vidlens-motion" "$bin/vidlens-motion"
say "command" "$bin/vidlens-motion"
case ":$PATH:" in *":$bin:"*) ;; *) echo "note: $bin is not in PATH; add it, or call $bin/vidlens-motion" ;; esac
