#include "cli/cli/core/mcp_internal/mcp_tisc_subgraph.hpp"

#include "t81/isa/encoding.hpp"
#include "t81/isa/opcodes.hpp"

#include <algorithm>
#include <atomic>
#include <cstring>
#include <fstream>
#include <iterator>
#include <system_error>
#include <unordered_set>

namespace t81::cli::mcp_detail {

const char* trap_name_str(t81::vm::Trap t) {
  using t81::vm::Trap;
  switch (t) {
    case Trap::None:
      return "None";
    case Trap::DecodeFault:
      return "DecodeFault";
    case Trap::TypeFault:
      return "TypeFault";
    case Trap::BoundsFault:
      return "BoundsFault";
    case Trap::StackFault:
      return "StackFault";
    case Trap::DivisionFault:
      return "DivisionFault";
    case Trap::SecurityFault:
      return "SecurityFault";
    case Trap::TierFault:
      return "TierFault";
    case Trap::ShapeFault:
      return "ShapeFault";
    case Trap::TrapInstruction:
      return "TrapInstruction";
    case Trap::Unimplemented:
      return "Unimplemented";
    case Trap::AssertionFailed:
      return "AssertionFailed";
    case Trap::EthicsViolation:
      return "EthicsViolation";
    case Trap::CapabilityDenied:
      return "CapabilityDenied";
    case Trap::ActivationFault:
      return "ActivationFault";
    case Trap::FFIPolicyDenied:
      return "FFIPolicyDenied";
    default:
      return "UnknownTrap";
  }
}

bool try_load_tisc_archive_bytes(const PathJail& jail, const std::vector<uint8_t>& raw,
                                 t81::tisc::Program& out_prog) {
  if (raw.size() < 88) return false;
  uint64_t ic = 0;
  std::memcpy(&ic, raw.data(), sizeof(uint64_t));
  if (ic == 0 || ic > 10'000'000ULL) return false;
  if (ic > (raw.size() - 8ULL) / 18ULL) return false;
  if (8ULL + ic * 18ULL + 80ULL > raw.size()) return false;
  std::error_code ec;
  const fs::path tmp_dir = !jail.roots.empty() ? jail.roots.front() : fs::temp_directory_path(ec);
  if (ec || tmp_dir.empty()) return false;
  static std::atomic<uint64_t> g_tmp_seq{0};
  const uint64_t seq = ++g_tmp_seq;
  const std::string full_sha = sha3_512_hex(raw);
  const size_t colon_pos = full_sha.rfind(':');
  const std::string hex_only =
      (colon_pos != std::string::npos) ? full_sha.substr(colon_pos + 1) : full_sha;
  const std::string tag =
      hex_only.substr(0, std::min<size_t>(16, hex_only.size())) + "_" + std::to_string(seq);
  const fs::path tmp_in = tmp_dir / (".t81_mcp_in_" + tag + ".tisc");
  const fs::path tmp_rt = tmp_dir / (".t81_mcp_rt_" + tag + ".tisc");
  auto cleanup = [&]() {
    std::error_code rm_ec;
    fs::remove(tmp_in, rm_ec);
    fs::remove(tmp_rt, rm_ec);
  };
  try {
    {
      std::ofstream os(tmp_in, std::ios::binary | std::ios::trunc);
      if (!os) {
        cleanup();
        return false;
      }
      os.write(reinterpret_cast<const char*>(raw.data()), static_cast<std::streamsize>(raw.size()));
      if (!os.good()) {
        cleanup();
        return false;
      }
    }
    auto prog = t81::tisc::load_program(tmp_in.string());
    t81::tisc::save_program(prog, tmp_rt.string());
    std::vector<uint8_t> rt_bytes;
    {
      std::ifstream rt(tmp_rt, std::ios::binary);
      rt_bytes.assign(std::istreambuf_iterator<char>(rt), std::istreambuf_iterator<char>());
    }
    cleanup();
    if (rt_bytes != raw) return false;
    out_prog = std::move(prog);
    return true;
  } catch (...) {
    cleanup();
    return false;
  }
}

bool decode_tisc_program_payload(const PathJail& jail, const std::vector<uint8_t>& raw,
                                 t81::tisc::Program& out_prog, std::string& err_code) {
  if (raw.empty()) {
    err_code = "REJECT_TRUNCATED_BYTECODE";
    return false;
  }
  if (try_load_tisc_archive_bytes(jail, raw, out_prog)) {
    return true;
  }
  std::vector<std::byte> bvec(raw.size());
  std::memcpy(bvec.data(), raw.data(), raw.size());
  auto dec = t81::tisc::decode(bvec);
  if (!dec.has_value()) {
    err_code = dec.error() == t81::tisc::EncodingError::Truncated ? "REJECT_TRUNCATED_BYTECODE"
                                                                  : "REJECT_INVALID_OPCODE";
    return false;
  }
  out_prog = std::move(dec.value());
  return true;
}

bool program_uses_canonfs_opcodes(const t81::tisc::Program& program) {
  return std::any_of(program.insns.begin(), program.insns.end(), [](const t81::tisc::Insn& insn) {
    using Op = t81::tisc::Opcode;
    return insn.opcode == Op::TLoadHash || insn.opcode == Op::WLOAD ||
           insn.opcode == Op::WeightsLoad || insn.opcode == Op::AxRead || insn.opcode == Op::AxSet;
  });
}

SubgraphVerifyResult verify_tisc_subgraph(const t81::tisc::Program& prog) {
  using t81::tisc::Opcode;
  if (prog.insns.empty()) return {false, "REJECT_EMPTY_PROGRAM", 0};
  std::unordered_set<int32_t> loaded, shaped, verified, computed;
  bool saw_halt = false;
  size_t matmuls = 0;
  size_t pure_compute_ops = 0;
  for (const auto& insn : prog.insns) {
    if (saw_halt) return {false, "REJECT_TRAILING_CODE_AFTER_HALT", matmuls};
    switch (insn.opcode) {
      case Opcode::Nop:
        break;
      case Opcode::LoadImm:
      case Opcode::Mov:
      case Opcode::Add:
      case Opcode::Sub:
      case Opcode::Mul:
      case Opcode::Div:
      case Opcode::Mod:
      case Opcode::Inc:
      case Opcode::Dec:
      case Opcode::Cmp:
      case Opcode::Less:
      case Opcode::LessEqual:
      case Opcode::Greater:
      case Opcode::GreaterEqual:
      case Opcode::Equal:
      case Opcode::NotEqual:
      case Opcode::I2F:
      case Opcode::F2I:
      case Opcode::FAdd:
      case Opcode::FSub:
      case Opcode::FMul:
      case Opcode::FDiv:
      case Opcode::TVecAdd:
      case Opcode::TVecSub:
      case Opcode::TVecMul:
      case Opcode::TTranspose:
      case Opcode::TRMSNorm:
      case Opcode::TRoPE:
      case Opcode::TSiLU:
      case Opcode::TSoftmax:
      case Opcode::TExp:
      case Opcode::TSqrt:
      case Opcode::TTenDot:
      case Opcode::TATTN:
      case Opcode::EMBED:
      case Opcode::TWEMBED:
      case Opcode::GATHER:
      case Opcode::SCATTER:
      case Opcode::TQUANT:
      case Opcode::TACT:
      case Opcode::TERNACCUM:
      case Opcode::TGet:
      case Opcode::TShape:
      case Opcode::TNew:
        computed.insert(insn.a);
        ++pure_compute_ops;
        break;
      case Opcode::TSet:
      case Opcode::Print:
        ++pure_compute_ops;
        break;
      case Opcode::Jump:
      case Opcode::JumpIfZero:
      case Opcode::JumpIfNotZero:
        if (insn.a < 0 || static_cast<size_t>(insn.a) >= prog.insns.size()) {
          return {false, "REJECT_JUMP_OUT_OF_BOUNDS", matmuls};
        }
        ++pure_compute_ops;
        break;
      case Opcode::WeightsLoad:
      case Opcode::TLoadHash:
      case Opcode::WLOAD:
        loaded.insert(insn.a);
        computed.insert(insn.a);
        break;
      case Opcode::ChkShape:
        if (loaded.contains(insn.b)) {
          shaped.insert(insn.b);
          computed.insert(insn.a);
        } else if (loaded.contains(insn.a)) {
          shaped.insert(insn.a);
        } else {
          return {false, "REJECT_SHAPE_BEFORE_LOAD", matmuls};
        }
        break;
      case Opcode::AxVerify:
        if (!loaded.contains(insn.b)) return {false, "REJECT_POLICY_BEFORE_LOAD", matmuls};
        verified.insert(insn.b);
        computed.insert(insn.a);
        break;
      case Opcode::TMatMul:
      case Opcode::TWMATMUL:
        if (loaded.contains(insn.c)) {
          if (!shaped.contains(insn.c)) return {false, "REJECT_UNCHECKED_SHAPE", matmuls};
          if (!verified.contains(insn.c)) return {false, "REJECT_UNVERIFIED_POLICY", matmuls};
        } else if (!computed.contains(insn.c)) {
          return {false, "REJECT_UNLOADED_WEIGHT", matmuls};
        }
        computed.insert(insn.a);
        ++matmuls;
        break;
      case Opcode::Halt:
        saw_halt = true;
        break;
      default:
        return {false, "REJECT_DISALLOWED_OPCODE", matmuls};
    }
  }
  if (!saw_halt) return {false, "REJECT_MISSING_HALT", matmuls};
  if (matmuls == 0 && pure_compute_ops == 0) return {false, "REJECT_NO_COMPUTE", 0};
  return {true, "VERIFIED_OK", matmuls};
}

}  // namespace t81::cli::mcp_detail
