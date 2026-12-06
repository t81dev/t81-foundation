#pragma once

#include <filesystem>
#include <string>

#include "tools/cli/core/cli_args.hpp"

struct ReceiptLedgerFilter {
  std::string receipt_ref;
  std::string quarantine_ref;
  std::string agent_id;
  std::string verdict;
  int trit = 2;        // 2 = unset; valid trits are -1, 0, +1
  std::string status;  // "", "pending", "approved", "rejected"
  int limit = 0;       // 0 = unlimited
};

struct ReceiptLedgerInspectResult {
  bool ok = false;
  bool ledger_not_found = false;
  int total_receipts = 0;
  int pending_quarantines = 0;
  int tamper_errors = 0;
  std::string json;
};

ReceiptLedgerInspectResult inspect_receipt_ledger_readonly(const std::filesystem::path& ledger_dir,
                                                           const ReceiptLedgerFilter& filter = {});

int run_receipt_command(const Args& args);
