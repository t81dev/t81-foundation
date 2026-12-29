#pragma once

#include <string>

#include "t81/types/T81BigInt.hpp"

namespace t81::core::internal {

// Canonical balanced-ternary rendering of a T81BigInt ('-', '0', '+', most
// significant trit first). The frozen T81BigInt::str() renders negative values
// as a '-' sign followed by the magnitude; this renderer negates each trit
// instead, so -2 renders as "-+".
[[nodiscard]] inline std::string canonical_bigint_str(const t81::v1::T81BigInt& value) {
  if (!value.is_negative()) return value.str();
  std::string digits = value.abs().str();
  for (char& digit : digits) {
    if (digit == '+') {
      digit = '-';
    } else if (digit == '-') {
      digit = '+';
    }
  }
  return digits;
}

}  // namespace t81::core::internal
