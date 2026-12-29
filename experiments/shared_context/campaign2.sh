#!/usr/bin/env bash
# rest of the PS4 part: larger shared context only with branches, then simultaneous requests
cd "$(dirname "$0")/../.."; r="python3 experiments/shared_context/run.py --worker ${1:-ps4-fat}"
$r --agents 4 --sections 40 --modes D,E --tag context40
for n in 2 3 4; do $r --agents $n --sections 6 --modes D --parallel $n --tag parallel; done
echo CAMPAIGN DONE
