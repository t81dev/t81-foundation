#pragma once

#include <cstddef>
#include <cstdint>

namespace t81::vm::internal {

// Runtime check for AVX-512F + AVX-512VPOPCNTDQ. False on non-x86 hosts and
// when T81_DUALRAIL_DISABLE_AVX512 is set to a non-zero value.
bool dualrail_avx512_vpopcntdq_available() noexcept;

// Exact Dual-Rail (P, N) dot over W64 64-trit words:
//   sum_w popcount((Ap & Bp) | (An & Bn)) - popcount((Ap & Bn) | (An & Bp))
// Caller must invoke this only when dualrail_avx512_vpopcntdq_available() is true.
std::int32_t dualrail_dot_avx512(const std::uint64_t* ap, const std::uint64_t* an,
                                 const std::uint64_t* bp, const std::uint64_t* bn,
                                 std::size_t W64) noexcept;

}  // namespace t81::vm::internal
