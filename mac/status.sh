#!/bin/sh
set -eu
run="$HOME/llm-kit/run"
[ -s "$run/server.pid" ] || { echo "not running"; exit 1; }
pid=$(cat "$run/server.pid")
case "$pid" in ''|0|1|*[!0-9]*) exit 1 ;; esac
case "$(ps -ww -p "$pid" -o command=)" in
  *"$HOME/llm-kit/llama-b13559/llama-server -m $HOME/llm-kit/models/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf "*) ;;
  *) echo "stale pid file"; exit 1 ;;
esac
echo "glimmer pid=$pid $(cat "$run/profile")"
curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8080/health
echo
ps -p "$pid" -o pid=,rss=,etime=
if [ "$(uname -s)" = Darwin ]; then sysctl vm.swapusage; fi
