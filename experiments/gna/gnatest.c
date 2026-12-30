/* Talks to the GNA driver without Intel's library, because the library is happy to compute on the processor and call it a day.
 * gcc -std=gnu11 -O2 -march=native -Wall -I/usr/include/drm -Ipatches/gna/files/include -o build/gnatest experiments/gna/gnatest.c
 * gnatest NODE params | memory | affine INPUTS OUTPUTS TIMES [key=value ...]
 * Layout of a job: Intel's archived library (github.com/intel/gna, LayerDescriptor.cpp and GnaConfig.h, read and not copied). */
#include <drm/gna_drm.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
static int fd;
static void die(const char *w) { fprintf(stderr, "%s: %s\n", w, strerror(errno)); exit(1); }
struct buf { uint32_t h; size_t n; uint8_t *p; };
static struct buf make(size_t n) {
    union gna_gem_new g = { .in.size = n }; if (ioctl(fd, DRM_IOCTL_GNA_GEM_NEW, &g)) die("new buffer");
    struct buf b = { g.out.handle, g.out.size_granted, 0 }; b.p = mmap(0, b.n, PROT_READ|PROT_WRITE, MAP_SHARED, fd, g.out.vma_fake_offset); if (b.p == MAP_FAILED) die("mmap"); return b;
}
static void drop(struct buf b) { munmap(b.p, b.n); struct gna_gem_free f = { b.h }; if (ioctl(fd, DRM_IOCTL_GNA_GEM_FREE, &f)) die("free buffer"); }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec+t.tv_nsec*1e-9; }
static int cmp(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return (x > y)-(x < y); }
static void put(uint8_t *d, int at, uint32_t v, int n) { memcpy(d+at, &v, n); }
/* out = bias + weights * in for 1 to 8 inputs that share the weights; 16-bit inputs, 32-bit sums. The answer is computed here too; the chip gets no credit for effort.
 * Memory as the chip sees it starts at 0: one layer descriptor of 128 bytes, then the arrays, each at a multiple of 64. A guard follows the output.
 * key=value: bits=16|8 groups=1..8 cache=leave|hot|cold (before each job the processor reads all weights, or throws them out of every cache) rate=JOBS_PER_SECOND on=gna|cpu|none check=0 */
static long opt(int c, char **v, const char *k, long d) { size_t n = strlen(k); for (int i = 6; i < c; i++) if (!strncmp(v[i], k, n) && v[i][n] == '=') return strtol(v[i]+n+1, 0, 10); return d; }
static const char *word(int c, char **v, const char *k, const char *d) { size_t n = strlen(k); for (int i = 6; i < c; i++) if (!strncmp(v[i], k, n) && v[i][n] == '=') return v[i]+n+1; return d; }
static void flush(const uint8_t *p, size_t n) { for (size_t i = 0; i < n; i += 64) __builtin_ia32_clflush(p+i); __builtin_ia32_mfence(); }
/* One processor thread. The inputs of all groups lie side by side, so the inner loop is one that a compiler likes. */
#define CPU(NAME, T) static __attribute__((optimize("O3"))) void NAME(int in, int out, int g, const int16_t *x, const T *w, const int32_t *bias, int32_t *want) { \
    static int16_t y[8][12288]; for (int k = 0; k < g; k++) for (int i = 0; i < in; i++) y[k][i] = x[i*g+k]; \
    for (int o = 0; o < out; o++) for (int k = 0; k < g; k++) { int32_t s = bias[o]; const T *q = w+(size_t)o*in; const int16_t *z = y[k]; for (int i = 0; i < in; i++) s += (int32_t)q[i]*z[i]; want[o*g+k] = s; } }
CPU(cpu16, int16_t) CPU(cpu8, int8_t)
static int affine(int c, char **v) {
    enum { GUARD = 4096 }; int in = atoi(v[3]), out = atoi(v[4]), times = atoi(v[5]), bits = opt(c, v, "bits", 16), g = opt(c, v, "groups", 1), check = opt(c, v, "check", 1); double rate = opt(c, v, "rate", 0);
    const char *cache = word(c, v, "cache", "leave"), *on = word(c, v, "on", "gna"); int gna = !strcmp(on, "gna"), cpu_ = !strcmp(on, "cpu"), hot = !strcmp(cache, "hot"), cold = !strcmp(cache, "cold");
    if (in < 8 || in % 8 || in > 12288 || out < 1 || out > 8192 || times < 1 || times > 1000000 || g < 1 || g > 8 || (bits != 8 && bits != 16)) { fprintf(stderr, "inputs: a multiple of 8 up to 12288; outputs up to 8192; groups 1 to 8; bits 8 or 16\n"); return 2; }
#define UP(x) (((size_t)(x)+63) & ~(size_t)63)
    static const int ROOM[] = { 12288, 12288, 12096, 12288, 12000, 12096, 12096, 12288 };     /* inputs that fit into the chip at once, for each number of groups */
    int iters = (in*g-1)/ROOM[g-1]+1, last = (in*g-(iters-1)*ROOM[g-1])/g; if (last % 8 || iters > 255) { fprintf(stderr, "this shape does not fit the input buffer\n"); return 2; }
    size_t nw = (size_t)in*out*(bits/8), nb = out*(bits == 8 ? 8 : 4), no = (size_t)out*g*4, oi = 128, ob = UP(oi+in*g*2), ow = UP(ob+nb), oo = UP(ow+nw), all = oo+UP(no)+GUARD; struct buf b = make(all);
    int16_t *x = malloc(in*g*2), *w16 = malloc((size_t)in*out*2); int8_t *w8 = (int8_t *)w16; int32_t *bias = malloc(out*4), *want = malloc(no), *got = malloc(no+GUARD); double *ms = malloc(times*sizeof *ms); if (!x || !w16 || !bias || !want || !got || !ms) die("memory");
    srand(1); for (int i = 0; i < in*g; i++) x[i] = rand()%401-200; for (size_t i = 0; i < (size_t)in*out; i++) if (bits == 8) w8[i] = rand()%201-100; else w16[i] = rand()%801-400;
    for (int i = 0; i < out; i++) { bias[i] = rand()%200001-100000; if (bits == 8) { put(b.p, ob+i*8, bias[i], 4); put(b.p, ob+i*8+4, 1, 4); } else put(b.p, ob+i*4, bias[i], 4); }     /* with 8 bits each bias brings a factor for its row: 1 */
    uint8_t d[128] = { 0 }; put(d, 0x01, bits == 8, 1); put(d, 0x02, in, 2); put(d, 0x04, out, 2); put(d, 0x06, g, 1); put(d, 0x07, iters, 1); put(d, 0x08, last, 2);
    put(d, 0x20, oi, 4); put(d, 0x24, oo, 4); put(d, 0x28, oo, 4); put(d, 0x30, ow, 4); put(d, 0x34, ob, 4);
    memcpy(b.p, d, 128); memcpy(b.p+ow, w16, nw); uint64_t cyc = 0, stall = 0; int wrong = 0; static volatile long sink; double t0 = now();
    for (int r = 0; r < times; r++) {
        if (rate > 0) { double w = t0+r/rate-now(); if (w > 0) { struct timespec s = { (time_t)w, (long)((w-(time_t)w)*1e9) }; nanosleep(&s, 0); } }
        if (!gna && !cpu_) { ms[r] = 0; continue; }
        x[r % (in*g)] ^= 1; if (gna) memcpy(b.p+oi, x, in*g*2);        /* another input every time */
        if (gna && check) memset(b.p+oo, 0xA5, UP(no)+GUARD);
        if (hot) for (size_t i = 0; i < all; i += 64) sink += b.p[i];
        if (cold) flush(b.p, all);
        double t = now();
        if (cpu_) { if (bits == 8) cpu8(in, out, g, x, (int8_t *)b.p+ow, bias, want); else cpu16(in, out, g, x, (int16_t *)(b.p+ow), bias, want); ms[r] = (now()-t)*1e3; continue; }
        struct gna_buffer gb = { .handle = b.h, .size = all }; union gna_compute j = { .in.config = { .layer_base = 0, .layer_count = 1, .buffers_ptr = (uintptr_t)&gb, .buffer_count = 1, .gna_mode = GNA_MODE_XNN, .hw_perf_encoding = 1 } };
        if (ioctl(fd, DRM_IOCTL_GNA_COMPUTE, &j)) die("submit");
        uint64_t id = j.out.request_id; union gna_wait q = { .in = { .request_id = id, .timeout = 12000 } };
        int e = ioctl(fd, DRM_IOCTL_GNA_WAIT, &q); ms[r] = (now()-t)*1e3; if (e) { fprintf(stderr, "job %d: %s, hardware status %#x\n", r, strerror(errno), q.out.hw_status); return 1; }
        cyc += q.out.hw_perf.total; stall += q.out.hw_perf.stall; if (!check) continue;
        if (bits == 8) cpu8(in, out, g, x, w8, bias, want); else cpu16(in, out, g, x, w16, bias, want);
        memcpy(got, b.p+oo, no+GUARD); int bad = 0; for (int o = 0; o < out*g; o++) bad += got[o] != want[o]; for (size_t k = no/4; k < (no+GUARD)/4; k++) bad += (uint32_t)got[k] != 0xA5A5A5A5u;
        if (bad && wrong++ < 3) printf("job %d: %d wrong values, first %d instead of %d\n", r, bad, got[0], want[0]);
    }
    double wall = now()-t0; qsort(ms, times, sizeof *ms, cmp); printf("{\"on\": \"%s\", \"inputs\": %d, \"outputs\": %d, \"bits\": %d, \"groups\": %d, \"cache\": \"%s\", \"jobs\": %d, \"checked\": %d, \"wrong_jobs\": %d, \"ms_median\": %.4f, \"ms_min\": %.4f, \"ms_max\": %.4f, \"gmac_s\": %.3f, \"cycles\": %llu, \"stalled\": %llu, \"seconds\": %.3f}\n",
        on, in, out, bits, g, cache, times, check && gna ? times : 0, wrong, ms[times/2], ms[0], ms[times-1], ms[times/2] > 0 ? (double)in*out*g/ms[times/2]/1e6 : 0, (unsigned long long)cyc/times, (unsigned long long)stall/times, wall);
    drop(b); return !!wrong;
}
int main(int c, char **v) {
    if (c < 3) { fprintf(stderr, "gnatest NODE params|memory|affine INPUTS OUTPUTS TIMES [key=value ...]\n"); return 2; }
    fd = open(v[1], O_RDWR|O_CLOEXEC); if (fd < 0) die(v[1]);
    struct drm_version ver = { 0 }; char name[16] = ""; ver.name = name; ver.name_len = 15; if (ioctl(fd, DRM_IOCTL_VERSION, &ver)) die("version");
    if (strcmp(name, "gna")) { fprintf(stderr, "%s belongs to %s, and it would not appreciate this\n", v[1], name); return 2; }
    if (!strcmp(v[2], "params")) {
        static const char *const N[] = { 0, "recovery_timeout_s", "device_type", "input_buffer_kb", "ddi_version" };
        for (int i = 1; i < 5; i++) { union gna_parameter p = { .in.id = i }; if (ioctl(fd, DRM_IOCTL_GNA_GET_PARAMETER, &p)) die(N[i]); printf("%s %#llx\n", N[i], (unsigned long long)p.out.value); }
        union gna_parameter p = { .in.id = 99 }; printf("nonsense parameter: %s\n", ioctl(fd, DRM_IOCTL_GNA_GET_PARAMETER, &p) ? strerror(errno) : "ACCEPTED, which is a bug");
    } else if (!strcmp(v[2], "memory")) {
        static const size_t S[] = { 1, 4096, 100000, 1 << 20, 16 << 20 };
        for (int r = 0; r < 20; r++) for (unsigned i = 0; i < sizeof S/sizeof *S; i++) { struct buf b = make(S[i]); for (size_t k = 0; k < b.n; k++) if (b.p[k]) { puts("new memory is not empty"); return 1; } else b.p[k] = (uint8_t)(k*7+r); for (size_t k = 0; k < b.n; k++) if (b.p[k] != (uint8_t)(k*7+r)) { puts("memory does not remember"); return 1; } drop(b); }
        union gna_gem_new g = { .in.size = 0 }; printf("empty buffer: %s\n", ioctl(fd, DRM_IOCTL_GNA_GEM_NEW, &g) ? strerror(errno) : "ACCEPTED"); g.in.size = 1ull << 40; printf("1 TB buffer: %s\n", ioctl(fd, DRM_IOCTL_GNA_GEM_NEW, &g) ? strerror(errno) : "ACCEPTED"); puts("memory ok: 100 buffers");
    } else if (!strcmp(v[2], "affine") && c > 5) return affine(c, v);
    else return 2;
    return close(fd);
}
