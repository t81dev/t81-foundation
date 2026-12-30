#include "t81/crypto/sha3.hpp"
#include "test_cli_capture.hpp"
#include "test_runtime_check.hpp"

#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace fs = std::filesystem;

namespace {

void set_env(const char* name, const std::string& value) {
#if defined(_WIN32)
  _putenv_s(name, value.c_str());
#else
  setenv(name, value.c_str(), 1);
#endif
}

void unset_env(const char* name) {
#if defined(_WIN32)
  _putenv_s(name, "");
#else
  unsetenv(name);
#endif
}

std::optional<std::string> read_env(const char* name) {
  const char* value = std::getenv(name);
  if (value == nullptr) {
    return std::nullopt;
  }
  return std::string(value);
}

void restore_env(const char* name, const std::optional<std::string>& value) {
  if (value) {
    set_env(name, *value);
  } else {
    unset_env(name);
  }
}

struct HubCacheEnvGuard {
  std::optional<std::string> hf_hub_cache = read_env("HF_HUB_CACHE");
  std::optional<std::string> huggingface_hub_cache = read_env("HUGGINGFACE_HUB_CACHE");
  std::optional<std::string> hf_home = read_env("HF_HOME");
  std::optional<std::string> xdg_cache_home = read_env("XDG_CACHE_HOME");

  HubCacheEnvGuard() {
    unset_env("HF_HUB_CACHE");
    unset_env("HUGGINGFACE_HUB_CACHE");
    unset_env("HF_HOME");
    unset_env("XDG_CACHE_HOME");
  }

  ~HubCacheEnvGuard() {
    restore_env("HF_HUB_CACHE", hf_hub_cache);
    restore_env("HUGGINGFACE_HUB_CACHE", huggingface_hub_cache);
    restore_env("HF_HOME", hf_home);
    restore_env("XDG_CACHE_HOME", xdg_cache_home);
  }
};

bool contains(std::string_view text, std::string_view pattern) {
  return text.find(pattern) != std::string_view::npos;
}

std::string read_file(const fs::path& path) {
  std::ifstream in(path, std::ios::binary);
  T81_TEST_CHECK(static_cast<bool>(in));
  return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
}

std::string sha3_512_file(const fs::path& path) {
  const std::string bytes = read_file(path);
  std::vector<std::uint8_t> raw(bytes.begin(), bytes.end());
  return "sha3-512:" + t81::crypto::sha3_512_hex(raw);
}

void write_bytes(const fs::path& path, std::string_view bytes) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  T81_TEST_CHECK(static_cast<bool>(out));
  out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
}

void copy_fixture_file(const fs::path& from, const fs::path& to) {
  fs::create_directories(to.parent_path());
  fs::copy_file(from, to, fs::copy_options::overwrite_existing);
}

fs::path make_temp_dir(const std::string& prefix) {
  const fs::path dir = fs::temp_directory_path() / (prefix + "-" + std::to_string(std::rand()));
  fs::create_directories(dir);
  return dir;
}

t81::test_cli::CommandResult run_cli(const fs::path& bin, const std::vector<std::string>& args) {
  return t81::test_cli::run_cli_in_dir(bin, args, std::nullopt, std::chrono::seconds(20));
}

}  // namespace

int main(int argc, char** argv) {
  T81_TEST_CHECK(argc >= 2);
  const fs::path t81_bin = argv[1];
  T81_TEST_CHECK(fs::exists(t81_bin));

  const fs::path repo_root = fs::current_path();
  const fs::path fixture = repo_root / "tests" / "fixtures" / "hf-local-intake";
  T81_TEST_CHECK(fs::exists(fixture / "model.safetensors"));
  T81_TEST_CHECK(fs::exists(fixture / "config.json"));
  T81_TEST_CHECK(fs::exists(fixture / "tokenizer.json"));

  const std::string expected_hash = sha3_512_file(fixture / "model.safetensors");
  T81_TEST_CHECK(expected_hash.rfind("sha3-512:", 0) == 0);
  T81_TEST_CHECK(expected_hash.size() == std::string("sha3-512:").size() + 128);

  {
    const auto help = run_cli(t81_bin, {"help", "model", "resolve-hf"});
    T81_TEST_CHECK(help.exit_code == 0);
    T81_TEST_CHECK(contains(help.stdout_text, "Usage: t81 model resolve-hf"));
    T81_TEST_CHECK(contains(help.stdout_text, "never opens a network socket"));
  }

  {
    const auto missing_args = run_cli(t81_bin, {"model", "resolve-hf"});
    T81_TEST_CHECK(missing_args.exit_code != 0);
    T81_TEST_CHECK(contains(missing_args.stdout_text, "\"schema\": \"t81.model-resolve-hf.v1\""));
    T81_TEST_CHECK(contains(missing_args.stdout_text, "\"ok\": false"));
    T81_TEST_CHECK(contains(missing_args.stdout_text, "\"network\": false"));
  }

  {
    const fs::path missing_dir = make_temp_dir("t81-resolve-hf-missing") / "absent";
    const auto missing =
        run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", missing_dir.string()});
    T81_TEST_CHECK(missing.exit_code != 0);
    T81_TEST_CHECK(contains(missing.stdout_text, "\"ok\": false"));
    T81_TEST_CHECK(contains(missing.stdout_text, "local directory is missing"));
  }

  {
    const fs::path empty_dir = make_temp_dir("t81-resolve-hf-empty");
    const auto empty = run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", empty_dir.string()});
    T81_TEST_CHECK(empty.exit_code != 0);
    T81_TEST_CHECK(
        contains(empty.stdout_text, "no .safetensors, .gguf, or .onnx weight file found"));
    fs::remove_all(empty_dir);
  }

  {
    const auto resolved =
        run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", fixture.string(), "--json"});
    T81_TEST_CHECK(resolved.exit_code == 0);
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"schema\": \"t81.model-resolve-hf.v1\""));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"ok\": true"));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"network\": false"));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"source\": \"local-dir\""));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"format\": \"safetensors\""));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"sha3_512\": \"" + expected_hash + "\""));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"config.json\""));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"tokenizer.json\""));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"present\": true"));
    T81_TEST_CHECK(contains(resolved.stdout_text, "t81 model import"));
    T81_TEST_CHECK(contains(resolved.stdout_text, "t81 weights import"));
    T81_TEST_CHECK(contains(resolved.stdout_text, "--hf-local-dir"));
  }

  {
    const fs::path no_tokenizer = make_temp_dir("t81-resolve-hf-companions");
    copy_fixture_file(fixture / "model.safetensors", no_tokenizer / "model.safetensors");
    copy_fixture_file(fixture / "config.json", no_tokenizer / "config.json");
    const auto resolved =
        run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", no_tokenizer.string()});
    T81_TEST_CHECK(resolved.exit_code == 0);
    T81_TEST_CHECK(
        contains(resolved.stdout_text, "\"tokenizer.json\": {\n      \"present\": false"));
    fs::remove_all(no_tokenizer);
  }

  {
    const fs::path prefer_dir = make_temp_dir("t81-resolve-hf-prefer");
    copy_fixture_file(fixture / "model.safetensors", prefer_dir / "model.safetensors");
    write_bytes(prefer_dir / "other.safetensors", "not-the-preferred-file");
    write_bytes(prefer_dir / "model.gguf", "GGUF-fake");
    write_bytes(prefer_dir / "model.onnx", "onnx-fake");
    const auto resolved =
        run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", prefer_dir.string()});
    T81_TEST_CHECK(resolved.exit_code == 0);
    T81_TEST_CHECK(contains(resolved.stdout_text, "model.safetensors"));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"format\": \"safetensors\""));
    fs::remove_all(prefer_dir);
  }

  {
    const fs::path gguf_dir = make_temp_dir("t81-resolve-hf-gguf");
    write_bytes(gguf_dir / "weights.gguf", "GGUF-fake-bytes");
    const auto resolved =
        run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", gguf_dir.string()});
    T81_TEST_CHECK(resolved.exit_code == 0);
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"format\": \"gguf\""));
    T81_TEST_CHECK(contains(resolved.stdout_text, "--format gguf"));
    fs::remove_all(gguf_dir);
  }

  {
    const fs::path onnx_dir = make_temp_dir("t81-resolve-hf-onnx");
    write_bytes(onnx_dir / "model.onnx", "onnx-fake-bytes");
    const auto resolved =
        run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", onnx_dir.string()});
    T81_TEST_CHECK(resolved.exit_code == 0);
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"format\": \"onnx\""));
    T81_TEST_CHECK(contains(resolved.stdout_text, "\"model_import\": null"));
    fs::remove_all(onnx_dir);
  }

  {
    const fs::path multi_dir = make_temp_dir("t81-resolve-hf-multi");
    write_bytes(multi_dir / "a.safetensors", "aaa");
    write_bytes(multi_dir / "b.safetensors", "bbb");
    const auto ambiguous =
        run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", multi_dir.string()});
    T81_TEST_CHECK(ambiguous.exit_code != 0);
    T81_TEST_CHECK(contains(ambiguous.stdout_text, "multiple .safetensors"));
    const auto selected =
        run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", multi_dir.string(), "--file",
                          "b.safetensors"});
    T81_TEST_CHECK(selected.exit_code == 0);
    T81_TEST_CHECK(contains(selected.stdout_text, "b.safetensors"));
    const auto missing_file =
        run_cli(t81_bin, {"model", "resolve-hf", "--local-dir", multi_dir.string(), "--file",
                          "missing.safetensors"});
    T81_TEST_CHECK(missing_file.exit_code != 0);
    T81_TEST_CHECK(contains(missing_file.stdout_text, "selected weight file is missing"));
    fs::remove_all(multi_dir);
  }

  {
    const fs::path hf_home = make_temp_dir("t81-resolve-hf-home");
    const std::string repo = "acme/tiny-local";
    const std::string revision = "0123456789abcdef0123456789abcdef01234567";
    const fs::path snapshot =
        hf_home / "hub" / "models--acme--tiny-local" / "snapshots" / revision;
    fs::create_directories(snapshot);
    copy_fixture_file(fixture / "model.safetensors", snapshot / "model.safetensors");
    copy_fixture_file(fixture / "config.json", snapshot / "config.json");
    copy_fixture_file(fixture / "tokenizer.json", snapshot / "tokenizer.json");
    fs::create_directories(hf_home / "hub" / "models--acme--tiny-local" / "refs");
    write_bytes(hf_home / "hub" / "models--acme--tiny-local" / "refs" / "main", revision + "\n");

    HubCacheEnvGuard env_guard;
    set_env("HF_HOME", hf_home.string());
    const auto by_sha = run_cli(t81_bin, {"model", "resolve-hf", "--repo", repo, "--revision",
                                          revision, "--json"});
    T81_TEST_CHECK(by_sha.exit_code == 0);
    T81_TEST_CHECK(contains(by_sha.stdout_text, "\"source\": \"hub-cache\""));
    T81_TEST_CHECK(contains(by_sha.stdout_text, "\"repo\": \"acme/tiny-local\""));
    T81_TEST_CHECK(contains(by_sha.stdout_text, "\"revision\": \"" + revision + "\""));
    T81_TEST_CHECK(contains(by_sha.stdout_text, expected_hash));

    const auto by_ref =
        run_cli(t81_bin, {"model", "resolve-hf", "--repo", repo, "--revision", "main"});
    T81_TEST_CHECK(by_ref.exit_code == 0);
    T81_TEST_CHECK(contains(by_ref.stdout_text, revision));

    const auto missing_snap =
        run_cli(t81_bin, {"model", "resolve-hf", "--repo", repo, "--revision", "does-not-exist"});
    T81_TEST_CHECK(missing_snap.exit_code != 0);
    T81_TEST_CHECK(contains(missing_snap.stdout_text, "Hub cache snapshot is missing"));
    fs::remove_all(hf_home);
  }

  {
    const fs::path hub_cache = make_temp_dir("t81-resolve-hf-hub-cache");
    const fs::path ignored_home = make_temp_dir("t81-resolve-hf-ignored-home");
    const std::string repo = "acme/tiny-local";
    const std::string revision = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    const fs::path snapshot =
        hub_cache / "models--acme--tiny-local" / "snapshots" / revision;
    fs::create_directories(snapshot);
    copy_fixture_file(fixture / "model.safetensors", snapshot / "model.safetensors");

    HubCacheEnvGuard env_guard;
    set_env("HF_HOME", ignored_home.string());
    set_env("HF_HUB_CACHE", hub_cache.string());
    const auto by_hub_cache =
        run_cli(t81_bin, {"model", "resolve-hf", "--repo", repo, "--revision", revision});
    T81_TEST_CHECK(by_hub_cache.exit_code == 0);
    T81_TEST_CHECK(contains(by_hub_cache.stdout_text, "\"source\": \"hub-cache\""));
    T81_TEST_CHECK(contains(by_hub_cache.stdout_text, expected_hash));
    fs::remove_all(hub_cache);
    fs::remove_all(ignored_home);
  }

  {
    const fs::path xdg_cache = make_temp_dir("t81-resolve-hf-xdg");
    const std::string repo = "acme/tiny-local";
    const std::string revision = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
    const fs::path snapshot = xdg_cache / "huggingface" / "hub" / "models--acme--tiny-local" /
                              "snapshots" / revision;
    fs::create_directories(snapshot);
    copy_fixture_file(fixture / "model.safetensors", snapshot / "model.safetensors");

    HubCacheEnvGuard env_guard;
    set_env("XDG_CACHE_HOME", xdg_cache.string());
    const auto by_xdg =
        run_cli(t81_bin, {"model", "resolve-hf", "--repo", repo, "--revision", revision});
    T81_TEST_CHECK(by_xdg.exit_code == 0);
    T81_TEST_CHECK(contains(by_xdg.stdout_text, "\"source\": \"hub-cache\""));
    T81_TEST_CHECK(contains(by_xdg.stdout_text, expected_hash));
    fs::remove_all(xdg_cache);
  }

  {
    const auto imported =
        run_cli(t81_bin, {"model", "import", (fixture / "model.safetensors").string(), "--json",
                          "--hf-repo", "acme/tiny-local", "--hf-revision", "abc123",
                          "--hf-local-dir", fixture.string()});
    T81_TEST_CHECK(imported.exit_code == 0);
    T81_TEST_CHECK(contains(imported.stdout_text, "\"schema\": \"t81.model-import.v1\""));
    T81_TEST_CHECK(contains(imported.stdout_text, "\"source_path\":"));
    T81_TEST_CHECK(
        contains(imported.stdout_text, "\"source_sha3_512\": \"" + expected_hash + "\""));
    T81_TEST_CHECK(contains(imported.stdout_text, "\"hf_repo\": \"acme/tiny-local\""));
    T81_TEST_CHECK(contains(imported.stdout_text, "\"hf_revision\": \"abc123\""));
    T81_TEST_CHECK(contains(imported.stdout_text, "\"hf_local_dir\":"));
  }

  return 0;
}
