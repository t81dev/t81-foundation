# t81 IO Utilities

Small C++ helpers that require compilation (live under `runtime/vm/io/`) and pair with
header APIs in `include/t81/io/`.

## Tensor Text IO

**Headers**

```cpp
#include <t81/io/tensor_loader.hpp>
```

**Implementation**

- `runtime/vm/io/tensor_loader.cpp`

**Format**

```
RANK D1 ... DR
v0 v1 v2 ... v{D1*...*DR-1}
```

Values are read/written in row-major order.

**APIs**

```cpp
t81::T729DynamicTensor t81::io::load_tensor_txt(std::istream& in);
t81::T729DynamicTensor t81::io::load_tensor_txt_file(const std::string& path);

void t81::io::save_tensor_txt(std::ostream& out, const t81::T729DynamicTensor& t);
void t81::io::save_tensor_txt_file(const std::string& path, const t81::T729DynamicTensor& t);
```

## Build

### CMake

The `t81_io` target in `runtime/src/io/CMakeLists.txt` compiles IO sources and links against `t81_core`:

```cmake
add_library(t81_io STATIC
  ${PROJECT_SOURCE_DIR}/runtime/vm/io/tensor_loader.cpp
)
target_link_libraries(t81_io PUBLIC t81_core)
```

## Tests

- `tests/cpp/tensor_loader_test.cpp` — roundtrip save/load in memory.

```
```
