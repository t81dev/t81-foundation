# T81 基金会

[English](README.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Русский](README.ru.md) · [한국어](README.ko.md)

### 研究替代表示法、自适应执行与可验证计算。

**平衡三进制 · 表示感知型 AI/ML · 确定性执行 · 实验性架构**

[研究章程](docs/research/RESEARCH_CHARTER.md) · [架构总览](docs/architecture/OVERVIEW.md) · [分层 AI OS 蓝图（地平线 D）](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) · [研究路线图](docs/ROADMAP.md) · [AI 研究上下文](docs/ai-context/) · [确定性表面注册表](docs/governance/DETERMINISM_SURFACE_REGISTRY.md)

---

## 什么是 T81？

**T81 基金会是一个已实现的实验性计算架构与开源科学研究项目，旨在探讨替代计算表示法——特别是平衡三进制（`{-1, 0, +1}`）——是否能相对传统二进制系统提供可测量的优势。**

T81 是一个**可运行的研究工具**，而非仅停留在纸面的构想：它以冻结的**三进制指令集计算机（`TISC v1.9.0`）**作为计算指令契约，在托管虚拟机（`T81VM`）与裸机独立微内核环境（AArch64 QEMU 上的 `Axion OS / TernaryOS`）之间展示了有边界的跨环境确定性执行，并配套默认拒绝策略执行引擎（`Axion`）、内容寻址构件存储（`CanonFS`）、17 工具原生 C++ MCP 控制面（`t81 mcp serve`）以及可离线验证的 C++23 Ed25519 回执（`RFC-00D4`）。

该项目跨多个维度研究计算：数学表示、算法、软件执行、存储、硬件架构与可验证的系统行为。其脉络源自离散数学、CWEB/Hanoi 以及替代数字系统研究，并逐步扩展到语言、虚拟机、指令集、策略治理和研究保障子系统。

第二个明确的实验方向是**表示感知型自适应执行**：为特定工作负载（尤其是 AI/ML）选择数据表示法、算法和执行路径，同时度量选择、转换、计算和准确率的完整成本。这是一种架构假设，**并非**既定的 T81 性能优势。

其核心研究问题是：

> 在什么条件下，三进制计算能够优于、简化或以其他方式改进同等的二进制方法？

答案并不预先假定。部分实验展示了有价值的数学、表示或系统集成特性；另一些实验表明传统二进制实现仍然更快或更高效；若干根本问题仍处于阻塞或未解决状态。

**这是一个实验性研究平台，不构成生产就绪声明，也不声称已经造出了更优越的三进制计算机。**

---

## 为什么研究平衡三进制？

现代计算几乎全部采用二进制状态（`0` 和 `1`）。平衡三进制使用三种对称状态：

\[
T = \{-1, 0, +1\}
\]

这种对称性为有符号算术、舍入、数值表示、认知/策略三值逻辑（`-1` 拒绝、`0` 暂缓/弃权、`+1` 允许/提交）以及分组 Base-81 编码带来了独特性质：

| 属性 | 数学关系 |
| :--- | :--- |
| 1 个三进制位（trit） | 3 种可能状态（`-1, 0, +1`） |
| 4 个 trit（1 个 Base-81 数字） | \(3^4 = 81\) 种状态 |
| 6 个 trit（1 个 tryte） | \(3^6 = 729\) 种状态 |
| 每 trit 信息量 | \(\log_2 3 \approx 1.585\) 比特 |

这些关系属于数学事实。它们**并不**证明三进制处理器更快、三进制存储器在物理上更密集或三进制算法更节能。这些属于工程问题，必须在同等语义与能力前提下与高水平二进制基线进行对照评估。

---

## 我们的研究发现（证据摘要）

只有将不利、负向和阻塞结果与正向结果同样醒目地公开，研究才具有科学价值。

| 领域 | 状态 / 结果 | 有边界结论 | 参考文档 |
| :--- | :--- | :--- | :--- |
| **AVX2 压缩三进制 vs INT8** | 负向（`-1`） | 原生 INT8（`17.15 GFLOP/s`）比压缩 2-bit 三进制（`12.91 GFLOP/s`）高约 `32.8%`。 | [压缩三进制报告](docs/research/PACKED_TERNARY_MATVEC_PERFORMANCE_REPORT.md) |
| **自适应分层（`H04-R02`）** | 有条件（`0`） | 建模成本优势取决于负载、元数据与转换假设；物理速度尚未解决。 | [H04-R02 结果](research/experiments/h04_r02_adaptive_representation/RESULTS.md) |
| **模式匹配（`T81-AIOPT-001`）** | M1 无定论 / M2 `EXECUTION_BLOCKED` | 当负载可化简为序数比较时，通过正确性测试不能确立优化优势。 | [T81-AIOPT-001](docs/research/aiopt/) |
| **跨环境确定性（`CPA-004`/`005`）** | 已验证（有边界） | 351 字节 / 17 条指令规范程序在 3 次托管 VM 与 3 次 AArch64 QEMU 启动中完全匹配预言机。 | [确定性注册表](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| **进位传播（`SCG-08`）** | Option A 已结案（`H02-A` 获支持 / `H02` 软件分段被证伪）· Option B 未授权 | `RFC-00E1` 已批准；马尔可夫进位缩减在 $10^7$ 步上获得支持，而软件多精度分段的 `W_ops` 未通过 `>2.0×` 停止规则（加法 `12.9×–17.8×`，乘法 `176.8×–203.7×`）。 | [`gate2_option_a/README.md`](research/experiments/scg08_arithmetic_work/gate2_option_a/README.md) |
| **受治理执行（`H07`）** | 已关闭 — 部分支持（区间有界） | T81 在体积、常驻内存、`p99` 策略尾延迟与回执集成占优；`Wasmtime + OPA` 在 AOT 计算（`18.4×`）与冷启动（`3.1×`）占优。 | [H07 对比报告](docs/research/H07_WASMTIME_OPA_COMPARISON.md) |
| **物理三进制芯片（`H01` / 调查 10A）** | `BLOCKED` | 二进制 CPU 上的软件模拟无法裁定原生三进制硬件；缺乏匹配的器件表征证据。 | [研究章程](docs/research/RESEARCH_CHARTER.md) |

### 1. AVX2 负向结果：表示密度不等于执行速度

压缩三进制数据可以降低存储占用，但二进制 CPU 上的软件仍须执行解包、解码与计算。在 T81 的历史 AVX2 矩阵-向量实验中：

| 实现方式 | 实测吞吐量 |
| :--- | ---: |
| 原生 INT8 AVX2 | 17.15 GFLOP/s |
| 压缩 2-bit 三进制 AVX2 | 12.91 GFLOP/s |

在该工作负载下，原生 INT8 的吞吐量比压缩 2-bit 三进制高约 **32.8%**。这是一个特定工作负载的实证结果——既不是普适进制排名，也不是需要掩盖的缺陷。

### 2. 自适应表示具有有条件优势（`H04-R02`）

关于自适应表示分层的研究识别出若干建模配置，其中三进制表示的建模成本低于匹配的二进制替代方案。但这些优势高度依赖工作负载假设、元数据开销、转换成本及表示边界，且未解决物理硬件性能问题。

### 3. 正确性不等于优化优势（`T81-AIOPT-001`）

调查 `T81-AIOPT-001` 评估了四 trit 模式匹配的多种表示。尽管 M1 通过了详尽的本地正确性测试，该工作负载可化简为简单序数比较——说明通过正确性检查不能替代具备区分度的对比基准。M2 仍保持 `EXECUTION_BLOCKED`。

### 4. 有边界的跨环境执行（`CPA-004`/`CPA-005`）

**证据分类：有边界确定性与可移植性，而非对比性能。** 在 3 次托管 `T81VM` 进程与 3 次全新裸机 AArch64 QEMU 启动（UEFI `ExitBootServices` 之后）中，冻结的 351 字节规范程序（17 条 TISC 指令）在全部 **25 个观测边界**上与独立数学预言机完全一致，覆盖全部 81 个寄存器、1,563 个逻辑内存字、标志位及系统寄存器（`R75–R80`）。

### 5. 现行研究冻结项（`SCG-08`、`F01`、`AXION-AI-001`）

项目 **SCG-08** 在冻结加权代价指标下研究平衡三进制进位传播。其 Gate 1 测试台已在 64–1024 位宽度下相对精确任意精度预言机完成验证，而 **Gate 2 实证基准测试仍保持 Option A 已结案（`RFC-00E1` 已批准；Option B 未授权）**，需明确授权方可解除。`F01-HOST-BOLQ-v1`（`M1–M6 STOP`）和 `AXION-AI-001`（`HD01–HD06`）冻结状态同样保持不变。

### 6. 受治理执行具有区间边界（`H07` 已关闭）

在 Apple Silicon M2 上与 `Wasmtime 51.0.0`（预编译 `.cwasm`）+ `OPA 1.23.0` + `OpenSSL 3.6.2` 的可复现对照基准测试（`#906`）中，假设 **`H07`** 以 **`PARTIALLY SUPPORTED (REGIME-BOUNDED)`（部分支持，区间有界）** 状态关闭：

- **T81 占优项：** 二进制体积（`5.48 MB` vs `83.36 MB`，缩小 `15.2×`）、常驻进程 RSS（`3.38 MiB` vs 仅 OPA `40.14 MiB`，降低 `11.9×`）、`p99` 策略尾延迟（`298 µs` vs `446 µs`，`N=1,000`）、CLI 受治理提交 + Ed25519（`2.75 ms` vs `10.64 ms`）、离线回执验证（`9.12 ms` vs `10.12 ms`）以及无需外部胶水代码的内置策略锚定与 Ed25519 回执集成。
- **`Wasmtime + OPA` 占优项：** 纯 AOT 计算（`8.52 ms` vs `157.11 ms` `.tisc` 解释器，快 `18.4×`）、端到端冷启动（`54.23 ms` vs `168.22 ms`，快 `3.1×`）以及热态策略中位数 `p50`（`152.1 µs` vs `166.1 µs`）。
- **归因：** 观测到的 T81 优势来自单二进制 C++23 系统集成，而非三进制算术优势。

### 7. 物理三进制计算仍是开放问题（`H01` / 调查 10A）

在二进制 CPU 上通过软件模拟三进制计算不等同于原生三进制硅片。评估物理器件需要面积、能耗、延迟、可靠性、传感、编码及外围电路的匹配证据。在缺乏充分器件表征证据时，评估保持 `BLOCKED`——既不宣称物理优势，也不宣称不可能。

---

## 架构与子系统成熟度

T81 将已实现的运行时与未来地平线 D 设计目标划分为四个平面（[`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md)，`DEC-004`）：

```text
+-------------------------------------------------------------------+
| Plane 1: Deterministic Policy & Context (Implemented)             |
|   Axion .apl (axion_root.apl) · TISC v1.9.0 · {-1, 0, +1} Lattice |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 2: Stochastic / Neural Helpers (Planned — Horizon D)        |
|   Advisory Only · Zero direct write authority · < 100 MB RSS cap  |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 3: Hybrid Reconciliation & Control Plane (Implemented)      |
|   17-Tool C++ MCP · DPE+MCP tx · KEV Gate · RegimeSelector R0–R4  |
+-------------------------------------------------------------------+
                                 |
+-------------------------------------------------------------------+
| Plane 0: Deterministic Foundation & Enclave Base (Implemented)    |
|   T81VM · CanonFS SHA3-512 · C++23 Ed25519 RFC-00D4 · SIMD/Metal  |
+-------------------------------------------------------------------+
```

### 核心执行配置文件

- **TISC（`v1.9.0`）：** 中央计算指令契约，定义操作码语义、64 位状态向量和确定性状态转移。
- **托管 `T81VM`：** 面向 Linux、macOS 与 Windows 的用户态确定性解释器、双轨 `SBDR1T2D` 内核及重放配置。
- **独立裸机 `Axion OS / TernaryOS`：** 不依赖宿主机操作系统的实验性裸机执行配置（`t81 enclave run`，AArch64 QEMU）。
- **`CanonFS`：** 内容寻址对象身份（`SHA3-512`）、不可变构件存储、`RFC-00D1` 外部文件系统互换和 Ed25519 `RFC-00D4` 回执包。注意：内容身份仅验证字节完整性，不证明外部来源的真实性。
- **`DAIOS`（`RFC-00D2`）：** 独立、非规范性的确定性 AI 操作系统架构构想，区别于已实现的 TISC 运行时。

### 子系统成熟度

代码存在或草案完成并不意味着同等成熟度或已验证优势：

| 组件 | 成熟度 | 角色与边界 |
| :--- | :--- | :--- |
| **TISC ISA** | 已冻结（Frozen） | 指令契约（`v1.9.0`，共 `209` 条操作码，`0–173` 核心已冻结） |
| **T81VM** | 稳定（Stable） | 托管解释器与双轨 `SBDR1T2D`（`fallback_count == 0`），边界见[确定性表面注册表](docs/governance/DETERMINISM_SURFACE_REGISTRY.md)（Trace-JIT 不在 DCP 范围内） |
| **Axion 内核** | 稳定（Stable） | 副作用前默认拒绝策略引擎（`axion_root.apl`）；独立 AArch64 飞地（`t81 enclave run`）属实验性质 |
| **原生 C++ MCP 与 DPE** | 稳定（有边界） | 17 工具紧凑 JSON-RPC 服务（`t81 mcp serve`；草案提案 [`RFC-00D8`](docs/research/proposals/RFC-00D8-mcp-compact-envelope.md)）、`DPE`+`MCP` `tx_begin`/`tx_commit`/`tx_abort` 事务隔离、KEV/公告默认拒绝门控 |
| **T81Lang** | 稳定（Stable） | 面向 TISC 的语言前端、标准库与编译器 |
| **T81 核心与 Python SDK** | 稳定（Stable） | 规范数值类型（`PUBLIC_API_LOCK.json` `v4.0.0`）与 `sdk/python/t81/`（`t81==4.0.0` 代码树与 PyPI） |
| **CanonFS 与 Ed25519 回执** | 稳定（有边界） | `SHA3-512` 存储、[`RFC-00D1`](spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md) 互换、原生 C++23 Ed25519 [`RFC-00D4`](spec/rfcs/RFC-00D4-accountable-decision-bundle.md) 回执包及离线 `t81 receipt export` |
| **分层 AI OS（地平线 D）** | 规划 / 设计目标 | 四平面神经-符号目标架构（[`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md)，`DEC-004`）；Plane 2 神经 OS 辅助模块**尚未实现** |
| **DAIOS** | 概念（Concept） | 前瞻性架构概念（`RFC-00D2`） |
| **研究实验** | 实验性（Experimental） | 假设检验、测试台与对比基准 |

---

## 快速开始与验证

### 环境要求

- **CMake** 3.24+
- **C++23 编译器**（GCC 14+、Clang 18+ 或 MSVC 2022；支持 C++20 兼容通道）
- **Python** 3.10+（用于治理、校验与端到端测试脚本）
- *可选：* Ninja、QEMU AArch64（裸机目标）

### 1. 从源码构建并运行核心测试

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81 -j4
ctest --test-dir build --output-on-failure
```

*（在 `8 GB` 统一内存主机如 Apple Silicon M2 上，建议使用按目标构建 `cmake --build build --target <target> -j4` 与过滤测试 `ctest --test-dir build -R <regex>`。）*

### 2. 60 秒验证（`stranger_proof`，`v4.0.0`）

运行自包含的 **BitNet-2B 流式导入 + 受治理 MCP 会话 + 离线 Ed25519 回执校验** 验证流程。

> **PyPI 说明：** 当前代码树中的 `pyproject.toml` 为 `t81==4.0.0`（包含 `t81.examples.stranger_proof`、`McpClient`、`AdvisoryProposer` 和 `eval_compare`，可通过 `pip install t81==4.0.0` 安装）。也可以从本地检出安装：

```bash
# 通过 PyPI（`pip install t81==4.0.0`）或从本地检出安装：
pip install -e .
python3 -m t81.examples.stranger_proof --keep-dir ./t81_proof_out

# 100% 离线复验导出的取证回执包（无需运行服务端）
python3 -m t81.examples.stranger_proof --verify-bundle ./t81_proof_out/forensic_bundle
```

预期的固定 `SHA3-512` 与 Ed25519 输出详见 [examples/stranger-proof/README.md](examples/stranger-proof/README.md)。

### 3. 端到端运行时、MCP 与研究实验台

```bash
# 原生 C++ MCP 服务（17 个工具：Axion 策略、CanonFS、DPE+MCP 事务、KEV 门控、双轨算子）
python3 examples/research/agent-receipt-sidecar/test_native_mcp.py

# 自托管 MCP 回执自测 + 11 场景受感染智能体对抗测试
bash scripts/ci/run_agent_receipt_dogfood_smoke.sh

# 全栈 CanonFS -> Axion -> TISC -> T81VM -> Dual-Rail TMatMul（比特精确 SHA3-512 回执）
./examples/research/full-stack-t81-pipeline/run_pipeline.sh

# 异构 CPU NEON <-> Apple Silicon Metal 双轨解码（Linux 自动回退至 CPU）
./examples/research/heterogeneous-dualrail/run_demo.sh --layers=8

# 三进制 AI 原语、精确有理数实验、重放共识与确定性风险分流
./examples/research/ternary-ai-primitives/run_primitives.sh
bash examples/research/exact-rational-lab/run_lab.sh
bash examples/research/replay-consensus/run_consensus.sh
bash examples/research/deterministic-risk-triage/run_triage_demo.sh
```

固定实测数据、对照组与安全边界见 [DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md](docs/research/DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md)、[QUICKSTART.md](examples/research/agent-receipt-sidecar/QUICKSTART.md) 与 [THREAT_MODEL.md](examples/research/agent-receipt-sidecar/THREAT_MODEL.md)。

### 4. 可选实验测试台（`SCG-08` Gate 1）

```bash
cmake -S . -B build -DT81_BUILD_EXPERIMENTS=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81_exp_scg08_01_test -j4
ctest --test-dir build -R scg08 --output-on-failure
python3 scripts/ci/validate_scg08_gate1_evidence.py
```

---

## 研究方法论

T81 中的每一项对比实验都必须回答五个问题：

1. **假设是什么？** 定义可证伪的命题。
2. **基线是什么？** 与功能等价、经过充分优化的传统替代方案对比。
3. **测量了什么？** 区分正确性、存储、延迟、吞吐、能耗与内存流量。
4. **局限性是什么？** 明确假设条件、宿主机硬件、负载范围与未解依赖。
5. **什么结论有依据？** 区分已支持、不支持、无定论、被阻塞与未测试的结果。

T81 严格执行证据层级，不同标签不可互换：

**已实现（Implemented）→ 已测试（Tested）→ 已测量（Measured）→ 已对比确立（Comparatively established）**

---

## 文档导航

| 目录 / 文件 | 说明 |
| :--- | :--- |
| [`docs/HANDOFF.md`](docs/HANDOFF.md) | 新贡献者与维护者交接入口 |
| [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md) | 权威架构快照、分层边界与四平面对齐 |
| [`docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) | 分层神经-符号 AI OS 蓝图（*规划 / 设计目标 — 地平线 D*，`DEC-004`） |
| [`docs/research/`](docs/research/) | 主要科学调查、基准测试与研究连续性记录 |
| [`research/experiments/`](research/experiments/) | 有边界实验测试台与证据记录 |
| [`spec/`](spec/) | 冻结 ISA 规范与已接受 RFC |
| [`docs/governance/`](docs/governance/) | 冻结边界、权威模型与[确定性表面注册表](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | 维护通道与研究推进顺序 |
| [`docs/ai-context/START_HERE.md`](docs/ai-context/START_HERE.md) | 面向 AI 协作者的连续性上下文与实时状态 |
| [`include/t81/`](include/t81/) | 冻结的公共 C++ 头文件与 API 契约 |
| [`runtime/vm/`](runtime/vm/)、[`runtime/kernel/axion/`](runtime/kernel/axion/)、[`runtime/fs/`](runtime/fs/) | 核心运行时实现（`T81VM`、`Axion`、`CanonFS`） |
| [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md) | 仓库目录结构说明 |
| [`SUPPORT_TAXONOMY.md`](SUPPORT_TAXONOMY.md) | 支持层级、平台边界与配置说明 |

---

## T81 不做哪些声明

T81 **不**声明：

- 三进制计算相对二进制计算具有普适优越性。
- 原生三进制硅片已证明具备优势或商业可行性。
- 生产就绪性，或相对优化的传统运行时具备普遍性能优势。
- 存在已验证且优于强固定策略或算法选择基线的自适应 AI 优化器。
- 历史 PDF 案例数据构成独立复现的实测结果。
- 三进制模型权重天然能够加速 AI 推理。
- 确定性执行或策略执行必须依赖三进制虚拟机。
- AI 生成的实验仅凭本地测试通过即等同于独立科学验证。
- 已合并的测试台代码或 Gate 1 验收在未经明确治理批准的情况下授权开展 Phase 2 基准测试。

---

## 问题依然开放

二进制计算因充分的工程原因主导当今基础设施。但这种主导地位并不削弱系统性检验替代表示法、确定性执行模型与未来硬件基底的价值——既弄清它们在哪里有效，也弄清它们在哪里无效。

**我们不是先定结论再寻找证据，而是在构建发现结论所需的实验基础。**

---

**T81 Foundation** — 实验性计算架构与系统研究  
[许可证：Apache 2.0](LICENSE) · [GitHub](https://github.com/t81dev/t81-foundation)
