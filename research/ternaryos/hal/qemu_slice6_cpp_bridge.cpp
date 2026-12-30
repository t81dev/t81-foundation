// ternaryos/hal/qemu_slice6_cpp_bridge.cpp
//
// Freestanding C++ kernel bridge for QEMU AArch64 bare-metal.
//
// Called from qemu_bare_kernel_entry() (qemu_slice6_bare_kernel.c) after
// ExitBootServices.  Provides the T81 governance banner and an interactive
// t81> prompt over the PL011 serial console without requiring a hosted C++
// standard-library environment.
//
// Compilation constraints:
//   -ffreestanding  -fno-exceptions  -fno-rtti  -fno-use-cxa-atexit
//   -nostdlib
//   --target=aarch64-pc-windows-msvc  (PE32+ for EDK2 loader)
//
// No dynamic allocation; no C++ runtime; no libcxx headers.  Only language-
// level C++ and the freestanding subset of <stdint.h>.
//
// On hosted (macOS / x86-64) builds the AArch64-only MMIO blocks compile to
// no-ops and the function returns immediately so unit tests can link it.
//
// RFC-00B3 §3.9 (QEMU lane), RFC-00B0 §4.4 (ethics-first boot).

#include <stdint.h>

#include "../shell/command_catalog.hpp"
#include "../shell/shared_command_core.hpp"
#include "../../../runtime/kernel/axion/shell/tisc_subset.hpp"

// ── QEMU virt AArch64 memory map ─────────────────────────────────────────────

static constexpr uint64_t kPl011Base     = UINT64_C(0x09000000);
static constexpr uint32_t kPl011DR       = 0x000u;  // Data Register
static constexpr uint32_t kPl011FR       = 0x018u;  // Flag Register
static constexpr uint32_t kPl011FRtxff   = (1u << 5);  // TX FIFO full
static constexpr uint32_t kPl011FRRXFE   = (1u << 4);  // RX FIFO empty

// ── MMIO helpers ─────────────────────────────────────────────────────────────

static inline void mmio_write32(uint64_t base, uint32_t off, uint32_t val) noexcept {
#if defined(__aarch64__) && !defined(__APPLE__)
  *reinterpret_cast<volatile uint32_t*>(static_cast<uintptr_t>(base + off)) = val;
#else
  (void)base; (void)off; (void)val;
#endif
}

static inline uint32_t mmio_read32(uint64_t base, uint32_t off) noexcept {
#if defined(__aarch64__) && !defined(__APPLE__)
  return *reinterpret_cast<const volatile uint32_t*>(
      static_cast<uintptr_t>(base + off));
#else
  (void)base; (void)off;
  return 0u;
#endif
}

// ── PL011 TX / RX ────────────────────────────────────────────────────────────

static void pl011_putchar(char c) noexcept {
  while (mmio_read32(kPl011Base, kPl011FR) & kPl011FRtxff) {
#if defined(__aarch64__) && !defined(__APPLE__)
    __asm__ volatile("yield" ::: "memory");
#endif
  }
  mmio_write32(kPl011Base, kPl011DR,
               static_cast<uint32_t>(static_cast<unsigned char>(c)));
}

static void pl011_puts(const char* s) noexcept {
  while (*s) pl011_putchar(*s++);
}

static unsigned long long cstr_len(const char* s) noexcept {
  unsigned long long len = 0u;
  while (s[len] != '\0') ++len;
  return len;
}

static void pl011_puts_text_block(const char* s) noexcept {
  while (*s) {
    if (*s == '\n') {
      pl011_puts("\r\n");
    } else {
      pl011_putchar(*s);
    }
    ++s;
  }
}

static void cmd_builtin_text(t81::ternaryos::ShellBuiltinCommand command) noexcept {
  const auto view =
      t81::ternaryos::shell_builtin_view(
          command, t81::ternaryos::ShellSurface::FreestandingSlice6);
  if (view.kind != t81::ternaryos::ShellBuiltinViewKind::TextBlock || view.text == nullptr) {
    return;
  }
  pl011_puts("  ");
  pl011_puts_text_block(view.text);
  pl011_puts("\r\n");
}

static bool pl011_rx_ready() noexcept {
  return !(mmio_read32(kPl011Base, kPl011FR) & kPl011FRRXFE);
}

static int pl011_getchar() noexcept {
  if (!pl011_rx_ready()) return -1;
  return static_cast<int>(mmio_read32(kPl011Base, kPl011DR) & 0xFFu);
}

// ── Virtio-blk MMIO probe ────────────────────────────────────────────────────
// Probe the second virtio MMIO slot for the CanonFS block device.
//
// QEMU virt allocates virtio-mmio slots top-down (highest slot first).
// With 32 slots (0x0A000000 + N*0x200) and two virtio-blk-device instances:
//   Slot 31 (0x0A003E00): first  device added = FAT32 boot disk
//   Slot 30 (0x0A003C00): second device added = CanonFS raw block store
//
// This is confirmed by the EDK2 BdsDxe boot log:
//   Boot0001: VenHw(…,003C000A…) → No EFI found  (CanonFS store, slot 30)
//   Boot0002: VenHw(…,003E000A…) → BOOTAA64.EFI  (boot disk, slot 31)
//
// Only checks the magic / version / device-ID registers — does not
// initialise the queue (the full driver lives in VirtioBlkMmioDevice).
// Used only to select the banner text; the hosted C++ kernel does the
// full initialisation through IBlockDevice.

static constexpr uint64_t kVirtioMmioBase = UINT64_C(0x0A003C00);

enum class CanonFsProbeStatus : uint8_t {
  NotRun = 0,
  Ok,
  FailFeatureNegotiation,
  FailQueueTooSmall,
  FailLba0Read,
  FailLba0Magic,
  FailLba1Write,
  FailLba1ReadBack,
  FailLba1Mismatch,
};

static CanonFsProbeStatus s_canonfs_probe_status = CanonFsProbeStatus::NotRun;

static const char* canonfs_probe_status_text(CanonFsProbeStatus status) noexcept {
  switch (status) {
    case CanonFsProbeStatus::NotRun:                 return "not-run";
    case CanonFsProbeStatus::Ok:                     return "ok";
    case CanonFsProbeStatus::FailFeatureNegotiation: return "fail(feature-negotiation)";
    case CanonFsProbeStatus::FailQueueTooSmall:      return "fail(queue-too-small)";
    case CanonFsProbeStatus::FailLba0Read:           return "fail(lba0-read)";
    case CanonFsProbeStatus::FailLba0Magic:          return "fail(lba0-magic)";
    case CanonFsProbeStatus::FailLba1Write:          return "fail(lba1-write)";
    case CanonFsProbeStatus::FailLba1ReadBack:       return "fail(lba1-read-back)";
    case CanonFsProbeStatus::FailLba1Mismatch:       return "fail(lba1-mismatch)";
  }
  return "unknown";
}

static bool probe_virtio_blk_bare() noexcept {
#if defined(__aarch64__) && !defined(__APPLE__)
  const uint32_t magic = mmio_read32(kVirtioMmioBase, 0x000u);
  const uint32_t ver   = mmio_read32(kVirtioMmioBase, 0x004u);
  const uint32_t devid = mmio_read32(kVirtioMmioBase, 0x008u);
  return magic == 0x74726976u && ver == 2u && devid == 2u;
#else
  return false;
#endif
}

// ── Virtio-blk I/O probe (AArch64, modern MMIO transport) ────────────────────
// Full virtio queue initialisation + 3-step I/O test:
//   1. READ  LBA 0 → verify CST1 magic
//   2. WRITE known pattern to LBA 1
//   3. READ  LBA 1 → byte-compare round-trip
// Called once from qemu_cpp_bridge_entry() when s_has_blk is true.
// Emits [axion] canonfs: I/O probe OK/FAIL banner.

static constexpr int kVQSize = 4;  // queue depth — power-of-2, ≥3 (descs/req)

// Virtio-mmio register offsets (spec 1.0 §4.2.2, modern transport).
static constexpr uint32_t kVR_Status      = 0x070u;
static constexpr uint32_t kVR_DrvFeatSel  = 0x024u;
static constexpr uint32_t kVR_DrvFeatures = 0x020u;
static constexpr uint32_t kVR_QueueSel    = 0x030u;
static constexpr uint32_t kVR_QueueNumMax = 0x034u;
static constexpr uint32_t kVR_QueueNum    = 0x038u;
static constexpr uint32_t kVR_QueueReady  = 0x044u;
static constexpr uint32_t kVR_QueueNotify = 0x050u;
static constexpr uint32_t kVR_QueueDescLo = 0x080u;
static constexpr uint32_t kVR_QueueDescHi = 0x084u;
static constexpr uint32_t kVR_QueueDrvLo  = 0x090u;
static constexpr uint32_t kVR_QueueDrvHi  = 0x094u;
static constexpr uint32_t kVR_QueueDevLo  = 0x0A0u;
static constexpr uint32_t kVR_QueueDevHi  = 0x0A4u;

static constexpr uint32_t kVS_Ack         = 0x01u;
static constexpr uint32_t kVS_Driver      = 0x02u;
static constexpr uint32_t kVS_DriverOk    = 0x04u;
static constexpr uint32_t kVS_FeaturesOk  = 0x08u;

static constexpr uint16_t kVD_Next        = 0x0001u;
static constexpr uint16_t kVD_Write       = 0x0002u;

static constexpr uint32_t kBlkIn          = 0u;  // device→memory (read)
static constexpr uint32_t kBlkOut         = 1u;  // memory→device (write)

struct VirtqDesc { uint64_t addr; uint32_t len; uint16_t flags; uint16_t next; };
struct VirtqAvail { uint16_t flags; uint16_t idx; uint16_t ring[kVQSize]; };
struct VirtqUsedElem { uint32_t id; uint32_t len; };
struct VirtqUsed  { uint16_t flags; uint16_t idx; VirtqUsedElem ring[kVQSize]; };
struct VirtioBlkReqHdr { uint32_t type; uint32_t reserved; uint64_t sector; };

// Static virtio queue data — resides in BSS (zero at startup, identity-mapped).
alignas(16)  static VirtqDesc       s_vq_desc[kVQSize];
alignas(2)   static VirtqAvail      s_vq_avail;
alignas(4)   static VirtqUsed       s_vq_used;
alignas(16)  static VirtioBlkReqHdr s_blk_req;
alignas(512) static uint8_t         s_sector_buf[512];
static uint8_t s_blk_status;

static inline void aarch64_dsb() noexcept {
#if defined(__aarch64__) && !defined(__APPLE__)
  __asm__ volatile("dsb sy" ::: "memory");
#endif
}

// Submit one virtio-blk request and poll for completion.
static bool vblk_do_io(uint32_t type, uint64_t lba) noexcept {
  s_blk_req.type     = type;
  s_blk_req.reserved = 0u;
  s_blk_req.sector   = lba;
  s_blk_status       = 0xFFu;

  s_vq_desc[0] = { reinterpret_cast<uint64_t>(&s_blk_req),
                   static_cast<uint32_t>(sizeof(s_blk_req)),
                   kVD_Next, 1u };
  s_vq_desc[1] = { reinterpret_cast<uint64_t>(s_sector_buf), 512u,
                   static_cast<uint16_t>(kVD_Next |
                     (type == kBlkIn ? kVD_Write : 0u)), 2u };
  s_vq_desc[2] = { reinterpret_cast<uint64_t>(&s_blk_status), 1u,
                   kVD_Write, 0u };

  const uint16_t old_used = s_vq_used.idx;
  s_vq_avail.ring[s_vq_avail.idx % kVQSize] = 0u;
  aarch64_dsb();
  s_vq_avail.idx = static_cast<uint16_t>(s_vq_avail.idx + 1u);
  aarch64_dsb();
  mmio_write32(kVirtioMmioBase, kVR_QueueNotify, 0u);
  aarch64_dsb();

  for (uint32_t i = 0u; i < 2000000u; ++i) {
    aarch64_dsb();
    if (s_vq_used.idx != old_used) break;
#if defined(__aarch64__) && !defined(__APPLE__)
    __asm__ volatile("yield" ::: "memory");
#endif
  }
  return (s_vq_used.idx != old_used) && (s_blk_status == 0u);
}

static void canonfs_io_probe() noexcept {
  const uint64_t mmio = kVirtioMmioBase;
  s_canonfs_probe_status = CanonFsProbeStatus::NotRun;

  // Reset → ACK → DRIVER → negotiate features (none) → FEATURES_OK.
  mmio_write32(mmio, kVR_Status, 0u);
  aarch64_dsb();
  mmio_write32(mmio, kVR_Status, kVS_Ack | kVS_Driver);
  mmio_write32(mmio, kVR_DrvFeatSel, 0u);
  mmio_write32(mmio, kVR_DrvFeatures, 0u);
  mmio_write32(mmio, kVR_Status, kVS_Ack | kVS_Driver | kVS_FeaturesOk);
  aarch64_dsb();
  if (!(mmio_read32(mmio, kVR_Status) & kVS_FeaturesOk)) {
    s_canonfs_probe_status = CanonFsProbeStatus::FailFeatureNegotiation;
    pl011_puts("[axion] canonfs: I/O probe FAIL (feature negotiation)\r\n");
    return;
  }

  // Queue 0 setup.
  mmio_write32(mmio, kVR_QueueSel, 0u);
  if (mmio_read32(mmio, kVR_QueueNumMax) < static_cast<uint32_t>(kVQSize)) {
    s_canonfs_probe_status = CanonFsProbeStatus::FailQueueTooSmall;
    pl011_puts("[axion] canonfs: I/O probe FAIL (queue too small)\r\n");
    return;
  }
  mmio_write32(mmio, kVR_QueueNum, static_cast<uint32_t>(kVQSize));

  const uint64_t desc_pa  = reinterpret_cast<uint64_t>(s_vq_desc);
  const uint64_t avail_pa = reinterpret_cast<uint64_t>(&s_vq_avail);
  const uint64_t used_pa  = reinterpret_cast<uint64_t>(&s_vq_used);
  mmio_write32(mmio, kVR_QueueDescLo, static_cast<uint32_t>(desc_pa));
  mmio_write32(mmio, kVR_QueueDescHi, static_cast<uint32_t>(desc_pa  >> 32));
  mmio_write32(mmio, kVR_QueueDrvLo,  static_cast<uint32_t>(avail_pa));
  mmio_write32(mmio, kVR_QueueDrvHi,  static_cast<uint32_t>(avail_pa >> 32));
  mmio_write32(mmio, kVR_QueueDevLo,  static_cast<uint32_t>(used_pa));
  mmio_write32(mmio, kVR_QueueDevHi,  static_cast<uint32_t>(used_pa  >> 32));
  mmio_write32(mmio, kVR_QueueReady, 1u);

  // DRIVER_OK — device is live.
  mmio_write32(mmio, kVR_Status,
               kVS_Ack | kVS_Driver | kVS_FeaturesOk | kVS_DriverOk);
  aarch64_dsb();

  // LBA 0 READ → check CST1 magic.
  for (int i = 0; i < 512; ++i) s_sector_buf[i] = 0u;
  if (!vblk_do_io(kBlkIn, 0u)) {
    s_canonfs_probe_status = CanonFsProbeStatus::FailLba0Read;
    pl011_puts("[axion] canonfs: I/O probe FAIL (LBA0 read error)\r\n");
    return;
  }
  if (s_sector_buf[0] != 'C' || s_sector_buf[1] != 'S' ||
      s_sector_buf[2] != 'T' || s_sector_buf[3] != '1') {
    s_canonfs_probe_status = CanonFsProbeStatus::FailLba0Magic;
    pl011_puts("[axion] canonfs: I/O probe FAIL (LBA0 bad magic)\r\n");
    return;
  }

  // LBA 1 WRITE known pattern.
  for (int i = 0; i < 512; ++i)
    s_sector_buf[i] = static_cast<uint8_t>(0xA5u ^ static_cast<uint8_t>(i));
  if (!vblk_do_io(kBlkOut, 1u)) {
    s_canonfs_probe_status = CanonFsProbeStatus::FailLba1Write;
    pl011_puts("[axion] canonfs: I/O probe FAIL (LBA1 write error)\r\n");
    return;
  }

  // LBA 1 READ back and verify.
  for (int i = 0; i < 512; ++i) s_sector_buf[i] = 0u;
  if (!vblk_do_io(kBlkIn, 1u)) {
    s_canonfs_probe_status = CanonFsProbeStatus::FailLba1ReadBack;
    pl011_puts("[axion] canonfs: I/O probe FAIL (LBA1 read-back error)\r\n");
    return;
  }
  for (int i = 0; i < 512; ++i) {
    if (s_sector_buf[i] !=
        static_cast<uint8_t>(0xA5u ^ static_cast<uint8_t>(i))) {
      s_canonfs_probe_status = CanonFsProbeStatus::FailLba1Mismatch;
      pl011_puts("[axion] canonfs: I/O probe FAIL (LBA1 mismatch)\r\n");
      return;
    }
  }

  s_canonfs_probe_status = CanonFsProbeStatus::Ok;
  pl011_puts("[axion] canonfs: I/O probe OK"
             " (LBA0 magic=CST1, LBA1 round-trip pass)\r\n");
}

// ── CanonFS I/O wrappers (used by canon_exec_loader.cpp) ─────────────────────
// These thin wrappers expose the static vblk_do_io() and s_sector_buf to other
// TUs.  The queue must already be initialised by canonfs_io_probe() before
// these are called.

extern "C" bool canon_store_read_lba(uint64_t lba) noexcept {
  return vblk_do_io(kBlkIn, lba);
}

extern "C" const uint8_t* canon_store_sector_buf() noexcept {
  return s_sector_buf;
}

// ── ARM generic timer ────────────────────────────────────────────────────────
// CNTPCT_EL0 (physical counter) and CNTFRQ_EL0 (frequency in Hz) are
// accessible from EL1 without additional configuration on QEMU virt.
// Typical QEMU value: 62 500 000 Hz.

static uint64_t read_cntpct() noexcept {
#if defined(__aarch64__) && !defined(__APPLE__)
  uint64_t v;
  __asm__ volatile("mrs %0, cntpct_el0" : "=r"(v));
  return v;
#else
  return 0;
#endif
}

static uint64_t read_cntfrq() noexcept {
#if defined(__aarch64__) && !defined(__APPLE__)
  uint64_t v;
  __asm__ volatile("mrs %0, cntfrq_el0" : "=r"(v));
  return v > 0 ? v : 1;
#else
  return 1;  // avoid div-by-zero on hosted builds
#endif
}

// ── String helpers (no stdlib) ───────────────────────────────────────────────

static bool str_eq(const char* a, const char* b) noexcept {
  while (*a && *b && *a == *b) { ++a; ++b; }
  return *a == *b;
}

static bool str_starts_with(const char* s, const char* prefix) noexcept {
  while (*prefix) {
    if (*s++ != *prefix++) return false;
  }
  return true;
}

static const char* str_trim(const char* s) noexcept {
  while (*s == ' ') ++s;
  return s;
}

static const char* str_after_token(const char* s) noexcept {
  while (*s && *s != ' ') ++s;
  while (*s == ' ') ++s;
  return s;
}

static bool parse_u32(const char* s, uint32_t* out) noexcept {
  s = str_trim(s);
  if (*s == '\0') return false;
  uint32_t value = 0u;
  while (*s >= '0' && *s <= '9') {
    value = value * 10u + static_cast<uint32_t>(*s - '0');
    ++s;
  }
  if (*str_trim(s) != '\0') return false;
  *out = value;
  return true;
}

// Render uint64_t as decimal into caller buffer (bufsz >= 21).
// Returns pointer into buf at the start of the rendered string.
static const char* u64_dec(uint64_t v, char* buf, int bufsz) noexcept {
  buf[bufsz - 1] = '\0';
  int i = bufsz - 2;
  if (v == 0) {
    buf[i--] = '0';
  } else {
    while (v > 0 && i >= 0) {
      buf[i--] = static_cast<char>('0' + v % 10);
      v /= 10;
    }
  }
  return &buf[i + 1];
}

static const char* u64_hex(uint64_t v, char* buf, int bufsz) noexcept {
  static constexpr char kHex[] = "0123456789abcdef";
  if (bufsz < 3) return "";
  buf[bufsz - 1] = '\0';
  int i = bufsz - 2;
  if (v == 0) {
    buf[i--] = '0';
  } else {
    while (v > 0 && i >= 2) {
      buf[i--] = kHex[static_cast<int>(v & 0xFu)];
      v >>= 4;
    }
  }
  buf[i--] = 'x';
  buf[i] = '0';
  return &buf[i];
}

static uint64_t fnv1a64(const uint8_t* data, uint32_t len) noexcept {
  uint64_t h = UINT64_C(14695981039346656037);
  for (uint32_t i = 0; i < len; ++i) {
    h ^= static_cast<uint64_t>(data[i]);
    h *= UINT64_C(1099511628211);
  }
  return h;
}

// ── Freestanding thread table ─────────────────────────────────────────────────
// Mirrors KernelRuntimeState::thread_runtime without heap allocation.
// Kernel thread (tid=1) is registered at bridge entry.

enum class FsThreadState : uint8_t { Empty = 0, Running = 1, Ready = 2, Blocked = 3 };

struct FsThread {
  uint32_t      tid        = 0;
  FsThreadState state      = FsThreadState::Empty;
  uint64_t      tick_count = 0;
};

static constexpr int kMaxFsThreads = 8;
static FsThread  s_threads[kMaxFsThreads];
static int       s_thread_count   = 0;
static int       s_current_thread = 0;

// ── Live kernel counters ──────────────────────────────────────────────────────
// Mirrors KernelRuntimeState::Counters for the freestanding bridge context.

static uint64_t s_boot_cntpct    = 0;  // captured at bridge entry
static uint64_t s_cmd_count      = 0;  // commands dispatched
static uint64_t s_loop_iters     = 0;  // priority-dispatch loop iterations
static uint64_t s_tick_count     = 0;  // scheduler tick calls
static uint64_t s_sched_switches = 0;  // thread context switches
static uint64_t s_interrupt_count = 0; // serial RX events (our interrupt source)
static uint64_t s_timer_irqs     = 0;  // hardware timer IRQ count (GICv3 PPI30)
static bool     s_has_blk        = false;
static bool     s_el0_page_isolated = false;
static bool     s_el0_init_ok = false;
static bool     s_el0_kernel_call_bridge_ok = false;
static uint32_t s_shell_tier = 1u;
static bool     s_shell_exit_requested = false;

enum class ShellPath : uint8_t { Root = 0, Refs = 1, Objects = 2 };
static ShellPath s_shell_path = ShellPath::Root;

static const char* shell_path_text(ShellPath path) noexcept {
  switch (path) {
    case ShellPath::Root: return "/";
    case ShellPath::Refs: return "/refs";
    case ShellPath::Objects: return "/objects";
  }
  return "/";
}

static bool parse_shell_path(const char* text, ShellPath current, ShellPath* out) noexcept {
  text = str_trim(text);
  if (*text == '\0' || str_eq(text, ".")) {
    *out = current;
    return true;
  }
  if (str_eq(text, "/")) {
    *out = ShellPath::Root;
    return true;
  }
  if (str_eq(text, "..")) {
    *out = ShellPath::Root;
    return true;
  }
  if (str_eq(text, "refs") || str_eq(text, "/refs")) {
    *out = ShellPath::Refs;
    return true;
  }
  if (str_eq(text, "objects") || str_eq(text, "/objects")) {
    *out = ShellPath::Objects;
    return true;
  }
  return false;
}

struct CanonFsArtifact {
  const char* alias;
  uint64_t    lba;
  uint8_t     t81x_version;
  bool        runnable;
};

static constexpr CanonFsArtifact kCanonFsArtifacts[] = {
  {"proc-stub",            3u, 1u, true},
  {"ipc-a",                4u, 1u, false},
  {"ipc-b",                5u, 1u, false},
  {"sched-a",              6u, 1u, false},
  {"sched-b",              7u, 1u, false},
  {"wait-test",            8u, 2u, true},
  {"wait-test-manifest",   9u, 0u, false},
  {"irq-wake",            10u, 2u, false},
  {"device-filter",       11u, 2u, false},
  {"fault-test",          12u, 2u, true},
  {"fault-summary",       13u, 2u, false},
  {"fault-detail",        14u, 2u, false},
  {"fault-ack",           15u, 2u, false},
  {"supervisor-recovery", 16u, 2u, false},
  {"supervisor-ack",      17u, 2u, false},
};

static constexpr uint32_t kT81XHeaderSize  = 64u;
static constexpr uint32_t kT81XMaxCodeSize = 448u;
static constexpr uint32_t kT81MHeaderSize  = 32u;
static constexpr uint32_t kT81MMaxEntries  = (512u - kT81MHeaderSize) / 12u;

// A governed program store exposes only its TISC-subset programs.
static bool s_program_dir = false;

static uint64_t fixture_count() noexcept {
  return s_program_dir ? 0u
                       : static_cast<uint64_t>(sizeof(kCanonFsArtifacts) / sizeof(kCanonFsArtifacts[0]));
}

static const CanonFsArtifact* find_canonfs_artifact(const char* alias) noexcept {
  if (s_program_dir) return nullptr;
  for (const auto& artifact : kCanonFsArtifacts) {
    if (str_eq(alias, artifact.alias)) return &artifact;
  }
  return nullptr;
}

struct ShellService {
  const char* id;
  const char* mode;
};

static constexpr ShellService kShellServices[] = {
    {"t81-session-mgr", "required"},
    {"t81-canonfs-daemon", "required"},
    {"t81-studio", "on_demand"},
    {"t81-agent", "on_demand"},
};

static void shell_print_prompt() noexcept {
  char buf[24];
  pl011_puts("[axion@T81 tier=");
  pl011_puts(u64_dec(static_cast<uint64_t>(s_shell_tier), buf, static_cast<int>(sizeof(buf))));
  pl011_puts("]$ ");
}

static constexpr uint64_t kSchedTickInterval = 500u;

// ── Hardware-timer IRQ callback ───────────────────────────────────────────────
// Called from axion_irq_handler_aarch64() (qemu_slice6_bridge_irq.cpp) on
// every GICv3 PPI 30 tick (~100Hz).  Declared extern "C" so the IRQ file can
// call it without name-mangling.

extern "C" void bridge_timer_irq_tick() noexcept {
  ++s_timer_irqs;
  // Drive the cooperative scheduler from the hardware timer tick.
  // freestanding_sched_tick() is defined below; forward-declare for clarity.
  // (The linker resolves the call since both are in the same translation unit.)
  ++s_tick_count;
  if (s_thread_count > 1 && (s_tick_count % kSchedTickInterval) == 0) {
    s_threads[s_current_thread].state = FsThreadState::Ready;
    int next = (s_current_thread + 1) % s_thread_count;
    while (next != s_current_thread) {
      if (s_threads[next].state == FsThreadState::Ready) break;
      next = (next + 1) % s_thread_count;
    }
    if (next != s_current_thread) {
      s_threads[next].state    = FsThreadState::Running;
      s_current_thread         = next;
      ++s_sched_switches;
    } else {
      s_threads[s_current_thread].state = FsThreadState::Running;
    }
  }
  ++s_threads[s_current_thread].tick_count;
}

// Forward declaration of the hw-init function (defined in bridge_irq.cpp).
extern "C" void bridge_hw_init_aarch64() noexcept;

// ── EL0 init bootstrap ────────────────────────────────────────────────────────
// Symbols from axion_el0_init.S, qemu_slice6_bridge_irq.cpp, and
// qemu_slice6_el0_mmu.cpp (Phase 5: controlled TTBR0 page tables).
extern "C" void     axion_el0_entry()  noexcept;
extern "C" uint64_t g_axion_el1_return_pc;
extern "C" void     el0_mmu_init()           noexcept;  // build + install TTBR0 tables
extern "C" uint64_t el0_mmu_stack_top()      noexcept;  // PA of top of EL0 init stack
// Phase 7: process pages (qemu_slice6_el0_mmu.cpp).
extern "C" uint8_t* el0_mmu_proc_code_page() noexcept;
extern "C" uint64_t el0_mmu_proc_stack_top() noexcept;

// Phase 7: CanonFS process loader (canon_exec_loader.cpp).
extern "C" void canon_exec_load_and_run() noexcept;
// Phase 8: EL0 IPC roundtrip (canon_exec_loader.cpp).
extern "C" void canon_ipc_load_and_run() noexcept;
// Phase 9 (RFC-00BE): cooperative scheduler roundtrip (canon_exec_loader.cpp).
extern "C" void canon_sched_load_and_run() noexcept;
// Phase 11 (RFC-00C0): T81X v2 identity validation + WaitForDevice waker.
extern "C" void canon_identity_load_and_run() noexcept;
// Phase 13 (RFC-00C2): IRQ-driven WaitForDevice wake (canon_exec_loader.cpp).
extern "C" void canon_irq_wake_load_and_run() noexcept;
// Phase 15 (RFC-00C4): per-device wake filtering (canon_exec_loader.cpp).
extern "C" void canon_device_filter_load_and_run() noexcept;
// Phase 16 (RFC-00C5): concurrent device wait (canon_exec_loader.cpp).
extern "C" void canon_concurrent_wait_load_and_run() noexcept;
// Phase 17 (RFC-00C6): per-thread address-space isolation (canon_exec_loader.cpp).
extern "C" void canon_per_thread_pt_load_and_run() noexcept;
// Phase 18 (RFC-00C7): EL0 fault containment (canon_exec_loader.cpp).
extern "C" void canon_fault_contain_load_and_run() noexcept;
// Phase 19 (RFC-00C8): concurrent fault isolation (canon_exec_loader.cpp).
extern "C" void canon_concurrent_fault_load_and_run() noexcept;
// Phase 20 (RFC-00CA): EL0 fault summary query (canon_exec_loader.cpp).
extern "C" void canon_fault_summary_query_load_and_run() noexcept;
// Phase 21 (RFC-00CB): EL0 fault detail query (canon_exec_loader.cpp).
extern "C" void canon_fault_detail_query_load_and_run() noexcept;
// Phase 22 (RFC-00CC): EL0 fault acknowledgement and drain.
extern "C" void canon_fault_ack_load_and_run() noexcept;
// Phase 23 (RFC-00CD): EL0 supervisor recovery status query.
extern "C" void canon_supervisor_recovery_query_load_and_run() noexcept;
// Phase 24 (RFC-00CE): EL0 supervisor fault-group acknowledgement.
extern "C" void canon_supervisor_ack_load_and_run() noexcept;
// Slice6 shell introspection helpers (qemu_slice6_el0_svc_bridge.cpp).
extern "C" uint64_t fs_sched_faulted_count() noexcept;
extern "C" bool fs_sched_fault_nth(uint32_t index,
                                    uint32_t* out_tid,
                                    uint32_t* out_ec,
                                    uint64_t* out_far) noexcept;
extern "C" uint64_t fs_sched_wait_count() noexcept;
extern "C" bool fs_sched_wait_nth(uint32_t index,
                                   uint32_t* out_tid,
                                   uint32_t* out_state,
                                   uint32_t* out_device_id) noexcept;
extern "C" uint64_t fs_gov_count() noexcept;
extern "C" uint64_t fs_gov_event_count(uint32_t event) noexcept;

// ERets to axion_el0_entry at EL0t (SPSR_EL1 = 0x3C0 — EL0 + DAIF masked).
// Saves the EL1 resume label in g_axion_el1_return_pc BEFORE ERET so the
// ExitToEL1 SVC (#2) handler can redirect the return ERET back here.
// Returns only after SVC #2 fires and the trap frame is patched.
// Phase 5: el0_sp comes from el0_mmu_stack_top() (4 KB page in controlled
// TTBR0); the old 1 KiB BSS buffer has been removed.
static void run_el0_init() noexcept {
#if defined(__aarch64__) && !defined(__APPLE__)
  const uint64_t el0_fn =
      reinterpret_cast<uint64_t>(reinterpret_cast<void*>(axion_el0_entry));
  const uint64_t el0_sp = el0_mmu_stack_top();

  __asm__ volatile(
      // Preserve EL1 callee-saved state across the EL0 roundtrip. The trap
      // exit path restores EL0 registers before it ERETs back here.
      "sub     sp, sp, #96\n\t"
      "stp     x19, x20, [sp, #0]\n\t"
      "stp     x21, x22, [sp, #16]\n\t"
      "stp     x23, x24, [sp, #32]\n\t"
      "stp     x25, x26, [sp, #48]\n\t"
      "stp     x27, x28, [sp, #64]\n\t"
      "stp     x29, x30, [sp, #80]\n\t"
      // x8 = address of EL1 resume label (after eret); save to global.
      "adr     x8, 1f\n\t"
      "str     x8, [%[ret_pc]]\n\t"
      // Set ERET target and EL0 stack.
      "msr     elr_el1,  %[el0_fn]\n\t"
      "msr     sp_el0,   %[el0_sp]\n\t"
      // SPSR_EL1 = 0x3C0: EL0t (M=0b0000) + DAIF all masked (bits[9:6]=1111).
      "mov     x8, #0x3c0\n\t"
      "msr     spsr_el1, x8\n\t"
      "isb\n\t"
      // ERET to EL0 — execution returns here when SVC #2 fires.
      "eret\n\t"
      "1:\n\t"
      "ldp     x19, x20, [sp, #0]\n\t"
      "ldp     x21, x22, [sp, #16]\n\t"
      "ldp     x23, x24, [sp, #32]\n\t"
      "ldp     x25, x26, [sp, #48]\n\t"
      "ldp     x27, x28, [sp, #64]\n\t"
      "ldp     x29, x30, [sp, #80]\n\t"
      "add     sp, sp, #96\n\t"
      :
      : [ret_pc] "r"(&g_axion_el1_return_pc),
        [el0_fn] "r"(el0_fn),
        [el0_sp] "r"(el0_sp)
      : "x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7",
        "x8", "x9", "x10", "x11", "x12", "x13", "x14", "x15",
        "x16", "x17", "memory");
#endif
}

// ── Freestanding scheduler tick ───────────────────────────────────────────────
// Fallback poll-based tick — used only when IRQs have not fired yet (e.g.
// the first few loop iterations before GICv3 is live).  After hardware timer
// IRQs start firing, bridge_timer_irq_tick() drives the scheduler directly.
// Round-robin among ready threads every kSchedTickInterval loop iterations.

static void freestanding_sched_tick() noexcept {
  ++s_tick_count;
  if (s_thread_count <= 1 || (s_tick_count % kSchedTickInterval) != 0) {
    ++s_threads[s_current_thread].tick_count;
    return;
  }
  // Mark current thread Ready; advance to next runnable thread.
  s_threads[s_current_thread].state = FsThreadState::Ready;
  int next = (s_current_thread + 1) % s_thread_count;
  while (next != s_current_thread) {
    if (s_threads[next].state == FsThreadState::Ready) break;
    next = (next + 1) % s_thread_count;
  }
  if (next != s_current_thread) {
    s_threads[next].state = FsThreadState::Running;
    s_current_thread = next;
    ++s_sched_switches;
  } else {
    s_threads[s_current_thread].state = FsThreadState::Running;
  }
  ++s_threads[s_current_thread].tick_count;
}

// ── Shell command handlers ────────────────────────────────────────────────────

static void cmd_canonfs_hash(const char* alias) noexcept;
static bool cmd_canonfs_run(const char* alias) noexcept;

// ── Host-supplied TISC subset programs ───────────────────────────────────────
namespace subset = t81::ternaryos::subset;

struct GuestProgram {
  char     name[subset::kNameBytes];
  uint32_t lba;
  uint32_t insns;
  uint64_t checksum;
  uint8_t  digest[32];
  uint32_t symbol_len;
};

static GuestProgram s_programs[subset::kMaxPrograms];
static uint32_t s_program_count = 0u;
static uint32_t s_max_steps = 100000u;
static uint32_t s_max_stack = subset::kStackWords;
static uint32_t s_max_tier = 5u;
static uint32_t s_dir_flags = 0u;
static uint32_t s_script_len = 0u;
static char s_script[subset::kScriptSectors * 512u];
static uint8_t  s_policy_digest[64];
static subset::Insn  s_code[subset::kMaxInsns];
static subset::State s_vm;
static uint8_t s_code_bytes[subset::kMaxInsns * subset::kInsnBytes];
static uint8_t s_symbol_bytes[subset::kSymbolBytes];
static subset::Symbols s_symbols;
static uint8_t s_render[subset::kMaxRender];

static void put_u64(uint64_t v) noexcept {
  char buf[24];
  pl011_puts(u64_dec(v, buf, static_cast<int>(sizeof(buf))));
}

static void put_i64(int64_t v) noexcept {
  if (v < 0) {
    pl011_putchar('-');
    put_u64(static_cast<uint64_t>(0) - static_cast<uint64_t>(v));
  } else {
    put_u64(static_cast<uint64_t>(v));
  }
}

static void put_hex_bytes(const uint8_t* data, uint32_t len) noexcept {
  static constexpr char kHex[] = "0123456789abcdef";
  for (uint32_t i = 0; i < len; ++i) {
    pl011_putchar(kHex[data[i] >> 4]);
    pl011_putchar(kHex[data[i] & 0xFu]);
  }
}

static void load_program_directory() noexcept {
  if (!s_has_blk || s_canonfs_probe_status != CanonFsProbeStatus::Ok) return;
  if (!canon_store_read_lba(subset::kDirLba)) return;
  const uint8_t* sec = canon_store_sector_buf();
  if (sec[0] != 'T' || sec[1] != '8' || sec[2] != 'S' || sec[3] != 'G') return;
  const uint32_t count = static_cast<uint32_t>(subset::read_le(sec + 4, 4));
  if (count > subset::kMaxPrograms) return;
  s_max_steps = static_cast<uint32_t>(subset::read_le(sec + 8, 4));
  s_max_stack = static_cast<uint32_t>(subset::read_le(sec + 12, 4));
  s_max_tier = static_cast<uint32_t>(subset::read_le(sec + 16, 4));
  s_dir_flags = static_cast<uint32_t>(subset::read_le(sec + 20, 4));
  s_script_len = static_cast<uint32_t>(subset::read_le(sec + 88, 4));
  if (s_max_tier < 1u) s_max_tier = 1u;
  if (s_max_tier > 5u) s_max_tier = 5u;
  for (uint32_t i = 0; i < 64u; ++i) s_policy_digest[i] = sec[24u + i];
  for (uint32_t i = 0; i < count; ++i) {
    const uint8_t* e = sec + subset::kEntriesOffset + i * subset::kEntryBytes;
    GuestProgram& p = s_programs[i];
    for (uint32_t j = 0; j < subset::kNameBytes; ++j) p.name[j] = static_cast<char>(e[j]);
    p.name[subset::kNameBytes - 1u] = '\0';
    p.lba = static_cast<uint32_t>(subset::read_le(e + 24, 4));
    p.insns = static_cast<uint32_t>(subset::read_le(e + 28, 4));
    p.checksum = subset::read_le(e + 32, 8);
    for (uint32_t j = 0; j < 32u; ++j) p.digest[j] = e[40u + j];
    p.symbol_len = static_cast<uint32_t>(subset::read_le(e + 72, 4));
  }
  s_program_count = count;
  s_program_dir = true;
  s_shell_tier = s_max_tier;
}

static const GuestProgram* find_guest_program(const char* name) noexcept {
  for (uint32_t i = 0; i < s_program_count; ++i) {
    if (str_eq(s_programs[i].name, name)) return &s_programs[i];
  }
  return nullptr;
}

static bool load_guest_program(const GuestProgram& p) noexcept {
  if (p.insns == 0u || p.insns > subset::kMaxInsns) return false;
  const uint32_t total = p.insns * subset::kInsnBytes;
  for (uint32_t off = 0; off < total; off += 512u) {
    if (!canon_store_read_lba(static_cast<uint64_t>(p.lba) + off / 512u)) return false;
    const uint8_t* sec = canon_store_sector_buf();
    for (uint32_t i = 0; i < 512u && off + i < total; ++i) s_code_bytes[off + i] = sec[i];
  }
  if (p.symbol_len > subset::kSymbolBytes) return false;
  for (uint32_t off = 0; off < p.symbol_len; off += 512u) {
    if (!canon_store_read_lba(static_cast<uint64_t>(p.lba) + (subset::kSymbolOffset + off) / 512u)) {
      return false;
    }
    const uint8_t* sec = canon_store_sector_buf();
    for (uint32_t i = 0; i < 512u && off + i < p.symbol_len; ++i) s_symbol_bytes[off + i] = sec[i];
  }
  if (subset::fnv1a(s_symbol_bytes, p.symbol_len, subset::fnv1a(s_code_bytes, total)) !=
      p.checksum) {
    return false;
  }
  if (!subset::decode_symbols(s_symbol_bytes, p.symbol_len, s_symbols)) return false;
  for (uint32_t i = 0; i < p.insns; ++i) {
    s_code[i] = subset::decode_insn(s_code_bytes + i * subset::kInsnBytes);
  }
  return true;
}

static void describe_guest_program(const GuestProgram& p) noexcept {
  pl011_puts("  kind TISC-subset\r\n  insns ");
  put_u64(p.insns);
  pl011_puts("\r\n  program_sha3_512_prefix ");
  put_hex_bytes(p.digest, 32u);
  pl011_puts("\r\n");
}

static uint32_t guest_budget() noexcept {
  return static_cast<uint32_t>(subset::tier_budget(s_max_steps, s_shell_tier, s_max_tier));
}

static void put_guest_budget() noexcept {
  if (!s_program_dir) return;
  pl011_puts(" budget=");
  put_u64(guest_budget());
}

static void run_guest_program(const GuestProgram& p) noexcept {
  if (!load_guest_program(p)) {
    pl011_puts("  run failed ");
    pl011_puts(p.name);
    pl011_puts(" integrity\r\n");
    return;
  }
  const subset::Status st =
      subset::run(s_code, p.insns, guest_budget(), s_max_stack, s_vm, &s_symbols);
  for (uint32_t i = 0; i < s_vm.print_count; ++i) {
    if (!subset::integer_tag(s_vm.print_tags[i])) {
      subset::Render r{s_render, subset::kMaxRender, 0u, false};
      if (!subset::render_value(s_vm, s_vm.print_tags[i], s_vm.prints[i], r) || r.full) {
        pl011_puts("  run failed render\r\n");
        return;
      }
      if ((s_dir_flags & (subset::kFlagScript | subset::kFlagAutorun)) == 0u) {
        pl011_puts("  out ");
        for (uint32_t k = 0; k < r.len; ++k) {
          const uint8_t ch = s_render[k];
          pl011_putchar(ch >= 0x20u && ch != 0x7Fu ? static_cast<char>(ch) : '?');
        }
        pl011_puts("\r\n");
        continue;
      }
      // Hex keeps arbitrary text from being read as shell output.
      pl011_puts("  outx ");
      if (r.len == 0u) pl011_putchar('-');
      put_hex_bytes(s_render, r.len);
      pl011_puts("\r\n");
      continue;
    }
    pl011_puts("  out ");
    if (s_vm.print_tags[i] == 1u) {
      pl011_puts(s_vm.prints[i] != 0 ? "true" : "false");
    } else {
      put_i64(s_vm.prints[i]);
    }
    pl011_puts("\r\n");
  }
  pl011_puts("  tisc result name=");
  pl011_puts(p.name);
  pl011_puts(" status=");
  pl011_puts(subset::status_name(st));
  pl011_puts(" steps=");
  put_u64(s_vm.steps);
  pl011_puts(" r2=");
  put_i64(s_vm.regs[2]);
  pl011_puts(" digest=");
  put_hex_bytes(p.digest, 32u);
  pl011_puts("\r\n");
  pl011_puts(st == subset::Status::Ok ? "  run ok " : "  run failed ");
  pl011_puts(p.name);
  pl011_puts("\r\n");
}

static bool artifact_present(const CanonFsArtifact& artifact) noexcept {
  if (!canon_store_read_lba(artifact.lba)) return false;
  const uint8_t* sec = canon_store_sector_buf();
  if (sec[0] != 'T' || sec[1] != '8' || sec[2] != '1') return false;
  if (artifact.t81x_version == 0u) return sec[3] == 'M';
  if (sec[3] != 'X') return false;
  const uint32_t code_size = static_cast<uint32_t>(subset::read_le(sec + 11, 4));
  return code_size > 0u && code_size <= kT81XMaxCodeSize;
}

static void cmd_help(bool include_operator = false) noexcept {
  t81::ternaryos::shell_emit_help(
      t81::ternaryos::ShellSurface::FreestandingSlice6,
      include_operator,
      [&](const char* name, const char* summary) {
    if (s_program_dir && str_starts_with(name, "compile")) return;
    pl011_puts("  ");
    pl011_puts(name);
    const auto name_len = cstr_len(name);
    if (name_len < 9u) {
      for (unsigned long long i = name_len; i < 9u; ++i) pl011_puts(" ");
    } else {
      pl011_puts(" ");
    }
    pl011_puts(" -- ");
    pl011_puts(summary);
    pl011_puts("\r\n");
  });
  if (!include_operator) pl011_puts("  help operator -- list operator and inspection commands\r\n");
}

static void cmd_uname() noexcept {
  cmd_builtin_text(t81::ternaryos::ShellBuiltinCommand::Uname);
}

static void cmd_version() noexcept {
  cmd_builtin_text(t81::ternaryos::ShellBuiltinCommand::Version);
}

static void cmd_exit(const char* arg) noexcept {
  uint32_t code = 0u;
  if (*str_trim(arg) != '\0' && (!parse_u32(arg, &code) || code > 255u)) {
    pl011_puts("  exit invalid\r\n");
    return;
  }
  pl011_puts("  session exit requested\r\n  exit code ");
  put_u64(code);
  pl011_puts("\r\n");
  s_shell_exit_requested = true;
}

// PSCI SYSTEM_OFF over HVC, the conduit QEMU virt exposes without EL2.
static void power_off() noexcept {
#if defined(__aarch64__) && !defined(__APPLE__)
  pl011_puts("[axion] power off\r\n");
  register uint64_t x0 __asm__("x0") = UINT64_C(0x84000008);
  __asm__ volatile("hvc #0" : "+r"(x0) : : "x1", "x2", "x3", "memory");
#endif
}

static void cmd_tier(const char* arg) noexcept {
  char buf[24];
  uint32_t next = 0u;
  if (arg == nullptr || *str_trim(arg) == '\0') {
    pl011_puts("  tier ");
    pl011_puts(u64_dec(static_cast<uint64_t>(s_shell_tier), buf, static_cast<int>(sizeof(buf))));
    put_guest_budget();
    pl011_puts("\r\n");
    return;
  }
  if (!parse_u32(arg, &next) || next < 1u || next > 5u) {
    pl011_puts("  tier invalid\r\n");
    return;
  }
  if (next > s_max_tier) {
    pl011_puts("  tier denied max=");
    put_u64(s_max_tier);
    pl011_puts("\r\n");
    return;
  }
  s_shell_tier = next;
  pl011_puts("  tier ok ");
  pl011_puts(u64_dec(static_cast<uint64_t>(s_shell_tier), buf, static_cast<int>(sizeof(buf))));
  put_guest_budget();
  pl011_puts("\r\n");
}

static void cmd_service(const char* args) noexcept {
  char buf[24];
  args = str_trim(args);
  if (*args == '\0' || str_eq(args, "list")) {
    pl011_puts("  service list ");
    pl011_puts(u64_dec(static_cast<uint64_t>(sizeof(kShellServices) / sizeof(kShellServices[0])),
                       buf,
                       static_cast<int>(sizeof(buf))));
    pl011_puts("\r\n");
    for (const auto& service : kShellServices) {
      pl011_puts("  ");
      pl011_puts(service.id);
      pl011_puts(" ");
      pl011_puts(service.mode);
      pl011_puts("\r\n");
    }
    return;
  }

  if (str_starts_with(args, "show ")) {
    const char* id = str_trim(str_after_token(args));
    for (const auto& service : kShellServices) {
      if (!str_eq(id, service.id)) continue;
      pl011_puts("  service show ");
      pl011_puts(service.id);
      pl011_puts("\r\n  activation ");
      pl011_puts(service.mode);
      pl011_puts("\r\n  backing none (registry entry only)\r\n");
      return;
    }
    pl011_puts("  service show missing\r\n");
    return;
  }

  if (str_starts_with(args, "start ")) {
    const char* id = str_trim(str_after_token(args));
    if (str_eq(id, "studio") || str_eq(id, "t81-studio")) {
      cmd_builtin_text(t81::ternaryos::ShellBuiltinCommand::Studio);
      return;
    }
    if (str_eq(id, "agent") || str_eq(id, "t81-agent")) {
      cmd_builtin_text(t81::ternaryos::ShellBuiltinCommand::Agent);
      return;
    }
    for (const auto& service : kShellServices) {
      if (str_eq(id, service.id)) {
        pl011_puts("  service start unavailable ");
        pl011_puts(service.id);
        pl011_puts(" (no service binary in guest)\r\n");
        return;
      }
    }
    pl011_puts("  service start missing\r\n");
    return;
  }

  pl011_puts("  service invalid\r\n");
}

static void cmd_cd(const char* arg) noexcept {
  ShellPath next = ShellPath::Root;
  if (!parse_shell_path(arg, s_shell_path, &next)) {
    pl011_puts("  cd missing\r\n");
    return;
  }
  s_shell_path = next;
  pl011_puts("  cd ok ");
  pl011_puts(shell_path_text(s_shell_path));
  pl011_puts("\r\n");
}

static void cmd_ls(const char* arg) noexcept {
  ShellPath path = s_shell_path;
  char buf[24];
  if (arg != nullptr && *str_trim(arg) != '\0') {
    if (!parse_shell_path(arg, s_shell_path, &path)) {
      pl011_puts("  ls missing\r\n");
      return;
    }
  }

  pl011_puts("  ls\r\n");
  if (!s_has_blk) {
    if (path == ShellPath::Root) {
      pl011_puts("  entries 0\r\n");
    } else {
      pl011_puts("  entries 0\r\n");
    }
    return;
  }

  if (path == ShellPath::Refs) {
    pl011_puts("  entries ");
    pl011_puts(u64_dec(fixture_count() + s_program_count,
                       buf,
                       static_cast<int>(sizeof(buf))));
    pl011_puts("\r\n");
    for (const auto& artifact : kCanonFsArtifacts) {
      if (s_program_dir) break;
      pl011_puts("  @");
      pl011_puts(artifact.alias);
      pl011_puts(" lba=");
      pl011_puts(u64_dec(artifact.lba, buf, static_cast<int>(sizeof(buf))));
      pl011_puts("\r\n");
    }
    for (uint32_t i = 0; i < s_program_count; ++i) {
      pl011_puts("  @");
      pl011_puts(s_programs[i].name);
      pl011_puts(" lba=");
      put_u64(s_programs[i].lba);
      pl011_puts("\r\n");
    }
    return;
  }

  if (path == ShellPath::Objects) {
    pl011_puts("  entries ");
    pl011_puts(u64_dec(fixture_count() + s_program_count,
                       buf,
                       static_cast<int>(sizeof(buf))));
    pl011_puts("\r\n");
    for (const auto& artifact : kCanonFsArtifacts) {
      if (s_program_dir) break;
      pl011_puts("  ");
      if (artifact.t81x_version == 0u) {
        pl011_puts("manifest ");
      } else {
        pl011_puts("artifact ");
      }
      pl011_puts(artifact.alias);
      pl011_puts("\r\n");
    }
    for (uint32_t i = 0; i < s_program_count; ++i) {
      pl011_puts("  program ");
      pl011_puts(s_programs[i].name);
      pl011_puts("\r\n");
    }
    return;
  }

  pl011_puts("  entries ");
  pl011_puts(u64_dec(2u + fixture_count() + s_program_count,
                     buf,
                     static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("  dir refs\r\n");
  pl011_puts("  dir objects\r\n");
  for (const auto& artifact : kCanonFsArtifacts) {
    if (s_program_dir) break;
    pl011_puts("  ");
    pl011_puts(artifact.alias);
    pl011_puts("\r\n");
  }
  for (uint32_t i = 0; i < s_program_count; ++i) {
    pl011_puts("  ");
    pl011_puts(s_programs[i].name);
    pl011_puts("\r\n");
  }
}

static void cmd_hash(const char* alias) noexcept {
  alias = str_trim(alias);
  if (*alias == '@') ++alias;
  pl011_puts("  hash ");
  pl011_puts(alias);
  pl011_puts("\r\n");
  if (!s_has_blk) {
    pl011_puts("  unavailable : no persistent CanonFS store attached\r\n");
    return;
  }
  if (const GuestProgram* p = find_guest_program(alias)) {
    describe_guest_program(*p);
    return;
  }
  const CanonFsArtifact* artifact = find_canonfs_artifact(alias);
  if (!artifact) {
    pl011_puts("  hash missing\r\n");
    return;
  }
  cmd_canonfs_hash(alias);
}

static void cmd_cat(const char* alias) noexcept {
  char buf[24];
  char hex[24];
  alias = str_trim(alias);
  if (*alias == '@') ++alias;
  pl011_puts("  cat ");
  pl011_puts(alias);
  pl011_puts("\r\n");
  if (!s_has_blk) {
    pl011_puts("  unavailable : no persistent CanonFS store attached\r\n");
    return;
  }
  if (const GuestProgram* p = find_guest_program(alias)) {
    describe_guest_program(*p);
    return;
  }
  const CanonFsArtifact* artifact = find_canonfs_artifact(alias);
  if (!artifact) {
    pl011_puts("  cat missing\r\n");
    return;
  }
  if (!artifact_present(*artifact) || !canon_store_read_lba(artifact->lba)) {
    pl011_puts("  cat missing\r\n");
    return;
  }
  const uint8_t* sec = canon_store_sector_buf();
  pl011_puts("  lba ");
  pl011_puts(u64_dec(artifact->lba, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  if (artifact->t81x_version == 0u) {
    uint64_t manifest_hash = 0u;
    __builtin_memcpy(&manifest_hash, sec + 8u, 8);
    pl011_puts("  kind T81M\r\n");
    pl011_puts("  code_hash ");
    pl011_puts(u64_hex(manifest_hash, hex, static_cast<int>(sizeof(hex))));
    pl011_puts("\r\n");
    pl011_puts("  entry_count ");
    pl011_puts(u64_dec(static_cast<uint64_t>(sec[16]), buf, static_cast<int>(sizeof(buf))));
    pl011_puts("\r\n");
    return;
  }
  uint32_t code_size = 0u;
  __builtin_memcpy(&code_size, sec + 11u, 4);
  uint64_t stored_hash = 0u;
  if (artifact->t81x_version >= 2u) {
    __builtin_memcpy(&stored_hash, sec + 19u, 8);
  } else {
    stored_hash = fnv1a64(sec + kT81XHeaderSize, code_size);
  }
  pl011_puts("  kind T81Xv");
  pl011_puts(u64_dec(static_cast<uint64_t>(artifact->t81x_version), buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("  code_size ");
  pl011_puts(u64_dec(static_cast<uint64_t>(code_size), buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("  code_hash ");
  pl011_puts(u64_hex(stored_hash, hex, static_cast<int>(sizeof(hex))));
  pl011_puts("\r\n");
}

static void cmd_run(const char* alias) noexcept {
  alias = str_trim(alias);
  if (*alias == '@') ++alias;
  if (!s_has_blk) {
    pl011_puts("  run unavailable\r\n");
    return;
  }
  if (const GuestProgram* p = find_guest_program(alias)) {
    run_guest_program(*p);
    return;
  }
  const CanonFsArtifact* artifact = find_canonfs_artifact(alias);
  if (!artifact) {
    pl011_puts("  run missing\r\n");
    return;
  }
  pl011_puts(cmd_canonfs_run(alias) ? "  run ok " : "  run failed ");
  pl011_puts(alias);
  pl011_puts("\r\n");
}

static void cmd_compile(const char* path) noexcept {
  path = str_trim(path);
  pl011_puts("  compile ");
  pl011_puts(path);
  pl011_puts("\r\n");
  pl011_puts("  compile unavailable: guest has no compiler; "
             "supply programs with 't81 ternaryos store'\r\n");
}

static void cmd_canonfs() noexcept {
  char hex[24];
  t81::ternaryos::ShellCommandContext context{};
  context.surface = t81::ternaryos::ShellSurface::FreestandingSlice6;
  context.path_summary = "bare-metal (EFI C++ bridge, AArch64)";
  context.canonfs_summary =
      s_has_blk ? "mounted (persistent, virtio-blk)" : "mounted (in-memory)";
  context.canonfs_mode_summary = s_has_blk ? "persistent (virtio-blk)" : "in-memory";
  context.canonfs_transport_summary = s_has_blk ? "virtio-mmio v2" : "none";
  context.canonfs_binding_summary = s_has_blk ? "0x0A003C00" : "none";
  context.canonfs_probe_summary =
      s_has_blk ? canonfs_probe_status_text(s_canonfs_probe_status)
                : "skipped (no virtio-blk store)";
  context.policy_engine_summary = "ready";
  context.has_canonfs_status = true;

  t81::ternaryos::shell_emit_canonfs_from_context(
      context,
      [&](const char* header) {
        pl011_puts("  ");
        pl011_puts(header);
        pl011_puts("\r\n");
      },
      [&](const char* label, const char* value) {
        pl011_puts("    ");
        pl011_puts(label);
        const auto name_len = cstr_len(label);
        if (name_len < 14u) {
          for (unsigned long long i = name_len; i < 14u; ++i) pl011_puts(" ");
        }
        pl011_puts(": ");
        pl011_puts(value);
        pl011_puts("\r\n");
      });
  if (s_has_blk) {
    pl011_puts("    lba0_expect   : CST1\r\n");
    pl011_puts("    lba1_probe    : round-trip pattern\r\n");
  }
}

static void cmd_canonfs_ls() noexcept {
  char buf[24];
  pl011_puts("  [canonfs inventory]\r\n");
  if (!s_has_blk) {
    pl011_puts("    unavailable   : no persistent CanonFS store attached\r\n");
    return;
  }

  for (const auto& artifact : kCanonFsArtifacts) {
    if (s_program_dir) break;
    pl011_puts("    ");
    pl011_puts(artifact.alias);
    pl011_puts("  lba=");
    pl011_puts(u64_dec(artifact.lba, buf, static_cast<int>(sizeof(buf))));
    if (artifact.t81x_version == 0u) {
      pl011_puts("  kind=T81M");
    } else {
      pl011_puts("  kind=T81Xv");
      pl011_puts(u64_dec(static_cast<uint64_t>(artifact.t81x_version), buf,
                         static_cast<int>(sizeof(buf))));
    }
    pl011_puts("  run=");
    pl011_puts(artifact.runnable ? "yes" : "no");
    pl011_puts(artifact_present(artifact) ? "  present=yes" : "  present=no");
    pl011_puts("\r\n");
  }
  for (uint32_t i = 0; i < s_program_count; ++i) {
    pl011_puts("    ");
    pl011_puts(s_programs[i].name);
    pl011_puts("  lba=");
    put_u64(s_programs[i].lba);
    pl011_puts("  kind=TISC-subset  run=yes  present=yes\r\n");
  }
}

static void cmd_canonfs_hash(const char* alias) noexcept {
  char buf[24];
  char hex[24];

  pl011_puts("  [canonfs hash]\r\n");
  if (!s_has_blk) {
    pl011_puts("    unavailable   : no persistent CanonFS store attached\r\n");
    return;
  }

  if (const GuestProgram* p = find_guest_program(alias)) {
    describe_guest_program(*p);
    return;
  }
  const CanonFsArtifact* artifact = find_canonfs_artifact(alias);
  if (!artifact) {
    pl011_puts("    error         : unknown artifact alias\r\n");
    return;
  }

  pl011_puts("    alias         : ");
  pl011_puts(artifact->alias);
  pl011_puts("\r\n");
  pl011_puts("    lba           : ");
  pl011_puts(u64_dec(artifact->lba, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");

  if (!canon_store_read_lba(artifact->lba)) {
    pl011_puts("    error         : LBA read error\r\n");
    return;
  }

  const uint8_t* sec = canon_store_sector_buf();
  if (artifact->t81x_version == 0u) {
    if (sec[0] != 'T' || sec[1] != '8' || sec[2] != '1' || sec[3] != 'M') {
      pl011_puts("    error         : bad T81M magic\r\n");
      return;
    }
    if (sec[4] != 1u) {
      pl011_puts("    error         : unsupported T81M version\r\n");
      return;
    }
    const uint32_t entry_count = static_cast<uint32_t>(sec[16]);
    if (entry_count == 0u || entry_count > kT81MMaxEntries) {
      pl011_puts("    error         : invalid T81M entry_count\r\n");
      return;
    }
    uint64_t manifest_hash = 0u;
    __builtin_memcpy(&manifest_hash, sec + 8u, 8);
    pl011_puts("    code_hash     : ");
    pl011_puts(u64_hex(manifest_hash, hex, static_cast<int>(sizeof(hex))));
    pl011_puts("\r\n");
    pl011_puts("    hash_source   : stored header (T81M)\r\n");
    pl011_puts("    entry_count   : ");
    pl011_puts(u64_dec(entry_count, buf, static_cast<int>(sizeof(buf))));
    pl011_puts("\r\n");
    return;
  }

  if (sec[0] != 'T' || sec[1] != '8' || sec[2] != '1' || sec[3] != 'X') {
    pl011_puts("    error         : bad T81X magic\r\n");
    return;
  }
  if (sec[4] != artifact->t81x_version) {
    pl011_puts("    error         : unexpected T81X version\r\n");
    return;
  }

  uint32_t code_size = 0u;
  __builtin_memcpy(&code_size, sec + 11u, 4);
  if (code_size == 0u || code_size > kT81XMaxCodeSize) {
    pl011_puts("    error         : T81X code_size out of range\r\n");
    return;
  }

  uint64_t stored_hash = 0u;
  if (artifact->t81x_version >= 2u) {
    __builtin_memcpy(&stored_hash, sec + 19u, 8);
  } else {
    stored_hash = fnv1a64(sec + kT81XHeaderSize, code_size);
  }
  pl011_puts("    code_hash     : ");
  pl011_puts(u64_hex(stored_hash, hex, static_cast<int>(sizeof(hex))));
  pl011_puts("\r\n");
  pl011_puts("    hash_source   : ");
  pl011_puts(artifact->t81x_version >= 2u ? "stored header (T81X v2)"
                                          : "computed payload (T81X v1)");
  pl011_puts("\r\n");
}

static bool cmd_canonfs_run(const char* alias) noexcept {
  pl011_puts("  [canonfs run]\r\n");
  if (!s_has_blk) {
    pl011_puts("    unavailable   : no persistent CanonFS store attached\r\n");
    return false;
  }

  if (const GuestProgram* p = find_guest_program(alias)) {
    run_guest_program(*p);
    return s_vm.status == subset::Status::Ok;
  }
  const CanonFsArtifact* artifact = find_canonfs_artifact(alias);
  if (!artifact) {
    pl011_puts("    error         : unknown artifact alias\r\n");
    return false;
  }
  if (!artifact->runnable) {
    pl011_puts("    error         : artifact is not operator-runnable\r\n");
    return false;
  }

  if (!artifact_present(*artifact)) {
    pl011_puts("    error         : artifact is absent from the store\r\n");
    return false;
  }

  pl011_puts("    launch        : ");
  pl011_puts(artifact->alias);
  pl011_puts("\r\n");

  if (str_eq(alias, "proc-stub")) {
    canon_exec_load_and_run();
  } else if (str_eq(alias, "wait-test")) {
    canon_identity_load_and_run();
  } else if (str_eq(alias, "fault-test")) {
    canon_fault_contain_load_and_run();
  } else {
    pl011_puts("    error         : runnable alias not wired\r\n");
    return false;
  }

  pl011_puts("    complete      : returned to shell\r\n");
  return true;
}

static void cmd_irq() noexcept {
  char buf[24];
  const uint64_t timer = s_timer_irqs;
  const uint64_t wakes = fs_gov_event_count(1u);
  const uint64_t async = fs_gov_event_count(2u);

  pl011_puts("  [irq]\r\n");
  pl011_puts("    source        : GICv3 PPI30 physical timer\r\n");
  pl011_puts("    timer_irqs    : ");
  pl011_puts(u64_dec(timer, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    timer_wake    : ");
  pl011_puts(u64_dec(wakes, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    async_switch  : ");
  pl011_puts(u64_dec(async, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
}

static void cmd_el0() noexcept {
  pl011_puts("  [el0]\r\n");
  pl011_puts("    page_isolation: ");
  pl011_puts(s_el0_page_isolated ? "active" : "inactive");
  pl011_puts("\r\n");
  pl011_puts("    init_probe    : ");
  pl011_puts(s_el0_init_ok ? "ok" : "not-run");
  pl011_puts("\r\n");
  pl011_puts("    svc_bridge    : ");
  pl011_puts(s_el0_kernel_call_bridge_ok ? "wired" : "not-wired");
  pl011_puts("\r\n");
  pl011_puts("    fault_summary : available\r\n");
  pl011_puts("    fault_detail  : available\r\n");
  pl011_puts("    canonfs_lane  : ");
  pl011_puts(s_has_blk ? "enabled" : "unavailable (no store)");
  pl011_puts("\r\n");
}

static const char* wait_state_text(uint32_t state) noexcept {
  switch (state) {
    case 1u: return "Runnable";
    case 2u: return "Running";
    case 4u: return "BlockedDeviceWait";
    default: return "Other";
  }
}

static void cmd_waits() noexcept {
  char buf[24];
  const uint64_t count = fs_sched_wait_count();

  pl011_puts("  [waits]\r\n");
  pl011_puts("    tracked       : ");
  pl011_puts(u64_dec(count, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");

  if (count == 0u) {
    pl011_puts("    retained      : none\r\n");
    return;
  }

  for (uint32_t i = 0u; i < count; ++i) {
    uint32_t tid = 0u;
    uint32_t state = 0u;
    uint32_t device_id = 0u;
    if (!fs_sched_wait_nth(i, &tid, &state, &device_id)) continue;

    pl011_puts("    tid=");
    pl011_puts(u64_dec(static_cast<uint64_t>(tid), buf, static_cast<int>(sizeof(buf))));
    pl011_puts(" state=");
    pl011_puts(wait_state_text(state));
    pl011_puts(" device_id=");
    if (device_id == 0u) {
      pl011_puts("any");
    } else {
      pl011_puts(u64_dec(static_cast<uint64_t>(device_id), buf, static_cast<int>(sizeof(buf))));
    }
    pl011_puts("\r\n");
  }
}

static void cmd_status() noexcept {
  char buf[24];

  const uint64_t now      = read_cntpct();
  const uint64_t freq     = read_cntfrq();
  const uint64_t uptime_s = (now - s_boot_cntpct) / freq;
  const t81::ternaryos::ShellCommandContext context = {
      t81::ternaryos::ShellSurface::FreestandingSlice6,
      nullptr,
      nullptr,
      nullptr,
      shell_path_text(s_shell_path),
      s_has_blk ? "mounted (persistent, virtio-blk)" : "mounted (in-memory)",
      nullptr,
      nullptr,
      nullptr,
      nullptr,
      "ready",
      false,
      static_cast<unsigned long long>(s_cmd_count),
      0u,
      0u,
      0u,
      static_cast<unsigned long long>(s_thread_count),
      static_cast<unsigned long long>(uptime_s),
      static_cast<unsigned long long>(s_loop_iters),
      static_cast<unsigned long long>(s_tick_count),
      static_cast<unsigned long long>(s_sched_switches),
      static_cast<unsigned long long>(s_interrupt_count),
      false,
      true,
      false,
  };

  t81::ternaryos::shell_emit_status_from_context(
      context,
      [&](const char* header) {
        pl011_puts("  ");
        pl011_puts(header);
        pl011_puts("\r\n");
      },
      [&](const char* label, const char* value) {
        pl011_puts("    ");
        pl011_puts(label);
        const auto name_len = cstr_len(label);
        if (name_len < 14u) {
          for (unsigned long long i = name_len; i < 14u; ++i) pl011_puts(" ");
        }
        pl011_puts(": ");
        pl011_puts(value);
        pl011_puts("\r\n");
      },
      [&](const char* label, unsigned long long value) {
        pl011_puts("    ");
        pl011_puts(label);
        const auto name_len = cstr_len(label);
        if (name_len < 14u) {
          for (unsigned long long i = name_len; i < 14u; ++i) pl011_puts(" ");
        }
        pl011_puts(": ");
        pl011_puts(u64_dec(value, buf, static_cast<int>(sizeof(buf))));
        pl011_puts("\r\n");
      });
}

static void cmd_threads() noexcept {
  char buf[24];
  pl011_puts("  [threads]\r\n");
  for (int i = 0; i < s_thread_count; ++i) {
    const FsThread& t = s_threads[i];
    pl011_puts("    tid=");
    pl011_puts(u64_dec(t.tid, buf, static_cast<int>(sizeof(buf))));
    switch (t.state) {
      case FsThreadState::Running: pl011_puts("  Running"); break;
      case FsThreadState::Ready:   pl011_puts("  Ready  "); break;
      case FsThreadState::Blocked: pl011_puts("  Blocked"); break;
      default:                     pl011_puts("  Empty  "); break;
    }
    pl011_puts("  ticks=");
    pl011_puts(u64_dec(t.tick_count, buf, static_cast<int>(sizeof(buf))));
    pl011_puts("\r\n");
  }
  pl011_puts("    count=");
  pl011_puts(u64_dec(static_cast<uint64_t>(s_thread_count), buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
}

static void cmd_sched() noexcept {
  char buf[24];
  pl011_puts("  [scheduler]\r\n");
  pl011_puts("    model        : preemptive (GICv3 PPI30, 100Hz)\r\n");
  pl011_puts("    loop_iters   : ");
  pl011_puts(u64_dec(s_loop_iters, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    tick_count   : ");
  pl011_puts(u64_dec(s_tick_count, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    timer_irqs   : ");
  pl011_puts(u64_dec(s_timer_irqs, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    switches     : ");
  pl011_puts(u64_dec(s_sched_switches, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    serial_rx    : ");
  pl011_puts(u64_dec(s_interrupt_count, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    tick_interval: ");
  pl011_puts(u64_dec(kSchedTickInterval, buf, static_cast<int>(sizeof(buf))));
  pl011_puts(" hw ticks\r\n");
}

static void cmd_faults() noexcept {
  char buf[24];
  char hex[24];
  const uint64_t count = fs_sched_faulted_count();

  pl011_puts("  [faults]\r\n");
  pl011_puts("    count         : ");
  pl011_puts(u64_dec(count, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");

  if (count == 0u) {
    pl011_puts("    retained      : none\r\n");
    return;
  }

  for (uint32_t i = 0u; i < count; ++i) {
    uint32_t tid = 0u;
    uint32_t ec = 0u;
    uint64_t far = 0u;
    if (!fs_sched_fault_nth(i, &tid, &ec, &far)) continue;

    pl011_puts("    tid=");
    pl011_puts(u64_dec(static_cast<uint64_t>(tid), buf, static_cast<int>(sizeof(buf))));
    pl011_puts(" ec=");
    pl011_puts(u64_hex(static_cast<uint64_t>(ec), hex, static_cast<int>(sizeof(hex))));
    pl011_puts(" far=");
    pl011_puts(u64_hex(far, hex, static_cast<int>(sizeof(hex))));
    pl011_puts("\r\n");
  }
}

static void cmd_gov() noexcept {
  char buf[24];
  const uint64_t total = fs_gov_count();
  const uint64_t timer = fs_gov_event_count(1u);
  const uint64_t async = fs_gov_event_count(2u);
  const uint64_t fault = fs_gov_event_count(3u);

  pl011_puts("  [governance]\r\n");
  pl011_puts("    ring events   : ");
  pl011_puts(u64_dec(total, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    timer_wake    : ");
  pl011_puts(u64_dec(timer, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    async_switch  : ");
  pl011_puts(u64_dec(async, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
  pl011_puts("    thread_fault  : ");
  pl011_puts(u64_dec(fault, buf, static_cast<int>(sizeof(buf))));
  pl011_puts("\r\n");
}

static void cmd_policy() noexcept {
  cmd_builtin_text(t81::ternaryos::ShellBuiltinCommand::Policy);
  if (!s_program_dir) {
    pl011_puts("  session policy: none attached\r\n");
    return;
  }
  pl011_puts("  policy_sha3_512 ");
  put_hex_bytes(s_policy_digest, 64u);
  pl011_puts("\r\n  max_steps ");
  put_u64(s_max_steps);
  pl011_puts("\r\n  max_stack ");
  put_u64(s_max_stack);
  pl011_puts("\r\n  max_tier ");
  put_u64(s_max_tier);
  pl011_puts("\r\n");
}

static void shell_dispatch(const char* line) noexcept {
  line = str_trim(line);
  if (*line == '\0') return;

  ++s_cmd_count;

  if (str_eq(line, "help operator")) {
    cmd_help(true);
    return;
  }

  switch (t81::ternaryos::shell_builtin_command(line)) {
    case t81::ternaryos::ShellBuiltinCommand::Help:
      cmd_help();
      return;
    case t81::ternaryos::ShellBuiltinCommand::Tui:
    case t81::ternaryos::ShellBuiltinCommand::Studio:
      cmd_builtin_text(t81::ternaryos::ShellBuiltinCommand::Studio);
      return;
    case t81::ternaryos::ShellBuiltinCommand::Agent:
      cmd_builtin_text(t81::ternaryos::ShellBuiltinCommand::Agent);
      return;
    case t81::ternaryos::ShellBuiltinCommand::Uname:
      cmd_uname();
      return;
    case t81::ternaryos::ShellBuiltinCommand::Version:
      cmd_version();
      return;
    case t81::ternaryos::ShellBuiltinCommand::Policy:
      cmd_policy();
      return;
    case t81::ternaryos::ShellBuiltinCommand::None:
      break;
  }

  if      (str_eq(line, "exit"))    { cmd_exit(""); }
  else if (str_starts_with(line, "exit ")) { cmd_exit(str_after_token(line)); }
  else if (str_starts_with(line, "policy ")) {
    pl011_puts("  policy denied: policy root is immutable in the guest\r\n");
  }
  else if (str_starts_with(line, "cd ")) { cmd_cd(str_after_token(line)); }
  else if (str_eq(line, "cd"))      { cmd_cd("/"); }
  else if (str_eq(line, "ls"))      { cmd_ls(""); }
  else if (str_starts_with(line, "ls ")) { cmd_ls(str_after_token(line)); }
  else if (str_eq(line, "cat"))     { pl011_puts("  cat invalid\r\n"); }
  else if (str_starts_with(line, "cat ")) { cmd_cat(str_after_token(line)); }
  else if (str_eq(line, "hash"))    { pl011_puts("  hash invalid\r\n"); }
  else if (str_starts_with(line, "hash ")) { cmd_hash(str_after_token(line)); }
  else if (str_eq(line, "run"))     { pl011_puts("  run invalid\r\n"); }
  else if (str_starts_with(line, "run ")) { cmd_run(str_after_token(line)); }
  else if (!s_program_dir && str_eq(line, "compile")) { pl011_puts("  compile invalid\r\n"); }
  else if (!s_program_dir && str_starts_with(line, "compile ")) {
    cmd_compile(str_after_token(line));
  }
  else if (str_eq(line, "service")) { cmd_service("list"); }
  else if (str_starts_with(line, "service ")) { cmd_service(str_after_token(line)); }
  else if (str_eq(line, "tier"))    { cmd_tier(""); }
  else if (str_starts_with(line, "tier ")) { cmd_tier(str_after_token(line)); }
  else if (str_eq(line, "canonfs")) { cmd_canonfs(); }
  else if (str_eq(line, "canonfs ls")) { cmd_canonfs_ls(); }
  else if (str_starts_with(line, "canonfs hash ")) {
    cmd_canonfs_hash(str_trim(str_after_token(str_after_token(line))));
  }
  else if (str_starts_with(line, "canonfs run ")) {
    (void)cmd_canonfs_run(str_trim(str_after_token(str_after_token(line))));
  }
  else if (str_eq(line, "irq"))     { cmd_irq(); }
  else if (str_eq(line, "el0"))     { cmd_el0(); }
  else if (str_eq(line, "waits"))   { cmd_waits(); }
  else if (str_eq(line, "status"))  { cmd_status(); }
  else if (str_eq(line, "threads")) { cmd_threads(); }
  else if (str_eq(line, "sched"))   { cmd_sched(); }
  else if (str_eq(line, "faults"))  { cmd_faults(); }
  else if (str_eq(line, "gov"))     { cmd_gov(); }
  else {
    pl011_puts("  [axion] ShellExec: Deny -- '");
    pl011_puts(line);
    pl011_puts("' not in builtin table\r\n");
  }
}

// ── Static shell buffer (file scope avoids static-local runtime concerns) ────

static char s_line[256];
static int  s_line_len;

// ── Bridge entry point ────────────────────────────────────────────────────────
//
// Called from qemu_bare_kernel_entry() (C linkage) after the bare-metal C
// probe has confirmed EL1 PL011 MMIO access.  Never returns on AArch64;
// returns immediately on hosted builds.

extern "C" void qemu_cpp_bridge_entry(void) noexcept {
  // Capture boot timestamp.
  s_boot_cntpct = read_cntpct();

  // Register kernel thread (tid=1) in the freestanding thread table.
  s_threads[0] = FsThread{1u, FsThreadState::Running, 0u};
  s_thread_count   = 1;
  s_current_thread = 0;

  s_has_blk = probe_virtio_blk_bare();

  // Governance banner.
  pl011_puts("\r\n");
  pl011_puts("  T81  --  Ternary OS for AI\r\n");
  pl011_puts("  ===========================\r\n");
  pl011_puts("\r\n");
  pl011_puts("[axion] policy engine: ready\r\n");
  if (s_has_blk) {
    pl011_puts("[axion] canonfs: mounted (persistent, virtio-blk)\r\n");
    canonfs_io_probe();
  } else {
    pl011_puts("[axion] canonfs: mounted (in-memory)\r\n");
  }
  pl011_puts("[axion] kernel thread tid=1: running\r\n");
  pl011_puts("[axion] event loop: priority dispatch (interrupt > pager > sched)\r\n");

  // Wire hardware timer interrupts: GICv3 + ARM physical timer (PPI 30, ~100Hz).
  bridge_hw_init_aarch64();
  pl011_puts("[axion] hw timer: GICv3 PPI30 armed (10ms)\r\n");

  // Phase 5: Install controlled TTBR0 page tables before ERETing to EL0.
  // el0_mmu_init() replaces EDK2's identity-mapped TTBR0 with a minimal table
  // that maps only the code page (EL0 R+X) and the stack page (EL0 R/W).
  el0_mmu_init();
  s_el0_page_isolated = true;
  pl011_puts("[axion] el0: page-isolated (TTBR0 active, EL0 stack mapped)\r\n");

  // EL0 init probe: ERET to axion_el0_entry at EL0t.
  // Phase 6 sequence (RFC-00BC):
  //   SVC #1 (KernelCall/GetThreadIdentity) → wire request on EL0 stack
  //   SVC #3 (WriteSerial) → "[axion] el0: init OK (tid=1)\r\n"
  //   SVC #2 (ExitThread)  → ERET returns here
  run_el0_init();
  s_el0_init_ok = true;
  // Phase 6 CI gate: KernelCall SVC bridge is wired if we reached this point.
  s_el0_kernel_call_bridge_ok = true;
  pl011_puts("[axion] el0: kernel call bridge OK (KernelCall SVC wired)\r\n");

  // Phase 7: CanonFS process loading — read T81X from LBA 3, copy to proc code
  // page (already mapped in TTBR0 by el0_mmu_init), set tid=2, ERET to EL0.
  // The process emits "[axion] el0: process loaded from CanonFS (tid=2)" via
  // WriteSerial SVC #3, which is the Phase 7 CI gate.
  load_program_directory();
  // A governed program store never runs native fixtures.
  bool run_probes = s_has_blk;
  if (s_program_dir) {
    run_probes = false;
    pl011_puts("[axion] el0: boot probes skipped (governed program store)\r\n");
  }
  if (run_probes) {
    canon_exec_load_and_run();
  }

  // Phase 8: EL0 IPC roundtrip — load Process A (LBA 4, tid=2) and
  // Process B (LBA 5, tid=3); confirm A→B message delivery.
  // CI gate: "[axion] el0: IPC roundtrip OK (A->B, tid=2,3)"
  if (run_probes) {
    canon_ipc_load_and_run();
  }

  // Phase 9 (RFC-00BE): cooperative scheduler roundtrip — Process B (LBA 7,
  // tid=3) blocks on IpcReceive; Process A (LBA 6, tid=2) sends and exits;
  // scheduler resumes B; B exits.
  // CI gate: "[axion] el0: sched roundtrip OK (B blocked, A->B, tid=3<-2)"
  if (run_probes) {
    canon_sched_load_and_run();
  }

  // Phase 11 (RFC-00C0): T81X v2 identity hash validation + WaitForDevice
  // waker roundtrip — Process C (LBA 8, tid=4) parks on WaitForDevice;
  // EL1 wakes it directly; C exits.
  // CI gates: "[axion] el0: identity OK (hash=verified, tid=4)"
  //           "[axion] el0: device wake OK (WaitForDevice tid=4)"
  if (run_probes) {
    canon_identity_load_and_run();
  }

  // Phase 13 (RFC-00C2): GICv3 timer-driven WaitForDevice wake.
  //   Process D (tid=5) calls WaitForDevice; the SVC handler redirects ERET to
  //   fs_sched_device_wait_loop (wfi idle); the timer ISR wakes D via
  //   fs_sched_timer_device_wake(); D resumes and calls ExitThread.
  //   CI gates:
  //     "[axion] el0: irq identity OK (hash=verified, tid=5)"
  //     "[axion] el0: irq wake OK (WaitForDevice tid=5, timer-driven)"
  if (run_probes) {
    canon_irq_wake_load_and_run();
  }

  // Phase 15 (RFC-00C4): per-device filter — Process E (tid=6) sends
  //   WaitForDevice(device_id=30); only the timer IRQ (INTID 30) unblocks it.
  //   CI gate: "[axion] el0: device filter OK (device_id=30, tid=6)"
  if (run_probes) {
    canon_device_filter_load_and_run();
  }

  // Phase 16 (RFC-00C5): concurrent device wait — Process E (tid=6, did=30) and
  //   Process F (tid=7, did=0/any) both park on WaitForDevice simultaneously.
  //   Timer IRQ (INTID 30) wakes both via per-device filter; both exit cleanly.
  //   CI gate: "[axion] el0: concurrent wake OK (device_id=30, tid=6+7)"
  if (run_probes) {
    canon_concurrent_wait_load_and_run();
  }

  // Phase 17 (RFC-00C6): per-thread address-space isolation — same scenario as
  //   Phase 16 but with per-thread L3 tables.  Before each ERET the scheduler
  //   swaps s_l2[block_idx] to the target thread's private L3 + TLBI, so each
  //   thread can only access its own EL0 proc pages.
  //   CI gate: "[axion] el0: per-thread pt OK (tid=6+7, isolated)"
  if (run_probes) {
    canon_per_thread_pt_load_and_run();
  }

  // Phase 18 (RFC-00C7): EL0 fault containment — Process G (tid=8) immediately
  //   dereferences address 0x0 (unmapped at EL0), triggering a Data Abort
  //   (ESR_EL1 EC=0x24).  The EL1 synchronous vector (offset 0x400) now checks
  //   the EC field; non-SVC faults route to fs_sched_fault_handler() which marks
  //   the thread Faulted, records kGovThreadFault in the gov ring, and returns
  //   to EL1 without hanging.
  //   CI gate: "[axion] el0: fault contained (tid=8, ec=0x24)"
  if (run_probes) {
    canon_fault_contain_load_and_run();
  }

  // Phase 19 (RFC-00C8): concurrent fault isolation — start faulting tid=7
  //   with healthy tid=6 already Runnable.  tid=7 faults immediately;
  //   fs_sched_fault_handler() must switch directly to tid=6, which then
  //   completes the normal WaitForDevice(timer) -> ExitThread path.
  //   CI gate:
  //     "[axion] el0: concurrent fault OK (tid=7 faulted, tid=6 exited)"
  if (run_probes) {
    canon_concurrent_fault_load_and_run();
  }

  // Phase 20 (RFC-00CA): start a faulting thread with an EL0 query thread
  //   already Runnable.  After the fault-handler handoff, the query thread
  //   calls KernelCall(QueryFaultSummary) from EL0 and exits; EL1 validates
  //   the returned summary block from the thread's stack.
  //   CI gate:
  //     "[axion] el0: fault summary OK (tid=9 sees tid=8 fault)"
  if (run_probes) {
    canon_fault_summary_query_load_and_run();
  }

  // Phase 21 (RFC-00CB): start a faulting thread with an EL0 observer thread
  //   already Runnable. After the fault-handler handoff, the observer issues
  //   KernelCall(ReadFaultInbox) for tid=8 and EL1 validates the returned
  //   retained EC/FAR detail block from the observer's stack.
  //   CI gate:
  //     "[axion] el0: fault detail OK (tid=10 sees tid=8 ec=0x24 far=0x0)"
  if (run_probes) {
    canon_fault_detail_query_load_and_run();
  }

  // Phase 22 (RFC-00CC): start a faulting thread with an EL0 observer thread
  //   already Runnable. The observer queries retained fault detail for tid=8,
  //   acknowledges it through KernelCall(AcknowledgeThreadFault), then proves
  //   the retained detail has been drained on a second ReadFaultInbox call.
  //   CI gate:
  //     "[axion] el0: fault ack OK (tid=11 drained tid=8 fault)"
  if (run_probes) {
    canon_fault_ack_load_and_run();
  }

  // Phase 23 (RFC-00CD): start a faulting thread with an EL0 observer thread
  //   already Runnable. The observer drains tid=8 at the thread-inbox level,
  //   then queries QuerySupervisorRecoveryStatus and proves supervisor
  //   recovery remains pending while drained_threads increases to 1.
  //   CI gate:
  //     "[axion] el0: supervisor recovery OK (tid=12 pending=1 drained=1)"
  if (run_probes) {
    canon_supervisor_recovery_query_load_and_run();
  }

  // Phase 24 (RFC-00CE): start a faulting thread with an EL0 observer thread
  //   already Runnable. The observer drains tid=8, queries supervisor
  //   recovery status, acknowledges supervisor fault group 1, and then proves
  //   recovery moved from pending to acknowledged.
  //   CI gate:
  //     "[axion] el0: supervisor ack OK (tid=13 pending->0 acked=1)"
  if (run_probes) {
    canon_supervisor_ack_load_and_run();
  }

  if (s_program_dir) {
    pl011_puts("[axion] programs: ");
    put_u64(s_program_count);
    pl011_puts(" policy=");
    put_hex_bytes(s_policy_digest, 64u);
    pl011_puts("\r\n");
    if ((s_dir_flags & subset::kFlagScript) != 0u && s_script_len <= sizeof(s_script)) {
      bool loaded = true;
      for (uint32_t off = 0; off < s_script_len; off += 512u) {
        if (!canon_store_read_lba(subset::kScriptLba + off / 512u)) {
          loaded = false;
          break;
        }
        const uint8_t* sec = canon_store_sector_buf();
        for (uint32_t i = 0; i < 512u; ++i) s_script[off + i] = static_cast<char>(sec[i]);
      }
      if (loaded) {
        s_shell_exit_requested = false;
        uint32_t pos = 0;
        uint32_t index = 0;
        while (pos < s_script_len && !s_shell_exit_requested) {
          int n = 0;
          while (pos < s_script_len && s_script[pos] != '\n') {
            if (n < static_cast<int>(sizeof(s_line)) - 1) s_line[n++] = s_script[pos];
            ++pos;
          }
          ++pos;
          s_line[n] = '\0';
          pl011_puts("[t8sg begin ");
          put_u64(index);
          pl011_puts("]\r\n");
          shell_dispatch(s_line);
          pl011_puts("[t8sg end ");
          put_u64(index);
          pl011_puts("]\r\n");
          ++index;
        }
        pl011_puts("[t8sg done]\r\n");
      }
      power_off();
      return;
    }
    if ((s_dir_flags & subset::kFlagAutorun) != 0u) {
      for (uint32_t i = 0; i < s_program_count; ++i) run_guest_program(s_programs[i]);
      power_off();
      return;
    }
  }
  pl011_puts("[axion] t81sh: ready (principal=axion, tier=");
  put_u64(s_shell_tier);
  pl011_puts(")\r\n");

  pl011_puts("\r\n");
  shell_print_prompt();

  s_line_len = 0;
  s_shell_exit_requested = false;

  // ── Priority-dispatch event loop ─────────────────────────────────────────────
  // Mirrors axion_kernel_step() priority order:
  //   1. Fault queue      (placeholder — no hardware faults in this context)
  //   2. Interrupt source (serial RX ≡ our hardware interrupt equivalent)
  //   3. Pager events     (placeholder — no memory pressure in this context)
  //   4. Scheduler tick   (cooperative round-robin, every kSchedTickInterval iters)
  //
  // On hosted builds all bare-metal asm compiles away and the loop exits
  // immediately so unit tests can link without MMIO access.
  for (;;) {
#if !defined(__aarch64__) || defined(__APPLE__)
    return;  // hosted: return immediately for test linkage
#endif
    ++s_loop_iters;

    // Priority 2 — serial RX (interrupt source).
    if (pl011_rx_ready()) {
      const int c = pl011_getchar();
      if (c >= 0) {
        ++s_interrupt_count;
        if (c == '\r' || c == '\n') {
          s_line[s_line_len] = '\0';
          pl011_puts("\r\n");
          shell_dispatch(s_line);
          s_line_len = 0;
          if (s_shell_exit_requested) {
            power_off();
            return;
          }
          shell_print_prompt();
        } else if (c == 127 || c == '\b') {
          if (s_line_len > 0) { --s_line_len; pl011_puts("\b \b"); }
        } else if (s_line_len < static_cast<int>(sizeof(s_line)) - 1) {
          s_line[s_line_len++] = static_cast<char>(c);
          pl011_putchar(static_cast<char>(c));
        }
      }
      continue;
    }

    // Priority 3 — pager (no-op placeholder).
    // Priority 4 — fallback poll tick (active before GICv3 IRQs are live, or
    //              every 10 000 iterations as a safety net).
    if (s_timer_irqs == 0 || (s_loop_iters % 10000u) == 0) {
      freestanding_sched_tick();
    }

    // Idle: WFI — wakes on the next timer or serial IRQ.
#if defined(__aarch64__) && !defined(__APPLE__)
    __asm__ volatile("wfi" ::: "memory");
#endif
  }
}
