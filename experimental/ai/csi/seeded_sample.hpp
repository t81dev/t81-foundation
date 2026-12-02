#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <variant>

#include "t81/axion/policy_engine.hpp"
#include "t81/canonfs/canon_driver.hpp"

namespace t81::experimental::csi {

enum class SampleError { EmptyWeights, ZeroTotalWeight, WeightOverflow };

// Each call starts a fresh MT19937-64 stream at seed.
std::expected<std::size_t, SampleError> sample_candidate(std::uint64_t seed,
                                                         std::span<const std::uint64_t> weights);

struct GovernedSample {
  std::size_t candidate;
  t81::canonfs::CanonRef evidence;
};

using GovernedSampleError = std::variant<SampleError, t81::axion::Verdict, t81::canonfs::Error>;

std::expected<GovernedSample, GovernedSampleError> sample_and_store(
    std::uint64_t seed, std::span<const std::uint64_t> weights, t81::axion::PolicyEngine& engine,
    t81::canonfs::Driver& storage);

}  // namespace t81::experimental::csi
