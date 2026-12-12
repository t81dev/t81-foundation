#pragma once

#include "cli/cli/core/mcp_internal/mcp_io_jail.hpp"
#include "t81/isa/binary_io.hpp"
#include "t81/vm/vm.hpp"

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace t81::cli::mcp_detail {

const char* trap_name_str(t81::vm::Trap t);

bool try_load_tisc_archive_bytes(const PathJail& jail, const std::vector<uint8_t>& raw,
                                 t81::tisc::Program& out_prog);

bool decode_tisc_program_payload(const PathJail& jail, const std::vector<uint8_t>& raw,
                                 t81::tisc::Program& out_prog, std::string& err_code);

bool program_uses_canonfs_opcodes(const t81::tisc::Program& program);

struct SubgraphVerifyResult {
  bool ok = false;
  std::string verdict;
  size_t matmul_count = 0;
};

SubgraphVerifyResult verify_tisc_subgraph(const t81::tisc::Program& prog);

}  // namespace t81::cli::mcp_detail
