// Ternary substrate conformance kit: C++ surface runner.
//
// Reads the TSV view of corpus.v1.json (produced by `oracle.py --tsv-out`) and
// checks T81's production arithmetic surfaces against every vector they bind:
//
//   scalar    t81::ternary::add / normalize           add, sub (as a + flip(b)), normalize
//   bigint    t81::v1::T81BigInt via decimal strings   neg, abs, sign, add, sub, mul, cmp
//   fixed     t81::T81Int<3|9|27>                      add_fixed, mul_fixed
//   packed    t81::ComputeTritVector                   pack, unpack
//
// div_trunc / mod_trunc are the TISC DIV/MOD opcode surface; they are not bound
// here because T81BigInt::div_mod is Euclidean by design and the VM composes
// truncation on top of it.
//
// T81BigInt::str() is reported separately: its output is compared with the
// canonical balanced-ternary string. Mismatches for negative values are a known,
// recorded discrepancy and do not fail the run; a mismatch for a non-negative
// value does. The staged canonical_bigint_str() renderer must match for every
// value.

#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "core/canonical_bigint_str.hpp"
#include "t81/packed_trit_vector.hpp"
#include "t81/ternary/arith.hpp"
#include "t81/types/T81BigInt.hpp"
#include "t81/types/T81Int.hpp"

namespace {

using t81::Trit;
using t81::v1::T81BigInt;

struct Row {
  std::string id, op, a, b, width, a_dec, b_dec, kind, expect, expect_dec;
};

std::string field(const std::string& s) { return s == "." ? std::string() : s; }

std::vector<Trit> parse_trits(const std::string& msb_first) {
  std::vector<Trit> out;
  for (auto it = msb_first.rbegin(); it != msb_first.rend(); ++it)
    out.push_back(*it == '+' ? Trit::Pos : *it == '-' ? Trit::Neg : Trit::Zero);
  if (out.empty()) out.push_back(Trit::Zero);
  return out;
}

std::string render_trits(const std::vector<Trit>& lsb_first) {
  std::string s;
  for (auto it = lsb_first.rbegin(); it != lsb_first.rend(); ++it)
    s.push_back(*it == Trit::Pos ? '+' : *it == Trit::Neg ? '-' : '0');
  return s.empty() ? "0" : s;
}

std::string trit_char(int v) { return v > 0 ? "+" : v < 0 ? "-" : "0"; }

std::vector<uint8_t> from_hex(const std::string& h) {
  std::vector<uint8_t> out;
  for (std::size_t i = 0; i + 1 < h.size(); i += 2)
    out.push_back(static_cast<uint8_t>(std::stoi(h.substr(i, 2), nullptr, 16)));
  return out;
}

std::string to_hex(const std::vector<uint8_t>& bytes) {
  static const char* digits = "0123456789abcdef";
  std::string s;
  for (uint8_t b : bytes) {
    s.push_back(digits[b >> 4]);
    s.push_back(digits[b & 0xF]);
  }
  return s;
}

struct Tally {
  std::map<std::string, std::pair<int, int>> by_surface;  // passed, failed
  int failures_shown = 0;

  void record(const std::string& surface, const Row& r, bool ok, const std::string& got) {
    auto& t = by_surface[surface];
    (ok ? t.first : t.second)++;
    if (!ok && failures_shown++ < 20)
      std::cerr << "FAIL [" << surface << "] " << r.id << ": expect " << r.kind << " " << r.expect
                << " got " << got << "\n";
  }
};

template <std::size_t N>
std::string run_fixed(const Row& r) {
  const t81::T81Int<N> a(static_cast<std::int64_t>(std::stoll(r.a_dec)));
  const t81::T81Int<N> b(static_cast<std::int64_t>(std::stoll(r.b_dec)));
  try {
    const auto res = r.op == "add_fixed" ? a + b : a * b;
    return "value:" + std::to_string(res.to_int64());
  } catch (const std::overflow_error&) {
    return "fault:OVERFLOW";
  }
}

std::string expected_fixed(const Row& r) {
  return r.kind == "fault" ? "fault:" + r.expect : "value:" + r.expect_dec;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 2) {
    std::cerr << "usage: " << argv[0] << " <corpus.v1.tsv>\n";
    return 2;
  }
  std::ifstream in(argv[1]);
  if (!in) {
    std::cerr << "cannot open " << argv[1] << "\n";
    return 2;
  }

  Tally tally;
  int str_negative_mismatch = 0;
  int str_checked = 0;
  std::string line;
  std::getline(in, line);  // header
  while (std::getline(in, line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line.empty()) continue;
    std::istringstream ss(line);
    Row r;
    for (std::string* f : {&r.id, &r.op, &r.a, &r.b, &r.width, &r.a_dec, &r.b_dec, &r.kind,
                           &r.expect, &r.expect_dec})
      std::getline(ss, *f, '\t');

    if (r.op == "add" || r.op == "sub" || r.op == "normalize") {
      std::vector<Trit> a = parse_trits(r.a);
      std::vector<Trit> res;
      if (r.op == "normalize") {
        res = a;
        t81::ternary::normalize(res);
      } else {
        std::vector<Trit> b = parse_trits(r.b);
        if (r.op == "sub")
          for (Trit& t : b) t = t == Trit::Pos ? Trit::Neg : t == Trit::Neg ? Trit::Pos : t;
        res = t81::ternary::add(a, b);
      }
      const std::string got = render_trits(res);
      tally.record("scalar", r, got == r.expect, got);
    }

    if (r.op == "neg" || r.op == "abs" || r.op == "sign" || r.op == "add" || r.op == "sub" ||
        r.op == "mul" || r.op == "cmp") {
      const T81BigInt a = T81BigInt::from_decimal_string(r.a_dec);
      std::string got;
      if (r.op == "sign") {
        got = trit_char(a.is_zero() ? 0 : a.is_negative() ? -1 : 1);
      } else if (r.op == "cmp") {
        const T81BigInt b = T81BigInt::from_decimal_string(r.b_dec);
        got = trit_char(a < b ? -1 : a == b ? 0 : 1);
      } else {
        T81BigInt res;
        if (r.op == "neg") res = -a;
        if (r.op == "abs") res = a.abs();
        if (r.op == "add") res = a + T81BigInt::from_decimal_string(r.b_dec);
        if (r.op == "sub") res = a - T81BigInt::from_decimal_string(r.b_dec);
        if (r.op == "mul") res = a * T81BigInt::from_decimal_string(r.b_dec);
        got = res.to_decimal_string();
        const bool ok = got == r.expect_dec;
        tally.record("bigint", r, ok, got);
        if (ok) {
          ++str_checked;
          const std::string canonical = t81::core::internal::canonical_bigint_str(res);
          tally.record("bigint_canonical_str", r, canonical == r.expect, canonical);
          if (res.str() != r.expect) {
            if (res.is_negative()) {
              ++str_negative_mismatch;
            } else {
              tally.record("bigint_str_nonnegative", r, false, res.str());
            }
          }
        }
        continue;
      }
      tally.record("bigint", r, got == r.expect, got);
    }

    if (r.op == "add_fixed" || r.op == "mul_fixed") {
      std::string got;
      if (r.width == "3")
        got = run_fixed<3>(r);
      else if (r.width == "9")
        got = run_fixed<9>(r);
      else if (r.width == "27")
        got = run_fixed<27>(r);
      else
        got = "unsupported width " + r.width;
      tally.record("fixed", r, got == expected_fixed(r), got);
    }

    if (r.op == "pack") {
      std::vector<int8_t> trits;
      for (char c : field(r.a))
        trits.push_back(static_cast<int8_t>(c == '+' ? 1 : c == '-' ? -1 : 0));
      auto res = t81::ComputeTritVector::from_trits(trits);
      const std::string got = res.is_err() ? "error" : to_hex(res.value().data());
      tally.record("packed", r, got == field(r.expect), got);
    }

    if (r.op == "unpack") {
      auto res = t81::ComputeTritVector::from_packed(from_hex(field(r.a)), std::stoul(r.width));
      std::string got;
      if (res.is_err()) {
        got = "fault";
      } else {
        auto trits = res.value().to_trits();
        if (trits.is_err()) {
          got = "fault";
        } else {
          got.clear();
          for (int8_t t : trits.value()) got += trit_char(t);
        }
      }
      const bool ok = r.kind == "fault" ? got == "fault" : got == field(r.expect);
      tally.record("packed", r, ok, got);
    }
  }

  int failed = 0;
  std::cout << "substrate kit C++ surfaces:\n";
  for (const auto& [surface, t] : tally.by_surface) {
    std::cout << "  " << surface << ": " << t.first << " passed, " << t.second << " failed\n";
    failed += t.second;
  }
  std::cout << "  bigint_str (known discrepancy, negative values): " << str_negative_mismatch
            << " of " << str_checked << " results not canonical balanced ternary\n";
  if (tally.by_surface.empty()) {
    std::cerr << "no corpus vectors were checked\n";
    return 1;
  }
  return failed == 0 ? 0 : 1;
}
