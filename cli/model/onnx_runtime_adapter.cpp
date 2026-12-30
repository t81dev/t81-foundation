#include "cli/model/onnx_runtime_adapter.hpp"

#include <algorithm>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <span>
#include <string>
#include <string_view>
#include <vector>

#include <onnxruntime_cxx_api.h>

#include "t81/axion/context.hpp"
#include "t81/axion/policy.hpp"
#include "t81/axion/policy_engine.hpp"
#include "t81/crypto/sha3.hpp"
#include "t81/isa/opcodes.hpp"

namespace t81::experimental {
namespace {

constexpr std::size_t kMaxTensorElements = 1u << 20;
constexpr std::size_t kPreviewCount = 8;

std::string sha3_512_prefixed(std::span<const std::uint8_t> bytes) {
  return "sha3-512:" + t81::crypto::sha3_512_hex(bytes);
}

std::string hash_bytes(const std::vector<std::uint8_t>& bytes) {
  return sha3_512_prefixed(std::span<const std::uint8_t>(bytes.data(), bytes.size()));
}

std::string hash_text(std::string_view text) {
  const auto* ptr = reinterpret_cast<const std::uint8_t*>(text.data());
  return sha3_512_prefixed(std::span<const std::uint8_t>(ptr, text.size()));
}

t81::expected<std::vector<std::uint8_t>, std::string> read_file_bytes(
    const std::filesystem::path& path) {
  std::ifstream input(path, std::ios::binary);
  if (!input) {
    return t81::make_unexpected("could not read file: " + path.string());
  }
  std::vector<std::uint8_t> bytes((std::istreambuf_iterator<char>(input)),
                                  std::istreambuf_iterator<char>());
  return bytes;
}

t81::expected<t81::axion::Policy, std::string> parse_policy_strict(const std::string& text) {
  if (text.empty()) {
    return t81::make_unexpected("policy text is required");
  }
  auto policy = t81::axion::parse_policy(text);
  if (!policy.has_value()) {
    return t81::make_unexpected(policy.error());
  }
  return policy.value();
}

std::string elem_type_name(ONNXTensorElementDataType type) {
  switch (type) {
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT:
      return "float32";
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_DOUBLE:
      return "float64";
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_INT32:
      return "int32";
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_INT64:
      return "int64";
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_UINT8:
      return "uint8";
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_BOOL:
      return "bool";
    default:
      return "unsupported";
  }
}

std::size_t elem_size(ONNXTensorElementDataType type) {
  switch (type) {
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT:
      return sizeof(float);
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_DOUBLE:
      return sizeof(double);
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_INT32:
      return sizeof(std::int32_t);
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_INT64:
      return sizeof(std::int64_t);
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_UINT8:
    case ONNX_TENSOR_ELEMENT_DATA_TYPE_BOOL:
      return 1;
    default:
      return 0;
  }
}

t81::expected<std::vector<std::int64_t>, std::string> concrete_shape(
    const std::vector<std::int64_t>& declared) {
  std::vector<std::int64_t> shape = declared;
  for (std::int64_t& dim : shape) {
    if (dim < 0) {
      dim = 1;
    }
  }
  return shape;
}

std::size_t element_count(const std::vector<std::int64_t>& shape) {
  std::size_t count = 1;
  for (std::int64_t dim : shape) {
    if (dim <= 0) {
      return 0;
    }
    count *= static_cast<std::size_t>(dim);
  }
  return count;
}

void append_preview(OnnxRuntimeTensorView& view, ONNXTensorElementDataType type, const void* data,
                    std::size_t count) {
  const std::size_t n = std::min(count, kPreviewCount);
  view.preview.reserve(n);
  for (std::size_t i = 0; i < n; ++i) {
    switch (type) {
      case ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT:
        view.preview.push_back(static_cast<const float*>(data)[i]);
        break;
      case ONNX_TENSOR_ELEMENT_DATA_TYPE_DOUBLE:
        view.preview.push_back(static_cast<const double*>(data)[i]);
        break;
      case ONNX_TENSOR_ELEMENT_DATA_TYPE_INT32:
        view.preview.push_back(static_cast<const std::int32_t*>(data)[i]);
        break;
      case ONNX_TENSOR_ELEMENT_DATA_TYPE_INT64:
        view.preview.push_back(static_cast<double>(static_cast<const std::int64_t*>(data)[i]));
        break;
      case ONNX_TENSOR_ELEMENT_DATA_TYPE_UINT8:
      case ONNX_TENSOR_ELEMENT_DATA_TYPE_BOOL:
        view.preview.push_back(static_cast<const std::uint8_t*>(data)[i]);
        break;
      default:
        break;
    }
  }
}

t81::expected<OnnxRuntimeTensorView, std::string> describe_tensor(const std::string& name,
                                                                  const Ort::Value& value) {
  OnnxRuntimeTensorView view;
  view.name = name;
  const auto info = value.GetTensorTypeAndShapeInfo();
  const auto type = info.GetElementType();
  view.elem_type = elem_type_name(type);
  view.shape = info.GetShape();
  const std::size_t count = info.GetElementCount();
  const std::size_t width = elem_size(type);
  if (width == 0) {
    return t81::make_unexpected("unsupported ONNX tensor type for " + name);
  }
  if (count > kMaxTensorElements) {
    return t81::make_unexpected("ONNX tensor size exceeds the bounded runner for " + name);
  }
  std::vector<std::uint8_t> bytes;
  if (count > 0) {
    const auto* raw = static_cast<const std::uint8_t*>(value.GetTensorRawData());
    bytes.assign(raw, raw + (count * width));
    append_preview(view, type, raw, count);
  }
  view.values_hash = hash_bytes(bytes);
  return view;
}

}  // namespace

t81::expected<OnnxRuntimeReceipt, std::string> OnnxRuntimeAdapter::run(
    const std::filesystem::path& model_path, std::string policy_text,
    std::string expected_model_hash) {
  if (!std::filesystem::exists(model_path)) {
    return t81::make_unexpected("model file not found: " + model_path.string());
  }

  auto model_bytes = read_file_bytes(model_path);
  if (!model_bytes.has_value()) {
    return t81::make_unexpected(model_bytes.error());
  }
  const std::string model_hash = hash_bytes(model_bytes.value());
  if (!expected_model_hash.empty() && expected_model_hash != model_hash) {
    return t81::make_unexpected("expected_model_hash mismatch");
  }

  auto parsed_policy = parse_policy_strict(policy_text);
  if (!parsed_policy.has_value()) {
    return t81::make_unexpected("policy parse failed: " + parsed_policy.error());
  }

  t81::axion::SyscallContext syscall_ctx;
  syscall_ctx.caller = "t81.onnx_runtime_adapter";
  syscall_ctx.syscall = "onnx_runtime.infer";
  syscall_ctx.payload = model_hash;
  syscall_ctx.next_opcode = t81::tisc::Opcode::TLoadHash;
  syscall_ctx.current_tier = parsed_policy->tier;
  syscall_ctx.policy = &(*parsed_policy);

  auto policy_engine = t81::axion::make_policy_engine(*parsed_policy);
  auto verdict = policy_engine->evaluate(syscall_ctx);
  if (verdict.kind == t81::axion::VerdictKind::Deny) {
    return t81::make_unexpected("policy denied inference: " + verdict.reason);
  }

  try {
    Ort::Env env(ORT_LOGGING_LEVEL_WARNING, "t81-onnx-run");
    Ort::SessionOptions session_options;
    session_options.SetIntraOpNumThreads(1);
    session_options.SetInterOpNumThreads(1);
    session_options.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_DISABLE_ALL);

    Ort::Session session(env, model_bytes->data(), model_bytes->size(), session_options);
    Ort::AllocatorWithDefaultOptions allocator;

    const std::size_t input_count = session.GetInputCount();
    const std::size_t output_count = session.GetOutputCount();
    std::vector<std::string> input_names_owned;
    std::vector<std::string> output_names_owned;
    std::vector<const char*> input_names;
    std::vector<const char*> output_names;
    input_names_owned.reserve(input_count);
    output_names_owned.reserve(output_count);

    std::vector<Ort::Value> input_tensors;
    std::vector<std::vector<std::uint8_t>> input_storage;
    input_tensors.reserve(input_count);
    input_storage.reserve(input_count);

    auto memory_info = Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault);

    for (std::size_t i = 0; i < input_count; ++i) {
      auto name = session.GetInputNameAllocated(i, allocator);
      input_names_owned.emplace_back(name.get());
      auto type_info = session.GetInputTypeInfo(i);
      auto tensor_info = type_info.GetTensorTypeAndShapeInfo();
      const auto elem_type = tensor_info.GetElementType();
      const std::size_t width = elem_size(elem_type);
      if (width == 0) {
        return t81::make_unexpected("unsupported ONNX input type for " + input_names_owned.back());
      }
      auto shape_or = concrete_shape(tensor_info.GetShape());
      if (!shape_or.has_value()) {
        return t81::make_unexpected(shape_or.error());
      }
      const auto shape = shape_or.value();
      const std::size_t count = element_count(shape);
      if (count == 0 || count > kMaxTensorElements) {
        return t81::make_unexpected("ONNX input tensor size is empty or exceeds the bounded runner");
      }
      input_storage.emplace_back(count * width, 0);
      input_tensors.push_back(Ort::Value::CreateTensor(memory_info, input_storage.back().data(),
                                                       input_storage.back().size(), shape.data(),
                                                       shape.size(), elem_type));
    }
    for (const auto& name : input_names_owned) {
      input_names.push_back(name.c_str());
    }
    for (std::size_t i = 0; i < output_count; ++i) {
      auto name = session.GetOutputNameAllocated(i, allocator);
      output_names_owned.emplace_back(name.get());
    }
    for (const auto& name : output_names_owned) {
      output_names.push_back(name.c_str());
    }

    auto outputs = session.Run(Ort::RunOptions{nullptr}, input_names.data(), input_tensors.data(),
                               input_tensors.size(), output_names.data(), output_names.size());

    OnnxRuntimeReceipt receipt;
    receipt.model_path = model_path.string();
    receipt.model_hash = model_hash;
    receipt.policy_hash = hash_text(policy_text);
    receipt.policy_reason = verdict.reason;
    receipt.policy_allowed = true;
    receipt.status = "pass";
    for (std::size_t i = 0; i < input_tensors.size(); ++i) {
      auto described = describe_tensor(input_names_owned[i], input_tensors[i]);
      if (!described.has_value()) {
        return t81::make_unexpected(described.error());
      }
      receipt.inputs.push_back(std::move(described.value()));
    }
    for (std::size_t i = 0; i < outputs.size(); ++i) {
      auto described = describe_tensor(output_names_owned[i], outputs[i]);
      if (!described.has_value()) {
        return t81::make_unexpected(described.error());
      }
      receipt.outputs.push_back(std::move(described.value()));
    }
    return receipt;
  } catch (const Ort::Exception& ex) {
    return t81::make_unexpected(std::string("ONNX Runtime failed: ") + ex.what());
  } catch (const std::exception& ex) {
    return t81::make_unexpected(std::string("ONNX Runtime failed: ") + ex.what());
  }
}

}  // namespace t81::experimental
