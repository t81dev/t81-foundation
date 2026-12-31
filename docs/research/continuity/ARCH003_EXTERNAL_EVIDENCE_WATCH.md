# ARCH-003 external evidence watch

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [ARCH-003 external evidence watch](#arch-003-external-evidence-watch)
  - [2026-12-18 entry (window 2026-12-11 to 2026-12-18)](#2026-12-18-entry-window-2026-12-11-to-2026-12-18)
    - [Repository relevance](#repository-relevance)
    - [Clock semantics (unchanged)](#clock-semantics-unchanged)
    - [Disposition](#disposition)
    - [Design notes for later Axion work (non-normative)](#design-notes-for-later-axion-work-non-normative)
  - [Adding an entry](#adding-an-entry)

<!-- T81-TOC:END -->


**Status:** Observation record only. It does not accept, amend, or activate the
proposed ARCH-002-R1 protocol, the ARCH-003 I2 implementation, or the
ARCH-003-R2 deadline-authority amendment
([`#714`](../archive/714-arch002-equality-protocol.md),
[`#716`](../archive/716-arch003-i2-implementation-report.md),
[`#719`](../archive/719-arch003-r2-proposal.md)). It authorizes no protocol
change, experiment, host qualification, or campaign.

The blocking qualification under canonical H05 remains
`HOST_CLOCK_ENFORCEMENT_BLOCKED`: there is no direct evidence that the target
ARM64 guest keeps correct, independently verifiable time across physical host
sleep and resume.

Machine-readable entries live in
[`evidence/arch003_external_watch.json`](evidence/arch003_external_watch.json).
`tests/ci/test_arch003_external_watch.py` fails if an entry marks the host-suspend
gap resolved without qualifying evidence, or flips an authorization flag.

## 2026-12-18 entry (window 2026-12-11 to 2026-12-18)

Source: a user-supplied research briefing. Its links carried AI referral tags;
those were stripped, and each item was re-checked against primary or mirrored
archives in this session.

| Development | Evidence grade | Session check | Closes host-suspend gap |
| --- | --- | --- | --- |
| [QEMU 11.2.0 release](https://www.qemu.org/2026/12/18/qemu-11-2-0/) (2026-12-18) | Upstream release | Verified: 3,900+ commits, 314 authors, new ARM CPU features, non-confidential guests on `guest_memfd`. No timekeeping claim. | No |
| [arm64 fp-stress KVM guest coverage](https://lists.openwall.net/linux-kernel/2026/12/13/777) (Mark Brown, v2) | Partially applied patch series | Verified: patches 01–07 applied to arm64 `for-next/selftests` on 2026-12-13; 08–11 held pending KVM-maintainer input. A reviewer reported on-list testing of the full series on QEMU and Apple M4 pKVM. That report is self-reported, not a published result. | No |
| [arm64 CCA Realm memory management](https://lore-kernel.gnuweeb.org/lkml/20261216161749.161009-1-steven.price@arm.com/t/) (Steven Price) | Active patch development | Verified with correction: the briefing cites v7 (2026-12-10); v8 was posted 2026-12-16, dropped earlier Tested-by tags, and states it does not by itself enable Realm creation. | No |

### Repository relevance

- QEMU 11.2.0 is not adopted here. `qemu-boot.yml` and `qemu-verification.yml`
  use Ubuntu 24.04's unpinned distro `qemu-system-aarch64`. The only recorded
  local QEMU evidence is 10.2.2 in
  `research/experiments/base01_resource_accounting/`. Upgrading QEMU is not
  evidence of clock correctness.
- The fp-stress series is a verification pattern: test a guest while the host
  runs a competing workload. Correctness in isolation does not establish
  correctness under contention.
- The CCA series is an architectural pattern: ordinary and protected VMs declare
  different memory-management behaviour rather than sharing one set of
  assumptions.

### Clock semantics (unchanged)

| Property | `CLOCK_BOOTTIME` | `CLOCK_MONOTONIC_RAW` |
| --- | --- | --- |
| Monotonic | Yes | Yes |
| Includes guest-recognized suspend | Yes | No |
| NTP frequency adjustment | Yes | No |
| Detects physical host sleep on its own | No | No |

A host entering sleep does not necessarily produce a guest-recognized suspend.
QEMU record/replay reproduces recorded clock events; it does not show that live
host timekeeping is correct through physical sleep. The R2 proposal pairs
`CLOCK_BOOTTIME` with `CLOCK_MONOTONIC` (matching rate) on the host, not inside
the guest, for the same reason.

References: [Linux timekeeping](https://docs.kernel.org/core-api/timekeeping.html),
[`clock_gettime(3)`](https://www.man7.org/linux/man-pages/man3/clock_gettime.3.html),
[QEMU record/replay](https://www.qemu.org/docs/master/system/replay.html).

### Disposition

| ARCH-003 question | Disposition |
| --- | --- |
| Guest monotonic continuity | No new ARM64 qualification |
| Host sleep detection | Unresolved |
| Guest suspend accounting | Semantics understood; target behaviour unqualified |
| Hypervisor pause/resume | No new ARM64 timekeeping result |
| Scheduler accounting | No new ARM64 qualification |
| Bounded execution | No new formal guarantee |
| Reproducible verification | Useful new upstream test pattern; not T81 evidence |

### Design notes for later Axion work (non-normative)

These are carried forward as research tracks, not commitments. Horizon D
(`DEC-004`) and TernaryOS remain planned or experimental.

1. **Execution isolation:** environments declare an explicit security level
   (general, restricted agent, protected, hardware-backed confidential). Process
   isolation is not described as hardware protection.
2. **Lifecycle management:** pause, resume, restore, and terminate are observable
   events.
3. **Execution accounting:** CPU consumption, elapsed time, and scheduling delay
   are measured independently of the guest.
4. **Reproducibility:** host/guest tests record kernel, hypervisor, firmware, and
   workload revisions, and include host contention.

Protection, determinism, and correct time accounting are three separate
properties. Evidence for one is not evidence for the others.

## Adding an entry

Append a new object to `entries` in the JSON file and a dated section here. Only
set `host_suspend_gap.status` to anything other than `unresolved` when
`qualifying_evidence` lists a direct experiment on the target ARM64 guest across
physical host sleep, with source, environment, and revisions. Changing any
`authorization` flag requires the applicable human decision and is out of scope
for a watch entry.
