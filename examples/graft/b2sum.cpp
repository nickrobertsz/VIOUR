// A new heart for /usr/bin/b2sum of coreutils-9.10-5.fc44: the function that takes 98 % of its time, for processors with AVX-512VL.
// Found with perf, understood with Ghidra through REA: void f(state*, block*), state = h[8], t[2], f[2]. The constants gave it away as BLAKE2b (RFC 7693), and this is written from the RFC.
#include <immintrin.h>
#include "graft.h"
namespace {
alignas(64) const uint64_t IV[8] = {0x6a09e667f3bcc908, 0xbb67ae8584caa73b, 0x3c6ef372fe94f82b, 0xa54ff53a5f1d36f1, 0x510e527fade682d1, 0x9b05688c2b3e6c1f, 0x1f83d9abfb41bd6b, 0x5be0cd19137e2179};
constexpr uint8_t S[10][16] = {{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15},{14,10,4,8,9,15,13,6,1,12,0,2,11,7,5,3},{11,8,12,0,5,2,15,13,10,14,3,6,7,1,9,4},{7,9,3,1,13,12,11,14,2,6,5,10,4,0,15,8},{9,0,5,7,2,4,10,15,14,1,11,12,6,8,3,13},{2,12,6,10,0,11,8,3,4,13,7,5,15,14,1,9},{12,5,1,15,14,13,4,10,0,7,6,3,9,2,8,11},{13,11,7,14,12,1,3,9,5,0,15,4,8,6,2,10},{6,15,14,9,11,3,0,8,12,2,13,7,1,4,10,5},{10,2,8,4,7,6,1,5,15,11,9,14,3,12,13,0}};
struct Order { alignas(64) uint64_t i[12][2][8]; };
constexpr Order order() {        // for each half round: the four words of the first step, then those of the second. The diagonals are turned by one, which saves turning a row that is needed next.
    Order o{}; for (int r = 0; r < 12; r++) for (int k = 0; k < 4; k++) { const uint8_t* s = S[r % 10]; o.i[r][0][k] = s[2 * k]; o.i[r][0][4 + k] = s[2 * k + 1]; int d = (k + 1) % 4; o.i[r][1][d] = s[8 + 2 * k]; o.i[r][1][4 + d] = s[9 + 2 * k]; }
    return o;
}
constexpr Order O = order();
void compress(uint64_t* s, const void* block) {
    const __m512i m0 = _mm512_loadu_si512(block), m1 = _mm512_loadu_si512(static_cast<const char*>(block) + 64);
    const __m256i h0 = _mm256_loadu_si256(reinterpret_cast<__m256i*>(s)), h1 = _mm256_loadu_si256(reinterpret_cast<__m256i*>(s + 4));
    __m256i a = h0, b = h1, c = _mm256_load_si256(reinterpret_cast<const __m256i*>(IV)), d = _mm256_xor_si256(_mm256_load_si256(reinterpret_cast<const __m256i*>(IV + 4)), _mm256_loadu_si256(reinterpret_cast<__m256i*>(s + 8)));
    auto g = [&](__m512i m) {
        a = _mm256_add_epi64(_mm256_add_epi64(a, _mm512_castsi512_si256(m)), b); d = _mm256_ror_epi64(_mm256_xor_si256(d, a), 32); c = _mm256_add_epi64(c, d); b = _mm256_ror_epi64(_mm256_xor_si256(b, c), 24);
        a = _mm256_add_epi64(_mm256_add_epi64(a, _mm512_extracti64x4_epi64(m, 1)), b); d = _mm256_ror_epi64(_mm256_xor_si256(d, a), 16); c = _mm256_add_epi64(c, d); b = _mm256_ror_epi64(_mm256_xor_si256(b, c), 63);
    };
#pragma GCC unroll 12
    for (int r = 0; r < 12; r++) {
        g(_mm512_permutex2var_epi64(m0, _mm512_load_si512(O.i[r][0]), m1));
        a = _mm256_permute4x64_epi64(a, 0x93); d = _mm256_permute4x64_epi64(d, 0x4e); c = _mm256_permute4x64_epi64(c, 0x39);
        g(_mm512_permutex2var_epi64(m0, _mm512_load_si512(O.i[r][1]), m1));
        a = _mm256_permute4x64_epi64(a, 0x39); d = _mm256_permute4x64_epi64(d, 0x4e); c = _mm256_permute4x64_epi64(c, 0x93);
    }
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(s), _mm256_ternarylogic_epi64(h0, a, c, 0x96)); _mm256_storeu_si256(reinterpret_cast<__m256i*>(s + 4), _mm256_ternarylogic_epi64(h1, b, d, 0x96));
}
__attribute__((constructor)) void start() {
    __builtin_cpu_init(); if (!__builtin_cpu_supports("avx512vl") || !__builtin_cpu_supports("avx512f")) return;
    const uint8_t old[12] = {0x48, 0xb9, 0xd1, 0x82, 0xe6, 0xad, 0x7f, 0x52, 0x0e, 0x51, 0x55, 0x48};
    graft::put("0e06b33c22d7d18ef1d95b5f7931a91634ec3ab7", 0x2650, old, reinterpret_cast<void*>(compress));
}
}
