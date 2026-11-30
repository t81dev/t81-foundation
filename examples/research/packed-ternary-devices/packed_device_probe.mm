// Local probe: int8 and packed 2-bit matvec on CPU, and the same packed
// kernel on Metal when a device exists. Outputs are compared with the float64
// logical-trit oracle. This binary does not run the Neural Engine and does not
// replace the frozen Xeon AVX2 result.

#include "matvec_experiment.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <string>
#include <vector>

#import <Foundation/Foundation.h>
#import <Metal/Metal.h>

using t81::research::matvec::MatrixData;
using t81::research::matvec::do_not_optimize;
using t81::research::matvec::matvec_int8_neon;
using t81::research::matvec::matvec_oracle_f64;
using t81::research::matvec::matvec_ternary_2bit_neon;

namespace {

constexpr int kRows = 64;
constexpr int kCols = 256;
constexpr int kReps = 30;
constexpr double kOracleTolerance = 2e-2;
constexpr uint32_t kOutputsMagic = 0x31503250u;
constexpr uint32_t kInt8Valid = 1u;
constexpr uint32_t kPackedValid = 2u;
constexpr uint32_t kNeonKernel = 4u;
constexpr uint32_t kGpuExecuted = 8u;

#if defined(__aarch64__) || defined(__ARM_NEON)
constexpr bool kNeon = true;
#else
constexpr bool kNeon = false;
#endif

double median_us(std::vector<double> samples) {
  std::sort(samples.begin(), samples.end());
  const size_t n = samples.size();
  if (n == 0) return 0.0;
  if (n % 2 == 1) return samples[n / 2];
  return 0.5 * (samples[n / 2 - 1] + samples[n / 2]);
}

double gflops_from_us(double us) {
  const double ops = 2.0 * static_cast<double>(kRows) * static_cast<double>(kCols);
  if (us <= 0.0) return 0.0;
  return (ops / (us * 1e-6)) / 1e9;
}

float max_abs_error(const std::vector<float>& got, const std::vector<float>& oracle) {
  float error = 0.0f;
  const size_t count = std::min(got.size(), oracle.size());
  for (size_t i = 0; i < count; ++i) error = std::max(error, std::abs(got[i] - oracle[i]));
  return error;
}

struct MetalResult {
  bool available = false;
  bool executed = false;
  float max_abs = 0.0f;
  double median_us = 0.0;
  std::vector<float> y;
  std::string detail;
};

MetalResult run_metal(const MatrixData& data, const std::vector<float>& x, const std::vector<float>& y_oracle) {
  MetalResult result;
  id<MTLDevice> device = MTLCreateSystemDefaultDevice();
  if (device == nil) {
    result.detail = "no Metal device";
    return result;
  }
  result.available = true;

  NSString* source = @R"metal(
#include <metal_stdlib>
using namespace metal;
kernel void packed_row(device const uchar* packed [[buffer(0)]],
                       device const float* x [[buffer(1)]],
                       device const float* scales [[buffer(2)]],
                       device float* y [[buffer(3)]],
                       constant uint& cols [[buffer(4)]],
                       uint row [[thread_position_in_grid]]) {
  float acc = 0.0f;
  uint base = row * cols;
  for (uint j = 0; j < cols; ++j) {
    uint idx = base + j;
    uchar code = (packed[idx / 4] >> ((idx % 4) * 2)) & 0x3;
    float weight = 0.0f;
    if (code == 1) weight = 1.0f;
    else if (code == 3) weight = -1.0f;
    acc += weight * x[j];
  }
  y[row] = acc * scales[row];
}
)metal";

  NSError* error = nil;
  id<MTLLibrary> library = [device newLibraryWithSource:source options:nil error:&error];
  if (library == nil) {
    result.detail = "metal library failed";
    return result;
  }
  id<MTLFunction> function = [library newFunctionWithName:@"packed_row"];
  id<MTLComputePipelineState> pipeline = [device newComputePipelineStateWithFunction:function error:&error];
  if (pipeline == nil) {
    result.detail = "metal pipeline failed";
    return result;
  }

  const size_t packed_bytes = data.w_packed_2bit.size();
  id<MTLBuffer> packed_buf = [device newBufferWithBytes:data.w_packed_2bit.data()
                                                 length:packed_bytes
                                                options:MTLResourceStorageModeShared];
  id<MTLBuffer> x_buf = [device newBufferWithBytes:x.data()
                                            length:x.size() * sizeof(float)
                                           options:MTLResourceStorageModeShared];
  id<MTLBuffer> scale_buf = [device newBufferWithBytes:data.row_scales.data()
                                                length:data.row_scales.size() * sizeof(float)
                                               options:MTLResourceStorageModeShared];
  id<MTLBuffer> y_buf = [device newBufferWithLength:kRows * sizeof(float) options:MTLResourceStorageModeShared];
  uint32_t cols = kCols;
  id<MTLBuffer> cols_buf = [device newBufferWithBytes:&cols length:sizeof(cols) options:MTLResourceStorageModeShared];

  id<MTLCommandQueue> queue = [device newCommandQueue];
  std::vector<double> samples;
  samples.reserve(kReps);
  for (int rep = 0; rep < kReps; ++rep) {
    id<MTLCommandBuffer> command = [queue commandBuffer];
    id<MTLComputeCommandEncoder> encoder = [command computeCommandEncoder];
    [encoder setComputePipelineState:pipeline];
    [encoder setBuffer:packed_buf offset:0 atIndex:0];
    [encoder setBuffer:x_buf offset:0 atIndex:1];
    [encoder setBuffer:scale_buf offset:0 atIndex:2];
    [encoder setBuffer:y_buf offset:0 atIndex:3];
    [encoder setBuffer:cols_buf offset:0 atIndex:4];
    [encoder dispatchThreads:MTLSizeMake(kRows, 1, 1) threadsPerThreadgroup:MTLSizeMake(std::min(kRows, 32), 1, 1)];
    [encoder endEncoding];
    auto t0 = std::chrono::steady_clock::now();
    [command commit];
    [command waitUntilCompleted];
    auto t1 = std::chrono::steady_clock::now();
    if (command.status != MTLCommandBufferStatusCompleted) {
      result.detail = "metal command buffer did not complete";
      return result;
    }
    samples.push_back(std::chrono::duration<double, std::micro>(t1 - t0).count());
  }

  const float* y_gpu = static_cast<const float*>(y_buf.contents);
  result.y.assign(y_gpu, y_gpu + kRows);
  result.max_abs = max_abs_error(result.y, y_oracle);
  result.executed = true;
  result.median_us = median_us(samples);
  result.detail = (static_cast<double>(result.max_abs) <= kOracleTolerance) ? "matches cpu oracle"
                                                                              : "mismatch against cpu oracle";
  return result;
}

bool read_problem(const std::string& path, std::vector<int8_t>& trits, std::vector<float>& scales,
                  std::vector<float>& x) {
  std::ifstream in(path, std::ios::binary);
  uint32_t rows = 0;
  uint32_t cols = 0;
  if (!in.read(reinterpret_cast<char*>(&rows), sizeof(rows)) ||
      !in.read(reinterpret_cast<char*>(&cols), sizeof(cols))) {
    return false;
  }
  if (rows != static_cast<uint32_t>(kRows) || cols != static_cast<uint32_t>(kCols)) return false;
  trits.resize(static_cast<size_t>(rows) * cols);
  scales.resize(rows);
  x.resize(cols);
  return static_cast<bool>(in.read(reinterpret_cast<char*>(trits.data()), trits.size())) &&
         static_cast<bool>(in.read(reinterpret_cast<char*>(scales.data()), scales.size() * sizeof(float))) &&
         static_cast<bool>(in.read(reinterpret_cast<char*>(x.data()), x.size() * sizeof(float)));
}

void write_io(const std::string& path, const MatrixData& data, const std::vector<float>& x,
              const std::vector<float>& oracle) {
  std::ofstream out(path, std::ios::binary);
  const uint32_t rows = kRows;
  const uint32_t cols = kCols;
  out.write(reinterpret_cast<const char*>(&rows), sizeof(rows));
  out.write(reinterpret_cast<const char*>(&cols), sizeof(cols));
  std::vector<float> weight(static_cast<size_t>(kRows) * kCols);
  for (int i = 0; i < kRows; ++i) {
    for (int j = 0; j < kCols; ++j) {
      weight[static_cast<size_t>(i) * kCols + j] =
          static_cast<float>(data.logical_trits[static_cast<size_t>(i) * kCols + j]) * data.row_scales[i];
    }
  }
  out.write(reinterpret_cast<const char*>(weight.data()), weight.size() * sizeof(float));
  out.write(reinterpret_cast<const char*>(x.data()), x.size() * sizeof(float));
  out.write(reinterpret_cast<const char*>(oracle.data()), oracle.size() * sizeof(float));
}

void write_outputs(const std::string& path, const std::vector<float>& int8, const std::vector<float>& packed,
                   const std::vector<float>& gpu, bool gpu_executed) {
  std::ofstream out(path, std::ios::binary);
  const uint32_t rows = kRows;
  uint32_t flags = kInt8Valid | kPackedValid;
  if (kNeon) flags |= kNeonKernel;
  if (gpu_executed) flags |= kGpuExecuted;
  out.write(reinterpret_cast<const char*>(&kOutputsMagic), sizeof(kOutputsMagic));
  out.write(reinterpret_cast<const char*>(&rows), sizeof(rows));
  out.write(reinterpret_cast<const char*>(&flags), sizeof(flags));
  out.write(reinterpret_cast<const char*>(int8.data()), int8.size() * sizeof(float));
  out.write(reinterpret_cast<const char*>(packed.data()), packed.size() * sizeof(float));
  std::vector<float> gpu_values = gpu_executed ? gpu : std::vector<float>(kRows, 0.0f);
  out.write(reinterpret_cast<const char*>(gpu_values.data()), gpu_values.size() * sizeof(float));
}

}  // namespace

int main(int argc, char** argv) {
  std::string io_in;
  std::string io_out;
  std::string outputs_out;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--io-in" && i + 1 < argc) io_in = argv[++i];
    else if (arg == "--io-out" && i + 1 < argc) io_out = argv[++i];
    else if (arg == "--outputs-out" && i + 1 < argc) outputs_out = argv[++i];
  }

  std::vector<int8_t> trits(static_cast<size_t>(kRows) * kCols);
  std::vector<float> scales(kRows);
  std::vector<float> x(kCols);
  if (!io_in.empty()) {
    if (!read_problem(io_in, trits, scales, x)) {
      std::cerr << "failed to read problem " << io_in << "\n";
      return 1;
    }
  } else {
    std::mt19937 rng(12345);
    std::uniform_int_distribution<int> trit_dist(-1, 1);
    for (int8_t& trit : trits) trit = static_cast<int8_t>(trit_dist(rng));
    for (int i = 0; i < kRows; ++i) scales[i] = 0.05f + static_cast<float>(i % 10) * 0.01f;
    std::uniform_real_distribution<float> x_dist(-1.0f, 1.0f);
    for (float& value : x) value = x_dist(rng);
  }
  MatrixData data = MatrixData::create(kRows, kCols, trits, &scales);

  std::vector<float> y_oracle(kRows), y_int8(kRows), y_packed(kRows);
  matvec_oracle_f64(kRows, kCols, data.logical_trits.data(), data.row_scales.data(), x.data(), y_oracle.data());

  auto time_kernel = [&](auto&& kernel) {
    std::vector<double> samples;
    samples.reserve(kReps);
    for (int rep = 0; rep < kReps; ++rep) {
      auto t0 = std::chrono::steady_clock::now();
      kernel();
      auto t1 = std::chrono::steady_clock::now();
      samples.push_back(std::chrono::duration<double, std::micro>(t1 - t0).count());
    }
    return median_us(samples);
  };

  const double int8_us = time_kernel([&]() {
    matvec_int8_neon(kRows, kCols, data.w_int8.data(), data.row_scales.data(), x.data(), y_int8.data());
    do_not_optimize(y_int8.data());
  });
  const double packed_us = time_kernel([&]() {
    matvec_ternary_2bit_neon(kRows, kCols, data.w_packed_2bit.data(), data.row_scales.data(), x.data(),
                             y_packed.data());
    do_not_optimize(y_packed.data());
  });
  const float int8_error = max_abs_error(y_int8, y_oracle);
  const float packed_error = max_abs_error(y_packed, y_oracle);
  MetalResult gpu = run_metal(data, x, y_oracle);
  if (!io_out.empty()) write_io(io_out, data, x, y_oracle);
  if (!outputs_out.empty()) write_outputs(outputs_out, y_int8, y_packed, gpu.y, gpu.executed);

  const bool int8_match = static_cast<double>(int8_error) <= kOracleTolerance;
  const bool packed_match = static_cast<double>(packed_error) <= kOracleTolerance;
  const bool gpu_match = !gpu.executed || static_cast<double>(gpu.max_abs) <= kOracleTolerance;

  std::cout << std::boolalpha << std::setprecision(9);
  std::cout << "{\n";
  std::cout << "  \"schema\": \"t81.packed-ternary-device-probe.native.v1\",\n";
  std::cout << "  \"cpu\": {\n";
  std::cout << "    \"neon\": " << kNeon << ",\n";
  std::cout << "    \"int8_neon_median_us\": " << int8_us << ",\n";
  std::cout << "    \"int8_neon_gflops\": " << gflops_from_us(int8_us) << ",\n";
  std::cout << "    \"int8_matches_cpu_oracle\": " << int8_match << ",\n";
  std::cout << "    \"int8_max_abs_error\": " << int8_error << ",\n";
  std::cout << "    \"packed_2bit_neon_median_us\": " << packed_us << ",\n";
  std::cout << "    \"packed_2bit_neon_gflops\": " << gflops_from_us(packed_us) << ",\n";
  std::cout << "    \"packed_matches_cpu_oracle\": " << packed_match << ",\n";
  std::cout << "    \"packed_max_abs_error\": " << packed_error << ",\n";
  std::cout << "    \"measurement\": \"in-process kernel median\"\n";
  std::cout << "  },\n";
  std::cout << "  \"gpu\": {\n";
  std::cout << "    \"backend\": \"metal\",\n";
  std::cout << "    \"available\": " << gpu.available << ",\n";
  std::cout << "    \"executed\": " << gpu.executed << ",\n";
  std::cout << "    \"matches_cpu_oracle\": " << (gpu.executed ? gpu_match : false) << ",\n";
  std::cout << "    \"max_abs_error\": " << (gpu.executed ? gpu.max_abs : 0.0f) << ",\n";
  std::cout << "    \"dispatch_wait_median_us\": " << gpu.median_us << ",\n";
  std::cout << "    \"dispatch_wait_gflops\": " << gflops_from_us(gpu.median_us) << ",\n";
  std::cout << "    \"measurement\": \"command buffer commit plus waitUntilCompleted\",\n";
  std::cout << "    \"detail\": \"" << gpu.detail << "\"\n";
  std::cout << "  }\n";
  std::cout << "}\n";
  if (gpu.available && !gpu.executed) return 1;
  return (int8_match && packed_match && gpu_match) ? 0 : 1;
}
