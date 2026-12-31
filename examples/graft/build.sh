#!/bin/sh
# Builds the two grafts into a folder: ./build.sh OUT [NVCC]. Each fits one exact program, known by its build ID; on every other it does nothing.
set -e; here=$(dirname "$0"); out=${1:?folder}; nvcc=${2:-nvcc}
g++ -std=c++20 -O3 -mavx512f -mavx512vl -mavx512bw -mtune=native -Wall -Wextra -fPIC -shared -o "$out/b2sum.so" "$here/b2sum.cpp"
if command -v "$nvcc" > /dev/null; then "$nvcc" -std=c++17 -O3 -shared -Xcompiler -fPIC -o "$out/cray.so" "$here/cray.cu"; else echo "no nvcc: the CUDA graft is left out"; fi
