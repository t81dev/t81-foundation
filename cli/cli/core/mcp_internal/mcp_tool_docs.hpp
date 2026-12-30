#pragma once

#include <string>

namespace t81::cli::mcp_detail {

// Adds per-parameter descriptions and behavior annotations to the tools/list array.
std::string annotate_tools_list_json(const std::string& tools_json);

// Guidance returned to MCP clients in the initialize result.
const char* mcp_server_instructions();

}  // namespace t81::cli::mcp_detail
