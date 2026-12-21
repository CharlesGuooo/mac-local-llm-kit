#!/bin/sh
set -eu
if [ "$(uname -s)" != Darwin ] || [ "$(uname -m)" != arm64 ]; then
  echo "Requires native Apple Silicon macOS" >&2
  exit 1
fi
sw_vers
sysctl -n machdep.cpu.brand_string
sysctl -n hw.memsize | awk '{printf "%.1f GiB unified memory\n",$1/1073741824}'
df -Ph "$HOME"
for name in curl tar awk shasum openssl; do command -v "$name" || exit 1; done
if lsof -nP -iTCP:8080 -sTCP:LISTEN; then echo "Port 8080 already in use" >&2; exit 1; fi
if xcode-select -p >/dev/null 2>&1; then
  git --version
  python3 --version || echo "Worker and calibration need Python 3.9+"
else
  echo "Check Python 3.9+ and Git before calibration or Copilot integration."
fi
for name in ffmpeg ffprobe; do command -v "$name" || echo "$name not found (optional for video)"; done
echo "Allow at least 22 GiB free for a fresh install."
