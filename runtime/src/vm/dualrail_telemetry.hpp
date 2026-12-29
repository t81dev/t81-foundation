#pragma once

// runtime/src/vm/dualrail_telemetry.hpp
//
// Process-wide Dual-Rail fast-path counters read by the CLI and MCP server.
// Staged under runtime/src/vm/ to preserve docs/governance/PUBLIC_API_LOCK.json.

#include <cstdint>

namespace t81::vm::internal {

struct DualRailTelemetry {
  std::uint64_t fastpath_hits{0};
  std::uint64_t fallback_count{0};
  std::uint64_t dense_hits{0};
  std::uint64_t sparse128_hits{0};
  std::uint64_t sparse128_blocks_skipped{0};
};

DualRailTelemetry dualrail_telemetry() noexcept;
void reset_dualrail_telemetry() noexcept;

}  // namespace t81::vm::internal
