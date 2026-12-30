/* A stand-in for NVIDIA's header, written from its public documentation. It lets clang check that our CUDA files compile
   on a computer without CUDA. Nothing built with it can run. */
#pragma once
#include <stddef.h>
#define __host__ __attribute__((host))
#define __device__ __attribute__((device))
#define __global__ __attribute__((global))
#define __shared__ __attribute__((shared))
struct dim3 { unsigned x, y, z; __host__ __device__ constexpr dim3(unsigned a = 1, unsigned b = 1, unsigned c = 1) : x(a), y(b), z(c) {} };
#ifdef __CUDA_ARCH__
#include <__clang_cuda_builtin_vars.h>
#else
extern const dim3 threadIdx, blockIdx, blockDim, gridDim;
#endif
typedef enum { cudaSuccess = 0, cudaErrorMemoryAllocation = 2, cudaErrorInsufficientDriver = 35, cudaErrorNoDevice = 100 } cudaError_t;
enum cudaMemcpyKind { cudaMemcpyHostToDevice = 1, cudaMemcpyDeviceToHost = 2 };
#define cudaHostAllocMapped 2
typedef struct cudaStream *cudaStream_t;
typedef struct cudaEvent *cudaEvent_t;
struct cudaDeviceProp { char name[256]; int major, minor, integrated, multiProcessorCount, managedMemory, concurrentManagedAccess, pageableMemoryAccess; };
extern "C" {
cudaError_t cudaConfigureCall(dim3, dim3, size_t = 0, cudaStream_t = 0); cudaError_t cudaSetupArgument(const void *, size_t, size_t); cudaError_t cudaLaunch(const void *);
unsigned __cudaPushCallConfiguration(dim3, dim3, size_t = 0, cudaStream_t = 0);
cudaError_t cudaLaunchKernel(const void *, dim3, dim3, void **, size_t, cudaStream_t);
const char *cudaGetErrorString(cudaError_t); cudaError_t cudaGetLastError(void); cudaError_t cudaDeviceSynchronize(void);
cudaError_t cudaFree(void *); cudaError_t cudaFreeHost(void *); cudaError_t cudaMemcpy(void *, const void *, size_t, cudaMemcpyKind);
cudaError_t cudaHostAlloc(void **, size_t, unsigned); cudaError_t cudaHostGetDevicePointer(void **, void *, unsigned);
cudaError_t cudaGetDeviceCount(int *); cudaError_t cudaGetDeviceProperties(cudaDeviceProp *, int); cudaError_t cudaDriverGetVersion(int *);
cudaError_t cudaRuntimeGetVersion(int *); cudaError_t cudaMemGetInfo(size_t *, size_t *);
cudaError_t cudaEventRecord(cudaEvent_t, cudaStream_t = 0); cudaError_t cudaEventSynchronize(cudaEvent_t); cudaError_t cudaEventElapsedTime(float *, cudaEvent_t, cudaEvent_t); cudaError_t cudaEventCreate(cudaEvent_t *);
}
template <class T> cudaError_t cudaMalloc(T **p, size_t n);
template <class T> cudaError_t cudaMallocManaged(T **p, size_t n, unsigned = 1);
