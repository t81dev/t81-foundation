#pragma once

// Freestanding subset of TISC v1.9.0 for the TernaryOS guest: integers, booleans,
// string literals, Option, and Result.
//
// The host T81VM remains the reference. Callers run this interpreter on the
// host first and require agreement with T81VM before trusting a guest result.
// No allocation, no exceptions, no standard library beyond <stdint.h>.

#include <stdint.h>

namespace t81::ternaryos::subset {

inline constexpr uint32_t kMaxInsns = 1024u;
inline constexpr uint32_t kInsnBytes = 20u;
inline constexpr uint32_t kRegs = 243u;
inline constexpr uint32_t kStackWords = 256u;
inline constexpr uint32_t kMaxPrints = 64u;
inline constexpr uint32_t kMaxAdts = 256u;
inline constexpr uint32_t kSymbolBytes = 4096u;
inline constexpr uint32_t kMaxSymbols = 64u;
inline constexpr uint32_t kMaxRender = 8192u;

// Guest store layout. Sector 64 is the directory; payload sectors follow.
inline constexpr uint32_t kDirLba = 64u;
inline constexpr uint32_t kMaxPrograms = 4u;
inline constexpr uint32_t kEntryBytes = 96u;
inline constexpr uint32_t kEntriesOffset = 128u;
inline constexpr uint32_t kNameBytes = 24u;
inline constexpr uint32_t kProgramSectors = 48u;
inline constexpr uint32_t kScriptLba = 320u;
inline constexpr uint32_t kScriptSectors = 16u;
inline constexpr uint32_t kFlagAutorun = 1u;
inline constexpr uint32_t kFlagScript = 2u;
// Directory: 0 "T8SG", 4 count, 8 max_steps, 12 max_stack, 16 max_tier,
// 20 flags, 24 policy digest[64], 88 script length.
// Entry: 0 name[24], 24 lba, 28 insns, 32 fnv1a u64, 40 program digest[32],
// 72 symbol table length.
// Each program slot holds instructions followed at kSymbolOffset by a symbol
// table: count u32, then (length u16, bytes) for each symbol. The checksum
// covers the instructions and then the symbol table.
inline constexpr uint32_t kSymbolOffset = kMaxInsns * kInsnBytes;

enum Tag : uint8_t {
  TagInt = 0,
  TagBool = 1,
  TagSymbol = 4,
  TagOption = 16,
  TagResult = 17,
};

enum Op : uint8_t {
  Nop = 0,
  Halt = 1,
  LoadImm = 2,
  Add = 5,
  Sub = 6,
  Mul = 7,
  Div = 8,
  Mod = 9,
  Jump = 10,
  JumpIfZero = 11,
  Mov = 12,
  Inc = 13,
  Dec = 14,
  Cmp = 15,
  Push = 16,
  Pop = 17,
  TNot = 18,
  TAnd = 19,
  TOr = 20,
  TXor = 21,
  JumpIfNotZero = 25,
  Call = 26,
  Ret = 27,
  TrapInsn = 28,
  SetF = 44,
  MakeOptionSome = 46,
  MakeOptionNone = 47,
  MakeResultOk = 48,
  MakeResultErr = 49,
  OptionIsSome = 50,
  OptionUnwrap = 51,
  ResultIsOk = 52,
  ResultUnwrapOk = 53,
  ResultUnwrapErr = 54,
  Neg = 59,
  JumpIfNegative = 60,
  JumpIfPositive = 61,
  Less = 62,
  LessEqual = 63,
  Greater = 64,
  GreaterEqual = 65,
  Equal = 66,
  NotEqual = 67,
  Print = 98,
  StrLen = 99,
  StrEmpty = 100,
};

enum class Status : uint8_t {
  Ok = 0,
  DecodeFault,
  TypeFault,
  StackFault,
  DivisionFault,
  TrapInstruction,
  Overflow,
  StepLimit,
  OutputLimit,
  HeapLimit,
};

inline const char* status_name(Status s) noexcept {
  switch (s) {
    case Status::Ok:
      return "None";
    case Status::DecodeFault:
      return "DecodeFault";
    case Status::TypeFault:
      return "TypeFault";
    case Status::StackFault:
      return "StackFault";
    case Status::DivisionFault:
      return "DivisionFault";
    case Status::TrapInstruction:
      return "TrapInstruction";
    case Status::Overflow:
      return "Overflow";
    case Status::StepLimit:
      return "StepLimit";
    case Status::OutputLimit:
      return "OutputLimit";
    case Status::HeapLimit:
      return "HeapLimit";
  }
  return "Unknown";
}

struct Insn {
  uint8_t op;
  uint8_t kind;  // TagInt, TagBool, or TagSymbol
  int32_t a;
  int64_t b;
  int32_t c;
};

inline uint64_t read_le(const uint8_t* p, int n) noexcept {
  uint64_t v = 0;
  for (int i = 0; i < n; ++i) v |= static_cast<uint64_t>(p[i]) << (8 * i);
  return v;
}

struct Symbols {
  const uint8_t* data[kMaxSymbols];
  uint32_t len[kMaxSymbols];
  uint32_t count;
};

inline bool decode_symbols(const uint8_t* table, uint32_t size, Symbols& out) noexcept {
  out.count = 0;
  if (size == 0) return true;
  if (size < 4 || size > kSymbolBytes) return false;
  const uint32_t count = static_cast<uint32_t>(read_le(table, 4));
  if (count > kMaxSymbols) return false;
  uint32_t pos = 4;
  for (uint32_t i = 0; i < count; ++i) {
    if (size - pos < 2) return false;
    const uint32_t len = static_cast<uint32_t>(read_le(table + pos, 2));
    pos += 2;
    if (len > size - pos) return false;
    out.data[i] = table + pos;
    out.len[i] = len;
    pos += len;
  }
  out.count = count;
  return pos == size;
}

struct Adt {
  int64_t payload;
  uint8_t tag;
  bool flag;  // Some or Ok
};

struct State {
  int64_t regs[kRegs];
  uint8_t tags[kRegs];
  int64_t stack[kStackWords];
  uint8_t stack_tags[kStackWords];
  uint32_t sp;
  uint32_t pc;
  uint32_t steps;
  uint32_t call_depth;
  uint32_t max_call_depth;
  bool zero;
  bool negative;
  bool positive;
  int64_t prints[kMaxPrints];
  uint8_t print_tags[kMaxPrints];
  uint32_t print_count;
  Status status;
  const Symbols* symbols;
  Adt options[kMaxAdts];
  Adt results[kMaxAdts];
  uint32_t option_count;
  uint32_t result_count;
};


inline void write_le(uint8_t* p, uint64_t v, int n) noexcept {
  for (int i = 0; i < n; ++i) p[i] = static_cast<uint8_t>(v >> (8 * i));
}

inline void encode_insn(const Insn& in, uint8_t* out) noexcept {
  out[0] = in.op;
  out[1] = in.kind;
  out[2] = 0;
  out[3] = 0;
  write_le(out + 4, static_cast<uint32_t>(in.a), 4);
  write_le(out + 8, static_cast<uint64_t>(in.b), 8);
  write_le(out + 16, static_cast<uint32_t>(in.c), 4);
}

inline Insn decode_insn(const uint8_t* p) noexcept {
  Insn in;
  in.op = p[0];
  in.kind = p[1];
  in.a = static_cast<int32_t>(static_cast<uint32_t>(read_le(p + 4, 4)));
  in.b = static_cast<int64_t>(read_le(p + 8, 8));
  in.c = static_cast<int32_t>(static_cast<uint32_t>(read_le(p + 16, 4)));
  return in;
}

inline uint64_t fnv1a(const uint8_t* data, uint32_t len,
                      uint64_t h = UINT64_C(14695981039346656037)) noexcept {
  for (uint32_t i = 0; i < len; ++i) {
    h ^= static_cast<uint64_t>(data[i]);
    h *= UINT64_C(1099511628211);
  }
  return h;
}

// Registers 75..80 are VM system registers and are excluded.
inline bool user_reg(int64_t r) noexcept {
  return (r >= 0 && r < 75) || (r > 80 && r < static_cast<int64_t>(kRegs));
}

inline bool supported(const Insn& in) noexcept {
  if (in.kind > 1u && !(in.kind == TagSymbol && in.op == LoadImm)) return false;
  switch (in.op) {
    case Nop:
    case Halt:
    case Jump:
    case Ret:
    case TrapInsn:
    case JumpIfNegative:
    case JumpIfPositive:
      return true;
    case LoadImm:
    case Inc:
    case Dec:
    case Push:
    case Pop:
    case SetF:
    case Print:
    case MakeOptionNone:
      return user_reg(in.a);
    case JumpIfZero:
    case JumpIfNotZero:
    case Call:
      return user_reg(in.b);
    case Mov:
    case Cmp:
    case TNot:
    case Neg:
    case MakeOptionSome:
    case MakeResultOk:
    case MakeResultErr:
    case OptionIsSome:
    case OptionUnwrap:
    case ResultIsOk:
    case ResultUnwrapOk:
    case ResultUnwrapErr:
    case StrLen:
    case StrEmpty:
      return user_reg(in.a) && user_reg(in.b);
    case Add:
    case Sub:
    case Mul:
    case Div:
    case Mod:
    case TAnd:
    case TOr:
    case TXor:
    case Less:
    case LessEqual:
    case Greater:
    case GreaterEqual:
    case Equal:
    case NotEqual:
      return user_reg(in.a) && user_reg(in.b) && user_reg(in.c);
    default:
      return false;
  }
}

inline void set_flags(State& s, int64_t v) noexcept {
  s.zero = v == 0;
  s.negative = v < 0;
  s.positive = v > 0;
}

inline void set_reg(State& s, int32_t r, int64_t v, uint8_t tag) noexcept {
  if (r == 0) return;
  s.regs[r] = v;
  s.tags[r] = tag;
}

inline int trit(int64_t v) noexcept { return v > 0 ? 1 : (v < 0 ? -1 : 0); }

inline bool checked_add(int64_t x, int64_t y, int64_t& out) noexcept {
  if ((y > 0 && x > INT64_MAX - y) || (y < 0 && x < INT64_MIN - y)) return false;
  out = x + y;
  return true;
}

inline bool checked_sub(int64_t x, int64_t y, int64_t& out) noexcept {
  if ((y < 0 && x > INT64_MAX + y) || (y > 0 && x < INT64_MIN + y)) return false;
  out = x - y;
  return true;
}

inline bool checked_mul(int64_t x, int64_t y, int64_t& out) noexcept {
  if (x == 0 || y == 0) {
    out = 0;
    return true;
  }
  if ((x == -1 && y == INT64_MIN) || (y == -1 && x == INT64_MIN)) return false;
  const int64_t r = static_cast<int64_t>(static_cast<uint64_t>(x) * static_cast<uint64_t>(y));
  if (r / x != y) return false;
  out = r;
  return true;
}

inline bool integer_tag(uint8_t t) noexcept { return t <= TagBool; }

// Session tiers scale the instruction budget; max_tier gets all of max_steps.
inline uint64_t tier_budget(uint64_t max_steps, uint32_t tier, uint32_t max_tier) noexcept {
  if (max_tier == 0) return max_steps;
  const uint64_t b = max_steps * tier / max_tier;
  return b == 0 ? 1 : b;
}

inline bool symbol_ok(const State& s, int64_t h) noexcept {
  return s.symbols != nullptr && h > 0 && h <= static_cast<int64_t>(s.symbols->count);
}

inline const Adt* adt_at(const State& s, uint8_t tag, int64_t h) noexcept {
  const uint32_t n = tag == TagOption ? s.option_count : s.result_count;
  if (h <= 0 || h > static_cast<int64_t>(n)) return nullptr;
  return tag == TagOption ? &s.options[h - 1] : &s.results[h - 1];
}

inline int64_t intern_adt(Adt* table, uint32_t& count, bool flag, uint8_t tag,
                          int64_t payload) noexcept {
  for (uint32_t i = 0; i < count; ++i) {
    if (table[i].flag == flag && table[i].tag == tag && table[i].payload == payload) {
      return static_cast<int64_t>(i) + 1;
    }
  }
  if (count >= kMaxAdts) return 0;
  table[count].payload = payload;
  table[count].tag = tag;
  table[count].flag = flag;
  return static_cast<int64_t>(++count);
}

inline bool compare_values(const State& s, uint8_t tag, int64_t x, int64_t y, int& rel,
                           int depth = 0) noexcept {
  if (depth > 16) return false;
  if (integer_tag(tag)) {
    rel = x < y ? -1 : (x > y ? 1 : 0);
    return true;
  }
  if (tag == TagSymbol) {
    if (!symbol_ok(s, x) || !symbol_ok(s, y)) return false;
    const uint8_t* a = s.symbols->data[x - 1];
    const uint8_t* b = s.symbols->data[y - 1];
    const uint32_t la = s.symbols->len[x - 1];
    const uint32_t lb = s.symbols->len[y - 1];
    for (uint32_t i = 0; i < la && i < lb; ++i) {
      if (a[i] != b[i]) {
        rel = a[i] < b[i] ? -1 : 1;
        return true;
      }
    }
    rel = la < lb ? -1 : (la > lb ? 1 : 0);
    return true;
  }
  const Adt* a = adt_at(s, tag, x);
  const Adt* b = adt_at(s, tag, y);
  if (a == nullptr || b == nullptr) return false;
  if (a->flag != b->flag) {
    rel = a->flag ? 1 : -1;
    return true;
  }
  if (tag == TagOption && !a->flag) {
    rel = 0;
    return true;
  }
  if (a->tag != b->tag) return false;
  return compare_values(s, a->tag, a->payload, b->payload, rel, depth + 1);
}

struct Render {
  uint8_t* out;
  uint32_t cap;
  uint32_t len;
  bool full;
};

inline void render_byte(Render& r, uint8_t c) noexcept {
  if (r.len >= r.cap) {
    r.full = true;
    return;
  }
  r.out[r.len++] = c;
}

inline void render_text(Render& r, const char* t) noexcept {
  while (*t != '\0') render_byte(r, static_cast<uint8_t>(*t++));
}

inline bool render_value(const State& s, uint8_t tag, int64_t v, Render& r, int depth = 0) noexcept {
  if (depth > 8) return false;
  if (tag == TagBool) {
    render_text(r, v != 0 ? "true" : "false");
    return true;
  }
  if (tag == TagInt) {
    uint64_t u = v < 0 ? static_cast<uint64_t>(0) - static_cast<uint64_t>(v)
                       : static_cast<uint64_t>(v);
    if (v < 0) render_byte(r, '-');
    char digits[24];
    int n = 0;
    do {
      digits[n++] = static_cast<char>('0' + u % 10u);
      u /= 10u;
    } while (u != 0);
    while (n > 0) render_byte(r, static_cast<uint8_t>(digits[--n]));
    return true;
  }
  if (tag == TagSymbol) {
    if (!symbol_ok(s, v)) return false;
    for (uint32_t i = 0; i < s.symbols->len[v - 1]; ++i) render_byte(r, s.symbols->data[v - 1][i]);
    return true;
  }
  const Adt* a = adt_at(s, tag, v);
  if (a == nullptr) return false;
  if (tag == TagOption && !a->flag) {
    render_text(r, "None");
    return true;
  }
  render_text(r, tag == TagOption ? "Some(" : (a->flag ? "Ok(" : "Err("));
  if (!render_value(s, a->tag, a->payload, r, depth + 1)) return false;
  render_byte(r, ')');
  return true;
}

inline Status run(const Insn* code, uint32_t count, uint32_t max_steps, uint32_t max_stack,
                  State& s, const Symbols* symbols = nullptr) noexcept {
  s.symbols = symbols;
  s.option_count = 0;
  s.result_count = 0;
  for (uint32_t i = 0; i < kRegs; ++i) {
    s.regs[i] = 0;
    s.tags[i] = 0;
  }
  s.sp = 0;
  s.pc = 0;
  s.steps = 0;
  s.call_depth = 0;
  s.max_call_depth = 0;
  s.zero = false;
  s.negative = false;
  s.positive = false;
  s.print_count = 0;
  s.status = Status::Ok;
  if (max_stack > kStackWords) max_stack = kStackWords;
  if (count == 0 || count > kMaxInsns) return s.status = Status::DecodeFault;
  for (uint32_t i = 0; i < count; ++i) {
    if (!supported(code[i])) return s.status = Status::DecodeFault;
    if (code[i].kind == TagSymbol && !symbol_ok(s, code[i].b)) {
      return s.status = Status::DecodeFault;
    }
  }

  auto store = [&](int32_t r, int64_t v) {
    set_reg(s, r, v, 0);
    set_flags(s, v);
  };
  auto direct = [&](int32_t r, int64_t v) {
    s.regs[r] = v;
    s.tags[r] = 0;
    set_flags(s, v);
  };
  auto jump = [&](int64_t target) -> bool {
    if (target < 0 || target > static_cast<int64_t>(count)) return false;
    s.pc = static_cast<uint32_t>(target);
    return true;
  };
  auto push = [&](int64_t v, uint8_t tag) -> bool {
    if (s.sp >= max_stack) return false;
    s.stack[s.sp] = v;
    s.stack_tags[s.sp] = tag;
    ++s.sp;
    return true;
  };

  while (s.pc < count) {
    if (s.steps >= max_steps) return s.status = Status::StepLimit;
    const Insn& in = code[s.pc++];
    ++s.steps;
    int64_t r = 0;
    switch (in.op) {
      case Inc:
      case Dec:
        if (!integer_tag(s.tags[in.a])) return s.status = Status::TypeFault;
        break;
      case Neg:
        if (!integer_tag(s.tags[in.b])) return s.status = Status::TypeFault;
        break;
      case Add:
      case Sub:
      case Mul:
      case Div:
      case Mod:
        if (!integer_tag(s.tags[in.b]) || !integer_tag(s.tags[in.c])) {
          return s.status = Status::TypeFault;
        }
        break;
      default:
        break;
    }
    switch (in.op) {
      case Nop:
        break;
      case Halt:
        return s.status;
      case LoadImm:
        set_reg(s, in.a, in.b, in.kind);
        set_flags(s, s.regs[in.a]);
        break;
      case Mov:
        set_reg(s, in.a, s.regs[in.b], s.tags[in.b]);
        set_flags(s, s.regs[in.a]);
        break;
      case Inc:
        if (!checked_add(s.regs[in.a], 1, r)) return s.status = Status::Overflow;
        store(in.a, r);
        break;
      case Dec:
        if (!checked_sub(s.regs[in.a], 1, r)) return s.status = Status::Overflow;
        store(in.a, r);
        break;
      case Add:
        if (!checked_add(s.regs[in.b], s.regs[in.c], r)) return s.status = Status::Overflow;
        store(in.a, r);
        break;
      case Sub:
        if (!checked_sub(s.regs[in.b], s.regs[in.c], r)) return s.status = Status::Overflow;
        store(in.a, r);
        break;
      case Mul:
        if (!checked_mul(s.regs[in.b], s.regs[in.c], r)) return s.status = Status::Overflow;
        store(in.a, r);
        break;
      case Div:
      case Mod: {
        const int64_t x = s.regs[in.b];
        const int64_t y = s.regs[in.c];
        if (y == 0) return s.status = Status::DivisionFault;
        if (x == INT64_MIN && y == -1) {
          if (in.op == Div) return s.status = Status::Overflow;
          store(in.a, 0);
          break;
        }
        store(in.a, in.op == Div ? x / y : x % y);
        break;
      }
      case Neg:
        if (s.regs[in.b] == INT64_MIN) return s.status = Status::Overflow;
        store(in.a, -s.regs[in.b]);
        break;
      case Jump:
        if (!jump(in.a)) return s.status = Status::DecodeFault;
        break;
      case JumpIfZero:
        if (s.regs[in.b] == 0 && !jump(in.a)) return s.status = Status::DecodeFault;
        break;
      case JumpIfNotZero:
        if (s.regs[in.b] != 0 && !jump(in.a)) return s.status = Status::DecodeFault;
        break;
      case JumpIfNegative:
        if (s.negative && !jump(in.a)) return s.status = Status::DecodeFault;
        break;
      case JumpIfPositive:
        if (s.positive && !jump(in.a)) return s.status = Status::DecodeFault;
        break;
      case Less:
      case LessEqual:
      case Greater:
      case GreaterEqual:
      case Equal:
      case NotEqual: {
        const uint8_t tb = s.tags[in.b];
        const uint8_t tc = s.tags[in.c];
        if (!(integer_tag(tb) && integer_tag(tc)) && tb != tc) return s.status = Status::TypeFault;
        int rel = 0;
        if (!compare_values(s, tb, s.regs[in.b], s.regs[in.c], rel)) {
          return s.status = Status::DecodeFault;
        }
        bool res = false;
        switch (in.op) {
          case Less:
            res = rel < 0;
            break;
          case LessEqual:
            res = rel <= 0;
            break;
          case Greater:
            res = rel > 0;
            break;
          case GreaterEqual:
            res = rel >= 0;
            break;
          case Equal:
            res = rel == 0;
            break;
          default:
            res = rel != 0;
            break;
        }
        direct(in.a, res ? 1 : 0);
        break;
      }
      case Cmp: {
        const uint8_t ta = s.tags[in.a];
        const uint8_t tb = s.tags[in.b];
        if (!(integer_tag(ta) && integer_tag(tb)) && ta != tb) return s.status = Status::TypeFault;
        int rel = 0;
        if (!compare_values(s, ta, s.regs[in.a], s.regs[in.b], rel)) {
          return s.status = Status::DecodeFault;
        }
        set_flags(s, rel);
        break;
      }
      case SetF:
        store(in.a, s.negative ? -1 : (s.zero ? 0 : 1));
        break;
      case Push:
        if (!push(s.regs[in.a], s.tags[in.a])) return s.status = Status::StackFault;
        break;
      case Pop:
        if (s.sp == 0) return s.status = Status::StackFault;
        --s.sp;
        s.regs[in.a] = s.stack[s.sp];
        s.tags[in.a] = s.stack_tags[s.sp];
        set_flags(s, s.regs[in.a]);
        break;
      case TNot:
        direct(in.a, -trit(s.regs[in.b]));
        break;
      case TAnd:
      case TOr:
      case TXor: {
        const int x = trit(s.regs[in.b]);
        const int y = trit(s.regs[in.c]);
        int t = 0;
        if (in.op == TAnd) {
          t = x < y ? x : y;
        } else if (in.op == TOr) {
          t = x > y ? x : y;
        } else {
          t = x - y;
          if (t > 1) t = -1;
          if (t < -1) t = 1;
        }
        direct(in.a, t);
        break;
      }
      case Call: {
        const int64_t target = s.regs[in.b];
        if (target < 0 || target > static_cast<int64_t>(count)) {
          return s.status = Status::DecodeFault;
        }
        if (!push(static_cast<int64_t>(s.pc), 0)) return s.status = Status::StackFault;
        ++s.call_depth;
        if (s.call_depth > s.max_call_depth) s.max_call_depth = s.call_depth;
        s.pc = static_cast<uint32_t>(target);
        break;
      }
      case Ret:
        if (s.sp == 0) return s.status = Status::StackFault;
        --s.sp;
        if (s.stack_tags[s.sp] != 0) return s.status = Status::TypeFault;
        if (!jump(static_cast<int32_t>(s.stack[s.sp]))) return s.status = Status::DecodeFault;
        if (s.call_depth > 0) --s.call_depth;
        break;
      case TrapInsn:
        return s.status = Status::TrapInstruction;
      case MakeOptionSome:
      case MakeOptionNone:
      case MakeResultOk:
      case MakeResultErr: {
        const bool option = in.op == MakeOptionSome || in.op == MakeOptionNone;
        const bool none = in.op == MakeOptionNone;
        const int64_t h = intern_adt(option ? s.options : s.results,
                                     option ? s.option_count : s.result_count,
                                     in.op == MakeOptionSome || in.op == MakeResultOk,
                                     none ? static_cast<uint8_t>(TagInt) : s.tags[in.b],
                                     none ? 0 : s.regs[in.b]);
        if (h == 0) return s.status = Status::HeapLimit;
        s.regs[in.a] = h;
        s.tags[in.a] = option ? TagOption : TagResult;
        set_flags(s, h);
        break;
      }
      case OptionIsSome:
      case OptionUnwrap:
      case ResultIsOk:
      case ResultUnwrapOk:
      case ResultUnwrapErr: {
        const uint8_t want =
            (in.op == OptionIsSome || in.op == OptionUnwrap) ? TagOption : TagResult;
        if (s.tags[in.b] != want) return s.status = Status::TypeFault;
        const Adt* a = adt_at(s, want, s.regs[in.b]);
        if (a == nullptr) return s.status = Status::DecodeFault;
        if (in.op == OptionIsSome || in.op == ResultIsOk) {
          set_reg(s, in.a, a->flag ? 1 : 0, TagInt);
        } else {
          if (a->flag != (in.op != ResultUnwrapErr)) return s.status = Status::DecodeFault;
          set_reg(s, in.a, a->payload, a->tag);
        }
        set_flags(s, s.regs[in.a]);
        break;
      }
      case StrLen:
      case StrEmpty: {
        const int64_t h = s.regs[in.b];
        if (s.tags[in.b] != TagSymbol || !symbol_ok(s, h)) return s.status = Status::DecodeFault;
        const uint32_t len = s.symbols->len[h - 1];
        if (in.op == StrLen) {
          direct(in.a, len);
        } else {
          s.regs[in.a] = len == 0 ? 1 : 0;
          s.tags[in.a] = TagBool;
          set_flags(s, s.regs[in.a]);
        }
        break;
      }
      case Print:
        if (s.print_count >= kMaxPrints) return s.status = Status::OutputLimit;
        s.prints[s.print_count] = s.regs[in.a];
        s.print_tags[s.print_count] = s.tags[in.a];
        ++s.print_count;
        break;
      default:
        return s.status = Status::DecodeFault;
    }
    // The VM resynchronizes R0 after every instruction.
    s.regs[0] = 0;
    s.tags[0] = 0;
  }
  return s.status;
}

}  // namespace t81::ternaryos::subset
