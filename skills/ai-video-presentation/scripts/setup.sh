#!/usr/bin/env bash
# The tools of the video scripts, once per computer.
#
#   setup.sh            install what is missing into $VIDEO_TOOLS (default ~/.local/share/ai-video-presentation)
#   setup.sh --check    only say what is there and what is missing
#
# Installed here: a Python environment with the speech recogniser (faster-whisper; with the CUDA libraries when
# the computer has an NVIDIA card) and the browser driver (playwright-core, which drives the Chrome that is
# already on the computer; no browser is downloaded). Expected from the system: ffmpeg, the poppler tools
# (pdftoppm, pdftotext, pdfinfo), node, python3 with numpy and Pillow, fontconfig, and Chrome or Chromium.
# The recogniser downloads its model (about 3 GB for large-v3) the first time it runs.
set -euo pipefail
TOOLS="${VIDEO_TOOLS:-$HOME/.local/share/ai-video-presentation}"
CHECK=0
[ "${1:-}" = "--check" ] && CHECK=1
missing=0
say() { printf '%-22s %s\n' "$1" "$2"; }

for tool in ffmpeg ffprobe pdftoppm pdftotext pdfinfo node npm python3 fc-match; do
  if command -v "$tool" >/dev/null 2>&1; then say "$tool" "found"; else say "$tool" "MISSING (install it with the system's package manager)"; missing=1; fi
done
if python3 -c "import numpy, PIL" 2>/dev/null; then say "numpy, Pillow" "found"; else say "numpy, Pillow" "MISSING for python3 (pip install numpy pillow)"; missing=1; fi

chrome="${VIDEO_CHROME:-}"
if [ -z "$chrome" ]; then
  for name in google-chrome google-chrome-stable chromium chromium-browser; do
    if command -v "$name" >/dev/null 2>&1; then chrome="$(command -v "$name")"; break; fi
  done
fi
if [ -z "$chrome" ]; then
  for file in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "/Applications/Chromium.app/Contents/MacOS/Chromium"; do
    if [ -x "$file" ]; then chrome="$file"; break; fi
  done
fi
if [ -n "$chrome" ]; then say "browser" "$chrome"; else say "browser" "MISSING (install Chrome or Chromium, or name its program in VIDEO_CHROME)"; missing=1; fi

# Looked for in a variable, not in a pipe: a search that stops at its first hit ends the program before it and
# that reads as a failure here.
filters="$(ffmpeg -hide_banner -filters 2>/dev/null || true)"
case "$filters" in
  *" atempo "*) say "ffmpeg atempo" "found" ;;
  *) say "ffmpeg atempo" "MISSING (needed only for a faster copy of the video)" ;;
esac

if [ -x "$TOOLS/venv/bin/python" ] && "$TOOLS/venv/bin/python" -c "import faster_whisper, numpy" 2>/dev/null; then
  say "speech recogniser" "$TOOLS/venv"
elif [ "$CHECK" = 1 ]; then
  say "speech recogniser" "MISSING (run setup.sh)"; missing=1
else
  mkdir -p "$TOOLS"
  python3 -m venv "$TOOLS/venv"
  "$TOOLS/venv/bin/python" -m pip install --quiet --upgrade pip
  "$TOOLS/venv/bin/python" -m pip install --quiet faster-whisper numpy
  if command -v nvidia-smi >/dev/null 2>&1; then
    # The recogniser finds these libraries by name; speech.py loads them before it starts.
    "$TOOLS/venv/bin/python" -m pip install --quiet nvidia-cublas-cu12 nvidia-cudnn-cu12
  fi
  say "speech recogniser" "installed in $TOOLS/venv"
fi

if [ -f "$TOOLS/node_modules/playwright-core/index.mjs" ]; then
  say "browser driver" "$TOOLS/node_modules/playwright-core"
elif [ "$CHECK" = 1 ]; then
  say "browser driver" "MISSING (run setup.sh)"; missing=1
else
  mkdir -p "$TOOLS"
  npm install --silent --no-fund --no-audit --prefix "$TOOLS" playwright-core
  say "browser driver" "installed in $TOOLS/node_modules"
fi

if [ "$missing" = 1 ]; then echo "something is missing, see above"; exit 1; fi
echo "ready"
