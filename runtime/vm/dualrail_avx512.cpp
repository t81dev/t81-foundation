#include "internal/dualrail_avx512.hpp"

#include <bit>
#include <cstdlib>
#include <cstring>

#if (defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__)
#include <immintrin.h>
#endif

namespace t81::vm::internal {
namespace {

bool env_disables_avx512() noexcept {
  const char* v = std::getenv("T81_DUALRAIL_DISABLE_AVX512");
  return v != nullptr && v[0] != '\0' && std::strcmp(v, "0") != 0;
}

#if (defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__)
bool detect_avx512_vpopcntdq() noexcept {
  __builtin_cpu_init();
  return __builtin_cpu_supports("avx512f") && __builtin_cpu_supports("avx512vpopcntdq");
}
#endif

#if !((defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__))
std::int32_t dualrail_dot_scalar(const std::uint64_t* ap, const std::uint64_t* an,
                                 const std::uint64_t* bp, const std::uint64_t* bn,
                                 std::size_t W64) noexcept {
  std::int32_t acc = 0;
  for (std::size_t w = 0; w < W64; ++w) {
    acc += static_cast<std::int32_t>(std::popcount((ap[w] & bp[w]) | (an[w] & bn[w]))) -
           static_cast<std::int32_t>(std::popcount((ap[w] & bn[w]) | (an[w] & bp[w])));
  }
  return acc;
}
#endif

#if (defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__)
__attribute__((target("avx512f,avx512vpopcntdq"))) std::int32_t dualrail_dot_avx512_impl(
    const std::uint64_t* ap, const std::uint64_t* an, const std::uint64_t* bp,
    const std::uint64_t* bn, std::size_t W64) noexcept {
  __m512i p_acc = _mm512_setzero_si512();
  __m512i n_acc = _mm512_setzero_si512();
  std::size_t w = 0;
  for (; w + 8 <= W64; w += 8) {
    if ((ap[w] | an[w] | ap[w + 1] | an[w + 1] | ap[w + 2] | an[w + 2] | ap[w + 3] | an[w + 3] |
         ap[w + 4] | an[w + 4] | ap[w + 5] | an[w + 5] | ap[w + 6] | an[w + 6] | ap[w + 7] |
         an[w + 7]) == 0ULL) {
      continue;
    }
    const __m512i avp = _mm512_loadu_si512(reinterpret_cast<const void*>(ap + w));
    const __m512i avn = _mm512_loadu_si512(reinterpret_cast<const void*>(an + w));
    const __m512i bvp = _mm512_loadu_si512(reinterpret_cast<const void*>(bp + w));
    const __m512i bvn = _mm512_loadu_si512(reinterpret_cast<const void*>(bn + w));
    const __m512i agree = _mm512_or_si512(_mm512_and_si512(avp, bvp), _mm512_and_si512(avn, bvn));
    const __m512i disagree =
        _mm512_or_si512(_mm512_and_si512(avp, bvn), _mm512_and_si512(avn, bvp));
    p_acc = _mm512_add_epi64(p_acc, _mm512_popcnt_epi64(agree));
    n_acc = _mm512_add_epi64(n_acc, _mm512_popcnt_epi64(disagree));
  }
  std::int32_t acc = static_cast<std::int32_t>(_mm512_reduce_add_epi64(p_acc) -
                                               _mm512_reduce_add_epi64(n_acc));
  for (; w < W64; ++w) {
    if ((ap[w] | an[w]) == 0ULL) continue;
    acc += static_cast<std::int32_t>(std::popcount((ap[w] & bp[w]) | (an[w] & bn[w]))) -
           static_cast<std::int32_t>(std::popcount((ap[w] & bn[w]) | (an[w] & bp[w])));
  }
  return acc;
}
#endif

}  // namespace

bool dualrail_avx512_vpopcntdq_available() noexcept {
  if (env_disables_avx512()) return false;
#if (defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__)
  return detect_avx512_vpopcntdq();
#else
  // MSVC / non-x86: AVX-512 Dual-Rail stays compiled out of this slice.
  return false;
#endif
}

std::int32_t dualrail_dot_avx512(const std::uint64_t* ap, const std::uint64_t* an,
                                 const std::uint64_t* bp, const std::uint64_t* bn,
                                 std::size_t W64) noexcept {
#if (defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__)
  return dualrail_dot_avx512_impl(ap, an, bp, bn, W64);
#else
  return dualrail_dot_scalar(ap, an, bp, bn, W64);
#endif
}

}  // namespace t81::vm::internal
