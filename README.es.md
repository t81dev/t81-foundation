# T81 Foundation

[English](README.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Русский](README.ru.md) · [한국어](README.ko.md)

### Investigando representaciones alternativas, ejecución adaptativa y computación verificable.

**Ternario equilibrado · IA/ML consciente de la representación · Ejecución determinista · Arquitectura experimental**

[Carta de Investigación](docs/research/RESEARCH_CHARTER.md) · [Resumen de Arquitectura](docs/architecture/OVERVIEW.md) · [Plano de AI OS Estratificado (Horizonte D)](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) · [Hoja de Ruta](docs/ROADMAP.md) · [Contexto de Investigación en IA](docs/ai-context/) · [Registro de Superficie de Determinismo](docs/governance/DETERMINISM_SURFACE_REGISTRY.md)

---

## ¿Qué es T81?

**T81 Foundation es una arquitectura informática experimental implementada y un programa de investigación científica de código abierto que estudia si las representaciones computacionales alternativas —en particular el ternario equilibrado (`{-1, 0, +1}`)— pueden ofrecer ventajas medibles sobre los sistemas binarios convencionales.**

T81 es un **instrumento de investigación funcional**, no solo una propuesta teórica: define el **Computador de Conjunto de Instrucciones Ternarias (`TISC v1.9.0`)** como su contrato de instrucciones congelado, con ejecución acotada entre perfiles demostrada tanto en una máquina virtual alojada (`T81VM`) como en un micronúcleo *bare-metal* independiente (`Axion OS / TernaryOS` en AArch64 QEMU), junto con aplicación de políticas con fallo cerrado (`Axion`), almacenamiento de artefactos direccionado por contenido (`CanonFS`), un plano de control MCP nativo en C++ de 17 herramientas (`t81 mcp serve`) y recibos Ed25519 en C++23 verificables sin conexión (`RFC-00D4`).

El proyecto estudia la computación en representación matemática, algoritmos, ejecución de software, almacenamiento, arquitectura de hardware y comportamiento verificable del sistema. Su linaje proviene de las matemáticas discretas, CWEB/Hanoi y sistemas numéricos alternativos antes de expandirse a lenguaje, VM, ISA, políticas y aseguramiento de la investigación.

Una dirección secundaria, explícitamente experimental, es la **ejecución adaptativa consciente de la representación**: elegir representaciones de datos, algoritmos y rutas de ejecución para cargas de trabajo concretas —en especial IA/ML— midiendo al mismo tiempo los costos completos de selección, conversión, cómputo y precisión. Es una hipótesis arquitectónica, **no** una ventaja de rendimiento establecida de T81.

Su pregunta central es:

> ¿Bajo qué condiciones puede la computación ternaria superar, simplificar o mejorar un enfoque binario equivalente?

La respuesta no se da por sentada. Algunos experimentos muestran propiedades útiles de representación o integración de sistemas; otros muestran que las implementaciones binarias convencionales siguen siendo más rápidas o eficientes; varias preguntas fundamentales siguen bloqueadas o abiertas.

**Esta es una plataforma de investigación experimental, no una afirmación de preparación para producción ni de que ya se haya construido una computadora ternaria superior.**

---

## ¿Por qué ternario equilibrado?

La computación moderna utiliza de forma abrumadora estados binarios (`0` y `1`). El ternario equilibrado usa tres estados simétricos:

\[
T = \{-1, 0, +1\}
\]

Esta simetría ofrece propiedades distintivas para aritmética con signo, redondeo, representación numérica, lógica epistémica y de políticas (`-1` Denegar, `0` Diferir/Abstenerse, `+1` Permitir/Confirmar) y codificación agrupada en base 81:

| Propiedad | Relación matemática |
| :--- | :--- |
| Un trit | Tres estados posibles (`-1, 0, +1`) |
| Cuatro trits (un dígito base 81) | \(3^4 = 81\) estados |
| Seis trits (un tryte) | \(3^6 = 729\) estados |
| Información por trit | \(\log_2 3 \approx 1.585\) bits |

Estas relaciones son hechos matemáticos. **No** demuestran que los procesadores ternarios sean más rápidos, que la memoria ternaria sea físicamente más densa ni que los algoritmos ternarios consuman menos energía. Esas son preguntas de ingeniería que requieren comparaciones equivalentes frente a líneas base binarias competentes.

---

## Qué hemos aprendido (Resumen de evidencia)

La investigación solo es útil cuando los resultados desfavorables, negativos y bloqueados se publican con la misma visibilidad que los positivos.

| Área | Estado / Resultado | Conclusión acotada | Referencia |
| :--- | :--- | :--- | :--- |
| **AVX2 ternario empaquetado vs INT8** | Negativo (`-1`) | INT8 nativo (`17.15 GFLOP/s`) superó al ternario empaquetado de 2 bits (`12.91 GFLOP/s`) en ~`32.8%`. | [Informe ternario empaquetado](docs/research/PACKED_TERNARY_MATVEC_PERFORMANCE_REPORT.md) |
| **Niveles adaptativos (`H04-R02`)** | Condicional (`0`) | Las ventajas de costo modeladas dependen de supuestos de carga, metadatos y conversión; la velocidad física sigue sin resolverse. | [Resultados H04-R02](research/experiments/h04_r02_adaptive_representation/RESULTS.md) |
| **Coincidencia de patrones (`T81-AIOPT-001`)** | M1 no concluyente / M2 `EXECUTION_BLOCKED` | Superar pruebas de corrección no demuestra optimización cuando la carga se reduce a una comparación ordinal. | [T81-AIOPT-001](docs/research/aiopt/) |
| **Determinismo entre perfiles (`CPA-004`/`005`)** | Verificado (acotado) | Programa canónico de 351 bytes / 17 opcodes coincidió con el oráculo en 3 ejecuciones VM y 3 arranques QEMU AArch64. | [Registro de Determinismo](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| **Propagación de acarreo (`SCG-08`)** | Opción A cerrada (`H02-A` respaldada / `H02` falsada) · Opción B no autorizada | `RFC-00E1` ratificado; la reducción de acarreo de Markov se respalda en $10^7$ pasos, mientras que el `W_ops` de los limbs multiprecisión en software no cumplió la regla de parada `>2.0×` (`12.9×–17.8×` suma, `176.8×–203.7×` multiplicación). | [`gate2_option_a/README.md`](research/experiments/scg08_arithmetic_work/gate2_option_a/README.md) |
| **Ejecución gobernada (`H07`)** | Cerrado — Parcialmente respaldado (acotado por régimen) | T81 ganó en tamaño binario, RSS, latencia `p99` de políticas e integración de recibos; `Wasmtime + OPA` ganó en cómputo AOT (`18.4×`) y arranque en frío (`3.1×`). | [Comparación H07](docs/research/H07_WASMTIME_OPA_COMPARISON.md) |
| **Silicio ternario físico (`H01` / Inv 10A)** | `BLOCKED` | La emulación por software en CPUs binarias no resuelve el hardware ternario nativo; faltan datos equiparables de caracterización de dispositivos. | [Carta de Investigación](docs/research/RESEARCH_CHARTER.md) |

### 1. Resultado negativo en AVX2: densidad de representación no es velocidad de ejecución

Los datos ternarios empaquetados reducen el tamaño de almacenamiento, pero el software en CPUs binarias debe desempaquetarlos, decodificarlos y ejecutarlos. En el experimento histórico AVX2 matriz-vector de T81:

| Implementación | Rendimiento reportado |
| :--- | ---: |
| INT8 AVX2 nativo | 17.15 GFLOP/s |
| Ternario empaquetado 2-bit AVX2 | 12.91 GFLOP/s |

INT8 nativo superó al ternario empaquetado de 2 bits en aproximadamente **32.8%** en esa carga. Es un hallazgo empírico específico de la carga, ni un ranking universal de bases ni un defecto a ocultar.

### 2. Las representaciones adaptativas tienen ventajas condicionales (`H04-R02`)

Las investigaciones sobre niveles adaptativos de representación hallaron configuraciones modeladas donde una representación ternaria tiene menor costo que una alternativa binaria equivalente. Esas ventajas dependen de supuestos de carga, sobrecarga de metadatos, costos de conversión y fronteras de representación, dejando sin resolver el rendimiento en hardware físico.

### 3. La corrección no demuestra optimización (`T81-AIOPT-001`)

La investigación `T81-AIOPT-001` evaluó representaciones para coincidencia de patrones de cuatro trits. Aunque M1 superó pruebas locales exhaustivas de corrección, la carga se redujo a una comparación ordinal simple, demostrando que las pruebas de corrección no sustituyen un benchmark comparativo discriminante. M2 sigue en estado `EXECUTION_BLOCKED`.

### 4. Ejecución acotada entre perfiles (`CPA-004`/`CPA-005`)

**Clasificación: determinismo acotado y portabilidad, no rendimiento comparativo.** En tres procesos alojados de `T81VM` y tres arranques limpios *bare-metal* en AArch64 QEMU (tras `ExitBootServices` de UEFI), un programa canónico congelado de 351 bytes (17 instrucciones TISC) coincidió con un oráculo matemático independiente en los **25 límites de observación** sobre los 81 registros, 1,563 palabras de memoria lógica, banderas y registros del sistema (`R75–R80`).

### 5. Retenciones activas de investigación (`SCG-08`, `F01`, `AXION-AI-001`)

El programa **SCG-08** estudia la propagación de acarreo en ternario equilibrado bajo una métrica de costo ponderada congelada. Su arnés Gate 1 está verificado en 64–1024 bits contra un oráculo de precisión arbitraria, mientras que **la Campaña Opción A cerró (`RFC-00E1` ratificado; Opción B no autorizada)** hasta autorización explícita. Las retenciones activas en `F01-HOST-BOLQ-v1` (`M1–M6 STOP`) y `AXION-AI-001` (`HD01–HD06`) siguen intactas.

### 6. La ejecución gobernada depende del régimen (`H07` cerrada)

En la comparación reproducible en Apple Silicon M2 frente a `Wasmtime 51.0.0` (`.cwasm` precompilado) + `OPA 1.23.0` + `OpenSSL 3.6.2` (`#906`), la hipótesis **`H07`** se cerró como **`PARTIALLY SUPPORTED (REGIME-BOUNDED)`**:

- **Dónde ganó T81:** Tamaño del binario (`5.48 MB` vs `83.36 MB`, `15.2×` menor), RSS del demonio (`3.38 MiB` vs `40.14 MiB` solo para OPA, `11.9×` menor), latencia de cola `p99` de políticas (`298 µs` vs `446 µs`, `N=1,000`), confirmación gobernada por CLI + Ed25519 (`2.75 ms` vs `10.64 ms`), verificación sin conexión (`9.12 ms` vs `10.12 ms`) e integración nativa de anclaje de políticas y recibos Ed25519 sin código pegamento externo.
- **Dónde ganó `Wasmtime + OPA`:** Cómputo puro AOT (`8.52 ms` vs `157.11 ms` del intérprete `.tisc`, `18.4×` más rápido), arranque en frío extremo a extremo (`54.23 ms` vs `168.22 ms`, `3.1×` más rápido) y mediana `p50` de políticas en caliente (`152.1 µs` vs `166.1 µs`).
- **Atribución:** Las ventajas observadas de T81 provienen de la integración de sistemas en un único binario C++23, no de superioridad aritmética ternaria.

### 7. La computación ternaria física sigue abierta (`H01` / Investigación 10A)

La emulación por software en CPUs binarias no equivale a silicio ternario nativo. Evaluar dispositivos físicos exige evidencia equiparable en área, energía, latencia, fiabilidad, sensado, codificación y circuitería periférica. Donde falta caracterización adecuada, la evaluación permanece `BLOCKED`, sin afirmar ni ventaja física ni imposibilidad.

---

## Arquitectura y Madurez de Subsistemas

T81 organiza su runtime implementado y su objetivo futuro de Horizonte D en cuatro planos ([`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md), `DEC-004`):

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

### Perfiles de ejecución principales

- **TISC (`v1.9.0`):** Contrato central de instrucciones que define la semántica de opcodes, vectores de estado de 64 bits y transiciones deterministas.
- **`T81VM` alojada:** Intérprete determinista en espacio de usuario, núcleos Dual-Rail `SBDR1T2D` y perfil de reproducción en Linux, macOS y Windows.
- **`Axion OS / TernaryOS` independiente:** Perfil experimental *bare-metal* (`t81 enclave run`, AArch64 QEMU) sin dependencias del SO anfitrión.
- **`CanonFS`:** Identidad de objetos direccionada por contenido (`SHA3-512`), almacenamiento inmutable de artefactos, intercambio `RFC-00D1` y paquetes de recibos Ed25519 `RFC-00D4`. Nota: la identidad de contenido verifica integridad de bytes, no la veracidad externa de la procedencia.
- **`DAIOS` (`RFC-00D2`):** Concepto independiente y no normativo para sistemas operativos deterministas de IA, distinto del runtime TISC implementado.

### Madurez de subsistemas

Una implementación funcional o un borrador de especificación no implica igual madurez ni ventaja validada:

| Componente | Madurez | Rol y límites |
| :--- | :--- | :--- |
| **TISC ISA** | Congelado (Frozen) | Contrato de instrucciones (`v1.9.0`, `209` opcodes, núcleo `0–173` congelado) |
| **T81VM** | Estable (Stable) | Intérprete alojado, Dual-Rail `SBDR1T2D` (`fallback_count == 0`), acotado por el [Registro de Determinismo](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) (Trace-JIT excluido del DCP) |
| **Núcleo Axion** | Estable (Stable) | Motor de políticas de fallo cerrado antes de efectos secundarios (`axion_root.apl`); el enclave AArch64 (`t81 enclave run`) es experimental |
| **MCP nativo en C++ y DPE** | Estable (acotado) | Servidor JSON-RPC compacto de 17 herramientas (`t81 mcp serve`; borrador [`RFC-00D8`](docs/research/proposals/RFC-00D8-mcp-compact-envelope.md)), aislamiento transaccional `DPE`+`MCP` (`tx_begin`/`tx_commit`/`tx_abort`), compuerta KEV con fallo cerrado |
| **T81Lang** | Estable (Stable) | Frontend de lenguaje, biblioteca estándar y compilador hacia TISC |
| **T81 Core y SDK de Python** | Estable (Stable) | Tipos numéricos canónicos (`PUBLIC_API_LOCK.json` `v4.0.0`) y `sdk/python/t81/` (`t81==4.0.0` en el árbol y PyPI) |
| **CanonFS y recibos Ed25519** | Estable (acotado) | Almacenamiento `SHA3-512`, intercambio [`RFC-00D1`](spec/rfcs/RFC-00D1-canonfs-foreign-filesystem-interchange.md), paquetes Ed25519 C++23 [`RFC-00D4`](spec/rfcs/RFC-00D4-accountable-decision-bundle.md) y `t81 receipt export` sin conexión |
| **AI OS Estratificado (Horizonte D)** | Planificado / Objetivo de diseño | Arquitectura objetivo neuro-simbólica de cuatro planos ([`AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md), `DEC-004`); los asistentes neuronales del Plano 2 **no están implementados** |
| **DAIOS** | Concepto | Propuesta arquitectónica a futuro (`RFC-00D2`) |
| **Experimentos de investigación** | Experimental | Pruebas de hipótesis, arneses y comparativas |

---

## Primeros Pasos y Verificación

### Requisitos previos

- **CMake** 3.24+
- **Compilador C++23** (GCC 14+, Clang 18+ o MSVC 2022; se soporta compatibilidad C++20)
- **Python** 3.10+ (scripts de gobernanza, validación y pruebas e2e)
- *Opcional:* Ninja, QEMU AArch64 (objetivos *bare-metal*)

### 1. Compilar desde fuentes y ejecutar pruebas básicas

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81 -j4
ctest --test-dir build --output-on-failure
```

*(En equipos con `8 GB` de memoria unificada como Apple Silicon M2, prefiera compilaciones selectivas `cmake --build build --target <target> -j4` y pruebas filtradas `ctest --test-dir build -R <regex>`.)*

### 2. Prueba de 60 segundos (`stranger_proof`, `v4.0.0`)

Ejecuta una prueba autónoma de **ingesta en streaming BitNet-2B + sesión MCP gobernada + verificación Ed25519 sin conexión**.

> **Nota sobre PyPI:** `pyproject.toml` en este árbol está en `t81==4.0.0`, que incluye `t81.examples.stranger_proof`, `McpClient`, `AdvisoryProposer` y `eval_compare` (`pip install t81==4.0.0`). También puede instalar desde una copia local:

```bash
# Desde PyPI (`pip install t81==4.0.0`) o una copia local:
pip install -e .
python3 -m t81.examples.stranger_proof --keep-dir ./t81_proof_out

# Reverificar el paquete forense 100% sin conexión (sin servidor en ejecución)
python3 -m t81.examples.stranger_proof --verify-bundle ./t81_proof_out/forensic_bundle
```

Consulte [examples/stranger-proof/README.md](examples/stranger-proof/README.md) para ver los hashes `SHA3-512` y salidas Ed25519 esperadas.

### 3. Runtime extremo a extremo, MCP y laboratorios de investigación

```bash
# Servidor MCP nativo en C++ (17 herramientas: Axion, CanonFS, DPE+MCP tx, KEV, Dual-Rail)
python3 examples/research/agent-receipt-sidecar/test_native_mcp.py

# Prueba interna de recibos MCP + batería de 11 escenarios de agente comprometido
bash scripts/ci/run_agent_receipt_dogfood_smoke.sh

# Canalización completa CanonFS -> Axion -> TISC -> T81VM -> Dual-Rail TMatMul (recibo SHA3-512 exacto)
./examples/research/full-stack-t81-pipeline/run_pipeline.sh

# Decodificación Dual-Rail heterogénea CPU NEON <-> Apple Silicon Metal (respaldo CPU en Linux)
./examples/research/heterogeneous-dualrail/run_demo.sh --layers=8

# Primitivas de IA ternaria, laboratorio racional exacto, consenso por repetición y triaje determinista
./examples/research/ternary-ai-primitives/run_primitives.sh
bash examples/research/exact-rational-lab/run_lab.sh
bash examples/research/replay-consensus/run_consensus.sh
bash examples/research/deterministic-risk-triage/run_triage_demo.sh
```

Consulte [DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md](docs/research/DUAL_RAIL_HETEROGENEOUS_TISC_NOTE.md), [QUICKSTART.md](examples/research/agent-receipt-sidecar/QUICKSTART.md) y [THREAT_MODEL.md](examples/research/agent-receipt-sidecar/THREAT_MODEL.md) para mediciones fijadas, controles y límites de seguridad.

### 4. Arneses experimentales opcionales (`SCG-08` Gate 1)

```bash
cmake -S . -B build -DT81_BUILD_EXPERIMENTS=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build --target t81_exp_scg08_01_test -j4
ctest --test-dir build -R scg08 --output-on-failure
python3 scripts/ci/validate_scg08_gate1_evidence.py
```

---

## Metodología de Investigación

Cada experimento comparativo en T81 debe responder cinco preguntas:

1. **¿Cuál es la hipótesis?** Definir una proposición falsable.
2. **¿Cuál es la línea base?** Comparar contra una alternativa convencional funcionalmente equivalente y bien optimizada.
3. **¿Qué se mide?** Separar corrección, almacenamiento, latencia, rendimiento, energía y tráfico de memoria.
4. **¿Cuáles son las limitaciones?** Declarar supuestos, hardware anfitrión, alcance de la carga y dependencias pendientes.
5. **¿Qué conclusión está justificada?** Distinguir resultados respaldados, no respaldados, no concluyentes, bloqueados y no probados.

T81 aplica una escalera estricta de evidencia; estas etiquetas no son intercambiables:

**Implementado → Probado → Medido → Establecido comparativamente**

---

## Navegación de Documentación

| Directorio / Archivo | Descripción |
| :--- | :--- |
| [`docs/HANDOFF.md`](docs/HANDOFF.md) | Traspaso operativo para nuevos colaboradores |
| [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md) | Instantánea canónica de arquitectura, límites de capas y alineación de cuatro planos |
| [`docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md`](docs/architecture/AI_OS_STRATIFIED_BLUEPRINT.md) | Plano de AI OS Neuro-Simbólico Estratificado (*Planificado / Objetivo de diseño — Horizonte D*, `DEC-004`) |
| [`docs/research/`](docs/research/) | Investigaciones científicas principales, benchmarks y continuidad |
| [`research/experiments/`](research/experiments/) | Arneses experimentales acotados y registros de evidencia |
| [`spec/`](spec/) | Especificaciones congeladas de ISA y RFCs aceptados |
| [`docs/governance/`](docs/governance/) | Límites de congelación, modelo de autoridad y [Registro de Determinismo](docs/governance/DETERMINISM_SURFACE_REGISTRY.md) |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Líneas de mantenimiento y secuencia de investigación |
| [`docs/ai-context/START_HERE.md`](docs/ai-context/START_HERE.md) | Contexto de continuidad y estado actual para colaboradores de IA |
| [`include/t81/`](include/t81/) | Cabeceras C++ públicas congeladas y contratos de API |
| [`runtime/vm/`](runtime/vm/), [`runtime/kernel/axion/`](runtime/kernel/axion/), [`runtime/fs/`](runtime/fs/) | Implementaciones principales del runtime (`T81VM`, `Axion`, `CanonFS`) |
| [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md) | Mapa de directorios del repositorio |
| [`SUPPORT_TAXONOMY.md`](SUPPORT_TAXONOMY.md) | Taxonomía de niveles de soporte, plataformas y perfiles |

---

## Lo que T81 no afirma

T81 **no** afirma:

- Superioridad universal de la computación ternaria sobre la computación binaria.
- Superioridad demostrada o viabilidad comercial del silicio ternario nativo.
- Preparación para producción ni ventaja general de rendimiento frente a runtimes convencionales optimizados.
- Un optimizador adaptativo de IA validado que supere líneas base sólidas de política fija o selección de algoritmos.
- Que las cifras de estudios de caso históricos en PDF constituyan mediciones reproducidas de forma independiente.
- Que los pesos ternarios aceleren inherentemente la inferencia de IA.
- Que la ejecución determinista o la aplicación de políticas requieran una máquina virtual ternaria.
- Que un experimento generado por IA quede validado de forma independiente solo porque sus pruebas locales pasen.
- Que el código de arnés fusionado o la calificación Gate 1 autoricen benchmarks de Fase 2 sin aprobación explícita de gobernanza.

---

## La pregunta sigue abierta

La computación binaria domina la infraestructura actual por sólidas razones de ingeniería. Ese dominio no elimina el valor de comprobar sistemáticamente dónde ayudan las representaciones alternativas, los modelos de ejecución determinista y los futuros sustratos de hardware, y dónde no.

**No estamos construyendo una conclusión para buscar evidencia que la respalde. Estamos construyendo la base experimental necesaria para descubrir la conclusión.**

---

**T81 Foundation** — Arquitectura Informática Experimental e Investigación de Sistemas  
[Licencia: Apache 2.0](LICENSE) · [GitHub](https://github.com/t81dev/t81-foundation)
