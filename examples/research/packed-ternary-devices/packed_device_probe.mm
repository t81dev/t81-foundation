// Local probe: same 2-bit packed matvec on CPU and Metal, NPU not executed.
// This does not replace the frozen Xeon AVX2 report.

#include "matvec_experiment.hpp"

#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <random>
#include <string>
#include <vector>

#import <Foundation/Foundation.h>
#import <Metal/Metal.h>

using t81::research::matvec::MatrixData;
using t81::research::matvec::do_not_optimize;
using t81::research::matvec::matvec_int8_neon;
using t81::research::matvec::matvec_ternary_2bit_neon;
using t81::research::matvec::matvec_ternary_2bit_onthefly;

namespace {

constexpr int kRows = 64;
constexpr int kCols = 256;
constexpr int kReps = 30;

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

struct MetalResult {
  bool available = false;
  bool matched = false;
  double median_us = 0.0;
  std::string detail;
};

MetalResult run_metal(const MatrixData& data, const std::vector<float>& x,
                      const std::vector<float>& y_cpu) {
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
  id<MTLBuffer> y_buf = [device newBufferWithLength:kRows * sizeof(float)
                                            options:MTLResourceStorageModeShared];
  uint32_t cols = kCols;
  id<MTLBuffer> cols_buf = [device newBufferWithBytes:&cols length:sizeof(cols)
                                              options:MTLResourceStorageModeShared];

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
    [encoder dispatchThreads:MTLSizeMake(kRows, 1, 1)
        threadsPerThreadgroup:MTLSizeMake(std::min(kRows, 32), 1, 1)];
    [encoder endEncoding];
    auto t0 = std::chrono::steady_clock::now();
    [command commit];
    [command waitUntilCompleted];
    auto t1 = std::chrono::steady_clock::now();
    samples.push_back(std::chrono::duration<double, std::micro>(t1 - t0).count());
  }

  const float* y_gpu = static_cast<const float*>(y_buf.contents);
  float max_abs = 0.0f;
  for (int i = 0; i < kRows; ++i) {
    max_abs = std::max(max_abs, std::abs(y_gpu[i] - y_cpu[i]));
  }
  result.matched = max_abs <= 1e-4f;
  result.median_us = median_us(samples);
  result.detail = result.matched ? "matches cpu on-the-fly oracle" : "mismatch against cpu on-the-fly";
  return result;
}

}  // namespace

void write_io(const std::string& path, const MatrixData& data, const std::vector<float>& x,
              const std::vector<float>& y) {
  std::ofstream out(path, std::ios::binary);
  const uint32_t m = kRows;
  const uint32_t k = kCols;
  out.write(reinterpret_cast<const char*>(&m), sizeof(m));
  out.write(reinterpret_cast<const char*>(&k), sizeof(k));
  std::vector<float> weight(static_cast<size_t>(kRows) * kCols);
  for (int i = 0; i < kRows; ++i) {
    for (int j = 0; j < kCols; ++j) {
      weight[static_cast<size_t>(i) * kCols + j] =
          static_cast<float>(data.logical_trits[static_cast<size_t>(i) * kCols + j]) * data.row_scales[i];
    }
  }
  out.write(reinterpret_cast<const char*>(weight.data()), weight.size() * sizeof(float));
  out.write(reinterpret_cast<const char*>(x.data()), x.size() * sizeof(float));
  out.write(reinterpret_cast<const char*>(y.data()), y.size() * sizeof(float));
}

int main(int argc, char** argv) {
  std::string io_path;
  for (int i = 1; i < argc; ++i) {
    if (std::string(argv[i]) == "--io-out" && i + 1 < argc) io_path = argv[++i];
  }

  std::mt19937 rng(12345);
  std::vector<int8_t> trits(static_cast<size_t>(kRows) * kCols);
  std::uniform_int_distribution<int> trit_dist(-1, 1);
  for (int8_t& trit : trits) trit = static_cast<int8_t>(trit_dist(rng));
  std::vector<float> scales(kRows);
  for (int i = 0; i < kRows; ++i) scales[i] = 0.05f + static_cast<float>(i % 10) * 0.01f;
  MatrixData data = MatrixData::create(kRows, kCols, trits, &scales);

  std::vector<float> x(kCols);
  std::uniform_real_distribution<float> x_dist(-1.0f, 1.0f);
  for (float& value : x) value = x_dist(rng);

  std::vector<float> y_oracle(kRows), y_int8(kRows), y_packed(kRows);
  matvec_ternary_2bit_onthefly(kRows, kCols, data.w_packed_2bit.data(), data.row_scales.data(),
                               x.data(), y_oracle.data());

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

  float packed_max_abs = 0.0f;
  for (int i = 0; i < kRows; ++i) {
    packed_max_abs = std::max(packed_max_abs, std::abs(y_packed[i] - y_oracle[i]));
  }
  MetalResult gpu = run_metal(data, x, y_oracle);
  if (!io_path.empty()) write_io(io_path, data, x, y_oracle);

  std::cout << std::fixed;
  std::cout << "{\n";
  std::cout << "  \"schema\": \"t81.packed-ternary-device-probe.v1\",\n";
  std::cout << "  \"shape\": {\"m\": " << kRows << ", \"k\": " << kCols << "},\n";
  std::cout << "  \"repetitions\": " << kReps << ",\n";
  std::cout << "  \"claim_boundary\": \"Cache-resident local probe. Does not replace the frozen Xeon AVX2 result of 17.15 versus 12.91 GFLOP/s.\",\n";
  std::cout << "  \"cpu\": {\n";
  std::cout << "    \"int8_neon_median_us\": " << int8_us << ",\n";
  std::cout << "    \"int8_neon_gflops\": " << gflops_from_us(int8_us) << ",\n";
  std::cout << "    \"packed_2bit_neon_median_us\": " << packed_us << ",\n";
  std::cout << "    \"packed_2bit_neon_gflops\": " << gflops_from_us(packed_us) << ",\n";
  std::cout << "    \"packed_matches_onthefly\": " << (packed_max_abs <= 1e-4f ? "true" : "false") << ",\n";
  std::cout << "    \"measurement\": \"in-process kernel median\"\n";
  std::cout << "  },\n";
  std::cout << "  \"gpu\": {\n";
  std::cout << "    \"backend\": \"metal\",\n";
  std::cout << "    \"available\": " << (gpu.available ? "true" : "false") << ",\n";
  std::cout << "    \"executed\": " << (gpu.available ? "true" : "false") << ",\n";
  std::cout << "    \"matches_cpu_onthefly\": " << (gpu.matched ? "true" : "false") << ",\n";
  std::cout << "    \"dispatch_wait_median_us\": " << gpu.median_us << ",\n";
  std::cout << "    \"dispatch_wait_gflops\": " << gflops_from_us(gpu.median_us) << ",\n";
  std::cout << "    \"measurement\": \"command buffer commit plus waitUntilCompleted\",\n";
  std::cout << "    \"detail\": \"" << gpu.detail << "\"\n";
  std::cout << "  },\n";
  std::cout << "  \"npu\": {\n";
  std::cout << "    \"executed\": false,\n";
  std::cout << "    \"kernel\": null,\n";
  std::cout << "    \"reason\": \"No T81 NPU kernel implements this 2-bit encoding. Device presence is reported by the runner and is not a measurement.\"\n";
  std::cout << "  }\n";
  std::cout << "}\n";
  return (packed_max_abs <= 1e-4f && (!gpu.available || gpu.matched)) ? 0 : 1;
}
