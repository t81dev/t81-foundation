#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <random>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#include "exact_oracle_adapter.hpp"
#include "tier1_markov_harness.hpp"
#include "tier2_work_harness.hpp"

namespace scg08 {
namespace {

constexpr uint64_t kSeed = Tier1MarkovHarness::DEFAULT_SEED;  // 0x5C608001ULL
constexpr size_t kOptionAContiguousSteps = 10'000'000ULL;
constexpr size_t kRandomPairsPerBand = 250;
constexpr size_t kAuthorizedCampaignCeiling = 6000;

void enforce_condition(bool ok, const char* msg) {
  if (!ok) {
    std::cerr << "INVALID EXPERIMENT (CORRECTNESS DEFECT: ORACLE MISMATCH): " << msg << "\n";
    std::exit(1);
  }
}

ExactBigIntOracle oracle_from_u64(uint64_t v) {
  if (v == 0) return ExactBigIntOracle(0);
  ExactBigIntOracle res;
  res.negative = false;
  while (v > 0) {
    res.limbs.push_back(static_cast<uint32_t>(v % ExactBigIntOracle::BASE));
    v /= ExactBigIntOracle::BASE;
  }
  return res;
}

// Exact uniform draw on [-2^(B-1), 2^(B-1) - 1] using raw ISO C++ mt19937_64 words (zero bias).
ExactBigIntOracle sample_signed_b_uniform(std::mt19937_64& rng, size_t bit_width) {
  const size_t words = bit_width / 64;
  const ExactBigIntOracle two64 = ExactBigIntOracle::from_power_of_two(64);
  ExactBigIntOracle u(0);
  for (size_t i = 0; i < words; ++i) {
    const uint64_t w = rng();
    u = ExactBigIntOracle::add(ExactBigIntOracle::mul(u, two64), oracle_from_u64(w));
  }
  const ExactBigIntOracle half = ExactBigIntOracle::from_power_of_two(bit_width - 1);
  return ExactBigIntOracle::sub(u, half);
}

struct BandCampaignSummary {
  size_t bit_width{0};
  size_t operand_trits{0};
  size_t add_trits_min{0};
  size_t mul_trits_min{0};
  size_t binary_limbs{0};
  size_t ternary_limbs_op{0};
  size_t ternary_limbs_add{0};
  size_t ternary_limbs_mul{0};
  size_t pairs_evaluated{0};

  OperationAccounting sum_add_ternary{};
  OperationAccounting sum_mul_ternary{};
  OperationAccounting sum_add_binary{};
  OperationAccounting sum_mul_binary{};

  uint64_t min_w_add_t{std::numeric_limits<uint64_t>::max()};
  uint64_t max_w_add_t{0};
  uint64_t min_w_mul_t{std::numeric_limits<uint64_t>::max()};
  uint64_t max_w_mul_t{0};
  uint64_t min_w_add_b{std::numeric_limits<uint64_t>::max()};
  uint64_t max_w_add_b{0};
  uint64_t min_w_mul_b{std::numeric_limits<uint64_t>::max()};
  uint64_t max_w_mul_b{0};
};

void accumulate_into(OperationAccounting& dst, const OperationAccounting& src) {
  dst.op_alu_add_sub += src.op_alu_add_sub;
  dst.op_alu_mul += src.op_alu_mul;
  dst.op_table_lookup += src.op_table_lookup;
  dst.op_branch_cond += src.op_branch_cond;
  dst.op_norm_pass += src.op_norm_pass;
  dst.diagnostic_convolution_ops += src.diagnostic_convolution_ops;
  dst.diagnostic_reduction_ops += src.diagnostic_reduction_ops;
  dst.norm_alu_add_sub += src.norm_alu_add_sub;
  dst.norm_alu_mul += src.norm_alu_mul;
  dst.norm_table_lookup += src.norm_table_lookup;
  dst.norm_branch_cond += src.norm_branch_cond;
  dst.conv_limb_unpacks += src.conv_limb_unpacks;
  dst.conv_limb_repacks += src.conv_limb_repacks;
  dst.conv_tryte_decodes += src.conv_tryte_decodes;
  dst.conv_tryte_encodes += src.conv_tryte_encodes;
  dst.bytes_read += src.bytes_read;
  dst.bytes_written += src.bytes_written;
  dst.mem_loads += src.mem_loads;
  dst.mem_stores += src.mem_stores;
}

template <size_t T_In, size_t T_Add, size_t T_Mul, size_t B_In, size_t B_Add, size_t B_Mul>
BandCampaignSummary run_band_campaign(size_t bit_width) {
  const auto& spec = get_accumulator_spec(bit_width);
  BandCampaignSummary out{};
  out.bit_width = spec.bit_width;
  out.operand_trits = spec.operand_trits;
  out.add_trits_min = spec.add_trits_min;
  out.mul_trits_min = spec.mul_trits_min;
  out.binary_limbs = spec.binary_limbs;
  out.ternary_limbs_op = spec.ternary_limbs_op;
  out.ternary_limbs_add = spec.ternary_limbs_add;
  out.ternary_limbs_mul = spec.ternary_limbs_mul;

  ExactBigIntOracle half = ExactBigIntOracle::from_power_of_two(bit_width - 1);
  ExactBigIntOracle val_max = ExactBigIntOracle::sub(half, ExactBigIntOracle(1));
  ExactBigIntOracle val_min = half;
  val_min.negative = true;
  ExactBigIntOracle val_zero(0);
  ExactBigIntOracle val_one(1);
  ExactBigIntOracle val_neg_one(-1);

  std::vector<std::pair<ExactBigIntOracle, ExactBigIntOracle>> pairs = {
      {val_zero, val_zero}, {val_one, val_one}, {val_one, val_neg_one}, {val_max, val_min},
      {val_max, val_max},   {val_min, val_min}, {val_min, val_one},
  };
  std::mt19937_64 rng(kSeed ^ static_cast<uint64_t>(bit_width));
  pairs.reserve(pairs.size() + kRandomPairsPerBand);
  for (size_t i = 0; i < kRandomPairsPerBand; ++i) {
    ExactBigIntOracle oa = sample_signed_b_uniform(rng, bit_width);
    ExactBigIntOracle ob = sample_signed_b_uniform(rng, bit_width);
    pairs.emplace_back(std::move(oa), std::move(ob));
  }

  for (const auto& [oa, ob] : pairs) {
    auto ta = TernaryMultiLimb<T_In>::from_oracle(oa);
    auto tb = TernaryMultiLimb<T_In>::from_oracle(ob);
    auto ba = BinaryMultiLimb<B_In>::from_oracle(oa);
    auto bb = BinaryMultiLimb<B_In>::from_oracle(ob);

    OperationAccounting acc_t_add, acc_t_mul, acc_b_add, acc_b_mul;
    auto t_sum = ArithmeticWorkHarness::add_ternary<T_In, T_Add>(ta, tb, acc_t_add);
    auto t_prod = ArithmeticWorkHarness::mul_ternary<T_In, T_Mul>(ta, tb, acc_t_mul);
    auto b_sum = ArithmeticWorkHarness::add_binary<B_In, B_Add>(ba, bb, acc_b_add);
    auto b_prod = ArithmeticWorkHarness::mul_binary<B_In, B_Mul>(ba, bb, acc_b_mul);

    ExactBigIntOracle expected_sum = ExactBigIntOracle::add(oa, ob);
    ExactBigIntOracle expected_prod = ExactBigIntOracle::mul(oa, ob);
    const bool sum_ovf = !is_in_signed_b_domain(expected_sum, bit_width);
    const bool prod_ovf = !is_in_signed_b_domain(expected_prod, bit_width);

    OracleValidationReport rep =
        evaluate_oracle_validation_report<T_In, T_Add, T_Mul, B_In, B_Add, B_Mul>(
            bit_width, oa, ob, ta, tb, t_sum, t_prod, ba, bb, b_sum, b_prod, expected_sum,
            expected_prod, sum_ovf, prod_ovf);
    enforce_condition(rep.all_passed(), "5-dimensional ExactBigIntOracle check failed");

    accumulate_into(out.sum_add_ternary, acc_t_add);
    accumulate_into(out.sum_mul_ternary, acc_t_mul);
    accumulate_into(out.sum_add_binary, acc_b_add);
    accumulate_into(out.sum_mul_binary, acc_b_mul);

    out.min_w_add_t = std::min(out.min_w_add_t, acc_t_add.compute_w_ops());
    out.max_w_add_t = std::max(out.max_w_add_t, acc_t_add.compute_w_ops());
    out.min_w_mul_t = std::min(out.min_w_mul_t, acc_t_mul.compute_w_ops());
    out.max_w_mul_t = std::max(out.max_w_mul_t, acc_t_mul.compute_w_ops());
    out.min_w_add_b = std::min(out.min_w_add_b, acc_b_add.compute_w_ops());
    out.max_w_add_b = std::max(out.max_w_add_b, acc_b_add.compute_w_ops());
    out.min_w_mul_b = std::min(out.min_w_mul_b, acc_b_mul.compute_w_ops());
    out.max_w_mul_b = std::max(out.max_w_mul_b, acc_b_mul.compute_w_ops());
    out.pairs_evaluated++;
  }
  return out;
}

void write_counter_json(std::ostream& os, const OperationAccounting& c, int indent) {
  const std::string pad(static_cast<size_t>(indent), ' ');
  os << "{\n"
     << pad << "  \"op_alu_add_sub\": " << c.op_alu_add_sub << ",\n"
     << pad << "  \"op_alu_mul\": " << c.op_alu_mul << ",\n"
     << pad << "  \"op_table_lookup\": " << c.op_table_lookup << ",\n"
     << pad << "  \"op_branch_cond\": " << c.op_branch_cond << ",\n"
     << pad << "  \"op_norm_pass\": " << c.op_norm_pass << ",\n"
     << pad << "  \"conv_limb_unpacks\": " << c.conv_limb_unpacks << ",\n"
     << pad << "  \"conv_limb_repacks\": " << c.conv_limb_repacks << ",\n"
     << pad << "  \"conv_tryte_decodes\": " << c.conv_tryte_decodes << ",\n"
     << pad << "  \"conv_tryte_encodes\": " << c.conv_tryte_encodes << ",\n"
     << pad << "  \"bytes_read\": " << c.bytes_read << ",\n"
     << pad << "  \"bytes_written\": " << c.bytes_written << "\n"
     << pad << "}";
}

double ci95_halfwidth(double p, double n_eff) {
  if (n_eff <= 0.0 || p <= 0.0 || p >= 1.0) return 0.0;
  return 1.96 * std::sqrt((p * (1.0 - p)) / n_eff);
}

}  // namespace
}  // namespace scg08

int main(int argc, char** argv) {
  std::string out_path;
  std::string baseline_sha = "f6a90d760dd55063d6f7f1c7364afc4e77c5e3de";
  std::string auth_sha = "3220c927f986076c5a5ac526c33397dda930a201";
  std::string timestamp_utc = "2026-12-02T12:20:00Z";

  for (int i = 1; i < argc; ++i) {
    std::string_view arg(argv[i]);
    if (arg == "--out" && i + 1 < argc) {
      out_path = argv[++i];
    } else if (arg == "--baseline-sha" && i + 1 < argc) {
      baseline_sha = argv[++i];
    } else if (arg == "--auth-sha" && i + 1 < argc) {
      auth_sha = argv[++i];
    } else if (arg == "--timestamp-utc" && i + 1 < argc) {
      timestamp_utc = argv[++i];
    } else {
      std::cerr << "Usage: t81_exp_scg08_01_gate2_option_a [--out FILE] [--baseline-sha SHA] "
                   "[--auth-sha SHA] [--timestamp-utc ISO]\n";
      return 2;
    }
  }

  auto& budget = scg08::TrialBudgetEnforcer::instance();
  budget.reset_for_test(0);
  budget.set_authorized_campaign_ceiling(scg08::kAuthorizedCampaignCeiling);

  // Tier 1: Option A — 10^7 contiguous digit steps (single initial c_0 = 0, seed 0x5C608001ULL).
  const auto t1_tern =
      scg08::Tier1MarkovHarness::simulate_ternary(1, scg08::kOptionAContiguousSteps, scg08::kSeed);
  const auto t1_bin =
      scg08::Tier1MarkovHarness::simulate_binary(1, scg08::kOptionAContiguousSteps, scg08::kSeed);

  // Tier 2: 5 matched signed bands (7 boundary + 250 uniform random pairs per band = 1,285 pairs).
  std::vector<scg08::BandCampaignSummary> bands;
  bands.push_back(scg08::run_band_campaign<2, 2, 3, 1, 2, 2>(64));
  bands.push_back(scg08::run_band_campaign<3, 4, 6, 2, 3, 4>(128));
  bands.push_back(scg08::run_band_campaign<6, 7, 12, 4, 5, 8>(256));
  bands.push_back(scg08::run_band_campaign<12, 12, 24, 8, 9, 16>(512));
  bands.push_back(scg08::run_band_campaign<24, 24, 48, 16, 17, 32>(1024));

  const bool t1_gen_ok = (t1_tern.f_gen_given_0() >= 0.217 && t1_tern.f_gen_given_0() <= 0.227);
  const bool t1_trans_ok = (t1_tern.f_trans() >= 0.161 && t1_tern.f_trans() <= 0.172);
  const bool t1_occ_ok = (t1_tern.f_occ() >= 0.245 && t1_tern.f_occ() <= 0.255);
  const bool t1_cont_ok =
      (t1_tern.f_cont_given_act() >= 0.328 && t1_tern.f_cont_given_act() <= 0.338);
  const bool t1_run_ok = (t1_tern.mean_run_length() >= 1.450 && t1_tern.mean_run_length() <= 1.550);
  const bool tier1_supported = t1_gen_ok && t1_trans_ok && t1_occ_ok && t1_cont_ok && t1_run_ok;

  bool all_bands_exceed_2x_add = true;
  bool all_bands_exceed_2x_mul = true;
  bool wide_mul_within_1_10x = true;
  for (const auto& b : bands) {
    const double ratio_add = static_cast<double>(b.sum_add_ternary.compute_w_ops()) /
                             static_cast<double>(b.sum_add_binary.compute_w_ops());
    const double ratio_mul = static_cast<double>(b.sum_mul_ternary.compute_w_ops()) /
                             static_cast<double>(b.sum_mul_binary.compute_w_ops());
    if (ratio_add <= 2.0) all_bands_exceed_2x_add = false;
    if (ratio_mul <= 2.0) all_bands_exceed_2x_mul = false;
    if (b.bit_width >= 512 && ratio_mul > 1.10) wide_mul_within_1_10x = false;
  }
  const bool tier2_falsified = all_bands_exceed_2x_add && all_bands_exceed_2x_mul;

  const double m_eff = 0.8 * static_cast<double>(scg08::kOptionAContiguousSteps);
  std::ostringstream js;
  js << std::fixed << std::setprecision(8);
  js << "{\n"
     << "  \"schema_id\": \"t81.scg08.gate2-option-a.v1\",\n"
     << "  \"compatible_gate1_schema_id\": \"t81.scg08.carry-experiment.v1\",\n"
     << "  \"experiment_id\": \"EXP-SCG08-01\",\n"
     << "  \"campaign_option\": \"Option A (10^7 contiguous carry-chain steps, c_0=0)\",\n"
     << "  \"specification_version\": \"RFC-00E1-ACCEPTED / "
        "T81-SCG-08-PHASE1-PROP-001-R3-ADDENDUM-06\",\n"
     << "  \"authorization_document_id\": \"T81-SCG-08-GATE2-AUTH-20261202-01\",\n"
     << "  \"authorizing_maintainer\": \"@t81dev\",\n"
     << "  \"timestamp_utc\": \"" << timestamp_utc << "\",\n"
     << "  \"prng_seed_hex\": \"0x5c608001\",\n"
     << "  \"git_context\": {\n"
     << "    \"baseline_sha\": \"" << baseline_sha << "\",\n"
     << "    \"authorization_sha\": \"" << auth_sha << "\",\n"
     << "    \"evaluated_implementation_sha\": \"" << auth_sha << "\"\n"
     << "  },\n"
     << "  \"trial_budget\": {\n"
     << "    \"max_cumulative_trials_ceiling\": " << budget.get_max_ceiling() << ",\n"
     << "    \"actual_cumulative_trials_executed\": " << budget.get_cumulative_trials() << ",\n"
     << "    \"budget_enforced_fail_closed\": true,\n"
     << "    \"tier1_streams\": 2,\n"
     << "    \"tier1_steps_per_stream\": " << scg08::kOptionAContiguousSteps << ",\n"
     << "    \"tier2_pairs_per_band\": " << (7 + scg08::kRandomPairsPerBand) << "\n"
     << "  },\n"
     << "  \"scientific_dispositions\": {\n"
     << "    \"tier1_markov_carry_hypothesis_H02_A\": \""
     << (tier1_supported ? "SUPPORTED" : "NOT_SUPPORTED") << "\",\n"
     << "    \"tier2_software_limb_work_hypothesis_H02\": \""
     << (tier2_falsified ? "FALSIFIED_BY_PREREGISTERED_2X_STOPPING_RULE"
                         : (wide_mul_within_1_10x ? "SUPPORTED" : "NOT_SUPPORTED"))
     << "\",\n"
     << "    \"physical_hardware_H01_10A_implication\": \"NONE_SOFTWARE_EMULATION_ONLY\"\n"
     << "  },\n"
     << "  \"tier1_markov\": {\n"
     << "    \"effective_sample_size_m_eff\": " << static_cast<uint64_t>(m_eff) << ",\n"
     << "    \"ternary\": {\n"
     << "      \"total_digits\": " << t1_tern.total_digits << ",\n"
     << "      \"quiescent_to_active\": " << t1_tern.quiescent_to_active << ",\n"
     << "      \"digits_cin_zero\": " << t1_tern.digits_cin_zero << ",\n"
     << "      \"active_cout\": " << t1_tern.active_cout << ",\n"
     << "      \"active_continuations\": " << t1_tern.active_continuations << ",\n"
     << "      \"digits_cin_active\": " << t1_tern.digits_cin_active << ",\n"
     << "      \"carry_runs\": " << t1_tern.carry_runs << ",\n"
     << "      \"total_run_length\": " << t1_tern.total_run_length << ",\n"
     << "      \"f_gen_given_0\": " << t1_tern.f_gen_given_0() << ",\n"
     << "      \"f_gen_given_0_ci95_halfwidth\": "
     << scg08::ci95_halfwidth(t1_tern.f_gen_given_0(),
                              0.8 * static_cast<double>(t1_tern.digits_cin_zero))
     << ",\n"
     << "      \"f_trans\": " << t1_tern.f_trans() << ",\n"
     << "      \"f_trans_ci95_halfwidth\": " << scg08::ci95_halfwidth(t1_tern.f_trans(), m_eff)
     << ",\n"
     << "      \"f_occ\": " << t1_tern.f_occ() << ",\n"
     << "      \"f_occ_ci95_halfwidth\": " << scg08::ci95_halfwidth(t1_tern.f_occ(), m_eff) << ",\n"
     << "      \"f_occ_per_bit_of_info\": " << (t1_tern.f_occ() / std::log2(3.0)) << ",\n"
     << "      \"f_cont_given_act\": " << t1_tern.f_cont_given_act() << ",\n"
     << "      \"f_cont_given_act_ci95_halfwidth\": "
     << scg08::ci95_halfwidth(t1_tern.f_cont_given_act(),
                              0.8 * static_cast<double>(t1_tern.digits_cin_active))
     << ",\n"
     << "      \"mean_run_length\": " << t1_tern.mean_run_length() << "\n"
     << "    },\n"
     << "    \"binary\": {\n"
     << "      \"total_digits\": " << t1_bin.total_digits << ",\n"
     << "      \"quiescent_to_active\": " << t1_bin.quiescent_to_active << ",\n"
     << "      \"digits_cin_zero\": " << t1_bin.digits_cin_zero << ",\n"
     << "      \"active_cout\": " << t1_bin.active_cout << ",\n"
     << "      \"active_continuations\": " << t1_bin.active_continuations << ",\n"
     << "      \"digits_cin_active\": " << t1_bin.digits_cin_active << ",\n"
     << "      \"carry_runs\": " << t1_bin.carry_runs << ",\n"
     << "      \"total_run_length\": " << t1_bin.total_run_length << ",\n"
     << "      \"f_gen_given_0\": " << t1_bin.f_gen_given_0() << ",\n"
     << "      \"f_trans\": " << t1_bin.f_trans() << ",\n"
     << "      \"f_occ\": " << t1_bin.f_occ() << ",\n"
     << "      \"f_cont_given_act\": " << t1_bin.f_cont_given_act() << ",\n"
     << "      \"mean_run_length\": " << t1_bin.mean_run_length() << "\n"
     << "    }\n"
     << "  },\n"
     << "  \"tier2_work\": {\n"
     << "    \"evaluated_bands\": [\n";

  for (size_t i = 0; i < bands.size(); ++i) {
    const auto& b = bands[i];
    const double n = static_cast<double>(b.pairs_evaluated);
    const uint64_t w_add_t = b.sum_add_ternary.compute_w_ops();
    const uint64_t w_mul_t = b.sum_mul_ternary.compute_w_ops();
    const uint64_t w_add_b = b.sum_add_binary.compute_w_ops();
    const uint64_t w_mul_b = b.sum_mul_binary.compute_w_ops();
    const double ratio_add = static_cast<double>(w_add_t) / static_cast<double>(w_add_b);
    const double ratio_mul = static_cast<double>(w_mul_t) / static_cast<double>(w_mul_b);
    js << "      {\n"
       << "        \"bit_width\": " << b.bit_width << ",\n"
       << "        \"operand_trits\": " << b.operand_trits << ",\n"
       << "        \"add_trits_min\": " << b.add_trits_min << ",\n"
       << "        \"mul_trits_min\": " << b.mul_trits_min << ",\n"
       << "        \"binary_limbs\": " << b.binary_limbs << ",\n"
       << "        \"ternary_limbs_op\": " << b.ternary_limbs_op << ",\n"
       << "        \"ternary_limbs_add\": " << b.ternary_limbs_add << ",\n"
       << "        \"ternary_limbs_mul\": " << b.ternary_limbs_mul << ",\n"
       << "        \"pairs_evaluated\": " << b.pairs_evaluated << ",\n"
       << "        \"counters_add_ternary\": ";
    scg08::write_counter_json(js, b.sum_add_ternary, 8);
    js << ",\n        \"counters_mul_ternary\": ";
    scg08::write_counter_json(js, b.sum_mul_ternary, 8);
    js << ",\n        \"counters_add_binary\": ";
    scg08::write_counter_json(js, b.sum_add_binary, 8);
    js << ",\n        \"counters_mul_binary\": ";
    scg08::write_counter_json(js, b.sum_mul_binary, 8);
    js << ",\n        \"w_ops_add_ternary\": " << w_add_t
       << ",\n        \"w_ops_mul_ternary\": " << w_mul_t
       << ",\n        \"w_ops_add_binary\": " << w_add_b
       << ",\n        \"w_ops_mul_binary\": " << w_mul_b
       << ",\n        \"mean_w_ops_add_ternary\": " << (static_cast<double>(w_add_t) / n)
       << ",\n        \"mean_w_ops_add_binary\": " << (static_cast<double>(w_add_b) / n)
       << ",\n        \"mean_w_ops_mul_ternary\": " << (static_cast<double>(w_mul_t) / n)
       << ",\n        \"mean_w_ops_mul_binary\": " << (static_cast<double>(w_mul_b) / n)
       << ",\n        \"min_w_ops_add_ternary\": " << b.min_w_add_t
       << ",\n        \"max_w_ops_add_ternary\": " << b.max_w_add_t
       << ",\n        \"min_w_ops_mul_ternary\": " << b.min_w_mul_t
       << ",\n        \"max_w_ops_mul_ternary\": " << b.max_w_mul_t
       << ",\n        \"min_w_ops_add_binary\": " << b.min_w_add_b
       << ",\n        \"max_w_ops_add_binary\": " << b.max_w_add_b
       << ",\n        \"min_w_ops_mul_binary\": " << b.min_w_mul_b
       << ",\n        \"max_w_ops_mul_binary\": " << b.max_w_mul_b
       << ",\n        \"w_ops_per_bit_ratio_add_ternary_over_binary\": " << ratio_add
       << ",\n        \"w_ops_per_bit_ratio_mul_ternary_over_binary\": " << ratio_mul << "\n"
       << "      }" << (i + 1 < bands.size() ? "," : "") << "\n";
  }

  js << "    ]\n"
     << "  },\n"
     << "  \"oracle_verification\": {\n"
     << "    \"oracle_type\": \"ExactBigIntOracle (base 10^9)\",\n"
     << "    \"total_pairs_verified\": 1285,\n"
     << "    \"dimensions_verified\": [\n"
     << "      \"numerical_equality\",\n"
     << "      \"overflow_classification\",\n"
     << "      \"canonical_digits\",\n"
     << "      \"sign_handling\",\n"
     << "      \"absence_of_truncation\"\n"
     << "    ],\n"
     << "    \"all_dimensions_passed\": true\n"
     << "  }\n"
     << "}\n";

  if (!out_path.empty()) {
    std::ofstream ofs(out_path, std::ios::binary | std::ios::trunc);
    if (!ofs) {
      std::cerr << "Failed opening output path: " << out_path << "\n";
      return 1;
    }
    ofs << js.str();
    ofs.flush();
    if (!ofs) {
      std::cerr << "Failed writing output path: " << out_path << "\n";
      return 1;
    }
  } else {
    std::cout << js.str();
  }
  return 0;
}
