"""Freeze a stopping-distance candidate from the audited development matrix."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from distance_braking import PROTOCOL_NAMES, inputs
from select_handoff_braking import evaluate_policy
from select_recovery import cohorts, load_audit


ORDER = [
    "meets_all_targets",
    "meets_nominal_targets",
    "passing_pressure_groups_desc",
    "min_pressure_joint_passes_desc",
    "total_pressure_joint_passes_desc",
    "worst_pressure_stop_distance_p95_asc",
    "max_three_step_force_jump_p95_asc",
    "policy_id_asc",
]


def rank(score):
    return (
        not score["meetsAllTargets"],
        not score["meetsNominalTargets"],
        -score["passingPressureGroups"],
        -score["minPressureJointPasses"],
        -score["totalPressureJointPasses"],
        score["worstPressureStopDistanceP95M"]
        if score["worstPressureStopDistanceP95M"] is not None else math.inf,
        score["forceJump"]["metrics"]["recovery3StepMaxForceJumpN"]["p95"],
        score["policy"],
    )


def score_policy(groups, protocol, policy):
    score = evaluate_policy(groups, protocol, policy, policy)
    distances = [group["stopDistanceP95"] for group in score["pressure"].values()]
    if all(distance["n"] == score["permanent"]["n"] for distance in distances):
        score["worstPressureStopDistanceP95M"] = max(distance["m"] for distance in distances)
    else:
        score["worstPressureStopDistanceP95M"] = None
    return score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", choices=PROTOCOL_NAMES, default="fixed")
    parser.add_argument("--matrix-audit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    _, _, _, protocol, raw, _ = inputs(args.study)
    protocol_hash = hashlib.sha256(raw).hexdigest()
    criteria = protocol["selection"]
    if criteria["order"] != ORDER:
        raise ValueError("Selection order does not match the frozen protocol")
    candidates = criteria["candidate_policies"]
    baselines = {criteria["original_baseline"], criteria["guarded_baseline"],
                 protocol["handoff"]["improvement_reference"], protocol["parent_policy"]}
    if not candidates or len(set(candidates)) != len(candidates) or baselines.intersection(candidates):
        raise ValueError("The protocol must name distinct distance candidates")
    cases, matrix_hash = load_audit(args.matrix_audit, "matrix", protocol, protocol_hash)
    groups = cohorts(cases)
    ranking = sorted((score_policy(groups, protocol, policy) for policy in candidates), key=rank)
    selected = ranking[0]
    selection = {
        "version": 1,
        "protocolSha256": protocol_hash,
        "matrixAuditSha256": matrix_hash,
        "candidate": selected["policy"],
        "candidateParameters": protocol["policies"][selected["policy"]],
        "candidateBrakingParameters": protocol["braking_variants"][selected["policy"]],
        "candidateScore": selected,
        "metDevelopmentTargets": selected["meetsAllTargets"],
        "baseline": score_policy(groups, protocol, protocol["parent_policy"]),
        "ranking": ranking,
    }
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(selection, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: selection[key] for key in ("candidate", "metDevelopmentTargets")}))


if __name__ == "__main__":
    main()
