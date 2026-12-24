#!/usr/bin/env bash
# Installs the `vidlens` command, once per computer; run it again after an update of the skill.
#
#   setup.sh            install what is missing into ${VIDLENS_HOME:-~/.local/share/vidlens}
#   setup.sh --check    only say what is there and what is missing
#
# Installed: a Python environment (about 4 GB, most of it GPU libraries), the speech model (about 800 MB after its
# conversion), and a link to the command in ~/.local/bin. Expected from the system: Linux, an NVIDIA GPU with its driver
# and about 3 GB of free memory, ffmpeg and uv.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
home="${VIDLENS_HOME:-$HOME/.local/share/vidlens}"
bin="$HOME/.local/bin"
missing=0
say() { printf '%-16s %s\n' "$1" "$2"; }

need() { # command, where to get it
  if command -v "$1" >/dev/null 2>&1; then say "$1" "found"; else say "$1" "MISSING: $2"; missing=1; fi
}
need ffmpeg "install it with the package manager of the system"
need ffprobe "it comes with ffmpeg"
need uv "https://docs.astral.sh/uv/getting-started/installation/"
need nvidia-smi "an NVIDIA GPU and its driver are needed for the speech model"

if [ "${1:-}" = "--check" ]; then
  if [ -x "$home/venv/bin/vidlens" ]; then say "environment" "$home/venv"; else say "environment" "MISSING: run setup.sh"; missing=1; fi
  if [ -f "$home/models/thewhisper-large-v3-turbo-ct2/model.bin" ]; then say "speech model" "found"; else say "speech model" "MISSING: run setup.sh"; missing=1; fi
  exit "$missing"
fi
[ "$missing" = 0 ] || exit 1

UV_PROJECT_ENVIRONMENT="$home/venv" uv sync --frozen --project "$here"
"$home/venv/bin/vidlens" setup
mkdir -p "$bin"
ln -sfn "$home/venv/bin/vidlens" "$bin/vidlens"
say "command" "$bin/vidlens"
case ":$PATH:" in *":$bin:"*) ;; *) echo "note: $bin is not in PATH; add it, or call $bin/vidlens" ;; esac
