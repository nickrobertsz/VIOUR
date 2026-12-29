#!/usr/bin/env bash
# The laptop part: one slot with all modes, then 2 and 4 slots with simultaneous requests. Env as in laptop_server.sh.
cd "$(dirname "$0")/../.."; run() { python3 experiments/shared_context/run.py --worker laptop --url http://127.0.0.1:8096/v1 --agents 4 --sections 6 "$@"; }
S=; up() { NP=$1 EXTRA=$2 experiments/shared_context/laptop_server.sh > logs/llama-np$1.log 2>&1 & S=$!; for i in $(seq 90); do curl -s -m 1 http://127.0.0.1:8096/health | grep -q ok && break; sleep 1; done; echo "np=$1 $2 memory $(nvidia-smi --query-gpu=memory.used --format=csv,noheader)"; }; down() { kill $S; wait $S 2>/dev/null; sleep 2; }
up 1; run --modes A,B,C,D,E --tag laptop-np1; down
up 2; run --modes D --parallel 2 --tag laptop-np2; down
up 3; run --modes D --parallel 3 --tag laptop-np3; down
up 4; run --modes B,D --parallel 4 --tag laptop-np4; down
up 4 --kv-unified; run --modes D --parallel 4 --tag laptop-np4-unified; down; echo LAPTOP DONE
