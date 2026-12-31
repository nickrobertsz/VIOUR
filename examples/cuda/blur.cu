// VIOUR example: box blur of 16-bit pictures in CUDA, written the plain way on purpose. Every pixel reads its whole window, like a tourist who reads every page of the menu.
// Whole numbers only: a right program writes the same bytes whatever its order of work is. Usage: blur WIDTH HEIGHT RADIUS PASSES SEED OUTPUT
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
#ifndef BW
#define BW 8
#endif
#ifndef BH
#define BH 8
#endif
#define CHECK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { fprintf(stderr, "%s: %s\n", #x, cudaGetErrorString(e)); exit(1); } } while (0)

// Outside the picture the nearest pixel of the edge counts.
__global__ void blur(const uint16_t *in, uint16_t *out, int w, int h, int r) {
    int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= w || y >= h) return;
    uint32_t sum = 0;
    for (int dy = -r; dy <= r; dy++)
        for (int dx = -r; dx <= r; dx++) {
            int sx = min(max(x + dx, 0), w - 1), sy = min(max(y + dy, 0), h - 1);
            sum += in[(size_t)sy * w + sx];
        }
    out[(size_t)y * w + x] = sum / ((2 * r + 1) * (2 * r + 1));
}

int main(int argc, char **argv) {
    if (argc != 7) { fprintf(stderr, "width height radius passes seed output\n"); return 2; }
    int w = atoi(argv[1]), h = atoi(argv[2]), r = atoi(argv[3]), passes = atoi(argv[4]); uint64_t s = strtoull(argv[5], 0, 10);
    if (w < 1 || h < 1 || r < 0 || r > 60 || passes < 1) return 2;
    size_t n = (size_t)w * h; std::vector<uint16_t> pic(n);
    for (size_t i = 0; i < n; i++) { s = s * 6364136223846793005ull + 1442695040888963407ull; pic[i] = s >> 48; }
    uint16_t *a, *b;
    CHECK(cudaMalloc(&a, n * sizeof(uint16_t)));
    CHECK(cudaMalloc(&b, n * sizeof(uint16_t)));
    CHECK(cudaMemcpy(a, pic.data(), n * sizeof(uint16_t), cudaMemcpyHostToDevice));
    dim3 block(BW, BH), grid((w + BW - 1) / BW, (h + BH - 1) / BH);
    for (int p = 0; p < passes; p++) {
        blur<<<grid, block>>>(a, b, w, h, r);
        CHECK(cudaGetLastError());
        uint16_t *t = a; a = b; b = t;
    }
    CHECK(cudaMemcpy(pic.data(), a, n * sizeof(uint16_t), cudaMemcpyDeviceToHost));
    FILE *f = fopen(argv[6], "wb"); if (!f) return 1;
    bool ok = fwrite(pic.data(), sizeof(uint16_t), n, f) == n;
    return fclose(f) || !ok;
}
