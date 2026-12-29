#!/usr/bin/env bash
# The whole PS4 part: small first, then more agents, more context, then simultaneous requests.
cd "$(dirname "$0")/../.." ; r="python3 experiments/shared_context/run.py --worker ${1:-ps4-fat}"
$r --agents 2 --sections 6 --tag small
$r --agents 4 --sections 6 --tag agents4
$r --agents 4 --sections 40 --tag context40
$r --agents 2 --sections 6 --modes D --parallel 2 --tag parallel
$r --agents 3 --sections 6 --modes D --parallel 3 --tag parallel
$r --agents 4 --sections 6 --modes D --parallel 4 --tag parallel
echo CAMPAIGN DONE
