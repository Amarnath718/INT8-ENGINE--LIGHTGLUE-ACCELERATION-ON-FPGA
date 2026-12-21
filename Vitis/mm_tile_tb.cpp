// mm_tile_tb.cpp -- C-simulation testbench for mm_tile (exact integer comparison, no tolerance needed)
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <iostream>
#include <vector>

#define T 64

void mm_tile(const uint64_t *A, const uint64_t *Bt, int32_t *C, int kt);

// Pack int8 values into 64-bit words, element 0 in the lowest byte (same as NumPy on the ARM).
static void pack(const std::vector<int8_t> &src, std::vector<uint64_t> &dst) {
    dst.assign(src.size() / 8, 0);
    for (size_t i = 0; i < src.size(); i++)
        dst[i >> 3] |= (uint64_t)(uint8_t)src[i] << (8 * (i & 7));
}

static int run_case(int kt, unsigned seed, bool extreme) {
    const int K = kt * T;
    srand(seed);
    // Logical matrices: A[64][K], Bt[64][K]
    std::vector<int8_t> A(T * K), Bt(T * K);
    for (auto &v : A)  v = extreme ? -128 : (int8_t)(rand() % 256 - 128);
    for (auto &v : Bt) v = extreme ? -128 : (int8_t)(rand() % 256 - 128);

    // Golden result straight from the logical matrices
    std::vector<int32_t> gold(T * T, 0);
    for (int i = 0; i < T; i++)
        for (int j = 0; j < T; j++) {
            int32_t s = 0;
            for (int k = 0; k < K; k++) s += (int32_t)A[i * K + k] * (int32_t)Bt[j * K + k];
            gold[i * T + j] = s;
        }

    // DDR layout the hardware expects: [kt][64][64], slice t holds columns t*64 .. t*64+63
    std::vector<int8_t> Ap(kt * T * T), Bp(kt * T * T);
    for (int t = 0; t < kt; t++)
        for (int r = 0; r < T; r++)
            for (int c = 0; c < T; c++) {
                Ap[(t * T + r) * T + c] = A [r * K + t * T + c];
                Bp[(t * T + r) * T + c] = Bt[r * K + t * T + c];
            }
    std::vector<uint64_t> Aw, Bw;
    pack(Ap, Aw);
    pack(Bp, Bw);

    std::vector<int32_t> out(T * T, 0x7fffffff);
    mm_tile(Aw.data(), Bw.data(), out.data(), kt);

    int errors = 0;
    for (int i = 0; i < T * T; i++)
        if (out[i] != gold[i]) {
            if (errors < 5) std::cout << "  mismatch at " << i << ": hw=" << out[i] << " gold=" << gold[i] << "\n";
            errors++;
        }
    std::cout << "kt=" << kt << " (K=" << K << ") " << (extreme ? "all -128" : "random")
              << ": " << (errors ? "FAILED" : "passed") << " (" << errors << " mismatches)\n";
    return errors;
}

int main() {
    int errors = 0;
    errors += run_case(1, 1, false);   // Q.K^T style, K = 64
    errors += run_case(2, 2, false);
    errors += run_case(4, 3, false);   // 256-wide linear layers
    errors += run_case(8, 4, false);   // 512-wide FFN
    errors += run_case(8, 5, true);    // worst case magnitude: 512 * 128 * 128 = 8.4M, fits easily in int32
    std::cout << (errors ? "TEST FAILED\n" : "ALL TESTS PASSED\n");
    return errors ? 1 : 0;
}
