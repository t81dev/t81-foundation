#pragma once

// Out-of-core ONNX Runtime adapter. This header is intentionally outside
// frozen include/t81/**/*.hpp. The lane is governed non-DCP / statistical.

#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

#include "t81/support/expected.hpp"

namespace t81::experimental {

struct OnnxRuntimeTensorView {
  std::string name;
  std::string elem_type;
  std::vector<std::int64_t> shape;
  std::vector<double> preview;
  std::string values_hash;
};

struct OnnxRuntimeReceipt {
  std::string schema{"t81.internal.onnx-run.v1"};
  std::string backend_name{"onnx_runtime"};
  std::string reproducibility_class{"statistical_deterministic"};
  std::string governance{"governed_non_dcp"};
  bool dcp{false};
  std::string model_path;
  std::string model_hash;
  std::string policy_hash;
  std::string policy_reason;
  bool policy_allowed{false};
  std::vector<OnnxRuntimeTensorView> inputs;
  std::vector<OnnxRuntimeTensorView> outputs;
  std::string status;
};

class OnnxRuntimeAdapter {
public:
  static t81::expected<OnnxRuntimeReceipt, std::string> run(
      const std::filesystem::path& model_path, std::string policy_text,
      std::string expected_model_hash = {});
};

}  // namespace t81::experimental
