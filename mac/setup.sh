#!/bin/sh
set -eu
umask 077
HERE=$(cd "$(dirname "$0")" && pwd)
BASE="$HOME/llm-kit"
sh "$HERE/preflight.sh"
mkdir -p "$BASE/run" "$BASE/results" "$BASE/models"
chmod 700 "$BASE/run" "$BASE/results"
sh "$HERE/fetch.sh" selftest "$BASE/selftest"
sh "$HERE/fetch.sh" llama-b13559 "$BASE/engines"
tar -xzf "$BASE/engines/llama-b13559-bin-macos-arm64.tar.gz" -C "$BASE"
"$BASE/llama-b13559/llama-server" --version
for tag in glimmer-1.5-30b-int4 glimmer-1.5-30b-dflash2 glimmer-1.5-30b-vision; do
  sh "$HERE/fetch.sh" "$tag" "$BASE/models"
done
if [ ! -s "$BASE/run/api.key" ]; then openssl rand -hex 32 > "$BASE/run/api.key"; fi
chmod 600 "$BASE/run/api.key"
echo "Ready. From the kit directory run: sh mac/start.sh check off"
