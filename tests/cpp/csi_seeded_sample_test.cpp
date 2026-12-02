#include <algorithm>
#include <array>
#include <chrono>
#include <filesystem>
#include <limits>
#include <optional>
#include <string>
#include <string_view>

#include "seeded_sample.hpp"
#include "t81/tracing/canonhash.hpp"
#include "test_runtime_check.hpp"

namespace {

namespace fs = std::filesystem;
using t81::axion::Policy;
using t81::axion::PolicyEngine;
using t81::axion::Verdict;
using t81::axion::VerdictKind;
using t81::experimental::csi::sample_and_store;
using t81::experimental::csi::sample_candidate;
using t81::experimental::csi::SampleError;

constexpr std::array<std::uint64_t, 3> weights{3, 4, 3};

void check_draw(std::uint64_t seed, std::span<const std::uint64_t> input, std::size_t expected) {
  const auto result = sample_candidate(seed, input);
  T81_TEST_CHECK(result && *result == expected);
}

void check_sampling() {
  // These seeds reduce to draws 4, 8, and 6 in [0, 10).
  check_draw(0, weights, 1);
  check_draw(1, weights, 2);
  check_draw(42, weights, 1);
  // Seed 1 rejects the first five words at this total before selecting index 1.
  constexpr auto edge = std::uint64_t{1} << 62;
  check_draw(1, std::array{edge, edge + 1}, 1);
  check_draw(0, std::array<std::uint64_t, 4>{0, 0, 4, 0}, 2);
  constexpr auto max = std::numeric_limits<std::uint64_t>::max();
  check_draw(0, std::array<std::uint64_t, 2>{max, 0}, 0);

  auto empty = sample_candidate(0, {});
  T81_TEST_CHECK(!empty && empty.error() == SampleError::EmptyWeights);
  auto zero = sample_candidate(0, std::array<std::uint64_t, 2>{0, 0});
  T81_TEST_CHECK(!zero && zero.error() == SampleError::ZeroTotalWeight);
  auto overflow = sample_candidate(0, std::array<std::uint64_t, 2>{max, 1});
  T81_TEST_CHECK(!overflow && overflow.error() == SampleError::WeightOverflow);
}

struct Cleanup {
  fs::path path;
  ~Cleanup() {
    std::error_code error;
    fs::remove_all(path, error);
  }
};

std::uint64_t read_word(std::span<const std::byte> bytes) {
  std::uint64_t value = 0;
  for (std::size_t i = 8; i != 0; --i) {
    value = (value << 8) | std::to_integer<std::uint64_t>(bytes[i - 1]);
  }
  return value;
}

class ObserveAuthorization final : public PolicyEngine {
public:
  ObserveAuthorization() : PolicyEngine(Policy{}) {}

  Verdict evaluate(const t81::axion::SyscallContext& context) override {
    T81_TEST_CHECK(context.caller == "experimental.csi");
    T81_TEST_CHECK(context.syscall == "csi.sample_and_store");
    T81_TEST_CHECK(context.policy == active_policy());
    T81_TEST_CHECK(context.final_authorization);
    T81_TEST_CHECK(context.next_opcode == t81::tisc::Opcode::Nop);
    request_digest = context.payload;
    ++calls;
    return PolicyEngine::evaluate(context);
  }

  std::size_t calls = 0;
  std::string request_digest;
};

void check_governed_storage() {
  const auto root = fs::temp_directory_path() /
                    ("t81-csi-seeded-sample-" +
                     std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
  T81_TEST_CHECK(fs::create_directory(root));
  const Cleanup cleanup{root};
  auto storage = t81::canonfs::make_persistent_driver(root);
  std::size_t writes = 0;
  bool can_write = true;
  std::optional<t81::canonfs::CanonRef> blocked_ref;
  ObserveAuthorization allow;
  storage->set_axion_hook([&](t81::canonfs::OpKind kind, const t81::canonfs::CanonRef& ref) {
    if (kind == t81::canonfs::OpKind::Write) {
      ++writes;
      T81_TEST_CHECK(allow.calls == writes);
      if (!can_write) {
        blocked_ref = ref;
      }
      return t81::canonfs::AxionVerdict{can_write, "test storage write policy"};
    }
    return t81::canonfs::AxionVerdict{true, "test storage read policy"};
  });

  PolicyEngine missing(std::nullopt);
  Policy restrictive;
  restrictive.alignment_requirements.push_back({"required alignment evidence"});
  PolicyEngine deny(restrictive);
  for (auto* policy : {&missing, &deny}) {
    const auto result = sample_and_store(1, weights, *policy, *storage);
    T81_TEST_CHECK(!result);
    const auto* verdict = std::get_if<Verdict>(&result.error());
    T81_TEST_CHECK(verdict && verdict->kind == VerdictKind::Deny);
  }
  T81_TEST_CHECK(writes == 0);

  const auto invalid = sample_and_store(1, {}, allow, *storage);
  T81_TEST_CHECK(!invalid && std::get<SampleError>(invalid.error()) == SampleError::EmptyWeights);
  T81_TEST_CHECK(allow.calls == 0 && writes == 0);

  const auto first = sample_and_store(1, weights, allow, *storage);
  const auto repeat = sample_and_store(1, weights, allow, *storage);
  T81_TEST_CHECK(first && repeat && first->candidate == 2 && repeat->candidate == 2);
  T81_TEST_CHECK(first->evidence.hash == repeat->evidence.hash);
  T81_TEST_CHECK(allow.calls == 2 && writes == 2);

  can_write = false;
  const auto blocked = sample_and_store(0, weights, allow, *storage);
  T81_TEST_CHECK(!blocked && std::get<t81::canonfs::Error>(blocked.error()) ==
                                 t81::canonfs::Error::CapabilityError);
  T81_TEST_CHECK(allow.calls == 3 && writes == 3);
  storage.reset();
  storage = t81::canonfs::make_persistent_driver(root);
  T81_TEST_CHECK(blocked_ref);
  const auto absent = storage->read_object_bytes(*blocked_ref);
  T81_TEST_CHECK(!absent && absent.error() == t81::canonfs::Error::NotFound);

  const auto bytes = storage->read_object_bytes(first->evidence);
  constexpr std::string_view tag = "t81.csi.weighted-sample.v1";
  constexpr std::array<std::uint64_t, 6> fields{1, 3, 3, 4, 3, 2};
  T81_TEST_CHECK(bytes && bytes->size() == tag.size() + fields.size() * 8);
  const auto tag_bytes = std::as_bytes(std::span(tag.data(), tag.size()));
  T81_TEST_CHECK(std::equal(tag_bytes.begin(), tag_bytes.end(), bytes->begin()));
  const std::span<const std::byte> record(*bytes);
  for (std::size_t i = 0; i < fields.size(); ++i) {
    T81_TEST_CHECK(read_word(record.subspan(tag.size() + i * 8, 8)) == fields[i]);
  }
  T81_TEST_CHECK(first->evidence.hash.h == t81::hash::hash_bytes(record));
  const auto replay = sample_and_store(1, weights, allow, *storage);
  T81_TEST_CHECK(replay && first->evidence.hash == replay->evidence.hash);
  T81_TEST_CHECK(allow.request_digest ==
                 t81::hash::hash_bytes(record.first(record.size() - 8)).to_string());
}

}  // namespace

int main() {
  check_sampling();
  check_governed_storage();
}
