#!/bin/sh
# Needs the open kernel module source of the running driver, for the struct layouts. Another place: NVSRC=/path ./build.sh
set -e; cd "$(dirname "$0")"; v=$(sed -n 's/^NVRM version:.* \([0-9][0-9.]*\)  *Release.*/\1/p' /proc/driver/nvidia/version); s=${NVSRC:-/usr/src/nvidia-$v}
[ -n "$v" ] && grep -qxF "NVIDIA_VERSION = $v" "$s/version.mk" || { echo "the source in $s is not version $v" >&2; exit 1; }
mkdir -p ../../build; gcc -std=gnu11 -O1 -Wall -Wextra -Wno-unused-parameter -isystem "$s/src/common/sdk/nvidia/inc" -isystem "$s/src/common/shared/inc" -o ../../build/rminfo rminfo.c; gcc -std=gnu11 -O1 -Wall -Wextra -march=native -o ../../build/smtest smtest.c -ldl -lm
