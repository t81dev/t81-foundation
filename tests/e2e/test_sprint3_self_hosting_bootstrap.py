#!/usr/bin/env python3
"""End-to-end Sprint 3 verification: Closed Self-Hosting Ternary Bootstrap Loop."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
for p in (str(REPO_ROOT / "ffi" / "python"), str(REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

_BOOT_PATH = REPO_ROOT / "examples" / "self-hosting-loop" / "bootstrap_loop.py"
_SPEC = importlib.util.spec_from_file_location("self_hosting_bootstrap_loop", _BOOT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_BOOT_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_BOOT_MOD)
run_self_hosting_bootstrap_loop = _BOOT_MOD.run_self_hosting_bootstrap_loop
from t81.tisc_codegen import default_t81_bin  # noqa: E402


class Sprint3SelfHostingBootstrapTest(unittest.TestCase):
    def test_closed_self_hosting_bootstrap_and_ed25519_tamper_rejection(self) -> None:
        cli = default_t81_bin()
        with tempfile.TemporaryDirectory(prefix="t81_sprint3_a_") as td_a, tempfile.TemporaryDirectory(
            prefix="t81_sprint3_b_"
        ) as td_b:
            ws_a = Path(td_a)
            ws_b = Path(td_b)

            res_a = run_self_hosting_bootstrap_loop(ws_a, t81_bin=cli, seed=20261130)
            res_b = run_self_hosting_bootstrap_loop(ws_b, t81_bin=cli, seed=20261130)

            self.assertTrue(res_a["ok"])
            self.assertTrue(res_b["ok"])

            # 1. Exact T81VM ternary inference parity & sparsity skipping
            inf = res_a["model_inference_on_t81vm"]
            self.assertTrue(inf["exact_token_parity"])
            self.assertTrue(inf["repeat_sha3_identical"])
            self.assertEqual(inf["dualrail_fallback_count"], 0)
            self.assertGreaterEqual(inf["sparse128_blocks_skipped"], 7872)
            self.assertGreater(inf["zero_trit_pct"], 70.0)

            # 2. Self-hosted kernel optimization reduced instructions & preserved output semantics
            opt = res_a["self_hosted_optimization"]
            self.assertGreater(opt["removed_nops"], 0)
            self.assertGreater(opt["fused_redundant_chk_shape"], 0)
            self.assertGreater(opt["fused_redundant_ax_verify"], 0)
            self.assertGreater(opt["insns_eliminated"], 0)
            self.assertLess(opt["candidate_insn_count"], opt["baseline_insn_count"])
            self.assertTrue(opt["semantic_equivalence"])
            self.assertTrue(opt["post_commit_repeat_sha3_identical"])

            # 3. Cross-run bit-exact determinism across independent workspaces
            self.assertEqual(inf["predicted_token"], res_b["model_inference_on_t81vm"]["predicted_token"])
            self.assertEqual(inf["execution_sha3_512"], res_b["model_inference_on_t81vm"]["execution_sha3_512"])
            self.assertEqual(opt["candidate_kernel_sha3_512"], res_b["self_hosted_optimization"]["candidate_kernel_sha3_512"])
            self.assertEqual(opt["post_commit_execution_sha3_512"], res_b["self_hosted_optimization"]["post_commit_execution_sha3_512"])

            # 4. Pre-commit airlock negative proofs & positive commit seal
            neg = res_a["airlock_negative_checks"]
            self.assertEqual(neg["immutable_root_denial_code"], "ERR_IMMUTABLE_POLICY_ROOT")
            self.assertEqual(neg["immutable_root_denial_trit"], -1)
            self.assertEqual(neg["unpinned_kernel_denial_code"], "ERR_POLICY_HASH_DENIED")
            self.assertEqual(neg["unpinned_kernel_denial_trit"], -1)
            self.assertTrue(neg["unpinned_kernel_auto_aborted"])

            seal = res_a["tx_commit_seal"]
            self.assertEqual(seal["trit"], 1)
            self.assertTrue(seal["committed"])
            self.assertTrue(seal["repeat_sha3_identical"])
            self.assertGreaterEqual(seal["dualrail_sparse128_blocks_skipped"], 7872)
            self.assertEqual(len(seal["evidence_canonfs_ref"]), 64)

            # 5. Exported Ed25519 forensic bundle integrity
            bundle = res_a["forensic_bundle"]
            self.assertTrue(bundle["export_cli"]["ed25519_verified"])
            self.assertTrue(bundle["offline_verification"]["manifest_verified"])
            self.assertTrue(bundle["offline_verification"]["ed25519_verified"])
            self.assertEqual(
                bundle["offline_verification"]["receipt_after_sha3_512"],
                opt["candidate_kernel_sha3_512"],
            )

            # 6. Negative tamper test: modifying 1 byte inside CanonFS receipt ledger
            # must cause `t81 receipt export` to fail closed.
            ref = seal["evidence_canonfs_ref"]
            ledger_dir = ws_a / ".t81_receipt_ledger"
            matching = list(ledger_dir.rglob(f"*{ref}*"))
            if not matching:
                # Fallback: locate the ledger file containing the signature
                matching = [
                    p
                    for p in ledger_dir.rglob("*")
                    if p.is_file() and seal["ed25519_signature_b64"] in p.read_text(encoding="utf-8", errors="ignore")
                ]
            self.assertTrue(matching, "Expected to find sealed receipt object in .t81_receipt_ledger")
            receipt_obj = matching[0]
            raw_txt = receipt_obj.read_text(encoding="utf-8")
            tampered_txt = raw_txt.replace('"verdict":"Allow"', '"verdict":"Tampr"', 1)
            self.assertNotEqual(tampered_txt, raw_txt)
            receipt_obj.write_text(tampered_txt, encoding="utf-8")

            tamper_out = ws_a / "tampered_bundle"
            tamper_proc = subprocess.run(
                [
                    str(cli),
                    "receipt",
                    "export",
                    "--receipt",
                    ref,
                    "--ledger",
                    str(ledger_dir),
                    "--out",
                    str(tamper_out),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(tamper_proc.returncode, 0, "Tampered ledger receipt must fail Ed25519 export")
            self.assertFalse((tamper_out / "bundle.json").exists())

            print(
                json.dumps(
                    {
                        "sprint3_model_token": inf["predicted_token"],
                        "sprint3_model_exec_sha3_512": inf["execution_sha3_512"],
                        "sprint3_insns_before": opt["baseline_insn_count"],
                        "sprint3_insns_after": opt["candidate_insn_count"],
                        "sprint3_insns_eliminated": opt["insns_eliminated"],
                        "sprint3_removed_nops": opt["removed_nops"],
                        "sprint3_fused_chk_shape": opt["fused_redundant_chk_shape"],
                        "sprint3_fused_ax_verify": opt["fused_redundant_ax_verify"],
                        "sprint3_tx_trit": seal["trit"],
                        "sprint3_sparse128_blocks_skipped_tx": seal["dualrail_sparse128_blocks_skipped"],
                        "sprint3_evidence_canonfs_ref": seal["evidence_canonfs_ref"],
                        "sprint3_bundle_sha3_512": bundle["export_cli"]["bundle_sha3_512"],
                        "sprint3_ed25519_verified": bundle["export_cli"]["ed25519_verified"],
                        "sprint3_tamper_rejected_rc": tamper_proc.returncode,
                    },
                    indent=2,
                )
            )


if __name__ == "__main__":
    unittest.main()
