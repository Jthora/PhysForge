/* Memory speed of the processor: a[i] = b[i] + s * c[i] on arrays far larger than the caches (the STREAM "triad").
   gcc -O3 -march=native -pthread cpu.c -o cpu && ./cpu 8        (8 is the number of cores)                       */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
static const size_t N = 40000000;               /* 3 arrays of 320 MB */
static double *a, *b, *c; static int cores;
typedef struct { size_t from, to; int fill; } Part;
static void *work(void *p) {
    Part *q = p; size_t i;
    if (q->fill) for (i = q->from; i < q->to; i++) { a[i] = 0; b[i] = 1; c[i] = 2; }
    else for (i = q->from; i < q->to; i++) a[i] = b[i] + 3.0 * c[i];
    return NULL;
}
static double pass(int fill) {
    pthread_t t[256]; Part p[256]; struct timespec s, e; int i;
    clock_gettime(CLOCK_MONOTONIC, &s);
    for (i = 0; i < cores; i++) { p[i].from = N / cores * i; p[i].to = i == cores - 1 ? N : N / cores * (i + 1); p[i].fill = fill; pthread_create(&t[i], NULL, work, &p[i]); }
    for (i = 0; i < cores; i++) pthread_join(t[i], NULL);
    clock_gettime(CLOCK_MONOTONIC, &e);
    return (e.tv_sec - s.tv_sec) + 1e-9 * (e.tv_nsec - s.tv_nsec);
}
int main(int n, char **v) {
    double best = 1e9, t; int i; size_t k;
    cores = n > 1 ? atoi(v[1]) : 4; if (cores < 1 || cores > 256) return 1;
    a = malloc(N * 8); b = malloc(N * 8); c = malloc(N * 8); if (!a || !b || !c) { puts("Needs 1 GB of free memory"); return 1; }
    pass(1); for (i = 0; i < 10; i++) { t = pass(0); if (t < best) best = t; }
    for (k = 0; k < N; k += N / 7) if (a[k] != 7.0) { puts("FAIL: wrong answer"); return 1; }
    printf("Processor, %d cores: %.1f GB/s\n", cores, 3.0 * N * 8 / best / 1e9); return 0;
}
