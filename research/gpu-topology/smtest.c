/* Which shader processors (SMs) of a graphics chip really work? Three independent looks with ordinary CUDA programs; nothing needs to be installed but the driver.
 *  spread      every block notes the SM it ran on (%smid)
 *  staircase   the time for 1, 2, 3 ... blocks of the same work; it rises whenever the blocks no longer fit on all SMs at once. Uses no SM number
 *  throughput  multiply-adds for each clock cycle, for each SM and for the whole chip
 * The first line of the kernel takes the SM number, the last line compares it with the number at the end. */
#include <dlfcn.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define FMAS 512
typedef unsigned long long P;
static void *lib;
static void *sym(const char *n) { void *p = dlsym(lib, n); if (!p) { fprintf(stderr, "libcuda has no %s\n", n); exit(2); } return p; }
#define CU(f, ...) do { int (*q)() = (int (*)())sym(#f); int e_ = q(__VA_ARGS__); if (e_) { fprintf(stderr, "%s: error %d\n", #f, e_); exit(2); } } while (0)
struct rec { uint32_t smid, nsmid, moved; float sum; uint64_t c0, c1, t0, t1; };     /* one for each block, 48 bytes */
static const char *head =
".version 7.0\n.target sm_75\n.address_size 64\n"
".visible .entry work(.param .u64 out, .param .u32 loops) {\n"
".reg .u64 %o, %a, %b, %c0, %c1, %t0, %t1; .reg .u32 %s, %s2, %n, %w, %i, %l, %t, %x; .reg .f32 %f, %m, %k; .reg .pred %p, %q, %z;\n"
"mov.u32 %s, %smid;\nld.param.u64 %o, [out]; cvta.to.global.u64 %o, %o; ld.param.u32 %l, [loops];\n"
"mov.u32 %x, %ctaid.x; mul.wide.u32 %b, %x, 48; add.u64 %a, %o, %b; mov.u32 %t, %tid.x; setp.eq.u32 %p, %t, 0;\n"
"cvt.rn.f32.u32 %f, %t; mov.f32 %m, 0f3F7FFFFE; mov.f32 %k, 0f33D6BF95;\n"
"bar.sync 0; mov.u64 %c0, %clock64; mov.u64 %t0, %globaltimer; mov.u32 %i, 0;\nagain:\n";
static const char *tail =
"add.u32 %i, %i, 1; setp.lt.u32 %q, %i, %l; @%q bra again;\n"
"bar.sync 0; mov.u64 %c1, %clock64; mov.u64 %t1, %globaltimer;\n"
"setp.eq.f32 %z, %f, 0fC2280000; @%z st.global.f32 [%a], %f;\n"      /* never true, but the compiler does not know: the work must not be removed */
"@!%p bra end;\nmov.u32 %n, %nsmid; mov.b32 %w, %f; mov.u32 %s2, %smid; xor.b32 %s2, %s2, %s;\n"
"st.global.u32 [%a], %s; st.global.u32 [%a+4], %n; st.global.u32 [%a+8], %s2; st.global.u32 [%a+12], %w;\n"
"st.global.u64 [%a+16], %c0; st.global.u64 [%a+24], %c1; st.global.u64 [%a+32], %t0; st.global.u64 [%a+40], %t1;\nend: ret;\n}\n";
static void *fn; static P buf; static struct rec *R; static int maxb;
static int wrong;       /* blocks whose result is not what the CPU gets for the same chain of multiply-adds: proof that the work was really done */
static float expect(int loops) { static int l = -1; static float f; if (l != loops) { f = 0; l = loops; for (long i = 0; i < (long)loops*FMAS; i++) f = fmaf(f, 0x1.fffffcp-1f, 0x1.ad7f2ap-24f); } return f; }
static void go(int blocks, int threads, int loops) {
    void *args[] = { &buf, &loops }; CU(cuMemsetD8_v2, buf, (unsigned char)0xFF, sizeof(struct rec)*(size_t)blocks);
    CU(cuLaunchKernel, fn, (unsigned)blocks, 1u, 1u, (unsigned)threads, 1u, 1u, 0u, (void *)0, args, (void **)0, (void **)0); { int (*q)(void) = (int (*)(void))sym("cuCtxSynchronize"); int e_ = q(); if (e_) { fprintf(stderr, "kernel: error %d\n", e_); exit(2); } } CU(cuMemcpyDtoH_v2, (void *)R, buf, sizeof(struct rec)*(size_t)blocks);
    float e = expect(loops); for (int i = 0; i < blocks; i++) wrong += memcmp(&R[i].sum, &e, 4) != 0;
}
static int cmp(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return (x > y)-(x < y); }
int main(int argc, char **argv) {
    char *end = ""; int dev = argc > 1 ? (int)strtol(argv[1], &end, 10) : 0; if (*end || (argc > 1 && !*argv[1])) { fprintf(stderr, "usage: smtest [GPU number]\n"); return 2; }
    int ctxflags = 4 /* wait without a busy loop */, d, v; void *ctx, *mod; char name[128] = "";
    lib = dlopen("libcuda.so.1", RTLD_NOW); if (!lib) { fprintf(stderr, "no libcuda.so.1\n"); return 2; }
    CU(cuInit, 0u); CU(cuDeviceGet, &d, dev); CU(cuDeviceGetName, name, (int)sizeof name, d); CU(cuCtxCreate_v2, &ctx, (unsigned)ctxflags, d);
    char pci[32] = ""; CU(cuDeviceGetPCIBusId, pci, (int)sizeof pci, d); printf("{\"name\": \"%s\", \"pci\": \"%s\"", name, pci); static const struct { const char *n; int a; } A[] = { {"cuda.sm_count", 16}, {"cuda.max_threads_per_block", 1}, {"cuda.clock_khz", 13}, {"cuda.memory_bus_width", 37}, {"cuda.compute_major", 75}, {"cuda.compute_minor", 76}, {"cuda.max_shared_bytes", 8} };
    int sms = 0, T = 1024; for (size_t i = 0; i < sizeof A/sizeof *A; i++) { CU(cuDeviceGetAttribute, &v, A[i].a, d); printf(", \"%s\": %d", A[i].n, v); if (!i) sms = v; if (i == 1 && v < T) T = v; }
    char *ptx = malloc(65536); strcpy(ptx, head); for (int i = 0; i < FMAS; i++) strcat(ptx, "fma.rn.f32 %f, %f, %m, %k;\n"); strcat(ptx, tail);
    char log[4096] = ""; int opt[] = { 5, 6 }; void *val[] = { log, (void *)(uintptr_t)sizeof log }; int (*load)() = (int (*)())sym("cuModuleLoadDataEx"); int e = load(&mod, ptx, 2u, opt, val); if (e) { fprintf(stderr, "PTX: error %d\n%s\n", e, log); return 2; }
    CU(cuModuleGetFunction, &fn, mod, "work"); maxb = sms*64 > 4096 ? sms*64 : 4096; CU(cuMemAlloc_v2, &buf, sizeof(struct rec)*(size_t)maxb); R = malloc(sizeof(struct rec)*(size_t)maxb);
    for (int i = 0; i < 6; i++) go(sms*4, T, 2500);                /* clocks up */
    /* spread: several shapes of work */
    int shape[][3] = { {sms*2, T, 500}, {sms*16, T, 125}, {sms*32, 256, 125}, {sms*64, 32, 125}, {sms, T, 500}, {1, T, 125} }; printf(",\n\"spread\": [");
    for (size_t k = 0; k < sizeof shape/sizeof *shape; k++) for (int rep = 0; rep < 5; rep++) {
        go(shape[k][0], shape[k][1], shape[k][2]); static int n[4096]; memset(n, 0, sizeof n); int bad = 0, moved = 0; unsigned ns = R[0].nsmid;
        for (int i = 0; i < shape[k][0]; i++) { if (R[i].smid < 4096) n[R[i].smid]++; else bad++; moved += R[i].moved != 0; }
        printf("%s\n {\"blocks\": %d, \"threads\": %d, \"loops\": %d, \"nsmid\": %u, \"moved\": %d, \"unwritten\": %d, \"by_smid\": {", k+rep ? "," : "", shape[k][0], shape[k][1], shape[k][2], ns, moved, bad); int f = 1; for (int i = 0; i < 4096; i++) if (n[i]) { printf("%s\"%d\": %d", f ? "" : ", ", i, n[i]); f = 0; } printf("}}");
    }
    /* staircase: median of 7 rounds in shuffled order; time from the first start to the last end on the common clock, and the longest cycle count of a single block */
    int N = sms*4+4; if (N > 1024) N = 1024; printf("],\n\"staircase\": ["); double *w = malloc(sizeof(double)*(size_t)N*7), *c = malloc(sizeof(double)*(size_t)N*7); int *o = malloc(sizeof(int)*(size_t)N); srand(1);
    for (int r = 0; r < 7; r++) { for (int i = 0; i < N; i++) o[i] = i; for (int i = N-1; i > 0; i--) { int j = rand() % (i+1), x = o[i]; o[i] = o[j]; o[j] = x; }
        for (int i = 0; i < N; i++) { int b = o[i]+1; go(b, T, 750); uint64_t a = ~0ull, z = 0, m = 0; for (int q = 0; q < b; q++) { if (R[q].t0 < a) a = R[q].t0; if (R[q].t1 > z) z = R[q].t1; if (R[q].c1-R[q].c0 > m) m = R[q].c1-R[q].c0; } w[(b-1)*7+r] = (double)(z-a)/1e3; c[(b-1)*7+r] = (double)m; } }
    for (int b = 0; b < N; b++) { qsort(w+b*7, 7, sizeof *w, cmp); qsort(c+b*7, 7, sizeof *c, cmp); printf("%s[%d, %.1f, %.0f]", b ? ", " : "", b+1, w[b*7+3], c[b*7+3]); }
    /* throughput: enough blocks to keep every SM full. Cycles are counted on each SM, from its first start to its last end */
    printf("],\n\"throughput\": ["); for (int rep = 0; rep < 9; rep++) {
        int b = sms*16, loops = 1500; go(b, T, loops); static uint64_t a[4096], z[4096]; static int n[4096]; memset(n, 0, sizeof n); uint64_t t0 = ~0ull, t1 = 0; double sum = 0, lo = 1e9, hi = 0; int k = 0;
        for (int i = 0; i < b; i++) { unsigned s = R[i].smid; if (s > 4095) { fprintf(stderr, "SM number %u is out of range\n", s); return 2; } if (!n[s] || R[i].c0 < a[s]) a[s] = R[i].c0; if (!n[s] || R[i].c1 > z[s]) z[s] = R[i].c1; n[s]++; if (R[i].t0 < t0) t0 = R[i].t0; if (R[i].t1 > t1) t1 = R[i].t1; }
        double cyc = 0; for (int i = 0; i < 4096; i++) if (n[i]) { double q = (double)n[i]*T*loops*FMAS/(double)(z[i]-a[i]); sum += q; if (q < lo) lo = q; if (q > hi) hi = q; cyc += (double)(z[i]-a[i]); k++; }
        double s = (double)(t1-t0)/1e9, all = (double)b*T*loops*FMAS; printf("%s\n {\"sms\": %d, \"fma_per_cycle_per_sm\": [%.2f, %.2f], \"fma_per_cycle_chip\": %.1f, \"seconds\": %.6f, \"gflops\": %.1f, \"mhz\": %.0f}", rep ? "," : "", k, lo, hi, sum, s, 2*all/s/1e9, cyc/k/s/1e6);
    }
    printf("],\n\"wrong_results\": %d\n}\n", wrong); CU(cuMemFree_v2, buf); CU(cuCtxDestroy_v2, ctx); return 0;
}
