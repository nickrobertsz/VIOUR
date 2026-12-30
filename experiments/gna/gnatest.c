/* Talks to the GNA driver without Intel's library, because the library is happy to compute on the processor and call it a day.
 * gcc -std=gnu11 -O2 -Wall -I/usr/include/drm -Ipatches/gna/files/include -o build/gnatest experiments/gna/gnatest.c
 * gnatest NODE params | memory | affine INPUTS OUTPUTS TIMES [PAUSE_MS]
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
/* out = bias + weights * in, 16-bit factors, 32-bit sums. The answer is computed here first; the chip gets no credit for effort.
 * Memory as the chip sees it starts at 0: one layer descriptor of 128 bytes, then the arrays, each at a multiple of 64. A guard follows the output. */
static int affine(int in, int out, int times, int pause) {
    enum { GUARD = 4096 }; if (in < 8 || in % 8 || in > 12288 || out < 1 || out > 8192 || times < 1 || times > 100000) { fprintf(stderr, "inputs: a multiple of 8 up to 12288; outputs up to 8192\n"); return 2; }
#define UP(x) (((size_t)(x)+63) & ~(size_t)63)
    size_t oi = 128, ob = UP(oi+in*2), ow = UP(ob+out*4), oo = UP(ow+(size_t)in*out*2), all = oo+UP(out*4)+GUARD; struct buf b = make(all);
    int16_t *x = malloc(in*2), *w = malloc((size_t)in*out*2); int32_t *bias = malloc(out*4), *want = malloc(out*4), *got = malloc(out*4+GUARD); double *ms = malloc(times*sizeof *ms); if (!x || !w || !bias || !want || !got || !ms) die("memory");
    srand(1); for (int i = 0; i < in; i++) x[i] = rand()%401-200; for (size_t i = 0; i < (size_t)in*out; i++) w[i] = rand()%801-400; for (int i = 0; i < out; i++) bias[i] = rand()%200001-100000;
    uint8_t d[128] = { 0 }; put(d, 0x00, 0, 1); put(d, 0x01, 0, 1); put(d, 0x02, in, 2); put(d, 0x04, out, 2); put(d, 0x06, 1, 1); put(d, 0x07, 1, 1); put(d, 0x08, in, 2);
    put(d, 0x20, oi, 4); put(d, 0x24, oo, 4); put(d, 0x28, oo, 4); put(d, 0x30, ow, 4); put(d, 0x34, ob, 4);
    memcpy(b.p, d, 128); memcpy(b.p+ob, bias, out*4); memcpy(b.p+ow, w, (size_t)in*out*2); uint64_t cyc = 0, stall = 0; int wrong = 0; double cpu = 0;
    for (int r = 0; r < times; r++) {
        x[r % in] ^= 1; memcpy(b.p+oi, x, in*2); memset(b.p+oo, 0xA5, UP(out*4)+GUARD);       /* another input every time, and an output that is certainly not the last one */
        double t = now(); for (int o = 0; o < out; o++) { int32_t s = bias[o]; const int16_t *q = w+(size_t)o*in; for (int i = 0; i < in; i++) s += q[i]*x[i]; want[o] = s; } cpu += now()-t;
        struct gna_buffer gb = { .handle = b.h, .size = all }; union gna_compute j = { .in.config = { .layer_base = 0, .layer_count = 1, .buffers_ptr = (uintptr_t)&gb, .buffer_count = 1, .gna_mode = GNA_MODE_XNN, .hw_perf_encoding = 1 } };
        t = now(); if (ioctl(fd, DRM_IOCTL_GNA_COMPUTE, &j)) die("submit"); uint64_t id = j.out.request_id; union gna_wait q = { .in = { .request_id = id, .timeout = 12000 } };
        int e = ioctl(fd, DRM_IOCTL_GNA_WAIT, &q); ms[r] = (now()-t)*1e3; if (e) { fprintf(stderr, "job %d: %s, hardware status %#x\n", r, strerror(errno), q.out.hw_status); return 1; }
        cyc = q.out.hw_perf.total; stall = q.out.hw_perf.stall; memcpy(got, b.p+oo, out*4+GUARD); int bad = 0; for (int o = 0; o < out; o++) bad += got[o] != want[o]; for (int g = out; g < out+GUARD/4; g++) bad += (uint32_t)got[g] != 0xA5A5A5A5u;
        if (r == 0) printf("first job: status %#x, %llu cycles, %llu stalled, outputs %d %d %d, expected %d %d %d, chip busy %.1f us\n", q.out.hw_status, (unsigned long long)cyc, (unsigned long long)stall, got[0], got[1], got[out-1], want[0], want[1], want[out-1], (q.out.drv_perf.hw_completed-q.out.drv_perf.processing)/1e3);
        if (bad && wrong++ < 3) printf("job %d: %d wrong values\n", r, bad);
        if (pause) usleep(pause*1000);
    }
    qsort(ms, times, sizeof *ms, cmp); printf("{\"inputs\": %d, \"outputs\": %d, \"jobs\": %d, \"wrong_jobs\": %d, \"ms_median\": %.4f, \"ms_min\": %.4f, \"ms_max\": %.4f, \"cycles\": %llu, \"stalled\": %llu, \"cpu_one_thread_ms\": %.4f}\n", in, out, times, wrong, ms[times/2], ms[0], ms[times-1], (unsigned long long)cyc, (unsigned long long)stall, cpu*1e3/times);
    drop(b); return !!wrong;
}
int main(int c, char **v) {
    if (c < 3) { fprintf(stderr, "gnatest NODE params|memory|affine INPUTS OUTPUTS TIMES [PAUSE_MS]\n"); return 2; }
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
    } else if (!strcmp(v[2], "affine") && c > 5) return affine(atoi(v[3]), atoi(v[4]), atoi(v[5]), c > 6 ? atoi(v[6]) : 0);
    else return 2;
    return close(fd);
}
