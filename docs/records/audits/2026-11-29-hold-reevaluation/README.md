# Hold reevaluation, 2026-11-29

**Label: AI-assisted read in the same session that recommended the records. Not an independent review. Not a maintainer decision.**

**Tree read:** `8c49c6b867db74aaec6d438cf8817b3070c6a8e0` (`main` at the branch point).
**Host:** macOS 26.5.2 (`25F84`), Darwin arm64, Homebrew clang 22.1.1, Python 3.14.3.
**Authority:** This packet records the five active execution holds and the Gate 2 criteria a maintainer would still have to sign. It does not adopt a protocol, accept a gate, select an authority model, authorize a benchmark, or amend Protocol 001.

| Hold | Record | Disposition this packet reaches |
|---|---|---|
| F01 M1–M6 | [F01_REVIEW_READ.md](F01_REVIEW_READ.md) | STOP remains. Reviewer return is **NOT SUPPORTED** for any GO. |
| SCG-08 Gate 1 read | [SCG08_GATE1_READ.md](SCG08_GATE1_READ.md) | Local smoke and schema checks passed. Gate 1 acceptance stays withheld. |
| SCG-08 Gate 2 | [SCG08_GATE2_AUTHORIZATION_CRITERIA.md](SCG08_GATE2_AUTHORIZATION_CRITERIA.md) | Criteria are written and **unsigned**. Status stays **STRICT NO-GO**. |
| H01 / Investigation 10A | [H01_10A_REEVALUATION.md](H01_10A_REEVALUATION.md) | **PHYSICAL EVALUATION BLOCKED** remains. |
| AXION-AI-001 HD01–HD06 | [AXION_AI_001_HD_REEVALUATION.md](AXION_AI_001_HD_REEVALUATION.md) | All six gates stay open. Drafts stay unmerged by this packet. |
| T81-AIOPT-001 M2 | [AIOPT_M2_DISPOSITION.md](AIOPT_M2_DISPOSITION.md) | Execution stays blocked. Candidate C is not authorized. |

Neighboring limits were re-read and left unchanged: Horizon D Plane 2 remains the DEC-004 design target, Protocol 001 remains not ready, and `TISC v1.9.0` plus `PUBLIC_API_LOCK.json` stay frozen. H07 stays closed as partially supported and regime-bounded. Software ternary addition stays falsified.

Commands and the retained transcripts are in [commands.txt](commands.txt). Draft 7 parity was rerun with the pinned `jsonschema==4.26.0` and passed.
