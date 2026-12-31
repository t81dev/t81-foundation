// Bit-exact Dual-Rail AVX-512 VPOPCNTDQ kernel vs scalar popcount oracle.

#include "../../runtime/vm/internal/dualrail_avx512.hpp"

#include <bit>
#include <cstdint>
#include <iostream>
#include <random>
#include <vector>

namespace {

int g_failures = 0;

void check(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::int32_t scalar_dot(const std::vector<std::uint64_t>& ap, const std::vector<std::uint64_t>& an,
                        const std::vector<std::uint64_t>& bp,
                        const std::vector<std::uint64_t>& bn) {
  std::int32_t acc = 0;
  for (std::size_t w = 0; w < ap.size(); ++w) {
    acc += static_cast<std::int32_t>(std::popcount((ap[w] & bp[w]) | (an[w] & bn[w]))) -
           static_cast<std::int32_t>(std::popcount((ap[w] & bn[w]) | (an[w] & bp[w])));
  }
  return acc;
}

void fill_disjoint(std::vector<std::uint64_t>& p, std::vector<std::uint64_t>& n,
                   std::mt19937_64& rng) {
  for (std::size_t i = 0; i < p.size(); ++i) {
    p[i] = rng();
    n[i] = rng() & ~p[i];
  }
}

}  // namespace

int main() {
  using t81::vm::internal::dualrail_avx512_vpopcntdq_available;
  using t81::vm::internal::dualrail_dot_avx512;

  const bool available = dualrail_avx512_vpopcntdq_available();
  std::cout << "dualrail_avx512_vpopcntdq_available=" << (available ? "true" : "false") << "\n";
  if (!available) {
    std::cout << "t81_dualrail_avx512_kernel_test: SKIPPED (AVX-512 VPOPCNTDQ unavailable)\n";
    return 0;
  }

  std::mt19937_64 rng(555);
  const std::size_t widths[] = {1, 2, 7, 8, 9, 16, 17, 64};
  for (const std::size_t W64 : widths) {
    std::vector<std::uint64_t> ap(W64), an(W64), bp(W64), bn(W64);
    fill_disjoint(ap, an, rng);
    fill_disjoint(bp, bn, rng);
    const std::int32_t expected = scalar_dot(ap, an, bp, bn);
    const std::int32_t got = dualrail_dot_avx512(ap.data(), an.data(), bp.data(), bn.data(), W64);
    if (got != expected) {
      std::cerr << "FAIL: W64=" << W64 << " got=" << got << " expected=" << expected << "\n";
      ++g_failures;
    }

    // Zero-activation skip path: second half of words cleared.
    if (W64 >= 8) {
      for (std::size_t w = W64 / 2; w < W64; ++w) {
        ap[w] = 0;
        an[w] = 0;
      }
      const std::int32_t expected_skip = scalar_dot(ap, an, bp, bn);
      const std::int32_t got_skip =
          dualrail_dot_avx512(ap.data(), an.data(), bp.data(), bn.data(), W64);
      if (got_skip != expected_skip) {
        std::cerr << "FAIL: zero-skip W64=" << W64 << " got=" << got_skip
                  << " expected=" << expected_skip << "\n";
        ++g_failures;
      }
    }
  }

  check(g_failures == 0, "AVX-512 Dual-Rail kernel mismatched scalar oracle");
  if (g_failures != 0) {
    std::cerr << "t81_dualrail_avx512_kernel_test: " << g_failures << " failure(s)\n";
    return 1;
  }
  std::cout << "t81_dualrail_avx512_kernel_test: PASSED\n";
  return 0;
}
