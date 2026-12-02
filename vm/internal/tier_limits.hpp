#pragma once

#include <cstddef>
#include <functional>

#include "t81/support/expected.hpp"

namespace t81::axion {
struct SyscallContext;
struct Verdict;
}

namespace t81::cog {
enum class TierId;
struct TierStatus;
}

namespace t81::vm::internal {

enum class TierPromotionError {
  NotEligible,
  AxionDenied,
};

using TierPromotionResult = t81::expected<t81::cog::TierStatus, TierPromotionError>;

TierPromotionResult try_promote_tier(
    const t81::cog::TierStatus& status,
    const std::function<t81::axion::Verdict(const t81::axion::SyscallContext&)>& callback);

int tier_rank(t81::cog::TierId tier);
std::size_t recursion_limit_for_tier(t81::cog::TierId tier);
t81::cog::TierId tier_from_rank(int rank);
std::size_t max_shape_complexity_for_tier(t81::cog::TierId tier);
int max_tensor_rank_for_tier(t81::cog::TierId tier);
std::size_t max_symbolic_complexity_for_tier(t81::cog::TierId tier);
double max_branch_entropy_for_tier(t81::cog::TierId tier);

}  // namespace t81::vm::internal
