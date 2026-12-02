"""Freeze one handoff and braking policy from the audited development cohorts."""

import argparse
import hashlib
import json
from pathlib import Path

from select_recovery import cohorts, load_audit, recovery_score
from select_sustained import p95, summarize


HERE = Path(__file__).resolve().parent
FORCE_JUMP_METRICS = ("recoveryForceJumpN", "recovery3StepMaxForceJumpN")
ORDER = [
    "passes_nominal_permanent_and_short",
    "lowers_both_first_and_max_three_step_force_jump_p95",
    "passing_pressure_groups_desc",
    "min_pressure_joint_passes_desc",
    "total_pressure_joint_passes_desc",
    "max_three_step_force_jump_p95_asc",
    "post_recovery_goal_error_p95_asc",
    "policy_id_asc",
]


def force_jump_score(rows, reference_rows):
    if not rows or len(rows) != len(reference_rows) or (
        {row["seed"] for row in rows} != {row["seed"] for row in reference_rows}
    ):
        raise ValueError("Force jump comparisons require the same seed cohort")

    scores = {}
    for metric in FORCE_JUMP_METRICS:
        candidate = p95(rows, metric)
        reference = p95(reference_rows, metric)
        if candidate["n"] != len(rows) or reference["n"] != len(rows):
            raise ValueError(f"Missing force jump metric: {metric}")
        delta = candidate["m"] - reference["m"]
        scores[metric] = {"p95": candidate["m"], "referenceP95": reference["m"],
                          "delta": delta, "improves": delta < 0}
    return {"n": len(rows), "metrics": scores, "improvesBoth": all(row["improves"] for row in scores.values())}


def evaluate_policy(groups, protocol, policy, permanent_policy):
    selection = protocol["selection"]
    reference = protocol["handoff"]["improvement_reference"]
    burst = groups["nominal", policy, "burst"]
    recovery = recovery_score(burst, groups["nominal", selection["original_baseline"], "burst"],
                              groups["nominal", selection["guarded_baseline"], "burst"], protocol["recovery"])
    force_jump = force_jump_score(burst, groups["nominal", reference, "burst"])
    force_jump["referencePolicy"] = reference
    permanent = summarize(groups["nominal", permanent_policy, "permanent"], protocol["evaluation"])
    pressure = {
        plant: summarize(groups[plant, permanent_policy, "permanent"], protocol["evaluation"])
        for plant in protocol["plant_cases"] if plant != "nominal"
    }
    if any(score["n"] != len(burst) for score in (permanent, *pressure.values())):
        raise ValueError("Permanent and recovery comparisons must contain every seed")
    passing_pressure = sum(score["meetsAllTargets"] for score in pressure.values())
    meets_nominal = permanent["meetsAllTargets"] and recovery["passes"]
    return {
        "policy": policy,
        "permanentPolicy": permanent_policy,
        "permanent": permanent,
        "recovery": recovery,
        "forceJump": force_jump,
        "pressure": pressure,
        "passingPressureGroups": passing_pressure,
        "minPressureJointPasses": min(score["jointPasses"] for score in pressure.values()),
        "totalPressureJointPasses": sum(score["jointPasses"] for score in pressure.values()),
        "meetsNominalTargets": meets_nominal,
        "meetsAllTargets": meets_nominal and force_jump["improvesBoth"] and passing_pressure == len(pressure),
    }


def rank(score):
    return (
        not score["meetsNominalTargets"],
        not score["forceJump"]["improvesBoth"],
        -score["passingPressureGroups"],
        -score["minPressureJointPasses"],
        -score["totalPressureJointPasses"],
        score["forceJump"]["metrics"]["recovery3StepMaxForceJumpN"]["p95"],
        score["recovery"]["metrics"]["recovery200msGoalErrorM"]["p95"],
        score["policy"],
    )


def pressure_equivalent(protocol, policy):
    family, separator, blend = policy.rpartition("-blend-")
    settings = protocol["policies"][policy]
    permanent_policy = f"{family}-local"
    if (not separator or settings["handoff"] != f"blend-{blend}"
            or protocol["policies"].get(permanent_policy) != {**settings, "handoff": "local"}
            or settings["calibration"] == "oracle"):
        raise ValueError(f"No policy-equivalent permanent loss arm for {policy}")
    return permanent_policy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handoff-audit", type=Path, required=True)
    parser.add_argument("--pressure-audit", type=Path, required=True)
    parser.add_argument("--joint-audit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    protocol_raw = (HERE / "handoff_protocol.json").read_bytes()
    protocol_hash = hashlib.sha256(protocol_raw).hexdigest()
    protocol = json.loads(protocol_raw)
    if protocol["selection"]["order"] != ORDER:
        raise ValueError("Selection order does not match the frozen protocol")
    handoff, handoff_hash = load_audit(args.handoff_audit, "handoff", protocol, protocol_hash)
    pressure, pressure_hash = load_audit(args.pressure_audit, "pressure", protocol, protocol_hash)
    joint, joint_hash = load_audit(args.joint_audit, "joint", protocol, protocol_hash)
    groups = cohorts([*handoff, *pressure, *joint])
    ranking = sorted((evaluate_policy(groups, protocol, policy, pressure_equivalent(protocol, policy))
                      for policy in protocol["selection"]["candidate_policies"]), key=rank)
    selected = ranking[0]
    selection = {
        "version": 1,
        "protocolSha256": protocol_hash,
        "matrixAuditSha256": handoff_hash,
        "handoffAuditSha256": handoff_hash,
        "pressureAuditSha256": pressure_hash,
        "jointAuditSha256": joint_hash,
        "candidate": selected["policy"],
        "candidateParameters": protocol["policies"][selected["policy"]],
        "candidateScore": selected,
        "metDevelopmentTargets": selected["meetsAllTargets"],
        "ranking": ranking,
    }
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(selection, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: selection[key] for key in ("candidate", "metDevelopmentTargets")}))


if __name__ == "__main__":
    main()
