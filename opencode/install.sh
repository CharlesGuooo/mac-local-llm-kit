#!/bin/sh
# Optional, per-user client for the existing llama.cpp service.
set -eu
umask 077
die() { echo "$*" >&2; exit 1; }
if [ "$(uname -s)" != Darwin ] || [ "$(uname -m)" != arm64 ]; then
  die "OpenCode client requires an Apple Silicon Mac."
fi
here=$(cd "$(dirname "$0")" && pwd)
root="$HOME/llm-kit/opencode"
cmd="$HOME/.local/bin/glimmer-code"
for target in "$cmd" "$root"; do
  if [ -e "$target" ] || [ -L "$target" ]; then die "$target already exists; preserve it before installing."; fi
done

mkdir -p "$HOME/llm-kit" "$HOME/.local/bin"
stage=$(mktemp -d "$HOME/llm-kit/.opencode-install.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
zip=${1:-}
if [ -z "$zip" ]; then
  zip="$stage/opencode.zip"
  curl -fLsS --retry 3 -o "$zip" https://github.com/anomalyco/opencode/releases/download/v2.6.6/opencode-darwin-arm64.zip
fi
sha=$(shasum -a 256 < "$zip" | awk '{print $1}')
[ "$sha" = bb743972e90a818371c432e7076646b7fb2872b94c8b3ebd31717de4c636253d ] || die "OpenCode SHA-256 mismatch"
mkdir -p "$stage/client/bin"
unzip -q "$zip" opencode -d "$stage/client/bin"
cp -R "$here/profile" "$stage/client/"
cp "$here/glimmer-code" "$stage/glimmer-code"
chmod 700 "$stage/client/bin/opencode" "$stage/glimmer-code"
mv "$stage/client" "$root"
mv "$stage/glimmer-code" "$cmd"
echo "OpenCode 2.6.6 ready. Start llama.cpp, then run $cmd in your project."
