#!/bin/sh
set -eu
umask 077
base="$HOME/llm-kit"
run="$base/run"
server="$base/llama-b13559/llama-server"
model="$base/models/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf"
draft="$base/models/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf"
proj="$base/models/mmproj-Muse-Glimmer-1.5-30B-INT4.gguf"
profile=${1:-daily}
candidate=${2:-auto}
vision=${3:-text}
die() { echo "$*" >&2; exit 1; }
case "$profile" in
  check) ctx=32768; effort=low ;;
  daily) ctx=65536; effort=medium ;;
  deep) ctx=65536; effort=high ;;
  long) ctx=131072; effort=medium ;;
  *) die "usage: sh mac/start.sh [check|daily|deep|long] [off|auto|A-F] [vision]" ;;
esac
case "$vision" in text|vision) ;; *) die "unknown modality" ;; esac
if [ ! -x "$server" ] || [ ! -s "$model" ] || [ ! -s "$run/api.key" ]; then die "run setup first"; fi
if [ -s "$run/server.pid" ] && kill -0 "$(cat "$run/server.pid")" 2>/dev/null; then die "already running, check status"; fi
if curl --noproxy '*' -s --max-time 2 http://127.0.0.1:8080/health >/dev/null; then die "port 8080 busy"; fi
if [ "$candidate" = auto ]; then
  candidate=A
  if [ "$vision" = text ] && [ -s "$run/best-$profile" ]; then candidate=$(cat "$run/best-$profile"); fi
fi
set -- "$server" -m "$model" -a glimmer -c "$ctx" -np 1 -ngl all -fa on -ctk f16 -ctv f16 -b 2048 -ub 512 \
  --jinja --reasoning-effort "$effort" --temp 1 --top-p 0.95 --top-k 64 --min-p 0 \
  --cache-prompt --ctx-checkpoints 4 --cache-ram 0 --no-cache-idle-slots --no-context-shift \
  --offline --host 127.0.0.1 --port 8080 --api-key-file "$run/api.key" --no-ui --no-agent --no-slots --cors-origins localhost
sampling=greedy
case "$candidate" in
  A|off) length=0 ;;
  B) length=6 ;;
  C) length=7 ;;
  D) length=15 ;;
  E) length=7; sampling=probabilistic ;;
  F) length=15; sampling=probabilistic ;;
  *) die "invalid draft candidate" ;;
esac
if [ "$length" -gt 0 ]; then
  [ -s "$draft" ] || die "missing draft"
  set -- "$@" -md "$draft" --spec-type draft-dflash2 --spec-draft-ngl all --spec-draft-n-max "$length" --spec-draft-sampling "$sampling"
fi
if [ "$vision" = vision ]; then
  [ -s "$proj" ] || die "missing Glimmer 1.5 projector"
  set -- "$@" --mmproj "$proj" --image-max-tokens 4096
else
  set -- "$@" --no-mmproj
fi
if [ "${GLIMMER_BENCH:-}" = 1 ]; then set -- "$@" --metrics; fi
nohup "$@" </dev/null > "$run/server.log" 2>&1 &
pid=$!
echo "$pid" > "$run/server.pid"
echo "$profile $ctx $effort $candidate $vision" > "$run/profile"
i=0
while [ "$i" -lt 180 ]; do
  sleep 1
  kill -0 "$pid" 2>/dev/null || die "server exited, inspect $run/server.log"
  if curl --noproxy '*' -fs --max-time 2 http://127.0.0.1:8080/health >/dev/null; then
    echo "glimmer ready on 127.0.0.1:8080 pid=$pid $(cat "$run/profile")"
    exit 0
  fi
  i=$((i+1))
done
echo "Startup timeout" >&2
sh "$(dirname "$0")/stop.sh"
exit 1
