"""Exercise the installed Python package without importing the source tree."""

import doctest
import operator
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import t81


class InstalledSdkTest(unittest.TestCase):
    def test_package_examples(self):
        result = doctest.testmod(t81)
        self.assertGreater(result.attempted, 0)
        self.assertEqual(result.failed, 0)

    def test_step_limit_is_resumable_and_convenience_api_checks_halt(self):
        source = "fn main() -> i32 { return 42; }"
        vm = t81.VM()
        vm.load_program(t81.compile(source))
        for limit in (0, 1):
            with self.assertRaises(t81.StepLimitExceeded):
                vm.run_to_halt(max_steps=limit)
            self.assertFalse(vm.halted)
        self.assertEqual(vm.get_register(2), 0)
        self.assertIsNone(vm.run_to_halt())
        self.assertTrue(vm.halted)
        self.assertEqual(vm.get_register(2), 42)
        self.assertIsNone(vm.run_to_halt(max_steps=0))
        with self.assertRaises(t81.StepLimitExceeded):
            t81.compile_and_run(source, max_steps=1)
        self.assertEqual(t81.compile_and_run(source), 42)

    def test_axion_events_are_read_only_snapshots(self):
        vm = t81.VM()
        vm.load_program(t81.compile("@axion_verify\nfn main() -> i32 { return 7; }"))
        vm.run_to_halt()
        events = vm.axion_events
        self.assertEqual([event.reason for event in events], vm.axion_log)
        policy = next(event for event in events if event.reason == "Default policy: allow all")
        self.assertEqual(policy.verdict, t81.VerdictKind.Allow)
        self.assertIsInstance(policy.pc, int)
        self.assertIsInstance(policy.opcode, int)
        self.assertIsInstance(policy.reason_code, str)
        with self.assertRaises(AttributeError):
            policy.reason = "changed"
        vm.load_program(t81.compile("fn main() -> i32 { return 0; }"))
        self.assertEqual(policy.reason, "Default policy: allow all")

    def test_dynamic_tensor_rejects_mismatched_replacement_before_mutation(self):
        for cls, wrap in ((t81.T729DynamicTensor, float), (t81.T729IntTensor, t81.T81Int)):
            with self.subTest(tensor=cls.__name__):
                original = [wrap(i) for i in range(4)]
                tensor = cls([2, 2], original)
                with self.assertRaisesRegex(ValueError, "data size mismatch"):
                    tensor.data = original[:3]
                self.assertEqual(tensor.shape, [2, 2])
                self.assertEqual(tensor.size(), 4)
                self.assertEqual(list(map(int, tensor.data)), [0, 1, 2, 3])
                tensor.data = list(reversed(original))
                self.assertEqual(list(map(int, tensor.data)), [3, 2, 1, 0])

    def test_fixed_tensors_support_python_indices_and_exact_integer_conversion(self):
        vector = t81.Tensor1D3()
        matrix = t81.Tensor2D33()
        vector[-1] = t81.T81Int(-7)
        matrix[-1, -2] = t81.T81Int(11)
        self.assertEqual(int(vector[2]), -7)
        self.assertEqual(operator.index(matrix[2, 1]), 11)
        for index in (-4, 3, 1 << 100):
            with self.assertRaises(IndexError):
                _ = vector[index]
        with self.assertRaises(IndexError):
            _ = matrix[0, -4]
        with self.assertRaises(TypeError):
            _ = matrix[0, 0.5]
        for sign in (1, -1):
            for cls in (t81.T81Int, t81.BigInt):
                wide = cls(sign * 2**32) * cls(2**32)
                self.assertEqual(int(wide), sign * 2**64)

    def test_canonfs_digest_recovers_fixture_in_another_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = str(Path(tmp) / "fixture-store")
            driver = t81.make_persistent_driver(store)
            payload = b"123\n\x00\xff"
            ref = driver.write_object(t81.ObjectType.RawBlock, payload)
            self.assertTrue(ref.to_cli_handle().startswith("sha3-256:"))
            output = subprocess.check_output(
                [
                    sys.executable, "-c",
                    "import sys,t81; ref=t81.CanonRef.from_hex(sys.argv[2]); "
                    "driver=t81.make_persistent_driver(sys.argv[1]); "
                    "sys.stdout.buffer.write(driver.read_object_bytes(ref))",
                    store, ref.hex(),
                ]
            )
            self.assertEqual(output, payload)

    def test_m3_tensor_matmul_and_zero_copy_buffer_protocol(self):
        v1 = t81.Tensor1D3()
        v2 = t81.Tensor1D3()
        for i, val in enumerate((1, 0, -1)):
            v1[i] = t81.T81Int(val)
            v2[i] = t81.T81Int(val)
        self.assertEqual(int(v1 @ v2), 2)

        a = t81.T729IntTensor([2, 3], [t81.T81Int(x) for x in (1, 0, -1, -1, 1, 0)])
        b = t81.T729IntTensor([3, 2], [t81.T81Int(x) for x in (1, -1, 0, 1, -1, 1)])
        c = a @ b
        self.assertEqual(c.shape, [2, 2])
        self.assertEqual([int(x) for x in c.data], [2, -2, -1, 2])

        dyn = t81.T729DynamicTensor([2, 2], [1.5, -2.0, 0.5, 4.0])
        mv = memoryview(dyn)
        self.assertEqual(mv.shape, (2, 2))
        self.assertEqual(mv.format, "f")
        self.assertEqual(dyn.__array_interface__["shape"], (2, 2))

    def test_m3_provider_governor_and_native_ed25519_verify_dag(self):
        kp = t81.ed25519_generate_keypair()
        s1 = t81.sign_rfc00d4_payload(
            kp["private_key_pem"], '{"action_type":"a"}', '{"h":"1"}', '{"verdict":"Allow"}'
        )
        s2 = t81.sign_rfc00d4_payload(
            kp["private_key_pem"], '{"action_type":"b"}', '{"h":"2"}', '{"verdict":"Allow"}'
        )
        ok = t81.verify_dag([
            {
                "bundle_id": "b1",
                "parent_bundle_ids": [],
                "canonical_signing_payload": s1["canonical_signing_payload"],
                "signature_b64": s1["signature_b64"],
                "public_key_pem": s1["public_key_pem"],
            },
            {
                "bundle_id": "b2",
                "parent_bundle_ids": ["b1"],
                "canonical_signing_payload": s2["canonical_signing_payload"],
                "signature_b64": s2["signature_b64"],
                "public_key_pem": s2["public_key_pem"],
            },
        ])
        self.assertTrue(ok["ok"], ok)
        self.assertEqual(ok["verified_nodes"], 2)

        bad = t81.verify_dag([
            {
                "bundle_id": "b1",
                "parent_bundle_ids": [],
                "canonical_signing_payload": s1["canonical_signing_payload"] + " ",
                "signature_b64": s1["signature_b64"],
                "public_key_pem": s1["public_key_pem"],
            },
        ])
        self.assertFalse(bad["ok"], bad)
        self.assertEqual(bad["code"], "ERR_RECEIPT_VERIFY_FAILED")

        import hashlib
        hello_sha = "sha3-512:" + hashlib.sha3_512(b"hello").hexdigest()
        policy = f'(policy (tier 1) (allowed-tensor-hashes ["{hello_sha}"]))'
        gov = t81.ProviderGovernor(policy)
        cp = t81.ControlledProvider()
        denied = gov.execute_controlled(cp, "hello", user_consent_verified=False, seed=42)
        self.assertFalse(denied["ok"], denied)
        allowed = gov.execute_controlled(cp, "hello", user_consent_verified=True, seed=42)
        self.assertTrue(allowed["ok"], allowed)
        self.assertEqual(allowed["trit"], 1)

    def test_bundled_cli_and_stranger_proof_out_of_tree(self):
        from t81.examples.stranger_proof import PINNED_BITNET_2B_MANIFEST_SHA3_512

        cli_bin = t81.cli_path()
        self.assertTrue(cli_bin.is_file(), f"bundled CLI missing: {cli_bin}")
        with tempfile.TemporaryDirectory(prefix="t81-wheel-stranger-") as td:
            out = subprocess.check_output(
                [sys.executable, "-m", "t81.examples.stranger_proof", "--json"],
                cwd=td,
                text=True,
            )
            import json

            res = json.loads(out)
            self.assertTrue(res["ok"], res)
            self.assertEqual(
                res["bitnet_2b"]["manifest_sha3_512"],
                PINNED_BITNET_2B_MANIFEST_SHA3_512,
            )
            self.assertEqual(res["mcp_session"]["plane_bypass_code"], "ERR_PLANE_BYPASS_DENIED")
            self.assertTrue(res["mcp_session"]["out_of_root_denied"])
            self.assertTrue(res["offline_verification"]["ed25519_dag_ok"])
            self.assertTrue(res["offline_verification"]["tamper_rejected"])

    def test_t81_console_script_runs_bundled_cli(self):
        import json
        import os
        import sysconfig

        exe = "t81.exe" if os.name == "nt" else "t81"
        script = Path(sysconfig.get_path("scripts")) / exe
        self.assertTrue(script.is_file(), f"console script missing: {script}")
        env = {k: v for k, v in os.environ.items() if k not in ("T81_BIN", "PYTHONPATH")}
        with tempfile.TemporaryDirectory(prefix="t81-console-") as td:
            out = subprocess.check_output(
                [str(script), "mcp", "init", "--root", td, "--json"], cwd=td, env=env, text=True
            )
            command = Path(json.loads(out)["mcp_config"]["mcpServers"]["t81"]["command"])
            self.assertTrue(command.samefile(Path(t81.__file__).resolve().parent / "bin" / exe))

    def test_external_consumer_template_out_of_tree(self):
        import json
        import os
        import shutil

        template = Path(__file__).resolve().parents[2] / "examples" / "external-consumer-template"
        env = {k: v for k, v in os.environ.items() if k not in ("T81_BIN", "PYTHONPATH")}
        with tempfile.TemporaryDirectory(prefix="t81-wheel-consumer-") as td:
            consumer = Path(td) / "consumer"
            shutil.copytree(template, consumer)
            result = subprocess.run(
                [sys.executable, "verify_substrate.py"],
                cwd=consumer,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
            report = json.loads(result.stdout)
            self.assertTrue(report["ok"], report)
            self.assertEqual(report["t81_version"], t81.__version__)

            result = subprocess.run(
                [sys.executable, "agent_golden_loop.py"],
                cwd=consumer,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
            self.assertTrue(json.loads(result.stdout)["steps"]["receipt"]["ed25519_verified"])

    def test_bundled_inspector_module_and_html_renderer(self):
        from t81 import inspector

        sample_html = inspector.render_html_report(
            {
                "ok": True,
                "mode": "ledger",
                "ledger": ".t81_receipt_ledger",
                "summary": {
                    "total_receipts": 1,
                    "allow_count": 0,
                    "defer_count": 1,
                    "deny_count": 0,
                    "verified_signatures": 1,
                    "failed_signatures": 0,
                    "quarantine_count": 0,
                },
                "receipts": [
                    {
                        "trit": 0,
                        "verdict": "Defer",
                        "ed25519_verified": True,
                        "tx_id": "tx-1",
                        "agent_id": "agent-1",
                        "code": "DEFER_POLICY_PATH_REVIEW",
                        "receipt_canonfs_ref": "a" * 64,
                        "policy_sha3_512": "sha3-512:" + ("b" * 128),
                        "parent_receipt_ref": "",
                        "quarantine_canonfs_ref": "",
                    }
                ],
                "quarantines": [],
            }
        )
        self.assertIn("T81 Receipt &amp; Airlock Inspector", sample_html)
        self.assertIn("DEFER_POLICY_PATH_REVIEW", sample_html)


if __name__ == "__main__":
    unittest.main()
