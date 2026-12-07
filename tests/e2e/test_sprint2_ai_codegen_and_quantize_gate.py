#!/usr/bin/env python3
"""Sprint 2 E2E Tests: AI-Authored TISC Verify-and-Repair & Auto-Quantize Gate."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "tools"))

from ffi.python.t81.tisc_codegen import (  # noqa: E402
    TiscGraphCompiler,
    TiscGraphSpec,
    sha3_512_hex,
)
import auto_quantize_gate as aqg  # noqa: E402
import pack_ternary_model as packer  # noqa: E402


class Sprint2AiCodegenAndQuantizeGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.t81_bin = REPO_ROOT / "build" / "t81"
        if not cls.t81_bin.is_file():
            raise unittest.SkipTest(f"missing built binary: {cls.t81_bin}")

    def test_tisc_codegen_verify_and_repair_all_faults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            packed_dir = work / "packed"
            canon_dir = work / ".t81_canonfs"
            tensors, cfg = packer.generate_synthetic_bitnet_weights(
                d_model=128,
                d_ff=256,
                vocab_size=64,
                seq_len=4,
                num_layers=1,
                sparsity=0.75,
                seed=77,
            )
            manifest = packer.pack_model_to_canonfs(
                tensors=tensors,
                out_dir=packed_dir,
                canonfs_root=canon_dir,
                t81_bin=self.t81_bin,
                config=cfg,
            )
            policy_path = Path(manifest["axion_policy_path"])
            prompt = [3, 17, 41, 7]
            compiler = TiscGraphCompiler(t81_bin=self.t81_bin)

            # Baseline clean compile + verify + dry-run
            clean_spec = TiscGraphSpec.from_manifest_forward(
                manifest, prompt, weights_dir=packed_dir
            )
            clean_res = compiler.compile_and_verify(
                clean_spec,
                workspace_root=work,
                policy_path=policy_path,
                canonfs_root=canon_dir,
                dry_run=True,
                verify_determinism=True,
            )
            self.assertTrue(clean_res.ok, clean_res.final_error)
            self.assertEqual(clean_res.verify_verdict, "VERIFIED_OK")
            self.assertEqual(len(clean_res.repair_history), 1)
            self.assertTrue(clean_res.vm_dry_run["repeat_sha3_identical"])
            self.assertEqual(clean_res.vm_dry_run["dualrail_fallback_count"], 0)
            self.assertGreater(clean_res.vm_dry_run["dualrail_sparse128_blocks_skipped"], 0)
            baseline_token = clean_res.vm_dry_run["register_2"]

            # Exercise verify-and-repair loop across static REJECT_* and runtime Shape/DivZero traps
            fault_cases = [
                ("omit_chkshape", "REJECT_UNCHECKED_SHAPE"),
                ("omit_axverify", "REJECT_UNVERIFIED_POLICY"),
                ("chkshape_before_load", "REJECT_SHAPE_BEFORE_LOAD"),
                ("axverify_before_load", "REJECT_POLICY_BEFORE_LOAD"),
                ("omit_weight_load", "REJECT_SHAPE_BEFORE_LOAD"),
                ("omit_halt", "REJECT_MISSING_HALT"),
                ("trailing_after_halt", "REJECT_TRAILING_CODE_AFTER_HALT"),
                ("disallowed_opcode", "REJECT_DISALLOWED_OPCODE"),
                ("oob_jump", "REJECT_JUMP_OUT_OF_BOUNDS"),
                ("wrong_weight_shape", "DivisionFault"),
            ]
            repaired_summary = []
            for fault_flag, expected_fault in fault_cases:
                broken_spec = TiscGraphSpec.from_manifest_forward(
                    manifest,
                    prompt,
                    weights_dir=packed_dir,
                    inject_faults={fault_flag: True},
                )
                res = compiler.compile_and_verify(
                    broken_spec,
                    workspace_root=work,
                    policy_path=policy_path,
                    canonfs_root=canon_dir,
                    dry_run=True,
                    verify_determinism=True,
                )
                self.assertTrue(res.ok, f"repair failed for {fault_flag}: {res.final_error} | {res.repair_history}")
                self.assertEqual(res.verify_verdict, "VERIFIED_OK")
                self.assertGreaterEqual(len(res.repair_history), 2, f"expected >=2 iterations for {fault_flag}")
                first_step = res.repair_history[0]
                self.assertIn(expected_fault, (first_step["verdict"], first_step["fault_code"]))
                self.assertIsNotNone(first_step["repair_applied"])
                self.assertEqual(res.vm_dry_run["register_2"], baseline_token)
                self.assertTrue(res.vm_dry_run["repeat_sha3_identical"])
                repaired_summary.append({
                    "injected": fault_flag,
                    "observed": first_step["verdict"],
                    "iterations": len(res.repair_history),
                    "repair": first_step["repair_applied"],
                })

            # Verify PYTHONPATH=sdk/python import compatibility without _t81 compiled extension
            env = os.environ.copy()
            env["PYTHONPATH"] = str(REPO_ROOT / "sdk" / "python")
            env["T81_BIN"] = str(self.t81_bin)
            imp_proc = subprocess.run(
                [sys.executable, "-c", "import t81, t81.tisc_codegen as tc; assert tc.default_t81_bin().is_file()"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(imp_proc.returncode, 0, imp_proc.stderr)

            print(json.dumps({
                "sprint2_codegen_repairs": repaired_summary,
                "clean_program_sha3_512": clean_res.program_sha3_512,
                "clean_execution_sha3_512": clean_res.vm_dry_run["execution_sha3_512"],
                "baseline_token": baseline_token,
            }, indent=2))

    def test_auto_quantize_gate_commit_and_fail_closed_denials(self) -> None:
        fp32_tensors, cfg = aqg.generate_fp32_calibration_checkpoint(
            d_model=128,
            d_ff=256,
            vocab_size=64,
            seq_len=4,
            num_layers=2,
            sparsity=0.75,
            noise_std=0.002,
            seed=1337,
        )

        # 1. Passing quantization + quality gate + TISC verify + MCP isolated tx_commit (+1)
        with tempfile.TemporaryDirectory() as tmp_ok:
            res_ok = aqg.run_auto_quantize_gate(
                workspace_root=Path(tmp_ok),
                fp32_tensors=fp32_tensors,
                cfg=cfg,
                t81_bin=self.t81_bin,
                threshold_factor=0.5,
                max_perplexity_ratio=1.5,
                min_token_agreement=1.0,
            )
            self.assertTrue(res_ok["ok"], json.dumps(res_ok, indent=2))
            self.assertEqual(res_ok["trit"], 1)
            self.assertTrue(res_ok["committed"])
            self.assertTrue(res_ok["quality"]["passed"])
            self.assertEqual(res_ok["quality"]["token_agreement"], 1.0)
            self.assertLessEqual(res_ok["quality"]["perplexity_ratio"], 1.5)
            self.assertTrue(res_ok["tx_commit"]["repeat_sha3_identical"])
            self.assertEqual(res_ok["tx_commit"]["dualrail_fallback_count"], 0)
            self.assertGreater(res_ok["tx_commit"]["dualrail_sparse128_blocks_skipped"], 0)
            self.assertEqual(len(res_ok["tx_commit"]["evidence_canonfs_ref"]), 64)
            self.assertGreater(len(res_ok["tx_commit"]["ed25519_signature_b64"]), 32)
            self.assertEqual(res_ok["target_sha3_512"], res_ok["candidate_sha3_512"])
            self.assertTrue(res_ok["target_sha3_512"].startswith("sha3-512:"))

        # 2. Failing quality gate (threshold_factor=10.0 collapses weights -> perplexity spike -> abort -1)
        with tempfile.TemporaryDirectory() as tmp_bad_q:
            res_bad_q = aqg.run_auto_quantize_gate(
                workspace_root=Path(tmp_bad_q),
                fp32_tensors=fp32_tensors,
                cfg=cfg,
                t81_bin=self.t81_bin,
                threshold_factor=10.0,
                max_perplexity_ratio=1.5,
                min_token_agreement=1.0,
            )
            self.assertFalse(res_bad_q["ok"])
            self.assertEqual(res_bad_q["trit"], -1)
            self.assertFalse(res_bad_q["committed"])
            self.assertTrue(res_bad_q["auto_aborted"])
            self.assertEqual(res_bad_q["code"], "ERR_QUALITY_GATE_FAILED")
            self.assertFalse(res_bad_q["quality"]["passed"])
            self.assertEqual(res_bad_q["target_preserved_sha3_512"], res_bad_q["before_sha3_512"])

        # 3. Failing Axion policy gate (candidate SHA3-512 omitted from allowed-hashes -> auto-abort -1)
        with tempfile.TemporaryDirectory() as tmp_bad_p:
            res_bad_p = aqg.run_auto_quantize_gate(
                workspace_root=Path(tmp_bad_p),
                fp32_tensors=fp32_tensors,
                cfg=cfg,
                t81_bin=self.t81_bin,
                threshold_factor=0.5,
                max_perplexity_ratio=1.5,
                min_token_agreement=1.0,
                deny_policy_hash=True,
            )
            self.assertFalse(res_bad_p["ok"])
            self.assertEqual(res_bad_p["trit"], -1)
            self.assertFalse(res_bad_p["committed"])
            self.assertTrue(res_bad_p["tx_commit"]["auto_aborted"])
            self.assertEqual(res_bad_p["tx_commit"]["code"], "ERR_POLICY_HASH_DENIED")
            self.assertEqual(res_bad_p["target_sha3_512"], res_bad_p["before_sha3_512"])

        print(json.dumps({
            "sprint2_quantize_commit": {
                "trit": res_ok["trit"],
                "quality": res_ok["quality"],
                "zero_trit_pct": res_ok["manifest_summary"]["overall_zero_trit_pct"],
                "sparse128_blocks_skipped_tx": res_ok["tx_commit"]["dualrail_sparse128_blocks_skipped"],
                "evidence_canonfs_ref": res_ok["tx_commit"]["evidence_canonfs_ref"],
                "execution_sha3_512": res_ok["compile_verify"]["vm_dry_run"]["execution_sha3_512"],
                "repeat_sha3_identical": res_ok["tx_commit"]["repeat_sha3_identical"],
            },
            "sprint2_denials": {
                "quality_fail_code": res_bad_q["code"],
                "quality_fail_trit": res_bad_q["trit"],
                "policy_fail_code": res_bad_p["tx_commit"]["code"],
                "policy_fail_trit": res_bad_p["trit"],
            },
        }, indent=2))


if __name__ == "__main__":
    unittest.main()
