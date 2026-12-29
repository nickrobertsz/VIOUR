#!/usr/bin/env bash
# llama-server with several slots for the laptop part of the experiment. Env: LLAMA (folder with llama-server), GGUF, LIBS, NP, CTX, PORT, EXTRA. Holds LOCK (when set) so that other GPU jobs wait.
set -e; [ -n "$LOCK" ] && { exec 9>>"$LOCK"; flock -w 600 9; }
export LD_LIBRARY_PATH="$LIBS"; exec "$LLAMA/llama-server" -m "$GGUF" -a dory2-4b-laptop -ngl 99 -c "${CTX:-24576}" -np "${NP:-1}" --host 127.0.0.1 --port "${PORT:-8096}" --jinja --reasoning auto --override-kv "dory2.num_loops=int:2,dory2.recurrent_kv_cache_mode=str:last_loop" $EXTRA
