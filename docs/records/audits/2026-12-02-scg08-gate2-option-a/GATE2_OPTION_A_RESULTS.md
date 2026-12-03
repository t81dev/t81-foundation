# EXP-SCG08-01 Gate 2 Campaign Option A — Execution Receipt & Scientific Closure (`2026-12-02`)

<!-- T81-TOC:BEGIN -->

## Table of Contents

- [EXP-SCG08-01 Gate 2 Campaign Option A — Execution Receipt & Scientific Closure (`2026-12-02`)](#exp-scg08-01-gate-2-campaign-option-a-—-execution-receipt-&-scientific-closure-`2026-12-02`)
  - [1. Executive Dispositions](#1-executive-dispositions)
  - [2. Tier 1 Results — $10^7$ Contiguous Carry-Chain Steps (`c_0 = 0`, `M_eff = 8,000,000`)](#2-tier-1-results-—-$10^7$-contiguous-carry-chain-steps-`c_0-=-0`-`m_eff-=-8000000`)
  - [3. Tier 2 Results — 5-Band Multi-Precision Work (`257` Pairs/Band = `1,285` Pairs, `5,142 / 6,000` Trials)](#3-tier-2-results-—-5-band-multi-precision-work-`257`-pairsband-=-`1285`-pairs-`5142--6000`-trials)
    - [Mechanistic Explanation & Boundary Preservation](#mechanistic-explanation-&-boundary-preservation)
  - [4. Exact Reproduction Commands](#4-exact-reproduction-commands)

<!-- T81-TOC:END -->


**Document ID:** `T81-SCG-08-GATE2-OPTION-A-RESULTS-20261202`  
**Experiment:** `EXP-SCG08-01` (Campaign Option A: $10^7$ Contiguous Carry-Chain Steps + 5-Band Multi-Precision Work)  
**Authorizing Record:** [`AUTHORIZATION_DECISION.md`](AUTHORIZATION_DECISION.md) (`24c8022a389e1911391fdc5f274f2b8bc5e83ee2`, signed by `@t81dev`)  
**Pinned Baseline (`origin/main`):** `f6a90d760dd55063d6f7f1c7364afc4e77c5e3de`  
**Raw Artifact:** [`experiments/scg08_arithmetic_work/gate2_option_a/gate2_option_a_campaign_record.json`](../../../../experiments/scg08_arithmetic_work/gate2_option_a/gate2_option_a_campaign_record.json)  
**Artifact SHA-256 (Bit-Identical Replay Verified):** `7d166233a79791f682625b6e15daa90acfb144c60afa4b2fafae3a7d21863ae1`  
**Host Environment:** `Apple Silicon M2 (arm64-apple-darwin, AppleClang 21.0.0.21000101, -O3 -DNDEBUG)`

---

## 1. Executive Dispositions

| Tier / Hypothesis | Preregistered Criterion (`SCG08_PHASE0_RESEARCH_CHARTER.md` §10.5) | Measured Outcome | Scientific Disposition |
| :--- | :--- | :--- | :--- |
| **Tier 1 (`H02-A`): Mathematical 3-State Carry Markov Chain** | All 5 empirical metrics over $M = 10^7$ contiguous steps (`c_0 = 0`, seed `0x5C608001ULL`) fall inside frozen intervals | **`5 / 5` intervals satisfied** ($f_{\text{occ}} = 0.250034$ vs binary $0.500584$; $\bar{L}_{\text{run}} = 1.4998$ trits vs binary $4.0022$ bits) | **`SUPPORTED`** (Mathematical digit-level carry reduction verified) |
| **Tier 2 (`H02` Software Limb Work): Multi-Precision `T81Limb27` vs 64-Bit Binary Limbs** | Parity target $\le 1.10\times$ at $B \ge 512$; **Immediate Falsification Closure Rule if $W_{\text{ops}}/B > 2.0\times$ across all 5 bands** | Addition $W_{\text{ops}}$ ratio **`12.92×–17.83×`**; Multiplication $W_{\text{ops}}$ ratio **`176.83×–203.66×`** across all 5 bands (`1,285/1,285` `ExactBigIntOracle` 5-D checks passed) | **`FALSIFIED`** (Closed under preregistered `> 2.0×` universal stopping rule) |
| **Physical Hardware (`H01` / Inv 10A)** | Software emulation on binary CPUs cannot establish native 3-state silicon metrics | Not evaluated on physical ternary silicon | **`PHYSICAL EVALUATION BLOCKED` (Unchanged)** |

---

## 2. Tier 1 Results — $10^7$ Contiguous Carry-Chain Steps (`c_0 = 0`, `M_eff = 8,000,000`)

| Metric | Theoretical Ternary | Preregistered Interval | Measured Ternary ($\pm$ 95% CI) | Measured Binary ($10^7$ bits) | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| $f_{\text{gen}\mid 0}$ | $2/9 \approx 0.222222$ | $[0.217, 0.227]$ | **`0.22229193`** ($\pm 0.00033271$) | `0.25044978` | **PASS** |
| $f_{\text{trans}}$ | $1/6 \approx 0.166667$ | $[0.161, 0.172]$ | **`0.16671150`** ($\pm 0.00025828$) | `0.12507860` | **PASS** |
| $f_{\text{occ}}$ | $1/4 = 0.250000$ | $[0.245, 0.255]$ | **`0.25003350`** ($\pm 0.00030008$) | `0.50058420` | **PASS** |
| $f_{\text{cont}\mid\text{act}}$ | $1/3 \approx 0.333333$ | $[0.328, 0.338]$ | **`0.33324335`** ($\pm 0.00065325$) | `0.75013489` | **PASS** |
| $\bar{L}_{\text{run}}$ | $1.500000$ trits | $[1.450, 1.550]$ | **`1.49979755`** trits | `4.00215704` bits | **PASS** |
| $f_{\text{occ}} / \log_2 3$ (per info bit) | $0.157732$ | $< 0.500$ | **`0.15775357`** | `0.50058420` | **PASS (`3.17×` lower)** |

---

## 3. Tier 2 Results — 5-Band Multi-Precision Work (`257` Pairs/Band = `1,285` Pairs, `5,142 / 6,000` Trials)

Every pair (`7` deterministic boundary pairs + `250` exact zero-bias uniform signed draws in $[-2^{B-1}, 2^{B-1}-1]$ per band) passed all 5 `ExactBigIntOracle` dimensions (`numerical_equality`, `overflow_classification`, `canonical_digits`, `sign_handling`, `absence_of_truncation`).

| Band ($B$ bits) | Mean Add $W_{\text{ops}}$ (Ternary vs Binary) | Add Ratio ($T / B$) | Mean Mul $W_{\text{ops}}$ (Ternary vs Binary) | Mul Ratio ($T / B$) | Ternary Mul Unpacks / Repacks / Tryte Decodes / Encodes (`257` pairs) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **64** | `88.40` vs `6.84` | **`12.92×`** | `5,107.31` vs `28.88` | **`176.83×`** | `1,028` / `1,285` / `37,008` / `30,069` |
| **128** | `140.92` vs `10.85` | **`12.99×`** | `18,494.99` vs `101.84` | **`181.60×`** | `1,542` / `2,056` / `55,512` / `46,260` |
| **256** | `289.25` vs `18.89` | **`15.31×`** | `74,394.02` vs `383.08` | **`194.20×`** | `3,084` / `3,598` / `111,024` / `87,894` |
| **512** | `587.55` vs `35.02` | **`16.78×`** | `298,195.41` vs `1,486.82` | **`200.56×`** | `6,168` / `6,682` / `222,048` / `171,162` |
| **1024** | `1,187.70` vs `66.60` | **`17.83×`** | `1,193,307.12` vs `5,859.33` | **`203.66×`** | `12,336` / `12,850` / `444,096` / `337,698` |

### Mechanistic Explanation & Boundary Preservation
1. **Why Tier 1 Succeeds While Tier 2 Falsifies Software Advantage:** At the mathematical digit level (`H02-A`), balanced ternary's symmetric carry cancellation reduces stationary carry occurrence to $1/4$ (vs $1/2$ in binary) and shortens expected carry runs to $1.5$ trits (vs $4.0$ bits). However, on binary 64-bit host CPUs (`H02` software limbs), `T81Limb27::addc()` executes `38` LUT lookups per 27-trit (`42.8`-bit) limb whereas binary addition uses 2 hardware 64-bit ALU instructions per limb, and ternary multiplication performs trit-level schoolbook convolution plus tryte unpacking/repacking compared to native $64 \times 64 \to 128$-bit hardware word multiplies.
2. **Preserved Boundaries:** `experiments/scg08_arithmetic_work/gate1_evidence_record.json` (`179` trials), `evidence_schema.json`, `W_ops` weights, `include/t81/**` (`PUBLIC_API_LOCK.json` `2.3.1`), and `TISC v1.9.0` have **`0` diff lines**. Software falsification on binary ALUs does **not** falsify hypothetical native 3-state hardware (`H01` / Investigation 10A remains `BLOCKED`).

---

## 4. Exact Reproduction Commands

```bash
cmake -S . -B build-scg08 -G Ninja -DCMAKE_BUILD_TYPE=Release -DT81_BUILD_EXPERIMENTS=ON
cmake --build build-scg08 --target t81_exp_scg08_01_test t81_exp_scg08_01_gate2_option_a -j4
./build-scg08/t81_exp_scg08_01_gate2_option_a \
  --out experiments/scg08_arithmetic_work/gate2_option_a/gate2_option_a_campaign_record.json \
  --baseline-sha f6a90d760dd55063d6f7f1c7364afc4e77c5e3de \
  --auth-sha 24c8022a389e1911391fdc5f274f2b8bc5e83ee2 \
  --timestamp-utc 2026-12-02T12:25:00Z
ctest --test-dir build-scg08 -R "^t81_exp_scg08_01" --output-on-failure
```
