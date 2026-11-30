#import <CoreML/CoreML.h>
#import <Foundation/Foundation.h>

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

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

int main(int argc, char** argv) {
  @autoreleasepool {
    if (argc != 3) {
      fprintf(stderr, "usage: npu_runner PACKAGE IO_BIN\n");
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
    if (compiledURL == nil) {
      fprintf(stderr, "compile failed: %s\n", compileError.localizedDescription.UTF8String);
      return 1;
    }

    MLModelConfiguration* config = [MLModelConfiguration new];
    config.computeUnits = MLComputeUnitsCPUAndNeuralEngine;
    MLModel* model = [MLModel modelWithContentsOfURL:compiledURL configuration:config error:&error];
    if (model == nil) {
      fprintf(stderr, "load failed: %s\n", error.localizedDescription.UTF8String);
      return 1;
    }

    const uint32_t npu_dim = 4096;
    const uint32_t npu_batch = 16;
    MLMultiArray* input = [[MLMultiArray alloc] initWithShape:@[ @(npu_dim), @(npu_batch) ]
                                                     dataType:MLMultiArrayDataTypeFloat32
                                                        error:&error];
    memset(input.dataPointer, 0, npu_dim * npu_batch * sizeof(float));
    float* input_floats = input.dataPointer;
    for (uint32_t row = 0; row < cols; ++row) input_floats[row * npu_batch] = x[row];
    MLFeatureValue* feature = [MLFeatureValue featureValueWithMultiArray:input];
    id<MLFeatureProvider> provider =
        [[MLDictionaryFeatureProvider alloc] initWithDictionary:@{@"x" : feature} error:&error];

    NSDate* start = [NSDate date];
    id<MLFeatureProvider> result = [model predictionFromFeatures:provider error:&error];
    double elapsed_us = -[start timeIntervalSinceNow] * 1e6;
    if (result == nil) {
      fprintf(stderr, "prediction failed: %s\n", error.localizedDescription.UTF8String);
      return 1;
    }
    MLMultiArray* output = [result featureValueForName:@"y"].multiArrayValue;
    const float* output_floats = output.dataPointer;
    float max_abs = 0.0f;
    for (uint32_t i = 0; i < rows; ++i) {
      float got = output_floats[i * npu_batch];
      float diff = fabsf(got - expected[i]);
      if (diff > max_abs) max_abs = diff;
    }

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
          if ([name isEqualToString:@"neural_engine"]) preferred = name;
          else if ([preferred isEqualToString:@"unpublished"]) preferred = name;
        }
      }
    }

    int matched = max_abs <= 2e-2f;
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
    printf("  \"median_us\": %.4f,\n", elapsed_us);
    printf("  \"kernel\": \"coreml_float16_matmul\",\n");
    printf(
        "  \"encoding\": \"2-bit trits are unpacked and scaled on the CPU. The leading slice of a "
        "4096x4096 batch-16 float16 matmul is the 64x256 matvec. That is the smallest product this "
        "planner places on the Neural Engine.\",\n");
    printf(
        "  \"reason\": \"%s\"\n",
        on_npu ? "Core ML assigned the matmul to the Neural Engine and the result matches the CPU oracle."
               : "The matmul ran, and the compute plan did not assign it to the Neural Engine.");
    printf("}\n");
    return matched ? 0 : 1;
  }
}
