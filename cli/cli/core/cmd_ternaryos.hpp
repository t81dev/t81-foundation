#pragma once

#include "cli/cli/core/cli_args.hpp"

#include <filesystem>

int run_ternaryos_command(const Args& args, const std::filesystem::path& build_dir,
                          const std::filesystem::path& canonfs_root);
int run_enclave_command(const Args& args, const std::filesystem::path& build_dir,
                        const std::filesystem::path& canonfs_root);
