# T81 Foundation

[English](README.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Русский](README.ru.md) · [한국어](README.ko.md)

### 개방형 균형 삼진(Balanced Ternary) 시스템 연구 플랫폼 위에 구축된 AI 에이전트용 결정론적 3값(`{-1, 0, +1}`) 제어 평면.

**균형 삼진 · Fail-closed `Axion` 에어록 · 오프라인 Ed25519 영수증 · `TISC v1.9.0` 및 `CanonFS`**

[5분 에이전트 사이드카 빠른 시작](docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md) · [OS 독립 제어 평면](docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md) · [아키텍처 개요](docs/architecture/OVERVIEW.md) · [연구 헌장](docs/research/RESEARCH_CHARTER.md) · [계층형 AI OS 청사진(Horizon D)](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) · [연구 로드맵](docs/ROADMAP.md) · [AI 연구 컨텍스트](docs/ai-context/) · [결정성 표면 레지스트리(Determinism Surface Registry)](docs/governance/DETERMINISM_SURFACE_REGISTRY.md)

---

## T81이란 무엇인가?

**T81 Foundation**은 대안적 수치 표현—특히 균형 삼진(`{-1, 0, +1}`)—을 결정론적 실행, 콘텐츠 주소 지정 아티팩트 저장소(`CanonFS`), 부작용 발생 전 fail-closed 정책 게이팅(`Axion`), 그리고 오프라인 검증 가능한 Ed25519 영수증(`RFC-00D4`)과 결합하여 탐구하는 실험적 컴퓨팅 아키텍처이자 오픈소스 시스템 연구 플랫폼입니다.

T81은 논문상의 개념에 머무르지 않는 **실제로 동작하는 연구 도구**이며, 현재 두 가지 밀접하게 연결된 표면을 제공합니다:

1. **OS 독립 3값 AI 에이전트 제어 평면 (2분 만에 체험 가능):**
   - **3값 게이팅(`+1 / 0 / -1`):** 일상적인 작업은 원자적으로 커밋하고(`+1 Allow`), 고위험 경로 또는 명령은 워크스페이스를 변경하지 않은 채 콘텐츠 주소 지정 `CanonFS` 격리 영역에 동결하며(`0 Defer`), 금지된 작업은 어떤 부작용도 발생하기 전에 fail-closed로 차단합니다(`-1 Deny`).
   - **17개 도구 네이티브 C++ MCP 서버(`t81 mcp serve`) 및 `PreToolUse` 훅 브리지(`t81 hook eval`):** Python 런타임 의존성 없음, `~5.48 MB` 바이너리, `~3.38 MiB` RSS, `~298 µs` `p99` 정책 지연 시간(`H07`), `PathJail` 격리, 격리된 다중 파일 트랜잭션(`t81.tx_begin`/`tx_commit`/`tx_abort`), 드라이런 `t81.policy_preflight`, 읽기 집합 검증(`expected_read_hashes`), 구조화된 `decision_reason` + `minimal_delta`, 그리고 읽기 전용 `t81.receipt_inspect`.
   - **5초 인간 검토 및 오프라인 검증:** `t81 receipt diff --quarantine <ref>`, `t81 receipt approve`/`reject`(`before_sha3_512` CAS 드리프트 검사 포함), `t81 receipt export`, 그리고 오프라인 `t81 receipt inspect --bundle`.
   - **순수 Python 제어 평면 SDK(`pip install t81==4.1.0`):** `t81` 콘솔 스크립트(`python -m t81`), `t81.McpClient`, `DEC-004` Plane 2 `t81.AdvisoryProposer`(preflight 단락 평가 + 필수 결정론적 폴백), 및 Second-Frontier `t81.DifficultyRouter` / `t81.compare_providers`.

2. **가설 기반 과학 연구 플랫폼(`H01`–`H08`):**
   - 동결된 **삼진 명령어 집합 컴퓨터(`TISC v1.9.0`)**, 호스티드 `T81VM`(및 Dual-Rail `(P, N)` `SBDR1T2D` 커널), AArch64 QEMU상의 실험적 베어메탈 프리스타딩 `Axion OS / TernaryOS`(`t81 enclave run`, `t81 ternaryos`), 승인된 `RFC-00D1` `CanonFS` v1 JSON 교환 규격, 그리고 동등한 이진 기준선 대비 재현 가능한 비교 벤치마크.

**본 프로젝트는 실험적 연구 플랫폼이며, 프로덕션 준비 완료나 보편적 삼진 우월성을 주장하지 않습니다.** 이진 기준선이 삼진 소프트웨어 구현보다 우수한 경우, 그러한 부정적 결과도 아래에 동일하게 명시적으로 공개합니다.

---

## 2분 만에 체험하기 (에이전트 에어록 및 오프라인 영수증)

### 1. 설치 또는 빌드

```bash
# Python SDK (PyPI — 네이티브 `t81` 콘솔 스크립트 및 `python -m t81` 포함)
pip install t81==4.1.0

# 또는 소스에서 네이티브 C++23 CLI(`t81`) 직접 빌드 (CMake 3.24+, C++23, Ninja)
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81 -j4
```

*(Apple Silicon M2 등 `8 GB` 통합 메모리 호스트에서는 전체 빌드 대신 타깃 빌드 `cmake --build build --target <target> -j4` 및 필터링된 `ctest --test-dir build -R <regex>` 사용을 권장합니다.)*

### 2. 에어록 워크스페이스 초기화 (`t81 mcp init`)

`4.1.0` 휠은 번들된 네이티브 CLI를 실행하는 `t81` 명령과 `python -m t81`을 함께 설치합니다. 소스 빌드를 사용하는 경우 `PATH`에 바이너리를 추가하십시오:

```bash
# 소스 빌드인 경우
export PATH="$PWD/build:$PATH"

# fail-closed axion_root.apl(경로 + 명령 규칙)을 생성하고
# 현재 t81 바이너리를 가리키는 mcpServers JSON을 출력합니다
t81 mcp init --root .
```

### 3. Python(`t81.McpClient`) 또는 `PreToolUse` 훅에서 실행하기

```python
from pathlib import Path
import t81

# 예제 파일 생성 (t81.tx_begin은 기존 파일이 필요합니다)
for name, body in (("src/app.py", "x = 1\n"), ("config/prod.json", '{"limit": 10}\n')):
    sample = Path(name)
    sample.parent.mkdir(parents=True, exist_ok=True)
    if not sample.exists():
        sample.write_text(body)

with t81.McpClient(".") as client:
    # 부작용 없는 드라이런 preflight (< 1 ms)
    pf = client.policy_preflight("axion_root.apl", ["src/app.py", "config/prod.json"])

    # 격리 트랜잭션 -> trit=0 Defer는 후보 변경을 CanonFS 격리 영역에 동결합니다
    tx = client.tx_begin(target_path="config/prod.json", backup_dir=".bk", isolated=True)
    Path(tx["staging_path"]).write_text('{"limit": 42}\n')
    commit = client.tx_commit(
        tx_id=tx["tx_id"],
        policy_path="axion_root.apl",
        justification="Raise limit for burst traffic",
        alternatives=["Keep limit=10 and scale horizontally"],
    )
    # commit["trit"] == 0, commit["quarantine_canonfs_ref"], commit["receipt_canonfs_ref"]
```

```bash
# 5초 인간 검토 + 승인 + 오프라인 포렌식 번들 검증
t81 receipt diff    --quarantine <64-hex-qref> --root . --ledger .t81_receipt_ledger
t81 receipt approve --quarantine <64-hex-qref> --root . --ledger .t81_receipt_ledger --json
t81 receipt export  --receipt    <64-hex-rref> --out ./forensic_bundle --ledger .t81_receipt_ledger --json
t81 receipt inspect --bundle ./forensic_bundle --json

# 또는 Claude Code / Cursor PreToolUse 훅에 연결 (파일 + 셸 명령)
echo '{"tool_input":{"command":"git push origin main"}}' | \
  t81 hook eval --policy axion_root.apl --root . --json
# 기본 종료 코드 2는 Defer와 Deny를 모두 차단합니다. 스크립트에서 Deny에 1을 받으려면 --trit-exit-codes를 추가하십시오.
```

> **보안 구분:** `Axion` 정책 규칙(`axion_root.apl`)은 **인가(authorization)**(`{-1, 0, +1}`)를 관장합니다. `RFC-00D4` Ed25519 영수증과 `CanonFS` `SHA3-512` 다이제스트는 평가된 대상의 **암호학적 진위성과 변조 탐지 무결성**을 입증할 뿐이며, 그 자체로 인가를 부여하거나 외부 입력의 의미적 진실성을 증명하지 않습니다.

전체 실행 가능한 예제는 [docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md](docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md), [examples/agent-airlock-ci/](examples/agent-airlock-ci/), [examples/cost-to-outcome-frontier/](examples/cost-to-outcome-frontier/)를 참조하십시오.

---

## 왜 균형 삼진인가?

균형 삼진은 대칭적인 세 상태를 사용합니다:

$$
T = \{-1, 0, +1\}
$$

이 대칭성은 부호 있는 산술, 편향 없는 반올림, Base-81 트라이트 그룹화(Base-81 자릿수당 $3^4 = 81$ 상태, 트라이트당 $3^6 = 729$ 상태, 트릿당 $\log_2 3 \approx 1.585$ 비트), 그리고 3값 인식/정책 논리(`-1` 거부, `0` 보류/격리/에스컬레이션, `+1` 허용/커밋)에 자연스럽게 대응됩니다.

이는 수학적 성질일 뿐이며, 이진 CPU에서 삼진 소프트웨어가 더 빠르다거나 물리적 삼진 실리콘이 우월하다는 증거가 아닙니다. 그 여부는 아래에 기록된 실증적 검증의 대상입니다.

---

## 연구를 통해 확인된 사실 (긍정적·부정적·차단된 증거)

연구는 불리하거나 부정적이거나 차단된 결과를 긍정적 결과만큼 분명하게 공개할 때 비로소 가치가 있습니다.

| 영역 | 상태 / 결과 | 범위가 한정된 결론 | 참고 문서 |
| :--- | :--- | :--- | :--- |
| **AVX2 패킹 삼진 vs INT8** | 부정적 (`-1`) | 네이티브 INT8(`17.15 GFLOP/s`)이 SIMD 디코드 오버헤드로 인해 패킹 2비트 삼진(`12.91 GFLOP/s`)보다 약 `32.8%` 빠름. | [Packed Ternary Report](docs/research/PACKED_TERNARY_MATVEC_PERFORMANCE_REPORT.md) |
| **자리올림 전파 (`SCG-08`)** | Option A 종료 (`H02-A` 지지 / `H02` 림 반증) · Option B 미승인 | `RFC-00E1` 비준; $10^7$ 단계에서 마르코프 자리올림 감소는 지지되었으나, 소프트웨어 다중 정밀도 림 `W_ops`는 `>2.0×` 중단 기준에 실패(`12.9×–17.8×` 덧셈, `176.8×–203.7×` 곱셈). | [`gate2_option_a/README.md`](research/experiments/scg08_arithmetic_work/gate2_option_a/README.md) |
| **거버넌스 실행 (`H07`)** | 종료 — 부분 지지 (영역 한정) | Apple M2에서 `Wasmtime 51.0.0 + OPA 1.23.0 + OpenSSL 3.6.2` 대비 T81이 바이너리 크기(`5.48 MB` vs `83.36 MB`), RSS(`3.38 MiB` vs `40.14 MiB`), `p99` 정책 지연(`298 µs` vs `446 µs`), 영수증 통합에서 우세; `Wasmtime + OPA`가 AOT 연산(`18.4×`) 및 콜드 스타트(`3.1×`)에서 우세. 이점은 삼진 산술이 아니라 단일 C++23 바이너리 통합에서 비롯됨. | [H07 Comparison](docs/research/H07_WASMTIME_OPA_COMPARISON.md) |
| **크로스 프로파일 결정성 (`CPA-004`/`005`)** | 검증됨 (범위 한정) | 동결된 351바이트 / 17-옵코드 TISC 프로그램이 호스티드 VM 3회 실행과 베어메탈 AArch64 QEMU 3회 부팅의 모든 25개 관측 경계에서 오라클과 일치. | [Determinism Registry](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| **적응형 티어링 (`H04-R02`)** | 조건부 (`0`) | 모델링된 비용 이점은 워크로드·메타데이터·변환 가정에 민감하게 의존하며, 물리적 속도는 미해결. | [H04-R02 Results](research/experiments/h04_r02_adaptive_representation/RESULTS.md) |
| **패턴 매칭 (`T81-AIOPT-001`)** | M1 판정 불가 / M2 종료-차단 | 워크로드가 순서 비교로 축소되는 경우 정확성 테스트 통과만으로는 최적화를 입증하지 못함. | [T81-AIOPT-001](docs/research/aiopt/) |
| **물리적 삼진 실리콘 (`H01` / Inv 10A)** | `BLOCKED` | 이진 CPU에서의 소프트웨어 에뮬레이션은 네이티브 삼진 하드웨어 문제를 해결하지 못하며, 대응되는 소자 특성 데이터가 부재함. | [Research Charter](docs/research/RESEARCH_CHARTER.md) |

기존의 중단/보류 조치(`F01-HOST-BOLQ-v1` `M1–M6 STOP`, `SCG-08` Option B 미승인, `T81-AIOPT-001` M2, `H01`/10A `BLOCKED`, 아카이브된 `AXION-AI-001` 초안)는 모두 그대로 유지됩니다.

---

## 아키텍처 및 서브시스템 성숙도

T81은 구현된 런타임과 향후 Horizon D 설계 목표를 4개 평면으로 구성합니다([`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md), `DEC-004`):

```text
+-------------------------------------------------------------------+
| Plane 1: 결정론적 정책 및 컨텍스트 (구현됨)                          |
|   Axion .apl (axion_root.apl) · TISC v1.9.0 · {-1, 0, +1} 격자     |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 2: 확률적 / 신경망 자문 (SDK 브리지; OS는 계획 단계)            |
|   자문 전용 · 직접 쓰기 권한 없음 · 결정론적 폴백 필수                 |
|   (Python AdvisoryProposer / DifficultyRouter; OS 헬퍼 = Horizon D)|
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 3: 하이브리드 조정 및 제어 평면 (구현됨)                        |
|   17-도구 C++ MCP · t81 hook eval · DPE+MCP tx · KEV 게이트 · R0–R4|
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 0: 결정론적 기반 및 엔클레이브 베이스 (구현됨)                   |
|   T81VM · CanonFS SHA3-512 · C++23 Ed25519 RFC-00D4 · SIMD/Metal  |
+-------------------------------------------------------------------+
```

| 구성 요소 | 성숙도 | 역할 및 경계 |
| :--- | :--- | :--- |
| **TISC ISA** | 동결됨 (Frozen) | 명령어 계약 (`v1.9.0`, `209`개 옵코드, `0–173` 핵심 동결) |
| **T81VM** | 안정 (Stable) | 호스티드 인터프리터, Dual-Rail `SBDR1T2D` (`fallback_count == 0`, NEON/AVX2/AVX-512 VPOPCNTDQ), [결정성 표면 레지스트리](docs/governance/DETERMINISM_SURFACE_REGISTRY.md)로 범위 한정 (Trace-JIT는 DCP 제외) |
| **Axion 커널** | 안정 (Stable) | 부작용 전 fail-closed 정책 엔진 (`axion_root.apl`, 경로 + 명령 게이팅); 프리스타딩 AArch64 엔클레이브(`t81 enclave run`) 및 `t81 ternaryos` CLI는 실험적 |
| **네이티브 C++ MCP, 훅 및 DPE** | 안정 (범위 한정) | 17개 도구 컴팩트 JSON-RPC 서버(`t81 mcp init`/`serve`), `t81 hook eval`(`--trit-exit-codes`), `DPE`+`MCP` `tx_begin`/`tx_commit`/`tx_abort` 격리(TLA+ `DpeBatchCommit`), KEV/자문 fail-closed 게이팅 |
| **CanonFS 및 Ed25519 영수증** | 안정 (범위 한정) | `SHA3-512` 저장소, **승인된** [`RFC-00D1`](spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md) v1 JSON 교환, 네이티브 C++23 Ed25519 [`RFC-00D4`](spec/rfcs/RFC-00D4-accountable-decision-bundle.md) 번들, `t81 receipt inspect`/`diff`/`approve`/`reject`/`export`/`verify-packet` |
| **T81 Core 및 Python SDK** | 안정 (Stable) | 동결된 C++ 헤더(`PUBLIC_API_LOCK.json` `v4.1.0`) 및 `sdk/python/t81/`(`t81==4.1.0`, `t81` 콘솔 스크립트, 순수 Python `McpClient`, `AdvisoryProposer`, `DifficultyRouter`, `eval_compare`, `discrete_process`) |
| **T81Lang** | 안정 (Stable) | TISC를 대상으로 하는 언어 프런트엔드, 표준 라이브러리 및 컴파일러 |
| **계층형 AI OS (Horizon D)** | 계획 / 설계 목표 | 4평면 신경-기호 목표 아키텍처([`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md), `DEC-004`); Plane 2 신경망 OS 서브시스템은 **미구현** |
| **초안 제안** | 초안 (비차단) | [`RFC-00D4-PQC`](docs/research/proposals/RFC-00D4-PQC-crypto-agility-addendum.md) (암호 민첩성), [`RFC-00D2`](spec/rfcs/RFC-00D2-daios-target-architecture-and-sequencing.md) (DAIOS 개념) |

---

## 검증 및 연구 랩

```bash
# 핵심 CTest 검증 실행
ctest --test-dir build --output-on-failure

# 종단 간 3값 에어록 + 오프라인 CI 영수증 번들 검증
python3 examples/agent-airlock-ci/run_agent_airlock.py

# 실제 25개 워크플로 Second-Frontier 비용-대-결과 분류 추적
python3 examples/cost-to-outcome-frontier/run_workflow_hygiene_triage.py

# 60초 stranger proof (BitNet-2B 스트리밍 + 거버넌스 MCP + 오프라인 Ed25519 검증)
python3 -m pip install .
python3 -m t81.examples.stranger_proof --keep-dir ./t81_proof_out
python3 -m t81.examples.stranger_proof --verify-bundle ./t81_proof_out/forensic_bundle

# 네이티브 MCP 테스트 스위트 + 11개 시나리오 침해 에이전트 검증
python3 examples/research/agent-receipt-sidecar/test_native_mcp.py
bash scripts/ci/run_agent_receipt_dogfood_smoke.sh
```

고정된 측정값, 대조군, 보안 경계는 [examples/stranger-proof/README.md](examples/stranger-proof/README.md), [DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md](docs/research/DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md), [THREAT_MODEL.md](examples/research/agent-receipt-sidecar/THREAT_MODEL.md)를 참조하십시오.

---

## 연구 방법론 및 증거 단계

T81의 모든 비교 실험은 반증 가능한 가설, 기능적으로 동등한 최적화된 기준선, 명시적인 비용/오버헤드 회계(선택·변환·연산·정확도), 호스트/워크로드 한계, 그리고 명확한 결론 분류를 정의해야 합니다.

T81은 엄격한 증거 단계를 적용하며, 아래 라벨은 결코 상호 교환될 수 없습니다:

**구현됨(Implemented) → 테스트됨(Tested) → 측정됨(Measured) → 비교 입증됨(Comparatively established)**

### T81이 주장하지 않는 것

T81은 다음을 주장하지 **않습니다**:
- 삼진 연산이 이진 연산보다 보편적으로 우월하다거나, 삼진 가중치가 본질적으로 CPU 추론을 가속한다는 주장.
- 네이티브 삼진 실리콘의 입증된 우월성 또는 상업적 타당성.
- 프로덕션 준비 완료 또는 최적화된 기존 런타임 대비 전반적인 성능 우위.
- 결정론적 실행이나 정책 집행에 삼진 가상 머신이 필수적이라는 주장.
- 콘텐츠 해시나 Ed25519 서명이 외부 입력의 의미적 진실성을 입증한다는 주장.
- AI가 작성한 요약이나 자체 작성한 통과 테스트가 독립적 과학 검증을 대체한다는 주장.

---

## 문서 탐색

| 디렉터리 / 파일 | 설명 |
| :--- | :--- |
| [`docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md`](docs/user-guide/quickstart/AGENT_SIDECAR_QUICKSTART.md) | 5~15분 에이전트 에어록, `McpClient`, 오프라인 영수증 빠른 시작 |
| [`docs/HANDOFF.md`](docs/HANDOFF.md) | 신규 참여자 및 기여자 운영 핸드오프 |
| [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md) | 정규 아키텍처 스냅샷 및 계층 경계 |
| [`docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md`](docs/architecture/OS_INDEPENDENT_CONTROL_PLANE_SUBSTRATE.md) | Linux, macOS, Windows 전반의 제어 평면 기판 구조 |
| [`docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) | 계층형 신경-기호 AI OS 청사진 (*계획 / 설계 목표 — Horizon D*, `DEC-004`) |
| [`docs/research/`](docs/research/) | 주요 과학적 조사, 벤치마크 및 연속성 기록 |
| [`research/experiments/`](research/experiments/) | 범위가 한정된 실험 하니스 및 증거 기록 |
| [`spec/`](spec/) | 동결된 ISA 명세 및 승인된 RFC (`RFC-00D1`, `RFC-00E1`, `RFC-0030`) |
| [`docs/governance/`](docs/governance/) | 동결 경계, `PUBLIC_API_LOCK.json`, [결정성 표면 레지스트리](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | 유지보수 트랙 및 활성 연구 순서 |
| [`docs/ai-context/START_HERE.md`](docs/ai-context/START_HERE.md) | AI 협업자를 위한 연속성 컨텍스트 및 최신 상태 검토 |
| [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md) | 리포지토리 디렉터리 레이아웃 |
| [`SUPPORT_TAXONOMY.md`](SUPPORT_TAXONOMY.md) | 지원 등급, 플랫폼 경계 및 프로파일 |

---

**T81 Foundation** — 실험적 컴퓨팅 아키텍처 및 시스템 연구  
[License: Apache 2.0](LICENSE) · [GitHub](https://github.com/t81dev/t81-foundation)
