# SCG-08 Gate 1 Acceptance, RFC-00E1 Ratification & Gate 2 Option A Authorization

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [SCG-08 Gate 1 Acceptance, RFC-00E1 Ratification & Gate 2 Option A Authorization](#scg-08-gate-1-acceptance-rfc-00e1-ratification-&-gate-2-option-a-authorization)
  - [1. Five Satisfaction Conditions (`SCG08_GATE2_AUTHORIZATION_CRITERIA.md`)](#1-five-satisfaction-conditions-`scg08_gate2_authorization_criteriamd`)
  - [2. Attributable Authorization Record](#2-attributable-authorization-record)

<!-- T81-TOC:END -->


**Document ID:** `T81-SCG-08-GATE2-AUTH-20261202-01`  
**Status:** SIGNED & ACTIVE (Bounded to `EXP-SCG08-01` Campaign Option A)  
**Decision Timestamp:** `2026-12-02T07:08:41-05:00`  
**Authorizing Maintainer:** `@t81dev` (Lead Developer, `t81dev/t81-foundation`)  
**Pinned Baseline Revision (`origin/main`):** `f6a90d760dd55063d6f7f1c7364afc4e77c5e3de`

---

## 1. Five Satisfaction Conditions (`SCG08_GATE2_AUTHORIZATION_CRITERIA.md`)

1. **`RFC-00E1` Ratification:** [`spec/rfcs/RFC-00E1-balanced-ternary-multi-precision-arithmetic-contract.md`](../../../../spec/rfcs/RFC-00E1-balanced-ternary-multi-precision-arithmetic-contract.md) and [`spec/rfcs/index.md`](../../../../spec/rfcs/index.md) are ratified to `Status: accepted`, locking the signed domain $\mathcal{D}_{\text{signed},B} = [-2^{B-1}, 2^{B-1}-1]$ across $B \in \{64, 128, 256, 512, 1024\}$, limb allocation table, stipulated $W_{\text{ops}}$ kernel proxy, 38 table lookups per `addc()`, and 5-dimensional `ExactBigIntOracle` validation rules. Historical `ADDENDUM-06` and pre-`2026-12-02` Gate 1 approval remain accurately classified as `NOT VERIFIED`.
2. **Formal Gate 1 Acceptance & Path Reconciliation:** [`SCG08_PHASE0_RESEARCH_CHARTER.md`](../../../research/continuity/SCG08_PHASE0_RESEARCH_CHARTER.md) §13 reconciles the placeholder path `tests/cpp/test_scg08_01_carry_work.cpp` to the implemented harness [`experiments/scg08_arithmetic_work/test_exp_scg08_01.cpp`](../../../../experiments/scg08_arithmetic_work/test_exp_scg08_01.cpp) and [`CMakeLists.txt`](../../../../experiments/scg08_arithmetic_work/CMakeLists.txt). All `8/8` `^t81_exp_scg08_01` CTest suites (`179 / 1,000` smoke ceiling, negative oracle rejection, and schema suites) are verified passing and Gate 1 is formally **ACCEPTED**.
3. **Preregistered Campaign Shape & Frozen Falsifiers (Option A Selected Prior to Execution):**
   - **Selected Design:** **Option A** (Registered Charter Protocol, [`SCG08_PHASE0_RESEARCH_CHARTER.md`](../../../research/continuity/SCG08_PHASE0_RESEARCH_CHARTER.md) §10.3–§10.5 and [`SCG08_RECONCILIATION_REPORT_20261111.md`](../../../research/continuity/SCG08_RECONCILIATION_REPORT_20261111.md) §2.1):
     - **Tier 1 (Contiguous Markov Stream):** $M = 10{,}000{,}000$ ($10^7$) contiguous elementary digit steps initialized with single initial carry $c_0 = 0$ and deterministic seed `0x5C608001ULL` for both balanced ternary and binary (`2` contiguous streams, `20,000,000` total digit steps), reporting asymptotic effective sample variance ($M_{\text{eff}} \approx 0.8M$).
     - **Tier 2 (5-Band Multi-Precision Work & Oracle Parity):** Across all 5 matched signed bands $B \in \{64, 128, 256, 512, 1024\}$, evaluate `250` uniformly sampled signed operand pairs $(A, B) \in [-2^{B-1}, 2^{B-1}-1]^2$ (`seed = 0x5C608001ULL ^ bit_width`) plus the `7` deterministic boundary pairs (`257` pairs/band × `5` bands = `1,285` multi-precision pairs × `4` kernel operations = `5,140` kernel invocations), enforcing all 5 dimensions of `ExactBigIntOracle` validation on every pair under a dedicated fail-closed campaign budget ceiling of `6,000` cumulative `record_trial()` calls (`5,142` total trials executed).
   - **Frozen Preregistered Thresholds & Stopping Rules (Immutable):**
     - Tier 1 intervals: $f_{\text{gen}|0} \in [0.217, 0.227]$, $f_{\text{trans}} \in [0.161, 0.172]$, $f_{\text{occ}} \in [0.245, 0.255]$, $f_{\text{cont}|\text{act}} \in [0.328, 0.338]$, $\bar{L}_{\text{run}} \in [1.450, 1.550]$ trits; Tier 1 falsification if ternary $f_{\text{occ}} > 0.300$ or $(f_{\text{occ}} / \log_2 3) \ge 0.500$.
     - Tier 2 parity target: $W_{\text{ops}}$ per bit ratio $\le 1.10\times$ vs binary at $B \ge 512$ bits.
     - **Universal Falsification Stopping Rule (Charter §10.5 line 507):** If total elementary operations per bit ($W_{\text{ops}} / B$) for balanced ternary exceeds binary by **$> 2.0\times$ across all evaluated bands**, software multi-precision arithmetic advantage on binary hosts (`H02` software limb work) is **FORMALLY FALSIFIED**.
4. **Strict Artifact & Invariant Separation:**
   - [`experiments/scg08_arithmetic_work/gate1_evidence_record.json`](../../../../experiments/scg08_arithmetic_work/gate1_evidence_record.json) (`179` trials, `evidence_generation_sha: null`) and [`evidence_schema.json`](../../../../experiments/scg08_arithmetic_work/evidence_schema.json) remain **byte-for-byte unmodified** (`0` diff lines).
   - Campaign Option A writes exclusively to `experiments/scg08_arithmetic_work/gate2_option_a/`.
   - `W_ops` weights, `include/t81/**` (`PUBLIC_API_LOCK.json` `2.3.1`), and `TISC v1.9.0` remain **unmodified** (`0` diff lines).
5. **Non-Equivalence to Physical Hardware (`H01` / Investigation 10A):**
   - Software execution on binary host CPUs (`Apple Silicon M2 arm64` / `x86_64`) does **not** measure native 3-state semiconductor silicon and does **not** unblock `H01` / Investigation 10A (`PHYSICAL EVALUATION BLOCKED`), `F01-HOST-BOLQ-v1` (`M1–M6 STOP`), `AXION-AI-001` (`HD01–HD06`), or `T81-AIOPT-001 M2` (`EXECUTION_BLOCKED`).

---

## 2. Attributable Authorization Record

- **Authorized By:** `@t81dev` (explicit interactive maintainer decision recorded `2026-12-02T07:08:41-05:00`: *"Ratify RFC-00E1, accept Gate 1, and authorize Gate 2 Campaign Option A (10^7 contiguous carry-chain steps)"*)
- **Scope:** Single-campaign authorization for `EXP-SCG08-01` **Option A** only. Committed prior to executing any Gate 2 campaign binary so the pre-execution commit SHA pins `evaluated_implementation_sha`.
