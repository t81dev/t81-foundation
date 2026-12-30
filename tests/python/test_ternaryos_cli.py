"""Tests for `t81 ternaryos`, `t81 enclave run`, and the `t81.ternaryos` SDK module."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
T81_BIN = Path(os.environ.get("T81_BIN", str(REPO_ROOT / "build" / "t81"))).resolve()
sys.path.insert(0, str(REPO_ROOT / "sdk" / "python"))

from t81 import ternaryos  # noqa: E402
import ternaryos_schema  # noqa: E402

PROGRAM = """fn sq(n: i32) -> i32 { return n * n; }
fn main() -> i32 {
  var i: i32 = 0;
  var s: i32 = 0;
  while (i < 20) {
    s = s + sq(i);
    i = i + 1;
  }
  print(s);
  return s;
}
"""
EXPECTED = sum(i * i for i in range(20))


def policy(*reasons: str, steps: int = 100000) -> str:
    clauses = "".join(f' (require-axion-event (reason "{r}"))' for r in reasons)
    return f"(policy (tier 1) (max-instructions {steps}){clauses})"


class TernaryOsCliTest(unittest.TestCase):
    def setUp(self) -> None:
        if not T81_BIN.exists():
            self.skipTest(f"t81 binary not built at {T81_BIN}")
        tmp = tempfile.TemporaryDirectory(prefix="t81-ternaryos-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "main.t81").write_text(PROGRAM, encoding="utf-8")
        self.apl = self.write_policy("policy.apl", policy())

        real_run = subprocess.run

        def checked_run(*args, **kwargs):
            proc = real_run(*args, **kwargs)
            ternaryos_schema.validate(json.loads(proc.stdout))
            return proc

        patcher = mock.patch.object(ternaryos.subprocess, "run", checked_run)
        self.subprocess_run = real_run
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_policy(self, name: str, text: str) -> Path:
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def cli(self, *args: str) -> tuple[int, dict]:
        proc = self.subprocess_run([str(T81_BIN), *args, "--json"], cwd=self.root,
                                   capture_output=True, text=True, encoding="utf-8", timeout=60)
        doc = json.loads(proc.stdout)
        ternaryos_schema.validate(doc)
        return proc.returncode, doc

    def shell(self, *cmds: str, **kwargs) -> dict:
        kwargs.setdefault("policy", self.apl)
        return ternaryos.shell(cmds, root=self.root, cli_bin=T81_BIN, **kwargs)

    def test_catalog(self) -> None:
        cat = ternaryos.commands(cli_bin=T81_BIN)
        names = {c["name"] for c in cat["commands"]}
        self.assertTrue({"compile", "run", "session", "receipt", "canonfs"} <= names)
        self.assertEqual(cat["agent_default_capabilities"], ["read", "write", "run"])

    def test_compile_run_and_receipt(self) -> None:
        res = self.shell("import main.t81", "compile main.t81", "run main.tisc", "receipt")
        self.assertTrue(res["ok"], res)
        data = res["results"][2]["data"]
        self.assertEqual(data["execution"]["register_2"], EXPECTED)
        self.assertEqual(data["execution"]["output"], [str(EXPECTED)])
        receipt = data["receipt"]
        self.assertEqual(receipt["signature"], "unsigned")
        ternaryos_schema.validate(receipt)
        self.assertEqual(ternaryos_schema.receipt_digest(receipt), receipt["receipt_sha3_512"])
        self.assertTrue(ternaryos.verify(receipt, cli_bin=T81_BIN)["verified"])
        receipt["body"]["execution"]["register_2"] += 1
        self.assertEqual(ternaryos.verify(receipt, cli_bin=T81_BIN)["code"],
                         "ERR_RECEIPT_MISMATCH")

    def test_persistent_session_and_diff(self) -> None:
        session = ternaryos.Session(self.root / "s", policy=self.apl, root=self.root,
                                    cli_bin=T81_BIN)
        first = session.run("put a one", "session checkpoint")
        self.assertTrue(first["ok"], first)
        checkpoint = first["results"][1]["data"]["name"]
        same = session.run(f"session diff {checkpoint}")
        self.assertTrue(same["results"][0]["data"]["equal"])
        changed = session.run("put b two", f"session diff {checkpoint}")
        self.assertEqual(changed["results"][1]["data"]["changes"], ["added b"])
        other = self.write_policy("other.apl", policy(steps=5000))
        res = self.shell("uname", session=self.root / "s", policy=other)
        self.assertEqual(res["code"], "ERR_SESSION_POLICY")
        res = self.shell("uname", session=self.root / "s", principal="operator")
        self.assertEqual(res["code"], "ERR_SESSION_PRINCIPAL")

    def test_capabilities_and_policy(self) -> None:
        res = self.shell("put a one", "rm a", "policy set x", "studio", "nope",
                         keep_going=True)
        self.assertFalse(res["ok"])
        codes = [r["code"] for r in res["results"]]
        self.assertEqual(codes[:2], ["OK", "ERR_CAPABILITY"])
        self.assertNotEqual(codes[2], "OK")
        self.assertEqual(codes[3:], ["ERR_HANDOFF_ONLY", "ERR_UNKNOWN_COMMAND"])

        granted = self.write_policy("g.apl", policy("ternaryos-grant:remove"))
        self.assertTrue(self.shell("put a one", "rm a", policy=granted)["ok"])
        denied = self.write_policy("d.apl", policy("deny-cmd:run*"))
        res = self.shell("import main.t81", "compile main.t81", "run main.tisc", policy=denied)
        self.assertFalse(res["ok"])
        self.assertEqual(res["results"][2]["trit"], -1)
        limited = self.write_policy("l.apl", policy(steps=50))
        res = self.shell("import main.t81", "compile main.t81", "run main.tisc", policy=limited)
        self.assertFalse(res["ok"])
        unknown = self.write_policy("u.apl", policy("ternaryos-bogus:1"))
        self.assertFalse(self.shell("uname", policy=unknown)["ok"])

    def test_workspace_jail_and_exit(self) -> None:
        res = self.shell("import ../outside.t81")
        self.assertFalse(res["ok"])
        res = self.shell("uname", "exit 7", "version")
        self.assertEqual(res["exit_code"], 7)
        self.assertEqual(res["executed"], 2)

    def test_store_and_image(self) -> None:
        out = self.root / "store.img"
        res = ternaryos.store({"main": self.root / "main.t81"}, out, policy=self.apl,
                              autorun=True, cli_bin=T81_BIN)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["programs"][0]["expected"]["register_2"], EXPECTED)
        blob = out.read_bytes()
        self.assertEqual(blob[:4], b"CST1")
        self.assertEqual(blob[64 * 512:64 * 512 + 4], b"T8SG")

        efi = self.root / "fake.efi"
        efi.write_bytes(b"MZ" + bytes(1022))
        img = self.root / "boot.img"
        res = ternaryos.image(img, efi=efi, cli_bin=T81_BIN)
        self.assertTrue(res["ok"], res)
        data = img.read_bytes()
        self.assertIn(b"BOOTAA64EFI", data)
        self.assertIn(b"TERNOS     ", data)

    def test_enclave(self) -> None:
        rc, res = self.cli("enclave", "run", "--payload", "main.t81", "--policy", "policy.apl",
                           "--dry-run")
        self.assertEqual(rc, 0)
        self.assertEqual(res["payload_status"], "resolved")
        self.assertIn("pflash", res["qemu_cmd"])
        rc, res = self.cli("enclave", "run", "--payload", "main.t81", "--policy", "policy.apl",
                           "--bogus")
        self.assertEqual((rc, res["code"]), (1, "ERR_USAGE"))
        rc, res = self.cli("enclave", "run", "--payload", "missing.t81", "--policy", "policy.apl")
        self.assertEqual(res["code"], "ERR_PAYLOAD_NOT_FOUND")
        self.write_policy("d.apl", policy("deny-path:main.t81"))
        rc, res = self.cli("enclave", "run", "--payload", "main.t81", "--policy", "d.apl")
        self.assertEqual(res["code"], "ERR_POLICY_DENIED")

        hello = self.root / "hello.t81"
        hello.write_text('fn main() -> i32 {\n  let half: T81Fraction = 1;\n'
                         '  let sum: T81Fraction = half + half;\n  return 0;\n}\n',
                         encoding="utf-8")
        res = ternaryos.enclave_run(hello, self.apl, cli_bin=T81_BIN)
        self.assertEqual(res["code"], "ERR_GUEST_UNSUPPORTED")
        res = ternaryos.enclave_run(hello, self.apl, allow_host_exec=True, cli_bin=T81_BIN)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["plane"], "host-t81vm")
        self.assertTrue(ternaryos.verify(res, cli_bin=T81_BIN)["verified"])

    def test_guest_subset_strings_and_adts(self) -> None:
        src = self.root / "adt.t81"
        src.write_text('''fn pick(v: Option[i32]) -> i32 {
  return match (v) {
    Some(n) => n * 2;
    None => -1;
  };
}
fn main() -> i32 {
  print("hello world");
  let r: Result[i32, T81String] = Err("boom");
  let extra: i32 = match (r) {
    Ok(n) => n;
    Err(_) => 2;
  };
  print(extra);
  return pick(Some(20)) + extra;
}
''', encoding="utf-8")
        res = ternaryos.store(src, self.root / "adt.img", cli_bin=T81_BIN)
        self.assertTrue(res["ok"], res)
        expected = res["programs"][0]["expected"]
        self.assertEqual(expected["output"], ["hello world", "2"])
        self.assertEqual(expected["register_2"], 42)
        many = REPO_ROOT / "examples/core-language/ternary_verification.t81"
        res = ternaryos.store([many], self.root / "many.img", cli_bin=T81_BIN)
        self.assertTrue(res["ok"], res)

    def test_command_aliases_and_denied_run(self) -> None:
        denied = self.write_policy("d.apl", policy("deny-cmd:run main.tisc"))
        res = self.shell("import main.t81", "compile main.t81", "run @main.tisc", policy=denied)
        self.assertEqual(res["results"][2]["code"], "ERR_POLICY_DENIED")
        res = self.shell("import main.t81", "compile main.t81", "service define s main.tisc",
                         "service start s", policy=denied, principal="operator")
        self.assertEqual(res["results"][3]["code"], "ERR_POLICY_DENIED")
        guest_deny = self.write_policy("gd.apl", policy("deny-cmd:run main"))
        for cmd in ("run  main", "run @main", "canonfs run main"):
            res = ternaryos.guest([cmd], policy=guest_deny, cli_bin=T81_BIN)
            self.assertEqual(res["code"], "ERR_POLICY_DENIED", cmd)
        no_run = self.write_policy("nr.apl", policy("ternaryos-deny:run"))
        res = ternaryos.enclave_run(self.root / "main.t81", no_run, dry_run=True,
                                    cli_bin=T81_BIN)
        self.assertEqual(res["code"], "ERR_CAPABILITY")

    @unittest.skipIf(os.name == "nt", "uses a POSIX stub")
    def test_guest_timeout(self) -> None:
        stub = self.root / "qemu"
        stub.write_text("#!/bin/sh\nexec sleep 30\n", encoding="utf-8")
        stub.chmod(0o755)
        efi = self.root / "fake.efi"
        efi.write_bytes(b"MZ" + bytes(1022))
        fw = self.root / "fw.fd"
        fw.write_bytes(bytes(64))
        res = ternaryos.guest(["uname"], efi=efi, qemu=stub, firmware=fw, firmware_vars=fw,
                              timeout=1, cli_bin=T81_BIN)
        self.assertEqual(res["code"], "ERR_GUEST_TIMEOUT")

    def test_schema_rejects_drift(self) -> None:
        _, doc = self.cli("ternaryos", "shell", "--exec", "uname")
        for broken in ({**doc, "extra": 1}, {**doc, "plane": "qemu-guest"},
                       {k: v for k, v in doc.items() if k != "results"}):
            with self.assertRaises(AssertionError):
                ternaryos_schema.validate(broken)
        rc, doc = self.cli("ternaryos", "nope")
        self.assertEqual((rc, doc["schema"]), (1, "t81.ternaryos-error.v1"))
        contract = (ternaryos_schema.SCHEMA_DIR / "README.md").read_text(encoding="utf-8")
        for schema, name in ternaryos_schema.FILES.items():
            self.assertIn(schema, contract)
            self.assertIn(name, contract)

    def test_tier_budget(self) -> None:
        res = self.shell("tier", "tier 2", "tier 3", keep_going=True)
        budgets = [r["data"].get("instruction_budget") for r in res["results"]]
        self.assertEqual(budgets, [100000, 40000, None])
        self.assertEqual(res["results"][2]["code"], "ERR_CAPABILITY")
        limited = self.write_policy("l.apl", policy(steps=50))
        res = self.shell("import main.t81", "compile main.t81", "run main.tisc", policy=limited)
        self.assertEqual(res["results"][2]["data"]["execution"]["status"], "StepLimit")

    @unittest.skipIf(os.name == "nt", "uses a POSIX stub")
    def test_guest_output_from_replayed_log(self) -> None:
        stored = ternaryos.store({"main": self.root / "main.t81"}, self.root / "s.img",
                                 policy=self.apl, cli_bin=T81_BIN)["programs"][0]
        x = stored["expected"]
        digest = stored["program_sha3_512"].split(":")[1][:64]
        policy_digest = hashlib.sha3_512(self.apl.read_bytes()).hexdigest()
        run = (f"  out {EXPECTED}\n  tisc result name=main status=None steps={x['steps']} "
               f"r2={EXPECTED} digest={digest}\n")
        log = f"[axion] programs: 1 policy={policy_digest}\n"
        for i, out in enumerate((run, "  tier ok 4 budget=80000\n", run)):
            log += f"[t8sg begin {i}]\n{out}[t8sg end {i}]\n"
        log += "[t8sg done]\n[axion] power off\n"
        (self.root / "guest.log").write_text(log, encoding="utf-8")
        stub = self.root / "qemu"
        stub.write_text(f"#!/bin/sh\nexec cat '{self.root / 'guest.log'}'\n", encoding="utf-8")
        stub.chmod(0o755)
        efi = self.root / "fake.efi"
        efi.write_bytes(b"MZ" + bytes(1022))
        fw = self.root / "fw.fd"
        fw.write_bytes(bytes(64))
        res = ternaryos.guest(["run main", "tier 4", "run main"],
                              programs={"main": self.root / "main.t81"}, policy=self.apl,
                              efi=efi, qemu=stub, firmware=fw, firmware_vars=fw, cli_bin=T81_BIN)
        self.assertTrue(res["ok"], res)
        self.assertEqual([e["budget"] for e in res["executions"]], [100000, 80000])
        self.assertTrue(all(e["matches_host"] for e in res["executions"]))
        self.assertEqual(ternaryos_schema.receipt_digest(res["receipt"]),
                         res["receipt"]["receipt_sha3_512"])

    def test_mcp_init_ternaryos(self) -> None:
        def init(*args: str) -> subprocess.CompletedProcess[str]:
            return self.subprocess_run([str(T81_BIN), "mcp", "init", "--root", str(self.root),
                                        *args, "--json"], capture_output=True, text=True,
                                       encoding="utf-8", timeout=60)

        plain = json.loads(init().stdout)
        self.assertNotIn("ternaryos_policy", plain)
        self.assertFalse((self.root / "ternaryos.apl").exists())

        doc = json.loads(init("--ternaryos", "--ternaryos-agent", "bot").stdout)
        self.assertEqual(doc["ternaryos_policy"], "ternaryos.apl")
        self.assertTrue(doc["ternaryos_policy_created"])
        args = doc["mcp_config"]["mcpServers"]["t81"]["args"]
        self.assertEqual(args[-4:], ["--ternaryos-policy", "ternaryos.apl",
                                     "--ternaryos-agent", "bot"])
        (self.root / "src").mkdir()
        (self.root / "src" / "main.t81").write_text(PROGRAM, encoding="utf-8")
        call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": "t81.ternaryos_shell",
            "arguments": {"commands": ["import src/main.t81", "compile main.t81",
                                       "run main.tisc"], "compact": True}}}
        proc = self.subprocess_run([str(T81_BIN), *args], input=json.dumps(call) + "\n",
                                   capture_output=True, text=True, encoding="utf-8", timeout=60)
        body = json.loads(proc.stdout)["result"]["structured"]
        self.assertTrue(body["ok"], body)
        self.assertEqual(body["principal"]["id"], "bot")

        again = json.loads(init("--ternaryos").stdout)
        self.assertFalse(again["ternaryos_policy_created"])
        custom = json.loads(init("--ternaryos-policy", "policy.apl").stdout)
        self.assertEqual(custom["ternaryos_policy"], "policy.apl")
        for bad in (("--ternaryos-policy", "../x.apl"), ("--ternaryos-policy", "missing.apl"),
                    ("--ternaryos-agent", "bad id")):
            self.assertEqual(init(*bad).returncode, 1, bad)

    def mcp(self, requests: list[dict], *extra: str) -> list[dict]:
        lines = "".join(json.dumps({"jsonrpc": "2.0", "id": i, **r}) + "\n"
                        for i, r in enumerate(requests))
        proc = self.subprocess_run([str(T81_BIN), "mcp", "serve", "--root", str(self.root), *extra],
                              input=lines, capture_output=True, text=True, encoding="utf-8",
                              timeout=60)
        return [json.loads(line) for line in proc.stdout.splitlines()]

    def test_mcp_is_opt_in(self) -> None:
        call = {"method": "tools/call", "params": {
            "name": "t81.ternaryos_shell",
            "arguments": {"commands": ["whoami"], "session": "one", "compact": True}}}
        listed, denied = self.mcp([{"method": "tools/list"}, call])
        self.assertNotIn("t81.ternaryos_shell", {t["name"] for t in listed["result"]["tools"]})
        self.assertFalse(denied["result"]["structured"]["ok"])
        listed, allowed = self.mcp([{"method": "tools/list"}, call],
                                   "--ternaryos-policy", "policy.apl", "--ternaryos-agent", "bot")
        self.assertIn("t81.ternaryos_shell", {t["name"] for t in listed["result"]["tools"]})
        body = allowed["result"]["structured"]
        self.assertTrue(body["ok"], body)
        ternaryos_schema.validate(body)
        self.assertEqual(body["principal"]["id"], "bot")
        self.assertTrue((self.root / ".t81_ternaryos" / "one" / "session.json").is_file())
        peek = {"method": "tools/call", "params": {
            "name": "t81.ternaryos_shell",
            "arguments": {"commands": ["import .t81_ternaryos/one/session.json"],
                          "compact": True}}}
        (body,) = self.mcp([peek], "--ternaryos-policy", "policy.apl")
        self.assertEqual(body["result"]["structured"]["results"][0]["code"], "ERR_PATH_JAIL")

    def test_mcp_reserves_session_state(self) -> None:
        def call(tool: str, **arguments) -> dict:
            return {"method": "tools/call", "params": {"name": tool, "arguments": arguments}}

        state = ".t81_ternaryos/one/session.json"
        replies = self.mcp([
            call("t81.ternaryos_shell", commands=["whoami"], session="one", compact=True),
            call("t81.tx_begin", target_path=state, backup_dir="bak"),
            call("t81.tx_begin", target_paths=["main.t81", state], backup_dir="bak"),
            call("t81.tx_begin", target_path="policy.apl", backup_dir="bak"),
            call("t81.tx_begin", target_path="main.t81", backup_dir="ok"),
        ], "--ternaryos-policy", "policy.apl")
        bodies = [r["result"]["structured"] for r in replies]
        self.assertEqual([b["ok"] for b in bodies], [True, False, False, False, True], bodies)
        self.assertFalse((self.root / "bak").exists())

        for i in range(31):
            (self.root / ".t81_ternaryos" / f"s{i}").mkdir()
        full, again = self.mcp([
            call("t81.ternaryos_shell", commands=["whoami"], session="new", compact=True),
            call("t81.ternaryos_shell", commands=["whoami"], session="one", compact=True),
        ], "--ternaryos-policy", "policy.apl")
        self.assertEqual(full["result"]["structured"]["code"], "ERR_STORE_FULL")
        self.assertTrue(again["result"]["structured"]["ok"])

    def test_failure_reporting(self) -> None:
        (self.root / "bad.t81").write_text("fn main() -> i32 { return x; }\n", encoding="utf-8")
        res = self.shell("import bad.t81", "compile bad.t81")
        self.assertEqual(res["code"], "ERR_COMPILE")
        (diag,) = res["results"][1]["data"]["diagnostics"]
        self.assertEqual((diag["file"], diag["line"], diag["column"]), ("bad.t81", 1, 27))
        self.assertIn("'x'", diag["message"])
        self.assertEqual(self.shell("exit 3")["code"], "ERR_EXIT")
        self.assertNotIn("code", self.shell("uname"))

        res = ternaryos.enclave_run(self.root / "main.t81", self.apl, dry_run=True,
                                    cli_bin=T81_BIN)
        self.assertTrue(res["guest_supported"])
        src = self.root / "float.t81"
        src.write_text("fn main() -> i32 { let f: T81Float = 1.5; return 0; }\n",
                       encoding="utf-8")
        res = ternaryos.enclave_run(src, self.apl, dry_run=True, cli_bin=T81_BIN)
        self.assertFalse(res["guest_supported"])
        self.assertIn("LoadImm Float", res["guest_unsupported_reason"])

    def test_program_inputs(self) -> None:
        src = self.root / "add.t81"
        src.write_text("fn main(a: i32, b: bool, c: T81String) -> i32 {\n"
                       "  print(c);\n  print(b);\n  return a * 2;\n}\n", encoding="utf-8")
        session = ternaryos.Session("s", policy=self.apl, root=self.root, cli_bin=T81_BIN)
        res = session.run("import add.t81", "compile add.t81")
        params = res["results"][1]["data"]["object"]["params"]
        self.assertEqual([p["type"] for p in params], ["i32", "bool", "T81String"])
        res = session.run('run add.tisc -4 true "two words"')
        self.assertTrue(res["ok"], res)
        receipt = res["results"][0]["data"]["receipt"]
        body = receipt["body"]
        self.assertEqual(body["execution"]["register_2"], -8)
        self.assertEqual(body["execution"]["output"], ["two words", "true"])
        self.assertEqual([i["value"] for i in body["inputs"]], [-4, True, "two words"])
        self.assertNotEqual(body["bound_program_sha3_512"], body["program_sha3_512"])
        self.assertEqual(ternaryos_schema.receipt_digest(receipt), receipt["receipt_sha3_512"])
        for cmd in ("run add.tisc", "run add.tisc x true c", "run add.tisc 1 yes c",
                    "run add.tisc 1 true std.x", "run add.tisc 1 true c d"):
            self.assertEqual(session.run(cmd)["code"], "ERR_INPUT", cmd)

        denied = self.write_policy("d.apl", policy("deny-cmd:run add.tisc"))
        res = self.shell("import add.t81", "compile add.t81", "run add.tisc 1 true c",
                         policy=denied)
        self.assertEqual(res["code"], "ERR_POLICY_DENIED")
        res = self.shell("import add.t81", "compile add.t81", "service define s add.tisc",
                         "service start s 5 false c", principal="operator")
        self.assertEqual(res["results"][3]["data"]["execution"]["register_2"], 10)

        out = self.root / "add.img"
        res = ternaryos.store({"add": "add.tisc"}, out, session=session,
                              inputs={"add": [6, False, "hi"]}, cli_bin=T81_BIN)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["programs"][0]["expected"]["register_2"], 12)
        self.assertEqual(res["programs"][0]["inputs"][0]["value"], 6)
        res = ternaryos.store({"add": "add.tisc"}, out, session=session, policy=denied,
                              inputs={"add": [6, False, "hi"]}, cli_bin=T81_BIN)
        self.assertEqual(res["code"], "ERR_SESSION_POLICY")
        res = ternaryos.store({"add": "add.t81"}, out, session=session, cli_bin=T81_BIN)
        self.assertEqual(res["code"], "ERR_NOT_PROGRAM")
        res = ternaryos.guest(["run add 1 true a", "run add 2 true a"], programs={"add": src},
                              cli_bin=T81_BIN)
        self.assertEqual(res["code"], "ERR_INPUT")

        res = ternaryos.enclave_run(src, self.apl, inputs=[1, True, "x"], dry_run=True,
                                    cli_bin=T81_BIN)
        self.assertTrue(res["guest_supported"], res)

    def test_session_retention_and_limits(self) -> None:
        session = ternaryos.Session("s", policy=self.apl, root=self.root, cli_bin=T81_BIN)
        res = session.run("import main.t81", "compile main.t81", *["run main.tisc"] * 70,
                          *["session checkpoint"] * 18, "receipt", "ls /checkpoint")
        self.assertTrue(res["ok"], res.get("code"))
        receipts = res["results"][-2]["data"]["receipts"]
        self.assertEqual(len(receipts), 64)
        self.assertNotIn("receipt-3", {r["name"] for r in receipts})
        self.assertEqual(len(res["results"][-1]["data"]["objects"]), 16)
        self.assertEqual(len(list((session.directory / "internal").iterdir())), 80)
        self.assertTrue(session.run(f"receipt {receipts[0]['name']}")["ok"])
        self.assertEqual(session.run("put receipt-1 x")["code"], "ERR_NAME")

        (self.root / "loud.t81").write_text(
            "fn main() -> i32 {\n  var i: i32 = 0;\n  while (i < 1100) {\n    print(i);\n"
            "    i = i + 1;\n  }\n  return 0;\n}\n", encoding="utf-8")
        res = self.shell("import loud.t81", "compile loud.t81", "run loud.tisc")
        self.assertEqual(res["results"][2]["data"]["execution"]["status"], "OutputLimit")
        huge = self.write_policy("h.apl", policy(steps=50000000))
        res = self.shell("tier", policy=huge)
        self.assertEqual(res["results"][0]["data"]["instruction_budget"], 1000000)

    @unittest.skipIf(os.name == "nt", "uses flock")
    def test_session_lock(self) -> None:
        import fcntl

        session = self.root / "s"
        self.assertTrue(self.shell("uname", session=session)["ok"])
        with open(session / ".lock", "r+") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.assertEqual(self.shell("uname", session=session)["code"], "ERR_SESSION_BUSY")
        self.assertTrue(self.shell("uname", session=session)["ok"])
        (session / ".lock").unlink()
        (session / ".lock").mkdir()
        self.assertTrue(self.shell("uname", session=session)["ok"])

    @unittest.skipIf(os.name == "nt", "uses a POSIX stub")
    def test_guest_guards(self) -> None:
        cat = {c["name"]: c["guest"] for c in ternaryos.commands(cli_bin=T81_BIN)["commands"]}
        self.assertFalse(cat["compile"])
        self.assertEqual(ternaryos.guest(["compile main"], cli_bin=T81_BIN)["code"], "ERR_USAGE")

        base = self.root / "base.img"
        blob = bytearray(8 * 512)
        blob[:4] = b"CST1"
        blob[3 * 512:3 * 512 + 4] = b"T81X"
        base.write_bytes(blob)
        res = ternaryos.guest(["uname"], base_store=base, cli_bin=T81_BIN)
        self.assertEqual(res["code"], "ERR_STORE")

        fixed = self.write_policy("f.apl", policy("ternaryos-deny:elevate"))
        res = ternaryos.guest(["tier 2", "tier 3"], policy=fixed, cli_bin=T81_BIN)
        self.assertEqual(res["code"], "ERR_CAPABILITY")

        # An empty authenticated EDK2 variable store.
        vars_img = bytearray(b"\xff" * 8192)
        vars_img[0x28:0x2c] = b"_FVH"
        vars_img[0x30:0x32] = (72).to_bytes(2, "little")
        vars_img[72:100] = (bytes.fromhex("782cf3aa7b949a43a1802e144ec37792") +
                            (4096).to_bytes(4, "little") + b"\x5a\xfe" + bytes(6))
        fw_vars = self.root / "vars.fd"
        fw_vars.write_bytes(vars_img)
        digest = hashlib.sha3_512(fixed.read_bytes()).hexdigest()
        log = (f"[axion] programs: 1 policy={digest}\n"
               "[t8sg begin 0]\n  tier ok 2 budget=40000\n[t8sg end 0]\n"
               "[t8sg begin 1]\n  run ok main\n[t8sg end 1]\n[t8sg done]\n[axion] power off\n")
        (self.root / "guest.log").write_text(log, encoding="utf-8")
        stub = self.root / "qemu"
        stub.write_text(
            "#!/bin/sh\nfor a in \"$@\"; do case \"$a\" in if=pflash,format=raw,file=*) "
            f"cp \"${{a#*file=}}\" '{self.root / 'seen.fd'}';; esac; done\n"
            f"exec cat '{self.root / 'guest.log'}'\n", encoding="utf-8")
        stub.chmod(0o755)
        efi = self.root / "fake.efi"
        efi.write_bytes(b"MZ" + bytes(1022))
        res = ternaryos.guest(["tier 2", "run main"], programs={"main": self.root / "main.t81"},
                              policy=fixed, efi=efi, qemu=stub, firmware=fw_vars,
                              firmware_vars=fw_vars, cli_bin=T81_BIN)
        self.assertEqual(res["code"], "ERR_GUEST_FAILED", res)
        self.assertEqual([r["status"] for r in res["results"]], ["ok", "failed"])
        seen = (self.root / "seen.fd").read_bytes()
        self.assertEqual(seen[100:103], b"\xaa\x55\x3f")
        self.assertEqual(seen[160:178], "Timeout".encode("utf-16-le") + bytes(4))
        self.assertEqual(fw_vars.read_bytes(), bytes(vars_img))


if __name__ == "__main__":
    unittest.main()
