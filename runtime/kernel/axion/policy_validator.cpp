#include "t81/axion/policy_validator.hpp"

#include <algorithm>
#include <sstream>

namespace t81::axion {
namespace {

std::string classify_policy_profile(const Policy& policy) {
  const bool hashes =
      !policy.allowed_tensor_hashes.empty() || !policy.allowed_ternary_model_hashes.empty();
  const bool events = !policy.axion_event_requirements.empty();
  if (hashes && events) return "mixed";
  if (events) return "airlock";
  if (hashes) return "model-admit";
  return "invalid";
}

}  // namespace

std::optional<PolicyViolation> PolicyValidator::validate_policy(const std::string& policy_text) {
  PolicyViolation violation{};
  if (policy_text.empty()) {
    violation.rule = "policy_empty";
    violation.reason = "Policy text cannot be empty";
    violation.is_violation = true;
    return violation;
  }

  const auto parsed = parse_policy(policy_text);
  if (!parsed.has_value()) {
    violation.rule = "policy_parse_failed";
    violation.reason = parsed.error();
    violation.is_violation = true;
    return violation;
  }

  const Policy& policy = parsed.value();
  const std::string profile = classify_policy_profile(policy);
  if (profile == "invalid") {
    violation.rule = "missing_policy_constraints";
    violation.reason = "Policy must include allowed-tensor-hashes, allowed-ternary-model-hashes, "
                       "or require-axion-event path/command rules";
    violation.is_violation = true;
    return violation;
  }

  violation.rule = "valid";
  violation.reason = "Policy parse/structure checks passed (" + profile + ")";
  violation.is_violation = false;
  return violation;
}

std::optional<PolicyViolation> PolicyValidator::validate_tensor_hash(
    const std::string& model_hash, const std::string& policy_text) {
  PolicyViolation violation{};
  const auto parsed = parse_policy(policy_text);
  if (!parsed.has_value()) {
    violation.rule = "policy_parse_failed";
    violation.reason = parsed.error();
    violation.is_violation = true;
    return violation;
  }

  const auto& policy = parsed.value();
  const auto admitted = [&](const auto& allowed) {
    return std::find(allowed.begin(), allowed.end(), model_hash) != allowed.end();
  };
  if (admitted(policy.allowed_tensor_hashes) || admitted(policy.allowed_ternary_model_hashes)) {
    violation.rule = "hash_valid";
    violation.reason = "Model hash is allowed by policy";
    violation.is_violation = false;
    return violation;
  }

  violation.rule = "hash_not_allowed";
  violation.reason =
      "Model hash is not listed in allowed-tensor-hashes or allowed-ternary-model-hashes";
  violation.is_violation = true;
  return violation;
}

std::string PolicyValidator::generate_policy_report(const PolicyViolation& violation) {
  std::ostringstream os;
  os << "Rule: " << violation.rule << "\n";
  os << "Reason: " << violation.reason << "\n";
  os << "Status: " << (violation.is_violation ? "VIOLATION" : "VALID");
  return os.str();
}

}  // namespace t81::axion
