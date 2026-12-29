// viour-clock PROGRAM ARGS: runs one program and reports its wall time, CPU time and memory as "NONCE {json}" on stdout.
// The nonce comes in on stdin and is not given to the program; the program's own stdout goes to stderr, and the clock cannot be inspected by it. So a program cannot forge its time.
#include <fcntl.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <cstdio>
#include <cstring>
int main(int c, char** v) {
    char nonce[128] = {}; if (c < 2 || !fgets(nonce, sizeof nonce, stdin)) return 2;
    nonce[strcspn(nonce, "\n")] = 0; prctl(PR_SET_DUMPABLE, 0);
    int result = fcntl(1, F_DUPFD_CLOEXEC, 10), null = open("/dev/null", O_RDWR); if (result < 0 || null < 0) return 3;
    dup2(null, 0); dup2(2, 1);
    timespec a, b; clock_gettime(CLOCK_MONOTONIC, &a); pid_t p = fork();
    if (!p) { memset(nonce, 0, sizeof nonce); execvp(v[1], v + 1); _exit(127); }
    int s = 0; rusage u{}; wait4(p, &s, 0, &u); clock_gettime(CLOCK_MONOTONIC, &b);
    int code = WIFEXITED(s) ? WEXITSTATUS(s) : 128 + WTERMSIG(s);
    dprintf(result, "%s {\"ms\": %.4f, \"cpu_ms\": %.4f, \"rss_mb\": %.1f, \"code\": %d}\n", nonce, (b.tv_sec - a.tv_sec) * 1e3 + (b.tv_nsec - a.tv_nsec) / 1e6, (u.ru_utime.tv_sec + u.ru_stime.tv_sec) * 1e3 + (u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e3, u.ru_maxrss / 1024.0, code);
    return code;
}
