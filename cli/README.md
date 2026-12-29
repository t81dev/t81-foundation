# cli

The `t81` command-line interface and supporting developer and inspection tools.

## **Structure Overview**

### **🔧 Core CLI**
- **cli/core/**: `t81` command dispatch, the native MCP server, and receipt commands
- **cli/canonfs_tools/**: CanonFS command helpers
- **cli/ai/**: AI command helpers

### **🛠️ Supporting Tools**
- **model/**: Model-related tools and adapters
- **diagnostics/**: Diagnostic and metrics tools
- **monitoring/**: Performance monitoring helper
- **tui/**: Terminal UI components
- **playground/**: WebAssembly playground
- **research_commons/**: Offline, read-only Research Commons discovery CLI
- **docker/**: Container entrypoint and demo scripts
- **vscode-t81/**: VS Code extension assets for syntax support
- **generate_dummy_safetensors.cpp**: Utility for generating test tensors
- **ir_inspector.cpp**: IR introspection helper
- **tisc_base81.cpp**: TISC/base81 utility tool
- **axion_policy_validator.py**: Policy validation helper
- **validator.py**: General validation utilities
- **pack_ternary_model.py**, **auto_quantize_gate.py**: Model packing and quantization helpers

### **⚠️ Experimental Research Tools**
- **research/experimental/**: Research-grade CLI tools
  - `experimental/ai_tools/`: AI research frameworks
  - `experimental/bundle_tools/`: Advanced bundle concepts
  - `research/experimental/*.cpp`: System research prototypes

## **Core vs Experimental**

### **✅ Core Tools**
- **Location**: `cli/`, `model/`, `diagnostics/`
- **Test Coverage**: Covered by the CTest suite in `tests/`; see `docs/status/IMPLEMENTATION_MATRIX.md` for known gaps
- **API Stability**: The frozen public C++ API is `include/t81/`; CLI behavior is documented in `docs/user-guide/reference/cli-user-manual.md`
- **Purpose**: Deterministic execution and governance for research use

### **⚠️ Experimental Tools (Research Only)**
- **Location**: `research/experimental/`
- **Test Coverage**: Not covered by stable test suite
- **API Stability**: May change without notice
- **Support**: Research-grade only
- **Purpose**: AI OS research and advanced concepts

## **VS Code Extension**

The `vscode-t81/` directory contains a VS Code extension for T81 bundle language support:

### Features
- Syntax highlighting for `.t81-bundle` files
- Auto-closing brackets and quotes
- Code folding support with `#region`/`#endregion` markers
- Comment support (`//` for line comments, `/* */` for block comments)

### Installation
1. Copy `vscode-t81` directory to your VS Code extensions folder
2. Reload VS Code
3. The extension will automatically activate for `.t81-bundle` files

## **Usage Guidelines**

### **For Regular Use**
- Use the main `t81` CLI for integrated operations
- Build it with `cmake --build build --target t81 -j4`

### **For Research and Experimentation**
- Use tools in `research/experimental/` for exploring advanced concepts
- Understand that experimental tools have no stability guarantees
- Contribute research findings back to the project

## **Development Guidelines**
- Keep tools deterministic and script-friendly.
- If a tool becomes core workflow, consider routing it through `t81` CLI surface.
- Maintain clear separation between core and experimental tools.
- Document experimental tool limitations and research goals.
