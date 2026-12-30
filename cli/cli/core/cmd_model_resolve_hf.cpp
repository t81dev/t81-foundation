#include "cli/cli/core/cmd_model_resolve_hf.hpp"

#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#include "cli/cli/core/cmd_weights_model.hpp"
#include "cli/cli/core/help_text.hpp"
#include "t81/crypto/sha3.hpp"

namespace fs = std::filesystem;

std::string json_escape(std::string_view text);

namespace {

constexpr std::string_view kSchema = "t81.model-resolve-hf.v1";

struct ResolveOptions {
  std::optional<fs::path> local_dir;
  std::optional<std::string> repo;
  std::optional<std::string> revision;
  std::optional<fs::path> file;
};

struct CompanionInfo {
  bool present = false;
  fs::path path;
};

struct ResolveSuccess {
  std::string source;
  fs::path local_dir;
  std::optional<std::string> repo;
  std::optional<std::string> revision;
  fs::path weight_path;
  std::string weight_format;
  std::string sha3_512;
  std::uint64_t size_bytes = 0;
  CompanionInfo config;
  CompanionInfo tokenizer;
};

std::string quote_json_string(std::string_view text) {
  return "\"" + json_escape(text) + "\"";
}

std::string json_null_or_string(const std::optional<std::string>& value) {
  if (!value) {
    return "null";
  }
  return quote_json_string(*value);
}

std::string json_null_or_path(const fs::path& path, bool present) {
  if (!present) {
    return "null";
  }
  return quote_json_string(path.string());
}

int emit_failure(std::string_view message) {
  std::cout << "{\n";
  std::cout << "  \"schema\": " << quote_json_string(kSchema) << ",\n";
  std::cout << "  \"ok\": false,\n";
  std::cout << "  \"network\": false,\n";
  std::cout << "  \"error\": " << quote_json_string(message) << "\n";
  std::cout << "}\n";
  return 1;
}

std::optional<std::string> env_value(const char* name) {
  const char* value = std::getenv(name);
  if (value == nullptr || value[0] == '\0') {
    return std::nullopt;
  }
  return std::string(value);
}

std::optional<fs::path> huggingface_hub_root(std::string& error) {
  // Match huggingface_hub cache resolution:
  // HF_HUB_CACHE, then deprecated HUGGINGFACE_HUB_CACHE, then HF_HOME/hub,
  // then $XDG_CACHE_HOME/huggingface/hub, then ~/.cache/huggingface/hub.
  if (const auto hub_cache = env_value("HF_HUB_CACHE")) {
    return fs::path(*hub_cache);
  }
  if (const auto legacy_hub_cache = env_value("HUGGINGFACE_HUB_CACHE")) {
    return fs::path(*legacy_hub_cache);
  }
  if (const auto hf_home = env_value("HF_HOME")) {
    return fs::path(*hf_home) / "hub";
  }
  if (const auto xdg_cache = env_value("XDG_CACHE_HOME")) {
    return fs::path(*xdg_cache) / "huggingface" / "hub";
  }
  auto home = env_value("HOME");
#ifdef _WIN32
  if (!home) {
    home = env_value("USERPROFILE");
  }
#endif
  if (!home) {
    error = "model resolve-hf: HOME is unset and no HF_HUB_CACHE, HF_HOME, or "
            "XDG_CACHE_HOME override is set; cannot locate the Hub cache";
    return std::nullopt;
  }
  return fs::path(*home) / ".cache" / "huggingface" / "hub";
}

std::string hub_repo_dirname(std::string_view repo) {
  std::string out = "models--";
  for (char c : repo) {
    if (c == '/') {
      out += "--";
    } else {
      out.push_back(c);
    }
  }
  return out;
}

std::string trim_copy(std::string text) {
  auto not_space = [](unsigned char c) { return !std::isspace(c); };
  text.erase(text.begin(), std::find_if(text.begin(), text.end(), not_space));
  text.erase(std::find_if(text.rbegin(), text.rend(), not_space).base(), text.end());
  return text;
}

std::optional<std::string> read_text_file(const fs::path& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return std::nullopt;
  }
  std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  return trim_copy(std::move(text));
}

bool is_existing_directory(const fs::path& path) {
  std::error_code ec;
  return fs::is_directory(path, ec);
}

bool is_existing_regular_file(const fs::path& path) {
  std::error_code ec;
  return fs::is_regular_file(path, ec);
}

std::optional<fs::path> resolve_hub_snapshot(const std::string& repo,
                                            const std::optional<std::string>& revision,
                                            std::string& error) {
  std::string hub_error;
  const auto hub_root = huggingface_hub_root(hub_error);
  if (!hub_root) {
    error = hub_error;
    return std::nullopt;
  }
  const fs::path repo_dir = *hub_root / hub_repo_dirname(repo);
  if (!is_existing_directory(repo_dir)) {
    error = "model resolve-hf: Hub cache snapshot is missing for repo '" + repo + "' under " +
            repo_dir.string();
    return std::nullopt;
  }

  const fs::path snapshots_dir = repo_dir / "snapshots";
  std::string resolved_revision;
  if (revision && !revision->empty()) {
    const fs::path direct = snapshots_dir / *revision;
    if (is_existing_directory(direct)) {
      resolved_revision = *revision;
    } else {
      const fs::path ref_path = repo_dir / "refs" / *revision;
      const auto ref_text = read_text_file(ref_path);
      if (!ref_text || ref_text->empty()) {
        error = "model resolve-hf: Hub cache snapshot is missing for repo '" + repo +
                "' revision '" + *revision + "'";
        return std::nullopt;
      }
      resolved_revision = *ref_text;
    }
  } else {
    const fs::path main_ref = repo_dir / "refs" / "main";
    if (const auto main_text = read_text_file(main_ref); main_text && !main_text->empty()) {
      resolved_revision = *main_text;
    } else if (is_existing_directory(snapshots_dir)) {
      std::vector<fs::path> snapshots;
      std::error_code ec;
      for (const auto& entry : fs::directory_iterator(snapshots_dir, ec)) {
        if (entry.is_directory()) {
          snapshots.push_back(entry.path());
        }
      }
      if (snapshots.size() == 1) {
        resolved_revision = snapshots.front().filename().string();
      } else {
        error = "model resolve-hf: --revision is required when the Hub cache has zero or multiple "
                "snapshots for repo '" +
                repo + "'";
        return std::nullopt;
      }
    } else {
      error = "model resolve-hf: Hub cache snapshot is missing for repo '" + repo + "'";
      return std::nullopt;
    }
  }

  const fs::path snapshot = snapshots_dir / resolved_revision;
  if (!is_existing_directory(snapshot)) {
    error = "model resolve-hf: Hub cache snapshot is missing for repo '" + repo + "' revision '" +
            resolved_revision + "'";
    return std::nullopt;
  }
  return snapshot;
}

std::vector<fs::path> list_top_level_files_with_ext(const fs::path& dir, std::string_view ext) {
  std::vector<fs::path> matches;
  std::error_code ec;
  for (const auto& entry : fs::directory_iterator(dir, ec)) {
    if (!entry.is_regular_file() && !entry.is_symlink()) {
      continue;
    }
    if (!has_extension_ci(entry.path(), ext)) {
      continue;
    }
    if (is_existing_regular_file(entry.path())) {
      matches.push_back(entry.path());
    }
  }
  std::sort(matches.begin(), matches.end());
  return matches;
}

std::optional<std::string> format_for_weight(const fs::path& path) {
  if (has_extension_ci(path, ".safetensors")) {
    return "safetensors";
  }
  if (has_extension_ci(path, ".gguf")) {
    return "gguf";
  }
  if (has_extension_ci(path, ".onnx")) {
    return "onnx";
  }
  return std::nullopt;
}

std::optional<fs::path> select_weight_file(const fs::path& dir,
                                          const std::optional<fs::path>& requested,
                                          std::string& error) {
  if (requested) {
    fs::path candidate = *requested;
    if (candidate.is_relative()) {
      candidate = dir / candidate;
    }
    if (!is_existing_regular_file(candidate)) {
      error = "model resolve-hf: selected weight file is missing: " + candidate.string();
      return std::nullopt;
    }
    if (!format_for_weight(candidate)) {
      error = "model resolve-hf: selected file is not a .safetensors, .gguf, or .onnx weight: " +
              candidate.string();
      return std::nullopt;
    }
    return candidate;
  }

  const fs::path preferred = dir / "model.safetensors";
  if (is_existing_regular_file(preferred)) {
    return preferred;
  }

  const auto safetensors = list_top_level_files_with_ext(dir, ".safetensors");
  if (safetensors.size() == 1) {
    return safetensors.front();
  }
  if (safetensors.size() > 1) {
    error = "model resolve-hf: directory contains multiple .safetensors files; pass --file";
    return std::nullopt;
  }

  const auto gguf = list_top_level_files_with_ext(dir, ".gguf");
  if (gguf.size() == 1) {
    return gguf.front();
  }
  if (gguf.size() > 1) {
    error = "model resolve-hf: directory contains multiple .gguf files; pass --file";
    return std::nullopt;
  }

  const auto onnx = list_top_level_files_with_ext(dir, ".onnx");
  if (onnx.size() == 1) {
    return onnx.front();
  }
  if (onnx.size() > 1) {
    error = "model resolve-hf: directory contains multiple .onnx files; pass --file";
    return std::nullopt;
  }

  error = "model resolve-hf: no .safetensors, .gguf, or .onnx weight file found in " + dir.string();
  return std::nullopt;
}

std::optional<std::string> sha3_512_file(const fs::path& path, std::string& error) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    error = "model resolve-hf: failed to read weight file: " + path.string();
    return std::nullopt;
  }
  std::vector<std::uint8_t> raw((std::istreambuf_iterator<char>(in)),
                                std::istreambuf_iterator<char>());
  if (in.bad()) {
    error = "model resolve-hf: failed to read weight file: " + path.string();
    return std::nullopt;
  }
  return "sha3-512:" + t81::crypto::sha3_512_hex(raw);
}

CompanionInfo detect_companion(const fs::path& dir, std::string_view name) {
  CompanionInfo info;
  info.path = fs::absolute(dir / std::string(name));
  info.present = is_existing_regular_file(info.path);
  return info;
}

std::string shell_quote_if_needed(const std::string& text) {
  bool needs_quote = false;
  for (char c : text) {
    if (std::isspace(static_cast<unsigned char>(c)) || c == '"' || c == '\'') {
      needs_quote = true;
      break;
    }
  }
  if (!needs_quote) {
    return text;
  }
  std::string out = "\"";
  for (char c : text) {
    if (c == '"' || c == '\\') {
      out.push_back('\\');
    }
    out.push_back(c);
  }
  out.push_back('"');
  return out;
}

void append_hf_provenance_flags(std::ostringstream& out, const ResolveSuccess& resolved) {
  if (resolved.repo) {
    out << " --hf-repo " << shell_quote_if_needed(*resolved.repo);
  }
  if (resolved.revision) {
    out << " --hf-revision " << shell_quote_if_needed(*resolved.revision);
  }
  out << " --hf-local-dir " << shell_quote_if_needed(resolved.local_dir.string());
}

void emit_success(const ResolveSuccess& resolved) {
  std::ostringstream model_import;
  model_import << "t81 model import " << shell_quote_if_needed(resolved.weight_path.string())
               << " --json";
  append_hf_provenance_flags(model_import, resolved);

  std::ostringstream weights_import;
  if (resolved.weight_format == "onnx") {
    weights_import << "";
  } else {
    fs::path t81w = resolved.weight_path.stem();
    t81w.replace_extension(".t81w");
    weights_import << "t81 weights import " << shell_quote_if_needed(resolved.weight_path.string());
    if (resolved.weight_format == "gguf") {
      weights_import << " --format gguf";
    }
    weights_import << " -o " << shell_quote_if_needed(t81w.string());
  }

  std::cout << "{\n";
  std::cout << "  \"schema\": " << quote_json_string(kSchema) << ",\n";
  std::cout << "  \"ok\": true,\n";
  std::cout << "  \"network\": false,\n";
  std::cout << "  \"source\": " << quote_json_string(resolved.source) << ",\n";
  std::cout << "  \"local_dir\": " << quote_json_string(resolved.local_dir.string()) << ",\n";
  std::cout << "  \"repo\": " << json_null_or_string(resolved.repo) << ",\n";
  std::cout << "  \"revision\": " << json_null_or_string(resolved.revision) << ",\n";
  std::cout << "  \"weight\": {\n";
  std::cout << "    \"path\": " << quote_json_string(resolved.weight_path.string()) << ",\n";
  std::cout << "    \"format\": " << quote_json_string(resolved.weight_format) << ",\n";
  std::cout << "    \"sha3_512\": " << quote_json_string(resolved.sha3_512) << ",\n";
  std::cout << "    \"size_bytes\": " << resolved.size_bytes << "\n";
  std::cout << "  },\n";
  std::cout << "  \"companions\": {\n";
  std::cout << "    \"config.json\": {\n";
  std::cout << "      \"present\": " << (resolved.config.present ? "true" : "false") << ",\n";
  std::cout << "      \"path\": "
            << json_null_or_path(resolved.config.path, resolved.config.present)
            << "\n";
  std::cout << "    },\n";
  std::cout << "    \"tokenizer.json\": {\n";
  std::cout << "      \"present\": " << (resolved.tokenizer.present ? "true" : "false") << ",\n";
  std::cout << "      \"path\": "
            << json_null_or_path(resolved.tokenizer.path, resolved.tokenizer.present)
            << "\n";
  std::cout << "    }\n";
  std::cout << "  },\n";
  std::cout << "  \"next_commands\": {\n";
  if (resolved.weight_format == "onnx") {
    std::cout << "    \"model_import\": null,\n";
    std::cout << "    \"weights_import\": null,\n";
    std::cout << "    \"note\": \"ONNX is selectable by resolve-hf; model import v1 formats remain "
                 "safetensors, bitnet, and gguf\"\n";
  } else {
    std::cout << "    \"model_import\": " << quote_json_string(model_import.str()) << ",\n";
    std::cout << "    \"weights_import\": " << quote_json_string(weights_import.str()) << "\n";
  }
  std::cout << "  }\n";
  std::cout << "}\n";
}

bool take_option_value(const Args& args, std::size_t& idx, std::string_view flag,
                       std::string& error, std::string& value) {
  if (idx >= args.command_args.size()) {
    error = "model resolve-hf: missing argument for " + std::string(flag) +
            ". Run 't81 help model resolve-hf'.";
    return false;
  }
  value = args.command_args[idx++];
  return true;
}

}  // namespace

int run_model_resolve_hf(const Args& args) {
  ResolveOptions opts;
  std::size_t idx = 1;
  while (idx < args.command_args.size()) {
    const auto& token = args.command_args[idx++];
    if (token == "-h" || token == "--help") {
      print_help_model_resolve_hf();
      return 0;
    }
    if (token == "--json") {
      continue;
    }
    std::string parse_error;
    std::string value;
    if (token == "--local-dir") {
      if (!take_option_value(args, idx, token, parse_error, value)) {
        return emit_failure(parse_error);
      }
      opts.local_dir = fs::path(value);
    } else if (token == "--repo") {
      if (!take_option_value(args, idx, token, parse_error, value)) {
        return emit_failure(parse_error);
      }
      opts.repo = value;
    } else if (token == "--revision") {
      if (!take_option_value(args, idx, token, parse_error, value)) {
        return emit_failure(parse_error);
      }
      opts.revision = value;
    } else if (token == "--file") {
      if (!take_option_value(args, idx, token, parse_error, value)) {
        return emit_failure(parse_error);
      }
      opts.file = fs::path(value);
    } else {
      return emit_failure("model resolve-hf: unexpected argument '" + token +
                          "'. Run 't81 help model resolve-hf'.");
    }
  }

  if (!opts.local_dir && !opts.repo) {
    return emit_failure(
        "model resolve-hf requires --local-dir or --repo. Run 't81 help model resolve-hf'.");
  }
  if (opts.revision && !opts.repo && !opts.local_dir) {
    return emit_failure("model resolve-hf: --revision requires --repo or --local-dir");
  }

  ResolveSuccess resolved;
  resolved.repo = opts.repo;
  resolved.revision = opts.revision;

  std::string error;
  fs::path dir;
  if (opts.local_dir) {
    dir = *opts.local_dir;
    resolved.source = "local-dir";
    if (!is_existing_directory(dir)) {
      return emit_failure("model resolve-hf: local directory is missing: " + dir.string());
    }
  } else {
    resolved.source = "hub-cache";
    const auto snapshot = resolve_hub_snapshot(*opts.repo, opts.revision, error);
    if (!snapshot) {
      return emit_failure(error);
    }
    dir = *snapshot;
    resolved.revision = dir.filename().string();
  }

  resolved.local_dir = fs::absolute(dir);
  const auto weight = select_weight_file(resolved.local_dir, opts.file, error);
  if (!weight) {
    return emit_failure(error);
  }
  resolved.weight_path = fs::absolute(*weight);
  const auto format = format_for_weight(resolved.weight_path);
  if (!format) {
    return emit_failure("model resolve-hf: selected weight file has an unsupported extension: " +
                        resolved.weight_path.string());
  }
  resolved.weight_format = *format;

  std::error_code size_ec;
  resolved.size_bytes = static_cast<std::uint64_t>(fs::file_size(resolved.weight_path, size_ec));
  if (size_ec) {
    return emit_failure("model resolve-hf: failed to stat weight file: " +
                        resolved.weight_path.string());
  }

  const auto digest = sha3_512_file(resolved.weight_path, error);
  if (!digest) {
    return emit_failure(error);
  }
  resolved.sha3_512 = *digest;
  resolved.config = detect_companion(resolved.weight_path.parent_path(), "config.json");
  resolved.tokenizer = detect_companion(resolved.weight_path.parent_path(), "tokenizer.json");
  emit_success(resolved);
  return 0;
}
