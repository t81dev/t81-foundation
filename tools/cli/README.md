# T81 CLI source layout

[The CMake target definitions](../../src/tools/CMakeLists.txt) list the files
compiled into `t81` and its support library.

- [Process entry point](core/main.cpp) for top-level dispatch and initialization.
- [VM, TISC, and IR](core/cmd_vm_tisc_ir.cpp), [policy](core/cmd_policy.cpp),
  [Axion and CanonFS](core/cmd_axion_canonfs.cpp),
  [determinism](core/cmd_determinism.cpp), and
  [weights and models](core/cmd_weights_model.cpp) for command implementations.
- [Driver](core/driver.cpp) for shared workflow logic and
  [debugger](core/debugger.cpp) for breakpoint-driven VM execution.
- [Help text](core/help_text.cpp) and [CLI docs generation](core/cli_docs_gen.cpp)
  for command documentation.
- [Standalone CanonFS performance tool](canonfs_tools/canonfs_performance_standalone.cpp)
  for the separately built diagnostic.

The [CLI manual](../../docs/user-guide/reference/cli-user-manual.md) describes
user-facing behavior. Earlier variants are in the
[CLI prototype archive](../../archive/development_tests/cli/README.md).
