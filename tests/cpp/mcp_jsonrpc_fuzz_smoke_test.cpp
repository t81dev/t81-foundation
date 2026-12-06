#include <cassert>
#include <cstdint>
#include <iostream>
#include <random>
#include <string>

#include "tools/cli/core/mcp_server.hpp"

int main() {
  using t81::cli::fuzz_mcp_jsonrpc_input;

  // 1. Valid JSON-RPC request object with typed fields, glob, and policy text.
  const std::string valid =
      R"({"jsonrpc":"2.0","id":1,"method":"tools/call","compact":true,"limit":42,"threshold":0.5,"max_steps":100,"pattern":"src/**/*.cpp","path":"src/tools/mcp.cpp","policy":"floor tools/call = -1","advisory":"CVE-2026-0001"})";
  assert(fuzz_mcp_jsonrpc_input(valid));

  // 2. Duplicate keys must be rejected.
  assert(!fuzz_mcp_jsonrpc_input(R"({"a":1,"a":2})"));

  // 3. Excessive nesting (> kMaxDepth = 64) must fail closed without stack overflow.
  std::string deep(80, '[');
  deep.append(80, ']');
  assert(!fuzz_mcp_jsonrpc_input(deep));

  // 4. Malformed escapes, truncated strings, trailing garbage, and embedded NULs.
  assert(!fuzz_mcp_jsonrpc_input(R"({"method":"\u12ZZ"})"));
  assert(!fuzz_mcp_jsonrpc_input(R"({"method":"unterminated)"));
  assert(!fuzz_mcp_jsonrpc_input(R"({"id":1} trailing)"));
  std::string with_nul("{\"path\":\"foo");
  with_nul.push_back('\0');
  with_nul.append("bar\"}");
  (void)fuzz_mcp_jsonrpc_input(with_nul);

  // 5. Integer overflow and adversarial glob/policy inputs must not throw or crash.
  assert(fuzz_mcp_jsonrpc_input(R"({"limit":999999999999999999999999999999,"max_steps":-1})"));
  assert(!fuzz_mcp_jsonrpc_input("**/**/**/**/**\na/b/c/d/e/f/g/h"));

  // 6. Deterministic pseudo-random fuzz corpus smoke (500 cases).
  std::mt19937_64 rng(0x5438315F534D4F4BULL);
  std::uniform_int_distribution<size_t> len_dist(1, 256);
  std::uniform_int_distribution<int> byte_dist(0, 255);
  for (int i = 0; i < 500; ++i) {
    std::string buf(len_dist(rng), '\0');
    for (char& c : buf) {
      c = static_cast<char>(byte_dist(rng));
    }
    (void)fuzz_mcp_jsonrpc_input(buf);
  }

  std::cout << "t81_mcp_jsonrpc_fuzz_smoke_test: PASSED\n";
  return 0;
}
