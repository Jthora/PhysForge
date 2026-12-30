/*  Does CUDA really work on this computer, are the answers right, and how fast are the loops a hull simulation needs?

    nvcc -O3 -std=c++14 -arch=sm_87 check.cu -o check && ./check            sm_87 is for compute capability 8.7
    ./check --side 64 96 --repeat 30 --sustain 60

    tools/qualify.py builds and runs this for you, and picks the right -arch.
    Every loop is written once and run on both the processor and the card, so a difference can only come from the hardware,
    the compiler or this file's launch code. Prints JSON.
    Exit codes: 0 passed, 1 CUDA fault, 2 a wrong answer, 4 no card, 6 not enough memory.
    Without CUDA, "c++ -x c++ -DPRETEND" builds the same tests with a pretend card, to check the loops themselves.        */
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#ifdef PRETEND
  #define HD
#else
  #include <cuda_runtime.h>
  #define HD __host__ __device__
  static void ok(cudaError_t e, const char *what) {
      if (e == cudaSuccess) return;
      printf("{\"fault\": \"%s: %s\"}\n", what, cudaGetErrorString(e)); exit(e == cudaErrorMemoryAllocation ? 6 : e == cudaErrorNoDevice || e == cudaErrorInsufficientDriver ? 4 : 1);
  }
  template <class F> __global__ void each(F f, int n) { const int i = blockIdx.x * blockDim.x + threadIdx.x; if (i < n) f(i); }
#endif

typedef double D;
template <class F> void on_processor(F f, int n) { for (int i = 0; i < n; i++) f(i); }
template <class F> void on_card(F f, int n) {
#ifdef PRETEND
    on_processor(f, n);
#else
    each<F><<<(n + 255) / 256, 256>>>(f, n); ok(cudaGetLastError(), "launch");
#endif
}
static void wait() {
#ifndef PRETEND
    ok(cudaDeviceSynchronize(), "wait");
#endif
}
static double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

/* One array in both places. h is the processor's copy and d the card's. */
template <class T> struct Both {
    T *h, *d; size_t n;
    explicit Both(size_t n, T v = T(0)) : h(new T[n]), n(n) {
        std::fill(h, h + n, v);
#ifdef PRETEND
        d = new T[n];
#else
        ok(cudaMalloc(&d, n * sizeof(T)), "allocate");
#endif
    }
    ~Both() {
        delete[] h;
#ifdef PRETEND
        delete[] d;
#else
        cudaFree(d);
#endif
    }
    void send() {
#ifdef PRETEND
        memcpy(d, h, n * sizeof(T));
#else
        ok(cudaMemcpy(d, h, n * sizeof(T), cudaMemcpyHostToDevice), "copy to card");
#endif
    }
    double difference() const {                                             /* largest difference, relative to the largest value */
        std::vector<T> c(n);
#ifdef PRETEND
        memcpy(c.data(), d, n * sizeof(T));
#else
        ok(cudaMemcpy(c.data(), d, n * sizeof(T), cudaMemcpyDeviceToHost), "copy from card");
#endif
        double most = 0, big = 1e-300;
        for (size_t i = 0; i < n; i++) { double e = std::fabs(double(c[i]) - double(h[i])); if (!(e <= 1e300)) return 1e300; most = std::max(most, e); big = std::max(big, std::fabs(double(h[i]))); }
        return most / big;
    }
};

/* The loops. Each one is what a thread does for item i. */
template <class T> struct Triad { T *a; const T *b, *c; HD void operator()(int i) const { a[i] = b[i] + T(3) * c[i]; } };
struct Total { D *out; const D *x; int n, chunk; HD void operator()(int i) const { D s = 0; int e = (i + 1) * chunk; if (e > n) e = n; for (int k = i * chunk; k < e; k++) s += x[k]; out[i] = s; } };
struct Multiply { D *c; const D *a, *b; int m; HD void operator()(int i) const { D s = 0; const int r = i / m, q = i % m; for (int k = 0; k < m; k++) s += a[r * m + k] * b[k * m + q]; c[i] = s; } };
struct Stencil { D *out; const D *x; int m; HD void operator()(int i) const {
    const int a = i % m, b = (i / m) % m, c = i / (m * m); D s = -6 * x[i];
    s += x[a ? i - 1 : i] + x[a < m - 1 ? i + 1 : i] + x[b ? i - m : i] + x[b < m - 1 ? i + m : i] + x[c ? i - m * m : i] + x[c < m - 1 ? i + m * m : i]; out[i] = s; } };

/* OpenFOAM's mesh layout. Faces are sorted by owner cell. "sort" lists the faces by neighbour cell. */
struct Mesh { const int *own, *nei, *ownStart, *neiStart, *sort; };
struct Divergence { Mesh m; D *out; const D *flux; HD void operator()(int c) const {
    D s = 0; for (int f = m.ownStart[c]; f < m.ownStart[c + 1]; f++) s += flux[f];
    for (int k = m.neiStart[c]; k < m.neiStart[c + 1]; k++) s -= flux[m.sort[k]]; out[c] = s; } };
struct Gradient { Mesh m; D *out; const D *x; int side; HD void operator()(int c) const {
    D g[3] = {0, 0, 0};
    for (int f = m.ownStart[c]; f < m.ownStart[c + 1]; f++) { const int o = m.nei[f] - c, k = o == 1 ? 0 : o == side ? 1 : 2; g[k] += .5 * (x[c] + x[m.nei[f]]); }
    for (int j = m.neiStart[c]; j < m.neiStart[c + 1]; j++) { const int f = m.sort[j], o = c - m.own[f], k = o == 1 ? 0 : o == side ? 1 : 2; g[k] -= .5 * (x[c] + x[m.own[f]]); }
    for (int k = 0; k < 3; k++) out[3 * c + k] = g[k]; } };
struct Matrix { Mesh m; D *out; const D *diag, *upper, *lower, *x; HD void operator()(int c) const {        /* lduMatrix::Amul */
    D s = diag[c] * x[c]; for (int f = m.ownStart[c]; f < m.ownStart[c + 1]; f++) s += upper[f] * x[m.nei[f]];
    for (int k = m.neiStart[c]; k < m.neiStart[c + 1]; k++) { const int f = m.sort[k]; s += lower[f] * x[m.own[f]]; } out[c] = s; } };
/* The shape of MULES::limiterCorr: each cell adds up its inflow and outflow, then each face takes the strictest limit. */
struct LimitCells { Mesh m; D *in, *out; const D *lambda, *flux, *room, *stock; HD void operator()(int c) const {
    D p = 0, q = 0;
    for (int f = m.ownStart[c]; f < m.ownStart[c + 1]; f++) { const D v = lambda[f] * flux[f]; if (v > 0) q += v; else p -= v; }
    for (int k = m.neiStart[c]; k < m.neiStart[c + 1]; k++) { const int f = m.sort[k]; const D v = lambda[f] * flux[f]; if (v > 0) p += v; else q -= v; }
    const D a = room[c] / (p + 1e-150), b = stock[c] / (q + 1e-150); in[c] = a < 1 ? a : 1; out[c] = b < 1 ? b : 1; } };
struct LimitFaces { Mesh m; D *lambda; const D *in, *out, *flux; HD void operator()(int f) const {
    const D a = flux[f] > 0 ? out[m.own[f]] : in[m.own[f]], b = flux[f] > 0 ? in[m.nei[f]] : out[m.nei[f]]; const D v = a < b ? a : b; if (v < lambda[f]) lambda[f] = v; } };
struct Smooth { Mesh m; D *out; const D *x; HD void operator()(int c) const {                               /* one sweep of the time-step smoothing */
    D v = x[c]; for (int f = m.ownStart[c]; f < m.ownStart[c + 1]; f++) { const D w = x[m.nei[f]] / 1.05; if (w > v) v = w; }
    for (int k = m.neiStart[c]; k < m.neiStart[c + 1]; k++) { const D w = x[m.own[m.sort[k]]] / 1.05; if (w > v) v = w; } out[c] = v; } };

static bool all_right = true, first = true;
struct Times { double lo, mid, mean, dev, p95, hi; };
static Times sum_up(std::vector<double> t) {
    std::sort(t.begin(), t.end()); double m = 0, v = 0; for (double x : t) m += x; m /= t.size(); for (double x : t) v += (x - m) * (x - m);
    return {t[0], t[t.size() / 2], m, std::sqrt(v / t.size()), t[std::min(t.size() - 1, size_t(.95 * t.size()))], t.back()};
}
/* work(card) runs the loop once. gap() compares the answers. */
template <class W, class G> void test(const char *name, int items, int repeat, double limit, W work, G gap) {
    double t = now(); work(false); const double alone = now() - t; t = now(); work(true); wait(); const double cold = now() - t; const double e = gap();
    std::vector<double> v; for (int i = 0; i < repeat; i++) { t = now(); work(true); wait(); v.push_back(now() - t); }
    const double again = gap(); const bool good = e <= limit && again <= limit; all_right &= good; const Times s = sum_up(v);
    printf("%s\n  {\"loop\": \"%s\", \"items\": %d, \"right\": %s, \"difference\": %.2e, \"difference_after_repeats\": %.2e, \"limit\": %.0e, \"one_core_ms\": %.3f, \"card_first_ms\": %.3f, "
           "\"card_ms\": {\"min\": %.4f, \"median\": %.4f, \"mean\": %.4f, \"spread\": %.4f, \"p95\": %.4f, \"max\": %.4f}, \"times_one_core\": %.2f}",
           first ? "" : ",", name, items, good ? "true" : "false", e, again, limit, 1e3 * alone, 1e3 * cold, 1e3 * s.lo, 1e3 * s.mid, 1e3 * s.mean, 1e3 * s.dev, 1e3 * s.p95, 1e3 * s.hi, alone / s.mid); first = false;
}

static void mesh_tests(int side, int repeat, double sustain) {
    const int n = side * side * side; std::vector<int> o, e;
    for (int c = 0; c < n; c++) { const int x = c % side, y = (c / side) % side, z = c / (side * side);
        if (x < side - 1) { o.push_back(c); e.push_back(c + 1); } if (y < side - 1) { o.push_back(c); e.push_back(c + side); } if (z < side - 1) { o.push_back(c); e.push_back(c + side * side); } }
    const int F = (int)o.size(); Both<int> own(F), nei(F), os(n + 1), ns(n + 1), so(F);
    for (int f = 0; f < F; f++) { own.h[f] = o[f]; nei.h[f] = e[f]; os.h[o[f] + 1]++; ns.h[e[f] + 1]++; }
    for (int c = 0; c < n; c++) { os.h[c + 1] += os.h[c]; ns.h[c + 1] += ns.h[c]; }
    { std::vector<int> at(ns.h, ns.h + n); for (int f = 0; f < F; f++) so.h[at[e[f]]++] = f; }
    own.send(); nei.send(); os.send(); ns.send(); so.send(); const Mesh H = {own.h, nei.h, os.h, ns.h, so.h}, C = {own.d, nei.d, os.d, ns.d, so.d};
    Both<D> x(n), y(n), g(3 * (size_t)n), flux(F), up(F), lo(F), diag(n, 6.5), lam(F, 1), in(n), out(n), room(n), stock(n);
    for (int c = 0; c < n; c++) { x.h[c] = std::sin(.37 * c) + 1.5; room.h[c] = .3 + .3 * std::cos(.11 * c); stock.h[c] = .4 + .3 * std::sin(.07 * c); }
    for (int f = 0; f < F; f++) { flux.h[f] = std::sin(.53 * f); up.h[f] = -1 + .1 * std::sin(.2 * f); lo.h[f] = -1 + .1 * std::cos(.3 * f); }
    x.send(); flux.send(); up.send(); lo.send(); diag.send(); lam.send(); room.send(); stock.send();
    auto same = [&] { return y.difference(); };
    test("stencil on a regular grid", n, repeat, 1e-12, [&](bool c) { if (c) on_card(Stencil{y.d, x.d, side}, n); else on_processor(Stencil{y.h, x.h, side}, n); }, same);
    test("faces to cells: divergence", n, repeat, 1e-12, [&](bool c) { if (c) on_card(Divergence{C, y.d, flux.d}, n); else on_processor(Divergence{H, y.h, flux.h}, n); }, same);
    test("faces to cells: gradient", n, repeat, 1e-12, [&](bool c) { if (c) on_card(Gradient{C, g.d, x.d, side}, n); else on_processor(Gradient{H, g.h, x.h, side}, n); }, [&] { return g.difference(); });
    test("matrix times vector, OpenFOAM layout", n, repeat, 1e-12, [&](bool c) { if (c) on_card(Matrix{C, y.d, diag.d, up.d, lo.d, x.d}, n); else on_processor(Matrix{H, y.h, diag.h, up.h, lo.h, x.h}, n); }, same);
    auto limit = [&](bool c) { for (int k = 0; k < 3; k++) if (c) { on_card(LimitCells{C, in.d, out.d, lam.d, flux.d, room.d, stock.d}, n); on_card(LimitFaces{C, lam.d, in.d, out.d, flux.d}, F); }
                                                           else { on_processor(LimitCells{H, in.h, out.h, lam.h, flux.h, room.h, stock.h}, n); on_processor(LimitFaces{H, lam.h, in.h, out.h, flux.h}, F); } };
    auto fresh = [&](bool c) { if (c) on_card(Triad<D>{lam.d, lam.d, lam.d}, 0); limit(c); };
    { double t = now(); limit(false); const double a = now() - t; limit(true); wait(); const double d = lam.difference(); std::vector<double> v; for (int i = 0; i < repeat; i++) { t = now(); fresh(true); wait(); v.push_back(now() - t); }
      const bool good = d <= 1e-12; all_right &= good; const Times s = sum_up(v);
      printf(",\n  {\"loop\": \"water limiter, 3 passes\", \"items\": %d, \"right\": %s, \"difference\": %.2e, \"limit\": 1e-12, \"one_core_ms\": %.3f, \"card_ms\": {\"min\": %.4f, \"median\": %.4f, \"p95\": %.4f, \"max\": %.4f}, \"times_one_core\": %.2f}",
             n, good ? "true" : "false", d, 1e3 * a, 1e3 * s.lo, 1e3 * s.mid, 1e3 * s.p95, 1e3 * s.hi, a / s.mid); }
    test("time-step smoothing, 20 sweeps", n, repeat, 1e-12, [&](bool c) { for (int k = 0; k < 10; k++) if (c) { on_card(Smooth{C, y.d, k ? in.d : x.d}, n); on_card(Smooth{C, in.d, y.d}, n); } else { on_processor(Smooth{H, y.h, k ? in.h : x.h}, n); on_processor(Smooth{H, in.h, y.h}, n); } }, [&] { return in.difference(); });
    if (sustain > 0) {                                                      /* does it slow down as it warms up? */
        std::vector<double> rate; const double begin = now(); while (now() - begin < sustain) { const double t = now(); int k = 0; while (now() - t < sustain / 10) { on_card(Matrix{C, y.d, diag.d, up.d, lo.d, x.d}, n); wait(); k++; } rate.push_back(k / (now() - t)); }
        on_processor(Matrix{H, y.h, diag.h, up.h, lo.h, x.h}, n); const double d = y.difference(); all_right &= d <= 1e-12;
        printf(",\n  {\"loop\": \"matrix times vector, sustained\", \"items\": %d, \"seconds\": %.0f, \"right\": %s, \"first_tenth_per_second\": %.1f, \"last_tenth_per_second\": %.1f, \"kept_percent\": %.1f}", n, sustain, d <= 1e-12 ? "true" : "false", rate[0], rate.back(), 100 * rate.back() / rate[0]);
    }
}

#ifndef PRETEND
/* A whole round trip: the processor fills an array, the card works on it, the processor adds up the answer. */
static void memory_kinds(int repeat) {
    const int n = 8000000; const char *names[] = {"card memory with copies", "managed memory", "pinned memory the card reads directly"}; printf(",\n \"memory\": [");
    for (int kind = 0; kind < 3; kind++) {
        D *b = 0, *a = 0, *hb = 0, *ha = 0; cudaError_t e;
        if (kind == 0) { e = cudaMalloc(&b, n * 8); if (!e) e = cudaMalloc(&a, n * 8); hb = new D[n]; ha = new D[n]; }
        else if (kind == 1) { e = cudaMallocManaged(&b, n * 8); if (!e) e = cudaMallocManaged(&a, n * 8); hb = b; ha = a; }
        else { e = cudaHostAlloc((void **)&hb, n * 8, cudaHostAllocMapped); if (!e) e = cudaHostAlloc((void **)&ha, n * 8, cudaHostAllocMapped); if (!e) e = cudaHostGetDevicePointer((void **)&b, hb, 0); if (!e) e = cudaHostGetDevicePointer((void **)&a, ha, 0); }
        if (e) { printf("%s\n  {\"kind\": \"%s\", \"works\": false, \"why\": \"%s\"}", kind ? "," : "", names[kind], cudaGetErrorString(e)); continue; }
        std::vector<double> whole, loop; bool good = true;
        for (int r = 0; r < repeat; r++) {
            const double t = now(); for (int i = 0; i < n; i++) hb[i] = r + (i & 7); if (kind == 0) ok(cudaMemcpy(b, hb, n * 8, cudaMemcpyHostToDevice), "copy to card");
            const double u = now(); on_card(Triad<D>{a, b, b}, n); wait(); loop.push_back(now() - u); if (kind == 0) ok(cudaMemcpy(ha, a, n * 8, cudaMemcpyDeviceToHost), "copy from card");
            D s = 0; for (int i = 0; i < n; i++) s += ha[i]; whole.push_back(now() - t); good &= s == 4.0 * n * (r + 3.5);
        }
        all_right &= good; const Times w = sum_up(whole), l = sum_up(loop);
        printf("%s\n  {\"kind\": \"%s\", \"works\": true, \"right\": %s, \"round_trip_ms\": %.2f, \"card_loop_ms\": %.2f}", kind ? "," : "", names[kind], good ? "true" : "false", 1e3 * w.mid, 1e3 * l.mid);
        if (kind == 0) { cudaFree(b); cudaFree(a); delete[] hb; delete[] ha; } else if (kind == 1) { cudaFree(b); cudaFree(a); } else { cudaFreeHost(hb); cudaFreeHost(ha); }
    }
    printf("\n ]");
}
#endif

int main(int argc, char **argv) {
    std::vector<int> sides; int repeat = 30; double sustain = 0; bool probe = false;
    for (int i = 1; i < argc; i++) { const std::string a = argv[i]; if (a == "--probe") probe = true; else if (a == "--repeat" && i + 1 < argc) repeat = std::max(1, atoi(argv[++i])); else if (a == "--sustain" && i + 1 < argc) sustain = atof(argv[++i]);
        else if (a == "--side") while (i + 1 < argc && argv[i + 1][0] != '-') sides.push_back(atoi(argv[++i])); }
    if (sides.empty()) sides.push_back(64);
#ifdef PRETEND
    printf("{\"card\": false, \"note\": \"pretend card: this checks the loops, not CUDA\"");
#else
    int count = 0; ok(cudaGetDeviceCount(&count), "find a card"); if (!count) { puts("{\"fault\": \"no card\"}"); return 4; }
    cudaDeviceProp p; ok(cudaGetDeviceProperties(&p, 0), "ask the card"); int driver = 0, runtime = 0; cudaDriverGetVersion(&driver); cudaRuntimeGetVersion(&runtime); size_t left = 0, total = 0; ok(cudaMemGetInfo(&left, &total), "ask for memory");
    printf("{\"card\": true, \"compute_capability\": \"%d.%d\", \"built_into_processor\": %s, \"multiprocessors\": %d, \"driver_cuda\": %d, \"runtime_cuda\": %d, \"memory_GB\": %.1f, \"memory_free_GB\": %.1f, \"managed_memory\": %s, \"managed_while_card_runs\": %s, \"reads_ordinary_memory\": %s",
           p.major, p.minor, p.integrated ? "true" : "false", p.multiProcessorCount, driver, runtime, total / 1e9, left / 1e9, p.managedMemory ? "true" : "false", p.concurrentManagedAccess ? "true" : "false", p.pageableMemoryAccess ? "true" : "false");
#endif
    if (probe) { puts("}"); return 0; }
    printf(",\n \"loops\": [");
    { const int n = 4000000; Both<D> a(n), b(n), c(n); Both<float> p(n), q(n), r(n); for (int i = 0; i < n; i++) { b.h[i] = std::sin(1e-3 * i); c.h[i] = std::cos(1e-3 * i); q.h[i] = (float)b.h[i]; r.h[i] = (float)c.h[i]; } b.send(); c.send(); q.send(); r.send();
      test("add arrays, double precision", n, repeat, 1e-14, [&](bool k) { if (k) on_card(Triad<D>{a.d, b.d, c.d}, n); else on_processor(Triad<D>{a.h, b.h, c.h}, n); }, [&] { return a.difference(); });
      test("add arrays, single precision", n, repeat, 1e-6, [&](bool k) { if (k) on_card(Triad<float>{p.d, q.d, r.d}, n); else on_processor(Triad<float>{p.h, q.h, r.h}, n); }, [&] { return p.difference(); });
      const int chunk = 1000; Both<D> s(n / chunk); test("add up an array", n, repeat, 1e-12, [&](bool k) { if (k) on_card(Total{s.d, b.d, n, chunk}, n / chunk); else on_processor(Total{s.h, b.h, n, chunk}, n / chunk); }, [&] { return s.difference(); });
      const int m = 200; test("multiply small matrices", m * m, repeat, 1e-12, [&](bool k) { if (k) on_card(Multiply{a.d, b.d, c.d, m}, m * m); else on_processor(Multiply{a.h, b.h, c.h, m}, m * m); }, [&] { double e = 0, g = 0; std::vector<D> t(m * m);
#ifdef PRETEND
          memcpy(t.data(), a.d, m * m * 8);
#else
          ok(cudaMemcpy(t.data(), a.d, m * m * 8, cudaMemcpyDeviceToHost), "copy from card");
#endif
          for (int i = 0; i < m * m; i++) { e = std::max(e, std::fabs(t[i] - a.h[i])); g = std::max(g, std::fabs(a.h[i])); } return e / g; }); }
    for (size_t k = 0; k < sides.size(); k++) mesh_tests(sides[k], repeat, k + 1 == sides.size() ? sustain : 0);
    printf("\n ]");
#ifndef PRETEND
    memory_kinds(std::min(repeat, 10));
#endif
    printf(",\n \"passed\": %s}\n", all_right ? "true" : "false"); return all_right ? 0 : 2;
}
