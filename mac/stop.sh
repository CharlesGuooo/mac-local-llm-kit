#!/bin/sh
set -eu
run="$HOME/llm-kit/run"
[ -s "$run/server.pid" ] || exit 0
pid=$(cat "$run/server.pid")
case "$pid" in ''|0|1|*[!0-9]*) echo "invalid pid" >&2; exit 1 ;; esac
if kill -0 "$pid" 2>/dev/null; then
  case "$(ps -ww -p "$pid" -o command=)" in
    *"$HOME/llm-kit/llama-b13559/llama-server -m $HOME/llm-kit/models/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf "*) ;;
    *) echo "unrelated process, refuse to stop" >&2; exit 1 ;;
  esac
  kill -TERM "$pid"
  i=0
  while kill -0 "$pid" 2>/dev/null; do
    case "$(ps -p "$pid" -o stat=)" in *Z*) break ;; esac
    [ "$i" -lt 30 ] || { echo "shutdown timeout" >&2; exit 1; }
    sleep 1
    i=$((i+1))
  done
fi
rm -f "$run/server.pid" "$run/profile"
echo "glimmer stopped"
