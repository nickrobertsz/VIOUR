#!/usr/bin/env bash
# VIOUR from any folder: viour.sh COMMAND (see README.md)
cd "$(dirname "$(readlink -f "$0")")" && exec python3 -m viour "$@"
