#include "seeded_sample.hpp"

#include <limits>
#include <random>
#include <string_view>
#include <utility>
#include <vector>

#include "t81/tracing/canonhash.hpp"

namespace t81::experimental::csi {
namespace {

constexpr std::string_view kSampleFormat = "t81.csi.weighted-sample.v1";

std::expected<std::uint64_t, SampleError> weight_total(std::span<const std::uint64_t> weights) {
  if (weights.empty()) {
    return t81::unexpected(SampleError::EmptyWeights);
  }

  std::uint64_t total = 0;
  for (const auto weight : weights) {
    if (weight > std::numeric_limits<std::uint64_t>::max() - total) {
      return t81::unexpected(SampleError::WeightOverflow);
    }
    total += weight;
  }
  if (total == 0) {
    return t81::unexpected(SampleError::ZeroTotalWeight);
  }
  return total;
}

std::size_t draw_candidate(std::uint64_t seed, std::span<const std::uint64_t> weights,
                           std::uint64_t total) {
  std::mt19937_64 words(seed);
  // Unsigned wrap computes 2^64 modulo total without a wider type.
  const auto cutoff = (std::uint64_t{0} - total) % total;
  std::uint64_t word = words();
  while (word < cutoff) {
    word = words();
  }
  auto draw = word % total;
  std::size_t index = 0;
  // The reduced draw is in [0, total), so a positive interval contains it.
  while (draw >= weights[index]) {
    draw -= weights[index];
    ++index;
  }
  return index;
}

void append_word(std::vector<std::byte>& bytes, std::uint64_t value) {
  for (unsigned shift = 0; shift < 64; shift += 8) {
    bytes.push_back(static_cast<std::byte>((value >> shift) & 0xff));
  }
}

}  // namespace

std::expected<std::size_t, SampleError> sample_candidate(std::uint64_t seed,
                                                         std::span<const std::uint64_t> weights) {
  const auto total = weight_total(weights);
  if (!total) {
    return t81::unexpected(total.error());
  }
  return draw_candidate(seed, weights, *total);
}

std::expected<GovernedSample, GovernedSampleError> sample_and_store(
    std::uint64_t seed, std::span<const std::uint64_t> weights, t81::axion::PolicyEngine& engine,
    t81::canonfs::Driver& storage) {
  // Keep the authorized input and the subsequent draw bound to the same values.
  const std::vector<std::uint64_t> request(weights.begin(), weights.end());
  const auto total = weight_total(request);
  if (!total) {
    return t81::unexpected(GovernedSampleError{total.error()});
  }

  const auto* policy = engine.active_policy();
  if (!policy) {
    return t81::unexpected(GovernedSampleError{t81::axion::Verdict{
        t81::axion::VerdictKind::Deny, "CSI sampling requires an active policy"}});
  }

  const auto format = std::as_bytes(std::span(kSampleFormat.data(), kSampleFormat.size()));
  std::vector<std::byte> evidence(format.begin(), format.end());
  append_word(evidence, seed);
  append_word(evidence, request.size());
  for (const auto weight : request) {
    append_word(evidence, weight);
  }

  t81::axion::SyscallContext context;
  context.caller = "experimental.csi";
  context.syscall = "csi.sample_and_store";
  context.payload = t81::hash::hash_bytes(evidence).to_string();
  context.policy = policy;
  context.final_authorization = true;
  auto verdict = engine.evaluate(context);
  if (verdict.kind != t81::axion::VerdictKind::Allow) {
    return t81::unexpected(GovernedSampleError{std::move(verdict)});
  }

  const auto candidate = draw_candidate(seed, request, *total);
  append_word(evidence, candidate);
  const auto stored = storage.write_object(t81::canonfs::ObjectType::RawBlock, evidence);
  if (!stored) {
    return t81::unexpected(GovernedSampleError{stored.error()});
  }
  return GovernedSample{candidate, *stored};
}

}  // namespace t81::experimental::csi
