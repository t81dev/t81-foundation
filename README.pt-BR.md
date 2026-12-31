# Fundação T81

[English](README.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Русский](README.ru.md) · [한국어](README.ko.md)

### Pesquisando representações alternativas, execução adaptativa e computação verificável.

**Ternário balanceado · IA/ML consciente de representação · Execução determinística · Arquitetura experimental**

[Carta de Pesquisa](docs/research/RESEARCH_CHARTER.md) · [Visão Geral da Arquitetura](docs/architecture/OVERVIEW.md) · [Blueprint de AI OS Estratificado (Horizonte D)](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) · [Roteiro de Pesquisa](docs/ROADMAP.md) · [Contexto de Pesquisa em IA](docs/ai-context/) · [Registro de Superfície de Determinismo](docs/governance/DETERMINISM_SURFACE_REGISTRY.md)

---

## O que é o T81?

**A Fundação T81 é uma arquitetura de computação experimental implementada e um programa de pesquisa científica de código aberto que investiga se representações computacionais alternativas — particularmente o ternário balanceado (`{-1, 0, +1}`) — podem oferecer vantagens mensuráveis sobre sistemas binários convencionais.**

O T81 é um **instrumento de pesquisa funcional**, não apenas uma proposta conceitual: ele define o **Computador com Conjunto de Instruções Ternárias (`TISC v1.9.0`)** como seu contrato congelado de instruções, com execução delimitada entre perfis demonstrada tanto em uma máquina virtual hospedada (`T81VM`) quanto em um microkernel independente *bare-metal* (`Axion OS / TernaryOS` em AArch64 QEMU), combinado com aplicação de políticas em falha fechada (`Axion`), armazenamento de artefatos endereçado por conteúdo (`CanonFS`), um plano de controle MCP nativo em C++ com 17 ferramentas (`t81 mcp serve`) e recibos Ed25519 em C++23 verificáveis offline (`RFC-00D4`).

O projeto estuda computação em representação matemática, algoritmos, execução de software, armazenamento, arquitetura de hardware e comportamento verificável de sistemas. Sua linhagem nasceu na matemática discreta, CWEB/Hanoi e sistemas numéricos alternativos antes de se expandir para linguagem, VM, ISA, políticas e garantia de pesquisa.

Uma direção secundária, explicitamente experimental, é a **execução adaptativa consciente de representação**: selecionar representações de dados, algoritmos e caminhos de execução para cargas específicas — sobretudo IA/ML — medindo todos os custos de seleção, conversão, computação e acurácia. Trata-se de uma hipótese arquitetônica, **não** de uma vantagem de desempenho estabelecida do T81.

Sua pergunta central é:

> Sob quais condições a computação ternária pode superar, simplificar ou melhorar uma abordagem binária equivalente?

A resposta não é presumida. Alguns experimentos mostram propriedades úteis de representação ou integração de sistemas; outros mostram que implementações binárias convencionais continuam mais rápidas ou eficientes; várias questões fundamentais permanecem bloqueadas ou em aberto.

**Esta é uma plataforma de pesquisa experimental, não uma alegação de prontidão para produção nem de que um computador ternário superior já tenha sido construído.**

---

## Por que ternário balanceado?

A computação moderna usa majoritariamente estados binários (`0` e `1`). O ternário balanceado usa três estados simétricos:

\[
T = \{-1, 0, +1\}
\]

Essa simetria oferece propriedades distintas para aritmética com sinal, arredondamento, representação numérica, lógica epistêmica e de políticas (`-1` Negar, `0` Adiar/Abster-se, `+1` Permitir/Confirmar) e codificação agrupada em base 81:

| Propriedade | Relação matemática |
| :--- | :--- |
| Um trit | Três estados possíveis (`-1, 0, +1`) |
| Quatro trits (um dígito base 81) | \(3^4 = 81\) estados |
| Seis trits (um tryte) | \(3^6 = 729\) estados |
| Informação por trit | \(\log_2 3 \approx 1.585\) bits |

Essas relações são fatos matemáticos. Elas **não** estabelecem que processadores ternários sejam mais rápidos, que memórias ternárias sejam fisicamente mais densas ou que algoritmos ternários consumam menos energia. Essas são questões de engenharia que exigem comparações equivalentes contra linhas de base binárias competentes.

---

## O que aprendemos (Resumo de evidências)

A pesquisa só é valiosa quando resultados desfavoráveis, negativos e bloqueados são publicados com o mesmo destaque que os positivos.

| Área | Status / Resultado | Conclusão delimitada | Referência |
| :--- | :--- | :--- | :--- |
| **AVX2 ternário empacotado vs INT8** | Negativo (`-1`) | INT8 nativo (`17.15 GFLOP/s`) superou o ternário empacotado de 2 bits (`12.91 GFLOP/s`) em ~`32.8%`. | [Relatório ternário empacotado](docs/research/PACKED_TERNARY_MATVEC_PERFORMANCE_REPORT.md) |
| **Camadas adaptativas (`H04-R02`)** | Condicional (`0`) | Vantagens de custo modeladas dependem de premissas de carga, metadados e conversão; velocidade física em aberto. | [Resultados H04-R02](research/experiments/h04_r02_adaptive_representation/RESULTS.md) |
| **Casamento de padrões (`T81-AIOPT-001`)** | M1 inconclusivo / M2 `EXECUTION_BLOCKED` | Passar testes de corretude não prova otimização quando a carga se reduz a uma comparação ordinal. | [T81-AIOPT-001](docs/research/aiopt/) |
| **Determinismo entre perfis (`CPA-004`/`005`)** | Verificado (delimitado) | Programa canônico de 351 bytes / 17 opcodes coincidiu com o oráculo em 3 execuções VM e 3 boots QEMU AArch64. | [Registro de Determinismo](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| **Propagação de transporte (`SCG-08`)** | Opção A encerrada (`H02-A` sustentada / limbs `H02` falsificados) · Opção B não autorizada | `RFC-00E1` ratificado; a redução de transporte de Markov foi sustentada em $10^7$ passos, enquanto o `W_ops` dos limbs de multiprecisão em software falhou na regra de parada `>2.0×` (`12.9×–17.8×` soma, `176.8×–203.7×` multiplicação). | [`gate2_option_a/README.md`](research/experiments/scg08_arithmetic_work/gate2_option_a/README.md) |
| **Execução governada (`H07`)** | Encerrada — Parcialmente suportada (limitada por regime) | T81 venceu em tamanho do binário, RSS, cauda `p99` de políticas e integração de recibos; `Wasmtime + OPA` venceu em computação AOT (`18.4×`) e cold-start (`3.1×`). | [Comparação H07](docs/research/H07_WASMTIME_OPA_COMPARISON.md) |
| **Silício ternário físico (`H01` / Inv 10A)** | `BLOCKED` | Emulação em software em CPUs binárias não decide hardware ternário nativo; falta caracterização equiparável de dispositivos. | [Carta de Pesquisa](docs/research/RESEARCH_CHARTER.md) |

### 1. Resultado negativo em AVX2: densidade de representação não é velocidade de execução

Dados ternários empacotados podem reduzir o armazenamento, mas o software em CPUs binárias ainda precisa desempacotá-los, decodificá-los e executá-los. No experimento histórico AVX2 matriz-vetor do T81:

| Implementação | Vazão reportada |
| :--- | ---: |
| INT8 AVX2 nativo | 17.15 GFLOP/s |
| Ternário empacotado 2-bit AVX2 | 12.91 GFLOP/s |

O INT8 nativo superou o ternário empacotado de 2 bits em aproximadamente **32.8%** nessa carga. Trata-se de um resultado empírico específico da carga — nem um ranking universal de bases, nem um defeito a esconder.

### 2. Representações adaptativas têm vantagens condicionais (`H04-R02`)

Investigações em camadas adaptativas de representação identificaram configurações modeladas em que uma representação ternária apresenta menor custo que uma alternativa binária equivalente. Essas vantagens dependem fortemente das premissas de carga, sobrecarga de metadados, custos de conversão e fronteiras de representação, deixando o desempenho em hardware físico sem solução.

### 3. Corretude não estabelece otimização (`T81-AIOPT-001`)

A investigação `T81-AIOPT-001` avaliou representações para casamento de padrões de quatro trits. Embora M1 tenha passado em testes locais exaustivos de corretude, a carga reduziu-se a uma comparação ordinal simples — demonstrando que testes de corretude não substituem um benchmark comparativo discriminante. M2 permanece `EXECUTION_BLOCKED`.

### 4. Execução delimitada entre perfis (`CPA-004`/`CPA-005`)

**Classificação: determinismo delimitado e portabilidade, não desempenho comparativo.** Em três processos hospedados do `T81VM` e três inicializações *bare-metal* limpas em AArch64 QEMU (após `ExitBootServices` da UEFI), um programa canônico congelado de 351 bytes (17 instruções TISC) coincidiu com um oráculo matemático independente em todas as **25 fronteiras de observação** sobre os 81 registradores, 1.563 palavras de memória lógica, flags e registradores de sistema (`R75–R80`).

### 5. Retenções ativas de pesquisa (`SCG-08`, `F01`, `AXION-AI-001`)

O programa **SCG-08** estuda a propagação de transporte em ternário balanceado sob uma métrica de custo ponderada congelada. Seu harness Gate 1 está verificado em 64–1024 bits contra um oráculo exato de precisão arbitrária, enquanto **o benchmark empírico Gate 2 permanece `NO-GO`** aguardando autorização explícita. As retenções em `F01-HOST-BOLQ-v1` (`M1–M6 STOP`) e `AXION-AI-001` (`HD01–HD06`) permanecem intactas.

### 6. A execução governada é limitada por regime (`H07` encerrada)

Na comparação reproduzível em Apple Silicon M2 contra `Wasmtime 51.0.0` (`.cwasm` pré-compilado) + `OPA 1.23.0` + `OpenSSL 3.6.2` (`#906`), a hipótese **`H07`** foi encerrada como **`PARTIALLY SUPPORTED (REGIME-BOUNDED)`**:

- **Onde o T81 venceu:** Tamanho do binário (`5.48 MB` vs `83.36 MB`, `15.2×` menor), RSS do daemon (`3.38 MiB` vs `40.14 MiB` só para o OPA, `11.9×` menor), latência de cauda `p99` de políticas (`298 µs` vs `446 µs`, `N=1,000`), commit governado via CLI + Ed25519 (`2.75 ms` vs `10.64 ms`), verificação offline (`9.12 ms` vs `10.12 ms`) e integração nativa de fixação de políticas e recibos Ed25519 sem cola externa.
- **Onde `Wasmtime + OPA` venceu:** Computação pura AOT (`8.52 ms` vs `157.11 ms` do interpretador `.tisc`, `18.4×` mais rápido), cold-start ponta a ponta (`54.23 ms` vs `168.22 ms`, `3.1×` mais rápido) e mediana `p50` de políticas aquecidas (`152.1 µs` vs `166.1 µs`).
- **Atribuição:** As vantagens observadas do T81 vêm da integração de sistemas em binário único C++23, não de superioridade aritmética ternária.

### 7. Computação ternária física permanece em aberto (`H01` / Investigação 10A)

Computação ternária emulada em software sobre CPUs binárias não equivale a silício ternário nativo. Avaliar dispositivos físicos exige evidências equiparáveis de área, energia, latência, confiabilidade, sensoriamento, codificação e circuitos periféricos. Onde falta caracterização adequada, a avaliação segue `BLOCKED` — sem alegar vantagem física nem impossibilidade.

---

## Arquitetura e Maturidade de Subsistemas

O T81 organiza seu runtime implementado e seu alvo futuro do Horizonte D em quatro planos ([`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md), `DEC-004`):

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

### Perfis principais de execução

- **TISC (`v1.9.0`):** Contrato central de instruções que define semântica de opcodes, vetores de estado de 64 bits e transições determinísticas.
- **`T81VM` hospedada:** Interpretador determinístico em espaço de usuário, kernels Dual-Rail `SBDR1T2D` e perfil de replay em Linux, macOS e Windows.
- **`Axion OS / TernaryOS` independente:** Perfil experimental *bare-metal* (`t81 enclave run`, AArch64 QEMU) sem dependências do SO hospedeiro.
- **`CanonFS`:** Identidade de objetos endereçada por conteúdo (`SHA3-512`), armazenamento imutável de artefatos, intercâmbio `RFC-00D1` e pacotes de recibos Ed25519 `RFC-00D4`. Nota: a identidade de conteúdo verifica integridade de bytes, não a veracidade externa da proveniência.
- **`DAIOS` (`RFC-00D2`):** Conceito independente e não normativo de sistema operacional determinístico para IA, distinto do runtime TISC implementado.

### Maturidade dos subsistemas

Uma implementação funcional ou rascunho de especificação não implica igual maturidade nem vantagem validada:

| Componente | Maturidade | Papel e limites |
| :--- | :--- | :--- |
| **TISC ISA** | Congelado (Frozen) | Contrato de instruções (`v1.9.0`, `209` opcodes, núcleo `0–173` congelado) |
| **T81VM** | Estável (Stable) | Interpretador hospedado, Dual-Rail `SBDR1T2D` (`fallback_count == 0`), delimitado pelo [Registro de Determinismo](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) (Trace-JIT excluído do DCP) |
| **Kernel Axion** | Estável (Stable) | Motor de políticas em falha fechada antes de efeitos colaterais (`axion_root.apl`); o enclave AArch64 (`t81 enclave run`) é experimental |
| **MCP nativo em C++ e DPE** | Estável (delimitado) | Servidor JSON-RPC compacto com 17 ferramentas (`t81 mcp serve`; rascunho [`RFC-00D8`](docs/research/proposals/RFC-00D8-mcp-compact-envelope.md)), isolamento transacional `DPE`+`MCP` (`tx_begin`/`tx_commit`/`tx_abort`), gate KEV em falha fechada |
| **T81Lang** | Estável (Stable) | Frontend de linguagem, biblioteca padrão e compilador para TISC |
| **T81 Core e SDK Python** | Estável (Stable) | Tipos numéricos canônicos (`PUBLIC_API_LOCK.json` `v4.0.0`) e `sdk/python/t81/` (`t81==4.0.0` na árvore e no PyPI) |
| **CanonFS e recibos Ed25519** | Estável (delimitado) | Armazenamento `SHA3-512`, intercâmbio [`RFC-00D1`](spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md), pacotes Ed25519 C++23 [`RFC-00D4`](spec/rfcs/RFC-00D4-accountable-decision-bundle.md) e `t81 receipt export` offline |
| **AI OS Estratificado (Horizonte D)** | Planejado / Alvo de design | Arquitetura alvo neuro-simbólica em quatro planos ([`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md), `DEC-004`); auxiliares neurais do Plano 2 **não estão implementados** |
| **DAIOS** | Conceito | Proposta arquitetônica futura (`RFC-00D2`) |
| **Experimentos de pesquisa** | Experimental | Testes de hipóteses, harnesses e benchmarks comparativos |

---

## Primeiros Passos e Verificação

### Pré-requisitos

- **CMake** 3.24+
- **Compilador C++23** (GCC 14+, Clang 18+ ou MSVC 2022; compatibilidade C++20 suportada)
- **Python** 3.10+ (scripts de governança, validação e testes e2e)
- *Opcional:* Ninja, QEMU AArch64 (alvos *bare-metal*)

### 1. Compilar a partir do código-fonte e rodar testes principais

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81 -j4
ctest --test-dir build --output-on-failure
```

*(Em máquinas com `8 GB` de memória unificada como Apple Silicon M2, prefira compilações direcionadas `cmake --build build --target <target> -j4` e testes filtrados `ctest --test-dir build -R <regex>`.)*

### 2. Prova de 60 segundos (`stranger_proof`, `v4.0.0`)

Executa uma prova autocontida de **ingestão em streaming BitNet-2B + sessão MCP governada + verificação Ed25519 offline**.

> **Nota sobre PyPI:** O `pyproject.toml` nesta árvore está em `t81==4.0.0`, incluindo `t81.examples.stranger_proof`, `McpClient`, `AdvisoryProposer` e `eval_compare` (`pip install t81==4.0.0`). Também é possível instalar a partir de um checkout local:

```bash
# Pelo PyPI (`pip install t81==4.0.0`) ou a partir de um checkout local:
pip install -e .
python3 -m t81.examples.stranger_proof --keep-dir ./t81_proof_out

# Reverificar o pacote forense 100% offline (sem servidor em execução)
python3 -m t81.examples.stranger_proof --verify-bundle ./t81_proof_out/forensic_bundle
```

Veja [examples/stranger-proof/README.md](examples/stranger-proof/README.md) para os hashes `SHA3-512` e saídas Ed25519 esperadas.

### 3. Runtime ponta a ponta, MCP e laboratórios de pesquisa

```bash
# Servidor MCP nativo em C++ (17 ferramentas: Axion, CanonFS, DPE+MCP tx, KEV, Dual-Rail)
python3 examples/research/agent-receipt-sidecar/test_native_mcp.py

# Teste interno de recibos MCP + bateria de 11 cenários de agente comprometido
bash scripts/ci/run_agent_receipt_dogfood_smoke.sh

# Pipeline completo CanonFS -> Axion -> TISC -> T81VM -> Dual-Rail TMatMul (recibo SHA3-512 exato)
./examples/research/full-stack-t81-pipeline/run_pipeline.sh

# Decodificação Dual-Rail heterogênea CPU NEON <-> Apple Silicon Metal (fallback CPU no Linux)
./examples/research/heterogeneous-dualrail/run_demo.sh --layers=8

# Primitivas de IA ternária, laboratório racional exato, consenso por replay e triagem determinística
./examples/research/ternary-ai-primitives/run_primitives.sh
bash examples/research/exact-rational-lab/run_lab.sh
bash examples/research/replay-consensus/run_consensus.sh
bash examples/research/deterministic-risk-triage/run_triage_demo.sh
```

Consulte [DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md](docs/research/DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md), [QUICKSTART.md](examples/research/agent-receipt-sidecar/QUICKSTART.md) e [THREAT_MODEL.md](examples/research/agent-receipt-sidecar/THREAT_MODEL.md) para medições fixadas, controles e limites de segurança.

### 4. Harnesses experimentais opcionais (`SCG-08` Gate 1)

```bash
cmake -S . -B build -DT81_BUILD_EXPERIMENTS=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81_exp_scg08_01_test -j4
ctest --test-dir build -R scg08 --output-on-failure
python3 scripts/ci/validate_scg08_gate1_evidence.py
```

---

## Metodologia de Pesquisa

Todo experimento comparativo no T81 deve responder a cinco perguntas:

1. **Qual é a hipótese?** Definir uma proposição falseável.
2. **Qual é a linha de base?** Comparar com uma alternativa convencional funcionalmente equivalente e bem otimizada.
3. **O que é medido?** Separar corretude, armazenamento, latência, vazão, energia e tráfego de memória.
4. **Quais são as limitações?** Declarar premissas, hardware hospedeiro, escopo da carga e dependências pendentes.
5. **Qual conclusão é justificada?** Distinguir resultados suportados, não suportados, inconclusivos, bloqueados e não testados.

O T81 aplica uma escada estrita de evidência — esses rótulos não são intercambiáveis:

**Implementado → Testado → Medido → Estabelecido comparativamente**

---

## Navegação de Documentação

| Diretório / Arquivo | Descrição |
| :--- | :--- |
| [`docs/HANDOFF.md`](docs/HANDOFF.md) | Passagem operacional para novos colaboradores |
| [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md) | Retrato canônico da arquitetura, fronteiras de camadas e alinhamento em quatro planos |
| [`docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) | Blueprint de AI OS Neuro-Simbólico Estratificado (*Planejado / Alvo de design — Horizonte D*, `DEC-004`) |
| [`docs/research/`](docs/research/) | Investigações científicas principais, benchmarks e registros de continuidade |
| [`research/experiments/`](research/experiments/) | Harnesses experimentais delimitados e registros de evidência |
| [`spec/`](spec/) | Especificações congeladas da ISA e RFCs aceitas |
| [`docs/governance/`](docs/governance/) | Fronteiras de congelamento, modelo de autoridade e [Registro de Determinismo](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Frentes de manutenção e sequência ativa de pesquisa |
| [`docs/ai-context/START_HERE.md`](docs/ai-context/START_HERE.md) | Contexto de continuidade e estado atual para colaboradores de IA |
| [`include/t81/`](include/t81/) | Cabeçalhos C++ públicos congelados e contratos de API |
| [`runtime/vm/`](runtime/vm/), [`runtime/kernel/axion/`](runtime/kernel/axion/), [`runtime/fs/`](runtime/fs/) | Implementações principais do runtime (`T81VM`, `Axion`, `CanonFS`) |
| [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md) | Mapa de diretórios do repositório |
| [`SUPPORT_TAXONOMY.md`](SUPPORT_TAXONOMY.md) | Taxonomia de níveis de suporte, plataformas e perfis |

---

## O que o T81 não afirma

O T81 **não** afirma:

- Superioridade universal da computação ternária sobre a computação binária.
- Superioridade demonstrada ou viabilidade comercial de silício ternário nativo.
- Prontidão para produção nem vantagem geral de desempenho sobre runtimes convencionais otimizados.
- Um otimizador adaptativo de IA validado que supere linhas de base fortes de política fixa ou seleção de algoritmos.
- Que números de estudos de caso históricos em PDF constituam medições reproduzidas de forma independente.
- Que pesos ternários acelerem inerentemente a inferência de IA.
- Que execução determinística ou aplicação de políticas exijam uma máquina virtual ternária.
- Que um experimento gerado por IA seja validado de forma independente apenas porque seus testes locais passam.
- Que código de harness mesclado ou qualificação Gate 1 autorizem benchmarks da Fase 2 sem aprovação explícita de governança.

---

## A questão permanece aberta

A computação binária domina a infraestrutura moderna por razões sólidas de engenharia. Esse domínio não elimina o valor de testar sistematicamente onde representações alternativas, modelos de execução determinística e futuros substratos de hardware ajudam — e onde não ajudam.

**Não estamos construindo uma conclusão e procurando evidências para sustentá-la. Estamos construindo a base experimental necessária para descobrir a conclusão.**

---

**T81 Foundation** — Arquitetura de Computação Experimental e Pesquisa de Sistemas  
[Licença: Apache 2.0](LICENSE) · [GitHub](https://github.com/t81dev/t81-foundation)
