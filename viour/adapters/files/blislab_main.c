/* Small driver of VIOUR for BLISlab, which is a library: C += A*B, several times, and one checksum for each column of C.
   All elements of A and B are small whole numbers, so every sum is exact and every correct program writes the same bytes, whatever its order of work is. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "bl_dgemm.h"
static uint64_t next(uint64_t *s) { uint64_t z = (*s += 0x9E3779B97F4A7C15ull); z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; return z ^ (z >> 31); }
static void fill(double *x, size_t n, uint64_t s) {
    for (size_t i = 0; i < n; i += 16) { uint64_t r = next(&s); for (size_t j = i; j < i + 16 && j < n; j++, r >>= 4) x[j] = (double)(int)(r & 15) - 7; }
}
int main(int argc, char **argv) {
    if (argc != 7) { fprintf(stderr, "m n k times seed output\n"); return 2; }
    int m = atoi(argv[1]), n = atoi(argv[2]), k = atoi(argv[3]), times = atoi(argv[4]); uint64_t seed = strtoull(argv[5], 0, 10);
    if (m < 1 || n < 1 || k < 1 || times < 1) return 2;
    int ldc = (m + DGEMM_MR - 1) / DGEMM_MR * DGEMM_MR;      /* the kernels always write whole tiles: room for the last one */
    double *A = bl_malloc_aligned(m, k, sizeof(double)), *B = bl_malloc_aligned(k, n, sizeof(double)), *C = bl_malloc_aligned(ldc, n + DGEMM_NR, sizeof(double));
    fill(A, (size_t)m * k, seed); fill(B, (size_t)k * n, seed + 1); memset(C, 0, sizeof(double) * ldc * (n + DGEMM_NR));
    for (int t = 0; t < times; t++) bl_dgemm(m, n, k, A, m, B, k, C, ldc);
    uint64_t *h = malloc(sizeof(uint64_t) * n); if (!h) return 1;
    for (int j = 0; j < n; j++) {
        uint64_t s = 0xcbf29ce484222325ull;
        for (int i = 0; i < m; i++) { double v = C[(size_t)j * ldc + i] + 0.0; uint64_t b; memcpy(&b, &v, 8); s = (s ^ b) * 0x100000001b3ull; s ^= s >> 29; }
        h[j] = s;
    }
    FILE *f = fopen(argv[6], "wb"); if (!f) return 1;
    int ok = fwrite(h, sizeof(uint64_t), n, f) == (size_t)n; return fclose(f) || !ok;
}
