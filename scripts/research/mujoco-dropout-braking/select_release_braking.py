"""Rank complete, audited development cohorts before opening the release holdout."""

import argparse
import hashlib
import json
from pathlib import Path

from run_release_braking import inputs
from select_handoff_braking import evaluate_policy
from select_recovery import cohorts, load_audit
from select_sustained import p95


ORDER = [
    "passes_core_and_low_ratio_recovery",
    "passes_original_core",
    "passes_low_ratio_recovery",
    "passes_original_criterion_count_desc",
    "nominal_pre_recovery_speed_p95_asc",
    "low_ratio_peak_speed_p95_asc",
    "low_ratio_goal_error_p95_asc",
    "policy_id_asc",
]
LOW_PLANTS = ("mass-up", "force-down")
PEAK = "recovery200msPeakSpeedMps"
ERROR = "recovery200msGoalErrorM"


def compare_pressure(rows, reference_rows, budget):
    seeds = {row["seed"] for row in rows}
    if not rows or len(reference_rows) != len(rows) or {row["seed"] for row in reference_rows} != seeds:
        raise ValueError("Recovery comparisons require matched low-ratio seeds")
    candidate_peak = p95(rows, PEAK)
    parent_peak = p95(reference_rows, PEAK)
    candidate_error = p95(rows, ERROR)
    parent_error = p95(reference_rows, ERROR)
    if any(metric["n"] != len(rows) for metric in (candidate_peak, parent_peak, candidate_error, parent_error)):
        raise ValueError("The complete 200 ms window is required")
    peak_delta = candidate_peak["m"] - parent_peak["m"]
    error_delta = candidate_error["m"] - parent_error["m"]
    return {
        "n": len(rows), PEAK: candidate_peak["m"], ERROR: candidate_error["m"],
        "referencePeakMps": parent_peak["m"], "referenceErrorM": parent_error["m"],
        "peakDeltaMps": peak_delta, "errorDeltaM": error_delta,
        "passes": (peak_delta < 0 if budget["require_lower_peak_speed_p95"] else peak_delta <= 0)
                  and error_delta <= budget["max_extra_goal_error_p95_m"],
    }


def evaluate(groups, protocol, policy, development):
    cfg = protocol["policies"][policy]
    core_policy = policy
    if development and cfg.get("ramp_s", 0):
        stem, _, _ = policy.rpartition("-r")
        parent = protocol["selection"]["parent_policy"]
        core_policy = parent if stem == "k6" else f"{stem}-r0"
        parameters = protocol["policies"][core_policy]
        if any(cfg[key] != parameters.get(key, 16 if key == "boost_gain" else 0)
               for key in ("guarded", "hold_kd", "handoff", "window", "calibration", "boost_gain", "impulse_weight")):
            raise ValueError(f"Compound policy {policy} and braking arm {core_policy} do not match")
        if any(row["estimatedActuationRatio"] < protocol["ratio_gate"]
               for row in groups["nominal", core_policy, "burst"]):
            raise ValueError("A pressure recovery ramp would also change a nominal run in the development cohort")
    original = {**protocol, "plant_cases": {
        plant: protocol["plant_cases"][plant] for plant in protocol["selection"]["primary_plants"]
    }}
    core = evaluate_policy(groups, original, core_policy, core_policy)
    pressure_budget = protocol["pressure_recovery"]
    low_ratio = {
        plant: compare_pressure(groups[plant, policy, "burst"],
                                groups[plant, pressure_budget["reference_policy"], "burst"], pressure_budget)
        for plant in (LOW_PLANTS[:1] if development else LOW_PLANTS)
    }
    original_criterion_count = sum(metric["passes"] for metric in core["recovery"]["metrics"].values())
    original_criterion_count += sum(metric["improves"] for metric in core["forceJump"]["metrics"].values())
    original_criterion_count += core["permanent"]["meetsAllTargets"] + core["passingPressureGroups"]
    return {"policy": policy, "core": core, "coreBrakingArm": core_policy, "pressureRecovery": low_ratio,
            "originalCriterionCount": original_criterion_count,
            "passesCore": core["meetsAllTargets"],
            "passesPressureRecovery": all(data["passes"] for data in low_ratio.values()),
            "passesComplete": core["meetsAllTargets"] and all(data["passes"] for data in low_ratio.values())}


def rank(score):
    core = score["core"]
    low = score["pressureRecovery"][LOW_PLANTS[0]]
    return (not score["passesComplete"], not score["passesCore"], not score["passesPressureRecovery"],
            -score["originalCriterionCount"], core["recovery"]["metrics"]["recoveryBeforeSpeedMps"]["p95"],
            low[PEAK], low[ERROR], score["policy"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix-audit", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    _, _, _, protocol, raw, _ = inputs()
    protocol_hash = hashlib.sha256(raw).hexdigest()
    if protocol["selection"]["order"] != ORDER:
        raise ValueError("Ranking criteria differ from the frozen study")
    cases, matrix_hash = load_audit(args.matrix_audit, "matrix", protocol, protocol_hash)
    groups = cohorts(cases)
    ranking = sorted((evaluate(groups, protocol, policy, True)
                      for policy in protocol["selection"]["candidate_policies"]), key=rank)
    finalist = ranking[0]
    selected = {
        "version": 1, "protocolSha256": protocol_hash, "matrixAuditSha256": matrix_hash,
        "candidate": finalist["policy"], "candidateParameters": protocol["policies"][finalist["policy"]],
        "candidateScore": finalist, "previous": evaluate(groups, protocol, protocol["selection"]["parent_policy"], True),
        "ranking": ranking,
    }
    with args.out.open("x", encoding="utf-8") as output:
        output.write(json.dumps(selected, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"candidate": selected["candidate"], "passedDevelopment": finalist["passesComplete"]}))


if __name__ == "__main__":
    main()
