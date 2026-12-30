/* Memory speed of an NVIDIA graphics card: the same sum as cpu.c, in double and in single precision.
   nvcc -O3 gpu.cu -o gpu && ./gpu                                                                    */
#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>
#define CHECK(x) do { cudaError_t fault = (x); if (fault != cudaSuccess) { printf("CUDA fault: %s\n", cudaGetErrorString(fault)); exit(1); } } while (0)
template <class T> __global__ void fill(T *a, T *b, T *c, size_t n) { size_t i = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (i < n) { a[i] = 0; b[i] = 1; c[i] = 2; } }
template <class T> __global__ void triad(T *a, const T *b, const T *c, size_t n) { size_t i = blockIdx.x * (size_t)blockDim.x + threadIdx.x; if (i < n) a[i] = b[i] + T(3) * c[i]; }
template <class T> void test(const char *name) {
    const size_t bytes = 320000000, n = bytes / sizeof(T); const int block = 256; const int grid = (int)((n + block - 1) / block);
    T *a, *b, *c, last; float ms, best = 1e30f; cudaEvent_t s, e;
    CHECK(cudaMalloc(&a, bytes)); CHECK(cudaMalloc(&b, bytes)); CHECK(cudaMalloc(&c, bytes)); CHECK(cudaEventCreate(&s)); CHECK(cudaEventCreate(&e));
    fill<T><<<grid, block>>>(a, b, c, n); CHECK(cudaDeviceSynchronize());
    for (int i = 0; i < 20; i++) {
        CHECK(cudaEventRecord(s)); triad<T><<<grid, block>>>(a, b, c, n); CHECK(cudaEventRecord(e));
        CHECK(cudaEventSynchronize(e)); CHECK(cudaEventElapsedTime(&ms, s, e)); if (ms < best) best = ms;
    }
    CHECK(cudaMemcpy(&last, a + n - 1, sizeof(T), cudaMemcpyDeviceToHost)); if (last != T(7)) { puts("FAIL: wrong answer"); exit(1); }
    printf("Graphics card, %s: %.1f GB/s\n", name, 3.0 * bytes / (best / 1000) / 1e9); CHECK(cudaFree(a)); CHECK(cudaFree(b)); CHECK(cudaFree(c));
}
int main() { test<double>("double precision"); test<float>("single precision"); return 0; }
