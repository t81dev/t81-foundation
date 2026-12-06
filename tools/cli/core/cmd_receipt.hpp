#pragma once

#include <filesystem>
#include <string>

#include "tools/cli/core/cli_args.hpp"

struct ReceiptLedgerInspectResult {
  bool ok = false;
  bool ledger_not_found = false;
  int total_receipts = 0;
  int pending_quarantines = 0;
  int tamper_errors = 0;
  std::string json;
};

ReceiptLedgerInspectResult inspect_receipt_ledger_readonly(
    const std::filesystem::path& ledger_dir, const std::string& filter_receipt = "",
    const std::string& filter_quarantine = "");

int run_receipt_command(const Args& args);
