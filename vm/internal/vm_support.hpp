#pragma once

#include <memory>
#include <string>
#include <string_view>

#include "t81/axion/engine.hpp"
#include "t81/axion/policy_engine.hpp"
#include "t81/fraction.hpp"
#include "t81/tensor.hpp"

namespace t81::vm::internal {

bool hash_matches_policy_entry(std::string_view expected, std::string_view actual_checksum);

bool is_exact_ternary_tensor(const t81::T729DynamicTensor& tensor);

std::unique_ptr<t81::axion::Engine> make_deny_with_reason_engine(std::string reason);

t81::T81Fraction fraction_from_double(double x);

}  // namespace t81::vm::internal
