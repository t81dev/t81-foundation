#!/usr/bin/env python3
"""Fail-closed validator for SCG-08 Gate 2 Option A campaign evidence artifact."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")


def fail(msg: str) -> None:
    print(f"[SCG-08 GATE 2 VALIDATION ERROR] {msg}", file=sys.stderr)
    raise SystemExit(1)


def load_strict_json(path: Path) -> dict:
    def reject_const(val: str) -> None:
        raise ValueError(f"non-finite JSON constant {val}")

    def parse_finite(val: str) -> float:
        f = float(val)
        if not math.isfinite(f):
            raise ValueError(f"non-finite float {val}")
        return f

    def reject_dupes(pairs: list[tuple[str, object]]) -> dict:
        out: dict[str, object] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key '{k}'")
            out[k] = v
        return out

    raw = path.read_text(encoding="utf-8")
    obj = json.loads(
        raw,
        parse_constant=reject_const,
        parse_float=parse_finite,
        object_pairs_hook=reject_dupes,
    )
    if not isinstance(obj, dict):
        fail("top-level artifact must be a JSON object")
    return obj


def expected_w_ops(c: dict) -> int:
    return (
        int(c["op_alu_add_sub"])
        + 3 * int(c["op_alu_mul"])
        + int(c["op_table_lookup"])
        + int(c["op_branch_cond"])
        + int(c["op_norm_pass"])
    )


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    artifact_path = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else repo_root
        / "experiments"
        / "scg08_arithmetic_work"
        / "gate2_option_a"
        / "gate2_option_a_campaign_record.json"
    )
    if not artifact_path.is_file():
        fail(f"missing artifact: {artifact_path}")

    data = load_strict_json(artifact_path)
    if data.get("schema_id") != "t81.scg08.gate2-option-a.v1":
        fail(f"unexpected schema_id: {data.get('schema_id')}")
    if data.get("experiment_id") != "EXP-SCG08-01":
        fail(f"unexpected experiment_id: {data.get('experiment_id')}")
    if not ISO_RE.fullmatch(str(data.get("timestamp_utc", ""))):
        fail("invalid timestamp_utc")

    gc = data.get("git_context", {})
    for k in ("baseline_sha", "authorization_sha", "evaluated_implementation_sha"):
        if not SHA_RE.fullmatch(str(gc.get(k, ""))):
            fail(f"invalid {k}: {gc.get(k)}")

    tb = data.get("trial_budget", {})
    if tb.get("budget_enforced_fail_closed") is not True:
        fail("budget_enforced_fail_closed must be true")
    if int(tb.get("actual_cumulative_trials_executed", 0)) != 5142:
        fail("expected 5142 cumulative trials (2 Tier 1 streams + 1285*4 Tier 2 kernel calls)")
    if int(tb.get("actual_cumulative_trials_executed", 0)) > int(
        tb.get("max_cumulative_trials_ceiling", 0)
    ):
        fail("actual trials exceeded campaign ceiling")
    if int(tb.get("tier1_steps_per_stream", 0)) != 10_000_000:
        fail("Option A requires 10,000,000 contiguous steps per stream")

    t1 = data.get("tier1_markov", {})
    tern = t1.get("ternary", {})
    bin_arm = t1.get("binary", {})
    if int(tern.get("total_digits", 0)) != 10_000_000 or int(bin_arm.get("total_digits", 0)) != 10_000_000:
        fail("Tier 1 ternary and binary total_digits must both equal 10,000,000")

    t1_ok = (
        0.217 <= float(tern["f_gen_given_0"]) <= 0.227
        and 0.161 <= float(tern["f_trans"]) <= 0.172
        and 0.245 <= float(tern["f_occ"]) <= 0.255
        and 0.328 <= float(tern["f_cont_given_act"]) <= 0.338
        and 1.450 <= float(tern["mean_run_length"]) <= 1.550
    )
    disp = data.get("scientific_dispositions", {})
    expected_t1_disp = "SUPPORTED" if t1_ok else "NOT_SUPPORTED"
    if disp.get("tier1_markov_carry_hypothesis_H02_A") != expected_t1_disp:
        fail("Tier 1 disposition does not match preregistered interval evaluation")

    bands = data.get("tier2_work", {}).get("evaluated_bands", [])
    if [b.get("bit_width") for b in bands] != [64, 128, 256, 512, 1024]:
        fail("Tier 2 must cover exact bit widths [64, 128, 256, 512, 1024]")

    all_gt_2x = True
    for b in bands:
        if int(b.get("pairs_evaluated", 0)) != 257:
            fail(f"band {b.get('bit_width')} must evaluate 257 pairs")
        for c_key, w_key in (
            ("counters_add_ternary", "w_ops_add_ternary"),
            ("counters_mul_ternary", "w_ops_mul_ternary"),
            ("counters_add_binary", "w_ops_add_binary"),
            ("counters_mul_binary", "w_ops_mul_binary"),
        ):
            if expected_w_ops(b[c_key]) != int(b[w_key]):
                fail(f"band {b.get('bit_width')} {w_key} mismatch with W_ops formula")
        if (
            float(b["w_ops_per_bit_ratio_add_ternary_over_binary"]) <= 2.0
            or float(b["w_ops_per_bit_ratio_mul_ternary_over_binary"]) <= 2.0
        ):
            all_gt_2x = False

    if all_gt_2x and (
        disp.get("tier2_software_limb_work_hypothesis_H02")
        != "FALSIFIED_BY_PREREGISTERED_2X_STOPPING_RULE"
    ):
        fail("Tier 2 exceeded 2.0x across all bands without recording FALSIFIED disposition")

    ov = data.get("oracle_verification", {})
    if ov.get("all_dimensions_passed") is not True or int(ov.get("total_pairs_verified", 0)) != 1285:
        fail("Oracle verification did not pass all 1285 pairs across all 5 dimensions")

    print(
        f"[SCG-08 GATE 2 VALIDATION PASSED] {artifact_path.name} verified "
        f"(Tier 1={disp.get('tier1_markov_carry_hypothesis_H02_A')}, "
        f"Tier 2={disp.get('tier2_software_limb_work_hypothesis_H02')})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
