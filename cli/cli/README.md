# `cli/cli`

Command-line entry points and interactive debugger implementation.

## Scope
- `t81` CLI main program and command dispatch.
- Compile/run/disasm/debug command orchestration.
- Interactive debugger loop for VM execution.
- Native MCP server (`t81 mcp`), `t81 hook eval`, and `t81 receipt`.

## Key Files
- `core/main.cpp`: process entry point and top-level CLI wiring.
- `core/driver.cpp`: command handling and workflow logic.
- `core/cmd_*.cpp`: command implementations.
- `core/mcp_server.cpp`: native MCP server.
- `core/help_text.cpp`: CLI help text.
- `core/debugger.cpp` / `debugger.hpp`: breakpoint-driven debugger over `IVirtualMachine`.

## Debugger Capabilities
- Register and memory inspection.
- Current-instruction display.
- Breakpoints (address and policy-related sets).

## Notes
- Keep CLI output stable where scripts/CI parse it.
- New user-facing flags should be reflected in root `README.md` and docs guides.
