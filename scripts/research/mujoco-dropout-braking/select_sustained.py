"""Freeze one candidate using only the independently audited development matrix."""

import argparse
import hashlib
import itertools
import json
import math
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent


def p95(cases, key):
    values = sorted(case[key] for case in cases if case[key] is not None)
    return {"n": len(values), "m": values[math.ceil(0.95 * len(values)) - 1] if values else None}


def distances_within_budget(summary, evaluation):
    maxima = (
        (summary["stopDistanceP95"], evaluation["stop_distance_p95_m"]),
        (summary["postTravelP95"], evaluation["post_travel_p95_m"]),
    )
    return all(metric["n"] == summary["n"] and metric["m"] <= limit for metric, limit in maxima)


def summarize(cases, evaluation):
    result = {
        "n": len(cases),
        "jointPasses": sum(case["jointOutcome"] == "passed" for case in cases),
        "onTimeConfirmations": sum(
            case["confirmedAfterTriggerS"] is not None
            and case["confirmedAfterTriggerS"] <= evaluation["confirmation_deadline_s"]
            for case in cases
        ),
        "jointOutcomes": dict(sorted(Counter(case["jointOutcome"] for case in cases).items())),
        "stopDistanceP95": p95(cases, "stopDistanceM"),
        "postTravelP95": p95(cases, "post2sTravelM"),
    }
    result["meetsAllTargets"] = (result["n"] > 0 and result["jointPasses"] == result["n"]
                                 and distances_within_budget(result, evaluation))
    return result


def rank(summary):
    return (
        not summary["meetsAllTargets"],
        -summary["jointPasses"],
        -summary["onTimeConfirmations"],
        summary["postTravelP95"]["m"] if summary["postTravelP95"]["n"] else math.inf,
        summary["stopDistanceP95"]["m"] if summary["stopDistanceP95"]["n"] else math.inf,
        summary["policy"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix-audit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    protocol_bytes = (HERE / "sustained_protocol.json").read_bytes()
    protocol_sha = hashlib.sha256(protocol_bytes).hexdigest()
    protocol = json.loads(protocol_bytes)
    audit_bytes = args.matrix_audit.read_bytes()
    audit = json.loads(audit_bytes)
    criteria = protocol["selection"]
    if audit["phase"] != criteria["phase"] or audit["protocolSha256"] != protocol_sha:
        raise ValueError("Only the current audited development matrix can select a policy")
    cases = audit["cases"]
    groups = [(case["policy"], case["noise"], case["seed"]) for case in cases]
    expected = set(itertools.product(protocol["policies"], protocol["noise_std_mps"],
                                     protocol["development_seeds"]))
    if len(groups) != len(expected) or set(groups) != expected or any(
        case["dropout"] != criteria["dropout"] or case["arm"] != "control" for case in cases
    ):
        raise ValueError("The audited development matrix is missing cases or contains other trials")

    scores = [{"policy": policy, **summarize(
        [case for case in cases if case["policy"] == policy and case["noise"] == criteria["noise"]],
        protocol["evaluation"],
    )} for policy in protocol["policies"]]
    baseline = next(score for score in scores if score["policy"] == protocol["baseline_policy"])
    ranking = sorted((score for score in scores if score is not baseline), key=rank)
    finalist = ranking[0]
    selection = {
        "version": 1,
        "protocolSha256": protocol_sha,
        "matrixAuditSha256": hashlib.sha256(audit_bytes).hexdigest(),
        "candidate": finalist["policy"],
        "candidateParameters": protocol["policies"][finalist["policy"]],
        "metDevelopmentTargets": finalist["meetsAllTargets"],
        "baseline": baseline,
        "ranking": ranking,
    }
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(selection, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"candidate": selection["candidate"],
                      "metDevelopmentTargets": selection["metDevelopmentTargets"]}))


if __name__ == "__main__":
    main()
