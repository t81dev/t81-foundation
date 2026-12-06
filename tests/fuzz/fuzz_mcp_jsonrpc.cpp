#include <cstddef>
#include <cstdint>
#include <iostream>
#include <random>
#include <string_view>
#include <vector>

#include "tools/cli/core/mcp_server.hpp"

extern "C" int LLVMFuzzerTestOneInput(const uint8_t* data, size_t size) {
  if (size == 0 || size > 65536) {
    return 0;
  }
  std::string_view input(reinterpret_cast<const char*>(data), size);
  (void)t81::cli::fuzz_mcp_jsonrpc_input(input);
  return 0;
}

#ifndef T81_FUZZ_TARGET
int main() {
  std::mt19937_64 rng(0x5438315F4D435001ULL);
  std::uniform_int_distribution<size_t> len_dist(1, 512);
  std::uniform_int_distribution<int> byte_dist(0, 255);
  constexpr int kIterations = 1000;
  for (int i = 0; i < kIterations; ++i) {
    std::vector<uint8_t> data(len_dist(rng));
    for (auto& b : data) {
      b = static_cast<uint8_t>(byte_dist(rng));
    }
    LLVMFuzzerTestOneInput(data.data(), data.size());
  }
  std::cout << "Standalone MCP JSON-RPC fuzz run completed (" << kIterations << " iterations).\n";
  return 0;
}
#endif
