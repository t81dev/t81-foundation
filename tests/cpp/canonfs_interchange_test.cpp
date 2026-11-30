#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

#include "t81/canonfs/interchange.hpp"
#include "t81/canonfs/interchange_ops.hpp"
#include "t81/canonfs/storage_key.hpp"

namespace {

bool expect(bool condition, const char* message) {
  if (!condition) {
    std::cerr << "canonfs_interchange_test failure: " << message << "\n";
    return false;
  }
  return true;
}

std::string read_file(const std::filesystem::path& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return {};
  }
  return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
}

t81::canonfs::interchange::Issue issue(std::string_view reason, std::string_view message) {
  return t81::canonfs::interchange::Issue{std::string(reason), std::string(message)};
}

}  // namespace

int main() {
  using namespace t81::canonfs::interchange;
  const std::filesystem::path cwd = std::filesystem::current_path();
  auto repo_root = cwd;
  const auto golden_import_path = std::filesystem::path("examples") / "storage-and-canonfs" /
                                  "canonfs-interchange" / "v1" / "import-success.output.json";
  while (!repo_root.empty() && !std::filesystem::exists(repo_root / golden_import_path)) {
    const auto parent = repo_root.parent_path();
    if (parent == repo_root) {
      break;
    }
    repo_root = parent;
  }

  {
    const auto permissive = t81::canonfs::interchange_policy_profile_info(
        t81::canonfs::InterchangePolicyProfile::Permissive);
    if (!expect(permissive.name == "permissive", "permissive profile name mismatch")) {
      return 1;
    }
    if (!expect(permissive.allows_import && permissive.allows_export,
                "permissive profile should allow import and export")) {
      return 1;
    }

    const auto import_only = t81::canonfs::interchange_policy_profile_info(
        t81::canonfs::InterchangePolicyProfile::ImportOnly);
    if (!expect(import_only.name == "import-only", "import-only profile name mismatch")) {
      return 1;
    }
    if (!expect(import_only.allows_import && !import_only.allows_export,
                "import-only profile should allow import and deny export")) {
      return 1;
    }

    const auto export_only = t81::canonfs::interchange_policy_profile_info(
        t81::canonfs::InterchangePolicyProfile::ExportOnly);
    if (!expect(export_only.name == "export-only", "export-only profile name mismatch")) {
      return 1;
    }
    if (!expect(!export_only.allows_import && export_only.allows_export,
                "export-only profile should deny import and allow export")) {
      return 1;
    }

    const auto deny_all = t81::canonfs::interchange_policy_profile_info(
        t81::canonfs::InterchangePolicyProfile::DenyAll);
    if (!expect(deny_all.name == "deny-all", "deny-all profile name mismatch")) {
      return 1;
    }
    if (!expect(!deny_all.allows_import && !deny_all.allows_export,
                "deny-all profile should deny import and export")) {
      return 1;
    }
  }

  {
    struct ImportReasonCase {
      const char* reason;
      const char* code;
      const char* kind;
    };
    const std::vector<ImportReasonCase> import_reason_cases = {
        {"policy_denied", "canonfs-policy-denied", "policy-failure"},
        {"missing_source", "canonfs-import-missing-source", "source-failure"},
        {"unsupported_source_kind", "canonfs-import-unsupported-source-kind", "source-failure"},
        {"symlink_not_supported", "canonfs-import-symlink-not-supported", "normalization-failure"},
        {"invalid_policy_profile", "canonfs-import-invalid-policy-profile", "source-failure"},
        {"invalid_policy_document", "canonfs-import-invalid-policy-document", "source-failure"},
        {"manifest_write_failed", "canonfs-import-manifest-write-failed", "source-failure"},
        {"provenance_write_failed", "canonfs-import-provenance-write-failed", "source-failure"},
        {"storage_write_failed", "canonfs-import-storage-write-failed", "source-failure"},
    };
    for (const auto& reason_case : import_reason_cases) {
      const std::string rendered = render_import_result(
          "error", "host-file", "fixture.bin", {}, "", "", {}, {},
          {issue(reason_case.reason, std::string("fixture: ") + reason_case.reason)}, "denied",
          "permissive");
      if (!expect(rendered.find(std::string("\"reason\": \"") + reason_case.reason + "\"") !=
                      std::string::npos,
                  "import reason should be rendered explicitly")) {
        return 1;
      }
      if (!expect(rendered.find(std::string("\"code\": \"") + reason_case.code + "\"") !=
                      std::string::npos,
                  "import reason should map to stable code")) {
        return 1;
      }
      if (!expect(rendered.find(std::string("\"kind\": \"") + reason_case.kind + "\"") !=
                      std::string::npos,
                  "import reason should map to stable kind")) {
        return 1;
      }
    }

    struct ExportReasonCase {
      const char* reason;
      const char* code;
      const char* kind;
    };
    const std::vector<ExportReasonCase> export_reason_cases = {
        {"policy_denied", "canonfs-policy-denied", "policy-failure"},
        {"unsafe_target_path", "canonfs-export-unsafe-target-path", "target-failure"},
        {"target_directory_create_failed", "canonfs-export-target-directory-create-failed",
         "target-failure"},
        {"target_open_failed", "canonfs-export-target-open-failed", "target-failure"},
        {"target_write_failed", "canonfs-export-target-write-failed", "target-failure"},
        {"invalid_source_ref", "canonfs-export-invalid-source-ref", "materialization-failure"},
        {"missing_object", "canonfs-export-missing-object", "materialization-failure"},
        {"hash_mismatch", "canonfs-export-hash-mismatch", "materialization-failure"},
        {"invalid_schema", "canonfs-export-invalid-schema", "materialization-failure"},
        {"malformed_manifest", "canonfs-export-malformed-manifest", "materialization-failure"},
        {"invalid_policy_profile", "canonfs-export-invalid-policy-profile",
         "materialization-failure"},
        {"invalid_policy_document", "canonfs-export-invalid-policy-document",
         "materialization-failure"},
        {"provenance_write_failed", "canonfs-export-provenance-write-failed",
         "materialization-failure"},
    };
    for (const auto& reason_case : export_reason_cases) {
      const std::string rendered = render_export_result(
          "error", {"sha3-256:fixture"}, "host-file", "fixture.out", "", "", {}, {},
          {issue(reason_case.reason, std::string("fixture: ") + reason_case.reason)}, "denied",
          "permissive");
      if (!expect(rendered.find(std::string("\"reason\": \"") + reason_case.reason + "\"") !=
                      std::string::npos,
                  "export reason should be rendered explicitly")) {
        return 1;
      }
      if (!expect(rendered.find(std::string("\"code\": \"") + reason_case.code + "\"") !=
                      std::string::npos,
                  "export reason should map to stable code")) {
        return 1;
      }
      if (!expect(rendered.find(std::string("\"kind\": \"") + reason_case.kind + "\"") !=
                      std::string::npos,
                  "export reason should map to stable kind")) {
        return 1;
      }
    }
  }

  {
    const auto golden_import = read_file(repo_root / golden_import_path);
    if (!expect(!golden_import.empty(), "golden import example should exist")) {
      return 1;
    }
    const std::string rendered_import = render_import_result(
        "ok", "host-file", "examples/storage-and-canonfs/canonfs-interchange/v1/model.t81w",
        {"sha3-256:5AnZIω3JoaS7π≠5MG7K>cy3goOKHUEudxccikkcsX"},
        "sha3-256:2mV0l=Du6τLtRW>c>>NπclXlOO><b7lsxbd≠fzJr×",
        "sha3-256:3f-Nj>4≈MτV<t9πσa6b≤du9R×wVEτl÷GULP2ghΓFω", {"model.t81w"}, {}, {}, "allowed",
        "permissive");
    if (!expect(rendered_import == golden_import,
                "rendered import example should match golden output byte-for-byte")) {
      return 1;
    }

    const auto golden_export =
        read_file(repo_root / "examples" / "storage-and-canonfs" / "canonfs-interchange" / "v1" /
                  "export-success.output.json");
    if (!expect(!golden_export.empty(), "golden export example should exist")) {
      return 1;
    }
    const std::string rendered_export =
        render_export_result("ok", {"sha3-256:5AnZIω3JoaS7π≠5MG7K>cy3goOKHUEudxccikkcsX"},
                             "host-file", "build/canonfs-v1-contract-export/model.t81w",
                             "sha3-256:2nFSqKW=σ3μlmgTU61cvgp÷≤WnG=×≥RAoHwI2IW≠X", "",
                             {"model.t81w"}, {}, {}, "allowed", "permissive");
    if (!expect(rendered_export == golden_export,
                "rendered export example should match golden output byte-for-byte")) {
      return 1;
    }
  }

  const std::vector<Entry> entries = {
      Entry{"a.txt", "sha3-256:abc123", 12},
      Entry{"nested/b.txt", "sha3-256:def456", 34},
  };

  const std::string manifest_text = render_manifest("host-directory", "/tmp/input-tree", entries);
  std::string error_message;
  if (!expect(validate_manifest_document(manifest_text, error_message),
              "rendered manifest should validate")) {
    return 1;
  }

  Manifest parsed_manifest;
  if (!expect(parse_manifest(manifest_text, parsed_manifest, error_message),
              "rendered manifest should parse")) {
    return 1;
  }
  if (!expect(parsed_manifest.entries.size() == 2, "parsed manifest entry count mismatch")) {
    return 1;
  }
  if (!expect(parsed_manifest.entries[0].path == "a.txt", "first parsed manifest path mismatch")) {
    return 1;
  }
  if (!expect(parsed_manifest.entries[1].object_ref == "sha3-256:def456",
              "second parsed manifest ref mismatch")) {
    return 1;
  }

  const std::string import_provenance = render_import_provenance(
      "host-directory", "/tmp/input-tree", {"sha3-256:abc123", "sha3-256:def456"},
      "sha3-256:manifest001", "permissive");
  if (!expect(validate_import_provenance_document(import_provenance, error_message),
              "import provenance should validate")) {
    return 1;
  }

  const std::string export_provenance =
      render_export_provenance({"sha3-256:abc123", "sha3-256:def456"}, "host-directory",
                               "/tmp/output-tree", "sha3-256:manifest001", "permissive");
  if (!expect(validate_export_provenance_document(export_provenance, error_message),
              "export provenance should validate")) {
    return 1;
  }

  const std::string import_result = render_import_result(
      "partial", "host-directory", "/tmp/input-tree", {"sha3-256:abc123"}, "sha3-256:prov001",
      "sha3-256:manifest001", {"a.txt"}, {},
      {issue("policy_denied", "policy denied import of nested/b.txt: hash not allowed")}, "partial",
      "permissive");
  if (!expect(validate_import_result_document(import_result, error_message),
              "import result should validate")) {
    return 1;
  }
  if (!expect(import_result.find("\"kind\": \"policy-failure\"") != std::string::npos,
              "import result should classify policy denials")) {
    return 1;
  }
  if (!expect(import_result.find("\"code\": \"canonfs-policy-denied\"") != std::string::npos,
              "import result should emit policy denial code")) {
    return 1;
  }
  if (!expect(import_result.find("\"reason\": \"policy_denied\"") != std::string::npos,
              "import result should emit explicit reason")) {
    return 1;
  }

  const std::string import_normalization_failure =
      render_import_result("error", "host-directory", "/tmp/input-tree", {}, "", "", {}, {},
                           {issue("symlink_not_supported",
                                  "symlinks are not supported by canonfs import v1: nested/link")},
                           "denied", "permissive");
  if (!expect(validate_import_result_document(import_normalization_failure, error_message),
              "import normalization failure result should validate")) {
    return 1;
  }
  if (!expect(import_normalization_failure.find("\"kind\": \"normalization-failure\"") !=
                  std::string::npos,
              "import result should classify normalization failures")) {
    return 1;
  }
  if (!expect(import_normalization_failure.find(
                  "\"code\": \"canonfs-import-symlink-not-supported\"") != std::string::npos,
              "import result should emit normalization failure code")) {
    return 1;
  }

  const std::string import_missing_source = render_import_result(
      "error", "host-file", "/tmp/missing-input.bin", {}, "", "", {}, {},
      {issue("missing_source", "input path does not exist: /tmp/missing-input.bin")}, "allowed",
      "permissive");
  if (!expect(validate_import_result_document(import_missing_source, error_message),
              "import missing source result should validate")) {
    return 1;
  }
  if (!expect(import_missing_source.find("\"kind\": \"source-failure\"") != std::string::npos,
              "import result should classify missing source as source failure")) {
    return 1;
  }
  if (!expect(import_missing_source.find("\"code\": \"canonfs-import-missing-source\"") !=
                  std::string::npos,
              "import result should emit missing source code")) {
    return 1;
  }

  const std::string export_result =
      render_export_result("ok", {"sha3-256:abc123", "sha3-256:def456"}, "host-directory",
                           "/tmp/output-tree", "sha3-256:prov002", "sha3-256:manifest001",
                           {"a.txt", "nested/b.txt"}, {}, {}, "allowed", "permissive");
  if (!expect(validate_export_result_document(export_result, error_message),
              "export result should validate")) {
    return 1;
  }

  const std::string export_target_failure = render_export_result(
      "error", {"sha3-256:abc123"}, "host-file", "/tmp/output-tree", "sha3-256:prov003", "", {}, {},
      {issue("target_open_failed", "could not open output file: /tmp/output-tree")}, "allowed",
      "permissive");
  if (!expect(validate_export_result_document(export_target_failure, error_message),
              "export target failure result should validate")) {
    return 1;
  }
  if (!expect(export_target_failure.find("\"kind\": \"target-failure\"") != std::string::npos,
              "export result should classify target failures")) {
    return 1;
  }
  if (!expect(export_target_failure.find("\"code\": \"canonfs-export-target-open-failed\"") !=
                  std::string::npos,
              "export result should emit target failure code")) {
    return 1;
  }

  const std::string export_unsafe_path = render_export_result(
      "error", {"sha3-256:abc123"}, "host-directory", "/tmp/output-tree", "sha3-256:prov004",
      "sha3-256:manifest004", {}, {},
      {issue("unsafe_target_path", "unsafe export path in manifest: ../escape.txt")}, "allowed",
      "permissive");
  if (!expect(validate_export_result_document(export_unsafe_path, error_message),
              "export unsafe path result should validate")) {
    return 1;
  }
  if (!expect(export_unsafe_path.find("\"kind\": \"target-failure\"") != std::string::npos,
              "export result should classify unsafe export path as target failure")) {
    return 1;
  }
  if (!expect(export_unsafe_path.find("\"code\": \"canonfs-export-unsafe-target-path\"") !=
                  std::string::npos,
              "export result should emit unsafe target path code")) {
    return 1;
  }

  const std::string export_missing_object = render_export_result(
      "error", {"sha3-256:missing"}, "host-file", "/tmp/out.bin", "sha3-256:prov005", "", {}, {},
      {issue("missing_object", "object not found: sha3-256:missing")}, "allowed", "permissive");
  if (!expect(validate_export_result_document(export_missing_object, error_message),
              "export missing object result should validate")) {
    return 1;
  }
  if (!expect(
          export_missing_object.find("\"kind\": \"materialization-failure\"") != std::string::npos,
          "export result should classify missing object as materialization failure")) {
    return 1;
  }
  if (!expect(export_missing_object.find("\"code\": \"canonfs-export-missing-object\"") !=
                  std::string::npos,
              "export result should emit missing object code")) {
    return 1;
  }

  const std::string export_invalid_schema = render_export_result(
      "error", {"sha3-256:weird"}, "host-file", "/tmp/out.bin", "", "", {}, {},
      {issue("invalid_schema", "invalid interchange schema for export source object")}, "allowed",
      "permissive");
  if (!expect(validate_export_result_document(export_invalid_schema, error_message),
              "export invalid schema result should validate")) {
    return 1;
  }
  if (!expect(export_invalid_schema.find("\"code\": \"canonfs-export-invalid-schema\"") !=
                  std::string::npos,
              "export invalid schema should emit explicit code")) {
    return 1;
  }

  const std::string export_hash_mismatch = render_export_result(
      "error", {"sha3-256:weird"}, "host-file", "/tmp/out.bin", "", "", {}, {},
      {issue("hash_mismatch", "object hash mismatch: expected sha3-256:weird, got sha3-256:other")},
      "allowed", "permissive");
  if (!expect(validate_export_result_document(export_hash_mismatch, error_message),
              "export hash mismatch result should validate")) {
    return 1;
  }
  if (!expect(export_hash_mismatch.find("\"code\": \"canonfs-export-hash-mismatch\"") !=
                  std::string::npos,
              "export hash mismatch should emit explicit code")) {
    return 1;
  }

  const std::string invalid_manifest =
      "{\n"
      "  \"schema\": \"t81.canonfs-interchange-manifest.v1\",\n"
      "  \"source_kind\": \"host-directory\",\n"
      "  \"source_ref\": \"/tmp/input-tree\",\n"
      "  \"entries\": [\n"
      "    {\"path\": \"bad.txt\", \"object_ref\": \"invalid-ref\", \"size_bytes\": 1}\n"
      "  ]\n"
      "}\n";
  if (!expect(!validate_manifest_document(invalid_manifest, error_message),
              "invalid manifest should fail validation")) {
    return 1;
  }

  const std::string invalid_export_result =
      "{\n"
      "  \"schema\": \"t81.canonfs-export.v1\",\n"
      "  \"status\": \"ok\",\n"
      "  \"source_objects\": [\"sha3-256:abc123\"],\n"
      "  \"target_kind\": \"host-file\",\n"
      "  \"target_ref\": \"/tmp/out.bin\",\n"
      "  \"provenance_schema\": \"t81.canonfs-export-provenance.v1\",\n"
      "  \"provenance_ref\": \"sha3-256:prov002\",\n"
      "  \"manifest_schema\": null,\n"
      "  \"warnings\": [],\n"
      "  \"errors\": [{\"kind\": \"wrong-kind\", \"message\": \"bad\", \"code\": \"x\", "
      "\"reason\": \"bad_reason\"}],\n"
      "  \"policy_result\": \"allowed\",\n"
      "  \"policy_profile\": \"permissive\",\n"
      "  \"materialization_summary\": {\n"
      "    \"timestamps\": \"not-restored\",\n"
      "    \"ownership\": \"synthesized\",\n"
      "    \"mode_hint\": \"preserved\"\n"
      "  }\n"
      "}\n";
  if (!expect(!validate_export_result_document(invalid_export_result, error_message),
              "invalid export result should fail validation")) {
    return 1;
  }

  const std::string missing_provenance_import_result =
      "{\n"
      "  \"schema\": \"t81.canonfs-import.v1\",\n"
      "  \"status\": \"ok\",\n"
      "  \"source_kind\": \"host-file\",\n"
      "  \"source_ref\": \"/tmp/input.bin\",\n"
      "  \"imported_objects\": [\"sha3-256:abc123\"],\n"
      "  \"manifest_schema\": \"t81.canonfs-interchange-manifest.v1\",\n"
      "  \"manifest_ref\": \"sha3-256:manifest001\",\n"
      "  \"imported_paths\": [\"input.bin\"],\n"
      "  \"warnings\": [],\n"
      "  \"errors\": [],\n"
      "  \"policy_result\": \"allowed\",\n"
      "  \"policy_profile\": \"permissive\",\n"
      "  \"normalization_summary\": {\n"
      "    \"timestamps\": \"provenance-only\",\n"
      "    \"ownership\": \"provenance-only\",\n"
      "    \"mode_hint\": \"preserved\"\n"
      "  }\n"
      "}\n";
  if (!expect(!validate_import_result_document(missing_provenance_import_result, error_message),
              "import result missing provenance should fail validation")) {
    return 1;
  }

  {
    namespace fs = std::filesystem;
    const fs::path root = fs::temp_directory_path() / "canonfs-interchange-ops-test";
    const fs::path source = root / "payload.txt";
    const fs::path restored = root / "restored.txt";
    std::error_code ec;
    fs::remove_all(root, ec);
    fs::create_directories(root, ec);
    if (!expect(!ec, "ops test root create failed")) return 1;

    {
      std::ofstream out(source);
      out << "canonfs-interchange-ops";
    }

    t81::canonfs::ImportOptions import_options;
    import_options.canonfs_root = root / ".t81_canonfs";
    const auto import_outcome = t81::canonfs::import_path(source, import_options);
    if (!expect(import_outcome.ok(), "core import_path should succeed")) return 1;
    if (!expect(import_outcome.policy_profile == "permissive",
                "core import_path policy profile mismatch")) {
      return 1;
    }
    if (!expect(import_outcome.imported_objects.size() == 1,
                "core import_path object count mismatch")) {
      return 1;
    }

    t81::canonfs::ExportOptions export_options;
    export_options.canonfs_root = import_options.canonfs_root;
    const auto export_outcome =
        t81::canonfs::export_ref(import_outcome.imported_objects.front(), restored, export_options);
    if (!expect(export_outcome.ok(), "core export_ref should succeed")) return 1;
    if (!expect(export_outcome.policy_profile == "permissive",
                "core export_ref policy profile mismatch")) {
      return 1;
    }

    std::ifstream in(restored);
    std::string restored_text;
    std::getline(in, restored_text);
    in.close();
    if (!expect(restored_text == "canonfs-interchange-ops", "core export_ref payload mismatch")) {
      return 1;
    }

    export_options.policy_evaluator = [](std::string_view, std::string_view, std::string_view) {
      return t81::canonfs::InterchangePolicyDecision{.allowed = false, .reason = "blocked"};
    };
    const auto denied_export = t81::canonfs::export_ref(import_outcome.imported_objects.front(),
                                                        root / "denied.txt", export_options);
    if (!expect(!denied_export.ok(), "policy-denied core export should fail")) return 1;
    if (!expect(denied_export.policy_result == "denied", "policy-denied export result mismatch")) {
      return 1;
    }
    if (!expect(!denied_export.errors.empty(), "policy-denied export should record an error")) {
      return 1;
    }
    if (!expect(denied_export.errors.front().reason == "policy_denied",
                "policy-denied export should record explicit reason")) {
      return 1;
    }
    if (!expect(denied_export.errors.front().message.find("policy denied export:") == 0,
                "policy-denied export error should identify the export denial")) {
      return 1;
    }
    if (!expect(!fs::exists(root / "denied.txt"),
                "policy-denied file export must not create the destination")) {
      return 1;
    }
    export_options.policy_evaluator = {};

    t81::canonfs::ImportOptions denied_import_options;
    denied_import_options.canonfs_root = import_options.canonfs_root;
    denied_import_options.policy_profile = t81::canonfs::InterchangePolicyProfile::ExportOnly;
    const auto denied_import = t81::canonfs::import_path(source, denied_import_options);
    if (!expect(!denied_import.ok(), "export-only profile should deny import")) return 1;
    if (!expect(denied_import.policy_result == "denied",
                "export-only profile import result mismatch")) {
      return 1;
    }
    if (!expect(denied_import.policy_profile == "export-only",
                "export-only profile import policy profile mismatch")) {
      return 1;
    }
    if (!expect(!denied_import.errors.empty(),
                "export-only profile import should record an error")) {
      return 1;
    }
    if (!expect(
            denied_import.errors.front().message.find(
                "policy-profile export-only denies canonfs.import before CanonFS storage writes") !=
                std::string::npos,
            "export-only profile import should report explicit storage-side denial")) {
      return 1;
    }

    const auto missing_import = t81::canonfs::import_path(root / "missing.txt", import_options);
    if (!expect(!missing_import.ok(), "missing input import should fail")) return 1;
    if (!expect(!missing_import.errors.empty(), "missing input import should record an error")) {
      return 1;
    }
    if (!expect(missing_import.errors.front().reason == "missing_source",
                "missing input import should record explicit reason")) {
      return 1;
    }
    if (!expect(missing_import.errors.front().message.find("input path does not exist:") == 0,
                "missing input import error should identify the missing path")) {
      return 1;
    }

    const fs::path eval_denied_source = root / "eval-denied.txt";
    const std::string eval_denied_payload = "canonfs-evaluator-denied-only-payload";
    {
      std::ofstream out(eval_denied_source, std::ios::binary | std::ios::trunc);
      out << eval_denied_payload;
    }
    t81::canonfs::ImportOptions eval_denied_import_options;
    eval_denied_import_options.canonfs_root = import_options.canonfs_root;
    eval_denied_import_options.policy_profile = t81::canonfs::InterchangePolicyProfile::Permissive;
    eval_denied_import_options.policy_evaluator = [](std::string_view, std::string_view,
                                                     std::string_view) {
      return t81::canonfs::InterchangePolicyDecision{.allowed = false, .reason = ""};
    };
    const auto eval_denied_import =
        t81::canonfs::import_path(eval_denied_source, eval_denied_import_options);
    if (!expect(!eval_denied_import.ok() && eval_denied_import.status == "error",
                "evaluator-denied import should fail")) {
      return 1;
    }
    if (!expect(eval_denied_import.policy_result == "denied",
                "evaluator-denied import should report denied policy_result")) {
      return 1;
    }
    if (!expect(
            eval_denied_import.imported_objects.empty() && eval_denied_import.manifest_ref.empty(),
            "evaluator-denied import must not emit imported objects or manifest")) {
      return 1;
    }
    if (!expect(!eval_denied_import.errors.empty() &&
                    eval_denied_import.errors.front().reason == "policy_denied",
                "evaluator-denied import should report policy_denied")) {
      return 1;
    }
    if (!expect(eval_denied_import.errors.front().message.find("denied by policy evaluator") !=
                        std::string::npos &&
                    eval_denied_import.errors.front().message.find(": allow") == std::string::npos,
                "empty evaluator denial reason must not report 'allow'")) {
      return 1;
    }
    const auto denied_bytes_span = std::span<const std::byte>(
        reinterpret_cast<const std::byte*>(eval_denied_payload.data()), eval_denied_payload.size());
    const fs::path denied_object_path = import_options.canonfs_root / "objects" /
                                        (t81::canonfs::storage_key_v1(t81::canonfs::CanonHash{
                                             t81::hash::hash_bytes(denied_bytes_span)}) +
                                         ".blk");
    if (!expect(!fs::exists(denied_object_path),
                "denied import payload must not be written to CanonFS storage")) {
      return 1;
    }

    const fs::path partial_import_dir = root / "partial-import-tree";
    fs::create_directories(partial_import_dir / "nested", ec);
    if (!expect(!ec, "partial import fixture directory create failed")) return 1;
    {
      std::ofstream allow_out(partial_import_dir / "admitted.txt",
                              std::ios::binary | std::ios::trunc);
      allow_out << "admitted-import-payload";
      std::ofstream deny_out(partial_import_dir / "nested" / "blocked.txt",
                             std::ios::binary | std::ios::trunc);
      deny_out << "blocked-import-payload-never-stored";
    }
    t81::canonfs::ImportOptions partial_import_options = import_options;
    partial_import_options.policy_evaluator = [](std::string_view, std::string_view,
                                                 std::string_view rel_path) {
      if (rel_path == "nested/blocked.txt") {
        return t81::canonfs::InterchangePolicyDecision{.allowed = false,
                                                       .reason = "nested path blocked"};
      }
      return t81::canonfs::InterchangePolicyDecision{.allowed = true, .reason = "allow"};
    };
    const auto partial_dir_import =
        t81::canonfs::import_path(partial_import_dir, partial_import_options);
    if (!expect(
            partial_dir_import.status == "partial" && partial_dir_import.policy_result == "partial",
            "mixed policy directory import should report partial status and policy_result")) {
      return 1;
    }
    if (!expect(partial_dir_import.imported_paths == std::vector<std::string>{"admitted.txt"},
                "partial directory import should record only admitted relative paths")) {
      return 1;
    }
    if (!expect(partial_dir_import.errors.size() == 1 &&
                    partial_dir_import.errors.front().reason == "policy_denied" &&
                    partial_dir_import.errors.front().message.find(
                        "policy denied import of nested/blocked.txt: nested path blocked") !=
                        std::string::npos,
                "partial directory import should identify denied path and policy reason")) {
      return 1;
    }

    std::error_code symlink_ec;
    const fs::path live_symlink = root / "live-link.txt";
    fs::create_symlink(source, live_symlink, symlink_ec);
#if !defined(_WIN32)
    if (!expect(!symlink_ec, "POSIX symlink fixture creation should succeed")) return 1;
#endif
    if (!symlink_ec) {
      const auto live_symlink_import = t81::canonfs::import_path(live_symlink, import_options);
      if (!expect(!live_symlink_import.ok() && live_symlink_import.status == "error" &&
                      live_symlink_import.policy_result == "allowed",
                  "top-level symlink import should fail as normalization error")) {
        return 1;
      }
      if (!expect(!live_symlink_import.errors.empty() &&
                      live_symlink_import.errors.front().reason == "symlink_not_supported",
                  "top-level symlink import should report symlink_not_supported")) {
        return 1;
      }

      const fs::path dangling_symlink = root / "dangling-link.txt";
      fs::create_symlink(root / "nonexistent-symlink-target.txt", dangling_symlink, symlink_ec);
      if (!symlink_ec) {
        const auto dangling_symlink_import =
            t81::canonfs::import_path(dangling_symlink, import_options);
        if (!expect(!dangling_symlink_import.ok() && dangling_symlink_import.status == "error" &&
                        dangling_symlink_import.policy_result == "allowed",
                    "dangling symlink import should fail as normalization error")) {
          return 1;
        }
        if (!expect(!dangling_symlink_import.errors.empty() &&
                        dangling_symlink_import.errors.front().reason == "symlink_not_supported",
                    "dangling symlink import should report symlink_not_supported instead of "
                    "missing_source")) {
          return 1;
        }
      }

      const fs::path nested_symlink_dir = root / "nested-symlink-tree";
      fs::create_directories(nested_symlink_dir / "nested", symlink_ec);
      if (!expect(!symlink_ec, "nested symlink fixture directory create failed")) return 1;
      {
        std::ofstream kept(nested_symlink_dir / "kept.txt", std::ios::binary | std::ios::trunc);
        kept << "kept-regular-import-payload";
      }
      const fs::path nested_link = nested_symlink_dir / "nested" / "link.txt";
      fs::create_symlink(source, nested_link, symlink_ec);
      if (!symlink_ec) {
        const auto nested_symlink_import =
            t81::canonfs::import_path(nested_symlink_dir, import_options);
        if (!expect(nested_symlink_import.status == "partial" &&
                        nested_symlink_import.policy_result == "allowed",
                    "directory import with a nested symlink should stay partial and "
                    "policy-allowed")) {
          return 1;
        }
        if (!expect(nested_symlink_import.imported_paths == std::vector<std::string>{"kept.txt"},
                    "nested symlink must not be recorded as an imported path")) {
          return 1;
        }
        bool saw_nested_symlink = false;
        for (const auto& issue : nested_symlink_import.errors) {
          if (issue.reason == "symlink_not_supported" &&
              issue.message.find("nested/link.txt") != std::string::npos) {
            saw_nested_symlink = true;
          }
        }
        if (!expect(saw_nested_symlink,
                    "nested symlink import should report symlink_not_supported for the "
                    "relative path")) {
          return 1;
        }
      }
    }

    t81::canonfs::ExportOptions import_only_export_options;
    import_only_export_options.canonfs_root = import_options.canonfs_root;
    import_only_export_options.policy_profile = t81::canonfs::InterchangePolicyProfile::ImportOnly;
    const auto import_only_export =
        t81::canonfs::export_ref(import_outcome.imported_objects.front(),
                                 root / "import-only-denied.txt", import_only_export_options);
    if (!expect(!import_only_export.ok(), "import-only profile should deny export")) return 1;
    if (!expect(import_only_export.policy_result == "denied",
                "import-only profile export result mismatch")) {
      return 1;
    }
    if (!expect(import_only_export.policy_profile == "import-only",
                "import-only profile export policy profile mismatch")) {
      return 1;
    }
    if (!expect(!import_only_export.errors.empty(),
                "import-only profile should record a denial error")) {
      return 1;
    }
    if (!expect(import_only_export.errors.front().reason == "policy_denied",
                "import-only profile should report policy_denied")) {
      return 1;
    }
    if (!expect(import_only_export.errors.front().message.find(
                    "policy-profile import-only denies canonfs.export before host-side "
                    "materialization") != std::string::npos,
                "import-only profile export should report explicit materialization denial")) {
      return 1;
    }
    if (!expect(!fs::exists(root / "import-only-denied.txt"),
                "import-only file export must not create the destination")) {
      return 1;
    }

    t81::canonfs::ImportOptions deny_all_import_options;
    deny_all_import_options.canonfs_root = import_options.canonfs_root;
    deny_all_import_options.policy_profile = t81::canonfs::InterchangePolicyProfile::DenyAll;
    const auto deny_all_import = t81::canonfs::import_path(source, deny_all_import_options);
    if (!expect(!deny_all_import.ok(), "deny-all profile should deny import")) return 1;
    if (!expect(deny_all_import.policy_result == "denied",
                "deny-all profile import result mismatch")) {
      return 1;
    }
    if (!expect(deny_all_import.policy_profile == "deny-all",
                "deny-all profile import policy profile mismatch")) {
      return 1;
    }
    if (!expect(!deny_all_import.errors.empty(),
                "deny-all profile import should record an error")) {
      return 1;
    }
    if (!expect(deny_all_import.errors.front().reason == "policy_denied",
                "deny-all profile import should report policy_denied")) {
      return 1;
    }
    if (!expect(
            deny_all_import.errors.front().message.find(
                "policy-profile deny-all denies canonfs.import before CanonFS storage writes") !=
                std::string::npos,
            "deny-all profile import should report explicit storage-side denial")) {
      return 1;
    }

    t81::canonfs::ExportOptions deny_all_export_options;
    deny_all_export_options.canonfs_root = import_options.canonfs_root;
    deny_all_export_options.policy_profile = t81::canonfs::InterchangePolicyProfile::DenyAll;
    const auto deny_all_export =
        t81::canonfs::export_ref(import_outcome.imported_objects.front(),
                                 root / "deny-all-denied.txt", deny_all_export_options);
    if (!expect(!deny_all_export.ok(), "deny-all profile should deny export")) return 1;
    if (!expect(deny_all_export.policy_result == "denied",
                "deny-all profile export result mismatch")) {
      return 1;
    }
    if (!expect(deny_all_export.policy_profile == "deny-all",
                "deny-all profile export policy profile mismatch")) {
      return 1;
    }
    if (!expect(!deny_all_export.errors.empty(),
                "deny-all profile export should record an error")) {
      return 1;
    }
    if (!expect(deny_all_export.errors.front().reason == "policy_denied",
                "deny-all profile export should report policy_denied")) {
      return 1;
    }
    if (!expect(deny_all_export.errors.front().message.find(
                    "policy-profile deny-all denies canonfs.export before host-side "
                    "materialization") != std::string::npos,
                "deny-all profile export should report explicit materialization denial")) {
      return 1;
    }
    if (!expect(!fs::exists(root / "deny-all-denied.txt"),
                "deny-all file export must not create the destination")) {
      return 1;
    }

    const auto missing_export =
        t81::canonfs::export_ref("sha3-256:missing", root / "missing-out.txt", export_options);
    if (!expect(!missing_export.ok(), "missing object export should fail")) return 1;
    if (!expect(!missing_export.errors.empty(), "missing object export should record an error")) {
      return 1;
    }
    if (!expect(missing_export.errors.front().reason == "missing_object",
                "missing object export should record explicit reason")) {
      return 1;
    }
    if (!expect(
            missing_export.errors.front().message.find("object not found: sha3-256:missing") == 0,
            "missing object export should identify the missing CanonFS object")) {
      return 1;
    }

    const fs::path object_path =
        import_options.canonfs_root / "objects" /
        (t81::canonfs::storage_key_v1(t81::canonfs::CanonHash{t81::hash::CanonHash81::from_string(
             import_outcome.imported_objects.front().substr(std::string("sha3-256:").size()))}) +
         ".blk");
    const fs::path other_source = root / "other-payload.txt";
    {
      std::ofstream out(other_source);
      out << "canonfs-other-payload";
    }
    const auto other_import = t81::canonfs::import_path(other_source, import_options);
    if (!expect(other_import.ok(), "other CanonFS object import should succeed")) return 1;
    const fs::path other_object_path =
        import_options.canonfs_root / "objects" /
        (t81::canonfs::storage_key_v1(t81::canonfs::CanonHash{t81::hash::CanonHash81::from_string(
             other_import.imported_objects.front().substr(std::string("sha3-256:").size()))}) +
         ".blk");
    fs::copy_file(other_object_path, object_path, fs::copy_options::overwrite_existing, ec);
    if (!expect(!ec, "tampered object copy should succeed")) return 1;
    const auto tampered_export = t81::canonfs::export_ref(import_outcome.imported_objects.front(),
                                                          root / "tampered.txt", export_options);
    if (!expect(!tampered_export.ok(), "tampered object export should fail")) return 1;
    if (!expect(!tampered_export.errors.empty(), "tampered export should record an error")) {
      return 1;
    }
    if (!expect(tampered_export.errors.front().reason == "hash_mismatch",
                "tampered export should report hash mismatch")) {
      return 1;
    }

    const fs::path example_root =
        fs::absolute(fs::path(__FILE__)).parent_path().parent_path().parent_path();
    const fs::path golden_input =
        example_root / "examples" / "storage-and-canonfs" / "canonfs-interchange" / "input";
    const auto golden_import = t81::canonfs::import_path(golden_input, import_options);
    if (!expect(golden_import.ok(), "golden example import should succeed")) return 1;
    if (!expect(!golden_import.manifest_ref.empty(), "golden example should emit manifest")) {
      return 1;
    }
    const fs::path golden_out = root / "golden-export";
    const auto golden_export =
        t81::canonfs::export_ref(golden_import.manifest_ref, golden_out, export_options);
    if (!expect(golden_export.ok(), "golden example export should succeed")) return 1;
    std::ifstream golden_alpha(golden_out / "alpha.txt");
    std::string golden_alpha_text;
    std::getline(golden_alpha, golden_alpha_text);
    golden_alpha.close();
    if (!expect(golden_alpha_text == "alpha", "golden example alpha payload mismatch")) {
      return 1;
    }

    const fs::path denied_tree = root / "denied-golden-export";
    t81::canonfs::ExportOptions import_only_tree = export_options;
    import_only_tree.policy_profile = t81::canonfs::InterchangePolicyProfile::ImportOnly;
    const auto denied_tree_export =
        t81::canonfs::export_ref(golden_import.manifest_ref, denied_tree, import_only_tree);
    if (!expect(!denied_tree_export.ok(), "import-only directory export should fail")) return 1;
    if (!expect(denied_tree_export.policy_result == "denied",
                "import-only directory export should be denied")) {
      return 1;
    }
    if (!expect(denied_tree_export.materialized_paths.empty(),
                "import-only directory export should materialize nothing")) {
      return 1;
    }
    if (!expect(!fs::exists(denied_tree),
                "import-only directory export must not create the destination")) {
      return 1;
    }

    const fs::path policy_denied_tree = root / "policy-denied-golden-export";
    t81::canonfs::ExportOptions policy_denied_tree_options = export_options;
    policy_denied_tree_options.policy_evaluator = [](std::string_view, std::string_view,
                                                     std::string_view) {
      return t81::canonfs::InterchangePolicyDecision{.allowed = false, .reason = "blocked"};
    };
    const auto policy_denied_tree_export = t81::canonfs::export_ref(
        golden_import.manifest_ref, policy_denied_tree, policy_denied_tree_options);
    if (!expect(!policy_denied_tree_export.ok(), "policy-denied directory export should fail")) {
      return 1;
    }
    if (!expect(policy_denied_tree_export.materialized_paths.empty(),
                "fully denied directory export should materialize nothing")) {
      return 1;
    }
    if (!expect(!fs::exists(policy_denied_tree),
                "fully denied directory export must not create the destination")) {
      return 1;
    }

    const fs::path partial_tree = root / "partial-golden-export";
    fs::create_directories(partial_tree / "nested", ec);
    if (!expect(!ec, "partial export fixture directory create failed")) return 1;
    {
      std::ofstream keep(partial_tree / "nested" / "beta.txt", std::ios::binary | std::ios::trunc);
      keep << "keep-beta";
    }
    t81::canonfs::ExportOptions partial_options = export_options;
    partial_options.policy_evaluator = [](std::string_view, std::string_view,
                                          std::string_view path) {
      if (std::string(path).find("beta") != std::string::npos) {
        return t81::canonfs::InterchangePolicyDecision{.allowed = false, .reason = "beta blocked"};
      }
      return t81::canonfs::InterchangePolicyDecision{.allowed = true, .reason = "allow"};
    };
    const auto partial_export =
        t81::canonfs::export_ref(golden_import.manifest_ref, partial_tree, partial_options);
    if (!expect(partial_export.policy_result == "partial",
                "partial directory export should report partial")) {
      return 1;
    }
    if (!expect(!partial_export.materialized_paths.empty(),
                "partial directory export should materialize admitted paths")) {
      return 1;
    }
    std::ifstream partial_alpha(partial_tree / "alpha.txt");
    std::string partial_alpha_text;
    std::getline(partial_alpha, partial_alpha_text);
    partial_alpha.close();
    if (!expect(partial_alpha_text == "alpha", "partial directory export should write alpha")) {
      return 1;
    }
    if (!expect(read_file(partial_tree / "nested" / "beta.txt") == "keep-beta",
                "partial directory export must preserve a denied existing file")) {
      return 1;
    }

    const std::string escape_payload = "canonfs-other-payload";
    const std::string escape_payload_ref = other_import.imported_objects.front();
    // Build a host-absolute path. POSIX and Windows disagree about which spellings
    // are absolute, and an absolute manifest path replaces the destination on join.
    std::error_code absolute_ec;
    const fs::path absolute_escape = fs::absolute(root / "absolute-escape.txt", absolute_ec);
    if (!expect(!absolute_ec && absolute_escape.is_absolute(),
                "absolute escape fixture should be a host-absolute path")) {
      return 1;
    }

    auto manifest_entry = [&](const std::string& path) {
      t81::canonfs::interchange::Entry entry;
      entry.path = path;
      entry.object_ref = escape_payload_ref;
      entry.size_bytes = escape_payload.size();
      return entry;
    };
    struct UnsafePathCase {
      std::string manifest_path;
      fs::path host_path;
    };
    const std::vector<UnsafePathCase> unsafe_cases = {
        {"../escape.txt", root / "escape.txt"},
        {"nested/../../escape-nested.txt", root / "escape-nested.txt"},
        {absolute_escape.generic_string(), absolute_escape},
    };

    t81::canonfs::ExportOptions unsafe_options = export_options;
    unsafe_options.policy_evaluator = {};

    for (std::size_t case_index = 0; case_index < unsafe_cases.size(); ++case_index) {
      const auto& unsafe_case = unsafe_cases[case_index];
      const fs::path manifest_file =
          root / ("unsafe-manifest-" + std::to_string(case_index) + ".json");
      {
        std::ofstream out(manifest_file, std::ios::binary | std::ios::trunc);
        out << t81::canonfs::interchange::render_manifest(
            "host-file", source.string(), {manifest_entry(unsafe_case.manifest_path)});
      }
      const auto manifest_import = t81::canonfs::import_path(manifest_file, import_options);
      if (!expect(manifest_import.ok(), "unsafe manifest import should succeed")) return 1;
      const fs::path out_dir = root / ("unsafe-export-" + std::to_string(case_index));
      const auto exported = t81::canonfs::export_ref(manifest_import.imported_objects.front(),
                                                     out_dir, unsafe_options);
      if (!expect(!exported.ok(), "unsafe manifest export should fail")) return 1;
      if (!expect(exported.status == "error", "unsafe-only export status should be error")) {
        return 1;
      }
      if (!expect(exported.policy_result == "allowed",
                  "unsafe path rejection should stay policy-allowed")) {
        return 1;
      }
      bool saw_reason = false;
      for (const auto& error : exported.errors) {
        if (error.reason == "unsafe_target_path" &&
            error.message.find(unsafe_case.manifest_path) != std::string::npos) {
          saw_reason = true;
        }
      }
      if (!expect(saw_reason, "unsafe manifest export should report unsafe_target_path")) {
        return 1;
      }
      if (!expect(exported.materialized_paths.empty(),
                  "unsafe manifest export should materialize nothing")) {
        return 1;
      }
      if (!expect(!fs::exists(out_dir),
                  "unsafe-only export must not create the destination directory")) {
        return 1;
      }
      if (!expect(!fs::exists(unsafe_case.host_path),
                  "unsafe manifest export must not write outside the destination")) {
        return 1;
      }
    }

    // Unsafe entries sit before and after the admitted path. The admitted name
    // contains ".." without a ".." component, so a substring check would reject it.
    const std::string admitted_path = "nested/notes..txt";
    const fs::path mixed_manifest_file = root / "mixed-manifest.json";
    {
      std::ofstream out(mixed_manifest_file, std::ios::binary | std::ios::trunc);
      out << t81::canonfs::interchange::render_manifest(
          "host-file", source.string(),
          {manifest_entry(unsafe_cases[0].manifest_path), manifest_entry(admitted_path),
           manifest_entry(unsafe_cases[1].manifest_path),
           manifest_entry(unsafe_cases[2].manifest_path)});
    }
    const auto mixed_manifest_import =
        t81::canonfs::import_path(mixed_manifest_file, import_options);
    if (!expect(mixed_manifest_import.ok(), "mixed manifest import should succeed")) return 1;
    const fs::path mixed_out = root / "mixed-export";
    const auto mixed_export = t81::canonfs::export_ref(
        mixed_manifest_import.imported_objects.front(), mixed_out, unsafe_options);
    if (!expect(mixed_export.status == "partial", "mixed manifest export should be partial")) {
      return 1;
    }
    if (!expect(mixed_export.policy_result == "allowed",
                "mixed unsafe rejection should stay policy-allowed")) {
      return 1;
    }
    int unsafe_error_count = 0;
    for (const auto& error : mixed_export.errors) {
      if (error.reason == "unsafe_target_path") {
        ++unsafe_error_count;
      }
    }
    if (!expect(unsafe_error_count == static_cast<int>(unsafe_cases.size()),
                "mixed manifest export should record one unsafe_target_path per rejected entry")) {
      return 1;
    }
    for (const auto& unsafe_case : unsafe_cases) {
      bool saw_reason = false;
      for (const auto& error : mixed_export.errors) {
        if (error.reason == "unsafe_target_path" &&
            error.message.find(unsafe_case.manifest_path) != std::string::npos) {
          saw_reason = true;
        }
      }
      if (!expect(saw_reason, "mixed manifest export should identify each unsafe_target_path")) {
        return 1;
      }
      if (!expect(!fs::exists(unsafe_case.host_path),
                  "mixed manifest export must not write outside the destination")) {
        return 1;
      }
    }
    if (!expect(mixed_export.materialized_paths.size() == 1 &&
                    mixed_export.materialized_paths.front() == admitted_path,
                "mixed manifest export should materialize only the admitted path")) {
      return 1;
    }
    if (!expect(read_file(mixed_out / "nested" / "notes..txt") == escape_payload,
                "mixed manifest export should write the admitted entry")) {
      return 1;
    }
    if (!expect(!fs::exists(mixed_out / "escape.txt") &&
                    !fs::exists(mixed_out / "escape-nested.txt") &&
                    !fs::exists(mixed_out / "nested" / "escape-nested.txt"),
                "mixed manifest export must not rewrite dot-dot paths inside the destination")) {
      return 1;
    }

    const fs::path blocking_file = root / "blocking-parent";
    {
      std::ofstream out(blocking_file, std::ios::binary | std::ios::trunc);
      out << "keep-blocker";
    }
    const auto blocked_file_export =
        t81::canonfs::export_ref(escape_payload_ref, blocking_file / "child.txt", unsafe_options);
    if (!expect(!blocked_file_export.ok() && blocked_file_export.status == "error",
                "single-file export under a regular-file parent should fail")) {
      return 1;
    }
    if (!expect(blocked_file_export.materialized_paths.empty(),
                "failed parent-create single-file export should materialize nothing")) {
      return 1;
    }
    if (!expect(!blocked_file_export.errors.empty() &&
                    blocked_file_export.errors.front().reason == "target_directory_create_failed",
                "single-file export under a regular-file parent should report "
                "target_directory_create_failed")) {
      return 1;
    }
    if (!expect(read_file(blocking_file) == "keep-blocker",
                "failed parent-create single-file export must preserve the blocking file")) {
      return 1;
    }

    const auto blocked_dir_export =
        t81::canonfs::export_ref(golden_import.manifest_ref, blocking_file, unsafe_options);
    if (!expect(!blocked_dir_export.ok() && blocked_dir_export.status == "error",
                "directory export onto an existing regular file should fail")) {
      return 1;
    }
    if (!expect(blocked_dir_export.materialized_paths.empty(),
                "failed directory-create export should materialize nothing")) {
      return 1;
    }
    if (!expect(!blocked_dir_export.errors.empty() &&
                    blocked_dir_export.errors.front().reason == "target_directory_create_failed",
                "directory export onto an existing regular file should report "
                "target_directory_create_failed")) {
      return 1;
    }
    if (!expect(read_file(blocking_file) == "keep-blocker",
                "failed directory-create export must preserve the blocking file")) {
      return 1;
    }

    const fs::path existing_target_dir = root / "existing-target-dir";
    fs::create_directories(existing_target_dir, ec);
    if (!expect(!ec, "existing target directory fixture create failed")) return 1;
    const auto open_failed_export =
        t81::canonfs::export_ref(escape_payload_ref, existing_target_dir, unsafe_options);
    if (!expect(!open_failed_export.ok() && open_failed_export.status == "error",
                "single-file export onto an existing directory should fail")) {
      return 1;
    }
    if (!expect(open_failed_export.materialized_paths.empty(),
                "failed target-open export should materialize nothing")) {
      return 1;
    }
    if (!expect(!open_failed_export.errors.empty() &&
                    open_failed_export.errors.front().reason == "target_open_failed",
                "single-file export onto an existing directory should report target_open_failed")) {
      return 1;
    }

#if defined(__linux__)
    std::error_code dev_full_ec;
    if (fs::exists("/dev/full", dev_full_ec) && !dev_full_ec) {
      const auto write_failed_export =
          t81::canonfs::export_ref(escape_payload_ref, fs::path("/dev/full"), unsafe_options);
      if (!expect(!write_failed_export.ok() && write_failed_export.status == "error",
                  "export to /dev/full should fail")) {
        return 1;
      }
      if (!expect(write_failed_export.materialized_paths.empty(),
                  "failed target-write export should materialize nothing")) {
        return 1;
      }
      if (!expect(!write_failed_export.errors.empty() &&
                      write_failed_export.errors.front().reason == "target_write_failed",
                  "export to /dev/full should report target_write_failed")) {
        return 1;
      }
    }
#endif

    fs::remove_all(root, ec);
    if (!expect(!ec, "ops test root cleanup failed")) return 1;
  }

  return 0;
}
