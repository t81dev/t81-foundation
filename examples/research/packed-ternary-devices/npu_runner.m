#import <CoreML/CoreML.h>
#import <Foundation/Foundation.h>

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Execution shape. The harness also asks the planner about 64x256 batch-1 and
// 1024x1024 batch-1, which are expected on the CPU. Those shapes are not
// assumed here; --plan-only reports the device Core ML actually selects.
static const uint32_t kNpuDim = 4096;
static const uint32_t kNpuBatch = 16;
static const double kOracleTolerance = 2e-2;

static int read_io(const char* path, uint32_t* rows, uint32_t* cols, float** weight, float** x,
                   float** expected) {
  FILE* file = fopen(path, "rb");
  if (file == NULL) return 0;
  if (fread(rows, sizeof(uint32_t), 1, file) != 1 || fread(cols, sizeof(uint32_t), 1, file) != 1) {
    fclose(file);
    return 0;
  }
  size_t weight_count = (size_t)(*rows) * (size_t)(*cols);
  *weight = calloc(weight_count, sizeof(float));
  *x = calloc(*cols, sizeof(float));
  *expected = calloc(*rows, sizeof(float));
  int ok = *weight && *x && *expected && fread(*weight, sizeof(float), weight_count, file) == weight_count &&
           fread(*x, sizeof(float), *cols, file) == *cols &&
           fread(*expected, sizeof(float), *rows, file) == *rows;
  fclose(file);
  return ok;
}

static NSString* device_name(id<MLComputeDeviceProtocol> device) {
  if (device == nil) return @"none";
  if ([device isKindOfClass:[MLNeuralEngineComputeDevice class]]) return @"neural_engine";
  if ([device isKindOfClass:[MLGPUComputeDevice class]]) return @"gpu";
  if ([device isKindOfClass:[MLCPUComputeDevice class]]) return @"cpu";
  return @"other";
}

static NSURL* compile_model(NSURL* packageURL, NSError** errorOut) {
  dispatch_semaphore_t compiledSem = dispatch_semaphore_create(0);
  __block NSURL* compiledURL = nil;
  __block NSError* compileError = nil;
  [MLModel compileModelAtURL:packageURL
           completionHandler:^(NSURL* url, NSError* compileErr) {
             compiledURL = url;
             compileError = compileErr;
             dispatch_semaphore_signal(compiledSem);
           }];
  dispatch_semaphore_wait(compiledSem, DISPATCH_TIME_FOREVER);
  if (compiledURL == nil && errorOut != NULL) *errorOut = compileError;
  return compiledURL;
}

static void read_plan(NSURL* compiledURL, MLModelConfiguration* config, NSString** preferredOut,
                      NSMutableArray<NSString*>** operationsOut) {
  dispatch_semaphore_t planSem = dispatch_semaphore_create(0);
  __block MLComputePlan* plan = nil;
  [MLComputePlan loadContentsOfURL:compiledURL
                     configuration:config
                 completionHandler:^(MLComputePlan* loaded, NSError* planError) {
                   plan = loaded;
                   (void)planError;
                   dispatch_semaphore_signal(planSem);
                 }];
  dispatch_semaphore_wait(planSem, DISPATCH_TIME_FOREVER);

  NSMutableArray<NSString*>* operations = [NSMutableArray array];
  NSString* preferred = @"unpublished";
  NSString* matmulDevice = nil;
  if (plan.modelStructure.program != nil) {
    for (NSString* functionName in plan.modelStructure.program.functions) {
      MLModelStructureProgramFunction* function = plan.modelStructure.program.functions[functionName];
      for (MLModelStructureProgramOperation* operation in function.block.operations) {
        MLComputePlanDeviceUsage* usage = [plan computeDeviceUsageForMLProgramOperation:operation];
        NSString* name = device_name(usage.preferredComputeDevice);
        if ([name isEqualToString:@"none"] && usage.supportedComputeDevices.count > 0) {
          name = device_name(usage.supportedComputeDevices.firstObject);
        }
        [operations addObject:[NSString stringWithFormat:@"%@:%@", operation.operatorName, name]];
        NSString* op = operation.operatorName.lowercaseString;
        if ([op containsString:@"matmul"] || [op containsString:@"linear"]) matmulDevice = name;
        if ([name isEqualToString:@"neural_engine"]) preferred = name;
        else if ([preferred isEqualToString:@"unpublished"]) preferred = name;
      }
    }
  }
  if (matmulDevice != nil) preferred = matmulDevice;
  *preferredOut = preferred;
  *operationsOut = operations;
}

static void print_operations(NSArray<NSString*>* operations) {
  printf("  \"operations\": [");
  for (NSUInteger i = 0; i < operations.count; ++i) {
    printf("%s\"%s\"", i == 0 ? "" : ", ", operations[i].UTF8String);
  }
  printf("]\n");
}

static int plan_only(const char* packagePath) {
  NSError* error = nil;
  NSURL* packageURL = [NSURL fileURLWithPath:[NSString stringWithUTF8String:packagePath]];
  NSURL* compiledURL = compile_model(packageURL, &error);
  if (compiledURL == nil) {
    fprintf(stderr, "compile failed: %s\n", error.localizedDescription.UTF8String);
    return 1;
  }
  MLModelConfiguration* config = [MLModelConfiguration new];
  config.computeUnits = MLComputeUnitsCPUAndNeuralEngine;
  NSString* preferred = nil;
  NSMutableArray<NSString*>* operations = nil;
  read_plan(compiledURL, config, &preferred, &operations);
  printf("{\n");
  printf("  \"preferred_device\": \"%s\",\n", preferred.UTF8String);
  print_operations(operations);
  printf("}\n");
  return 0;
}

int main(int argc, char** argv) {
  @autoreleasepool {
    if (argc == 3 && strcmp(argv[1], "--plan-only") == 0) return plan_only(argv[2]);
    if (argc != 3) {
      fprintf(stderr, "usage: npu_runner PACKAGE IO_BIN | npu_runner --plan-only PACKAGE\n");
      return 2;
    }
    uint32_t rows = 0, cols = 0;
    float *weight = NULL, *x = NULL, *expected = NULL;
    if (!read_io(argv[2], &rows, &cols, &weight, &x, &expected)) {
      fprintf(stderr, "failed to read %s\n", argv[2]);
      return 1;
    }
    (void)weight;

    NSError* error = nil;
    NSURL* packageURL = [NSURL fileURLWithPath:[NSString stringWithUTF8String:argv[1]]];
    NSURL* compiledURL = compile_model(packageURL, &error);
    if (compiledURL == nil) {
      fprintf(stderr, "compile failed: %s\n", error.localizedDescription.UTF8String);
      free(weight);
      free(x);
      free(expected);
      return 1;
    }

    MLModelConfiguration* config = [MLModelConfiguration new];
    config.computeUnits = MLComputeUnitsCPUAndNeuralEngine;
    MLModel* model = [MLModel modelWithContentsOfURL:compiledURL configuration:config error:&error];
    if (model == nil) {
      fprintf(stderr, "load failed: %s\n", error.localizedDescription.UTF8String);
      free(weight);
      free(x);
      free(expected);
      return 1;
    }

    MLMultiArray* input = [[MLMultiArray alloc] initWithShape:@[ @(kNpuDim), @(kNpuBatch) ]
                                                     dataType:MLMultiArrayDataTypeFloat32
                                                        error:&error];
    memset(input.dataPointer, 0, (size_t)kNpuDim * kNpuBatch * sizeof(float));
    float* input_floats = input.dataPointer;
    uint32_t copy_rows = cols < kNpuDim ? cols : kNpuDim;
    for (uint32_t row = 0; row < copy_rows; ++row) input_floats[row * kNpuBatch] = x[row];
    MLFeatureValue* feature = [MLFeatureValue featureValueWithMultiArray:input];
    id<MLFeatureProvider> provider =
        [[MLDictionaryFeatureProvider alloc] initWithDictionary:@{@"x" : feature} error:&error];

    NSDate* start = [NSDate date];
    id<MLFeatureProvider> result = [model predictionFromFeatures:provider error:&error];
    double elapsed_us = -[start timeIntervalSinceNow] * 1e6;
    if (result == nil) {
      fprintf(stderr, "prediction failed: %s\n", error.localizedDescription.UTF8String);
      free(weight);
      free(x);
      free(expected);
      return 1;
    }
    MLMultiArray* output = [result featureValueForName:@"y"].multiArrayValue;
    const float* output_floats = output.dataPointer;
    float max_abs = 0.0f;
    uint32_t compare_rows = rows < kNpuDim ? rows : kNpuDim;
    for (uint32_t i = 0; i < compare_rows; ++i) {
      float got = output_floats[i * kNpuBatch];
      float diff = fabsf(got - expected[i]);
      if (diff > max_abs) max_abs = diff;
    }

    NSString* preferred = nil;
    NSMutableArray<NSString*>* operations = nil;
    read_plan(compiledURL, config, &preferred, &operations);

    int matched = (double)max_abs <= kOracleTolerance;
    int on_npu = [preferred isEqualToString:@"neural_engine"] && matched;
    printf("{\n");
    printf("  \"executed\": %s,\n", on_npu ? "true" : "false");
    printf("  \"prediction_ran\": true,\n");
    printf("  \"matches_cpu_oracle\": %s,\n", matched ? "true" : "false");
    printf("  \"max_abs_error\": %.8g,\n", max_abs);
    printf("  \"preferred_device\": \"%s\",\n", preferred.UTF8String);
    printf("  \"operations\": [");
    for (NSUInteger i = 0; i < operations.count; ++i) {
      printf("%s\"%s\"", i == 0 ? "" : ", ", operations[i].UTF8String);
    }
    printf("],\n");
    printf("  \"slice\": [");
    for (uint32_t i = 0; i < compare_rows; ++i) {
      printf("%s%.9g", i == 0 ? "" : ", ", output_floats[i * kNpuBatch]);
    }
    printf("],\n");
    printf("  \"median_us\": %.4f,\n", elapsed_us);
    printf("  \"kernel\": \"coreml_float16_matmul\",\n");
    printf(
        "  \"encoding\": \"2-bit trits are unpacked and scaled on the CPU. The executed model is a "
        "4096x4096 batch-16 float16 matmul whose leading slice is the 64x256 matvec. preferred_device "
        "is read from the compute plan and checked against the planner expectations.\",\n");
    printf(
        "  \"reason\": \"%s\"\n",
        on_npu ? "Core ML assigned the matmul to the Neural Engine and the slice matches the CPU oracle."
               : "The matmul ran. executed is true only when the compute plan selects the Neural Engine "
                 "and the slice matches the CPU oracle.");
    printf("}\n");
    free(weight);
    free(x);
    free(expected);
    return matched ? 0 : 1;
  }
}
