/* The smallest version of what OpenFOAM v2612 asks of a compiler: a standard C++ loop over ordinary memory, sent to the card.
   If this fails, OpenFOAM will too, and this fails in seconds. tools/qualify.py tries it with every compiler it finds.  */
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <vector>
#ifndef SERIAL
#include <execution>
#define WHERE std::execution::par_unseq,
#else
#define WHERE
#endif
int main() {
    const int n = 2000000; std::vector<double> x(n), y(n, 1.0); std::vector<int> i(n);
    for (int k = 0; k < n; k++) { x[k] = k % 1000; i[k] = k; }
    const double *a = x.data(); double *b = y.data(); auto t = std::chrono::steady_clock::now();
    for (int r = 0; r < 100; r++) std::for_each(WHERE i.begin(), i.end(), [=](int k) { b[k] = .5 * b[k] + a[k]; });
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count(); bool good = true;
    for (int k = 0; k < n; k++) { double w = 2.0 * (k % 1000), e = y[k] - w; if (e > 1e-9 || e < -1e-9) good = false; }
    printf("%s %.4f seconds\n", good ? "RIGHT" : "WRONG", s); return good ? 0 : 2;
}
