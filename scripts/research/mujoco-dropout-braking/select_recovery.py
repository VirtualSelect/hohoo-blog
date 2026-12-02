"""Freeze one recovery candidate from the preregistered development phases."""

import argparse
import hashlib
import itertools
import json
from collections import defaultdict
from pathlib import Path

from select_sustained import p95, summarize


HERE = Path(__file__).resolve().parent
RECOVERY_LIMITS = {
    "recoveryBeforeSpeedMps": ("original", None),
    "pathBeforeResumeM": ("guarded", "max_extra_path_p95_m"),
    "recovery200msPeakSpeedMps": ("guarded", "max_extra_peak_speed_p95_mps"),
    "recovery200msGoalErrorM": ("guarded", "max_extra_goal_error_p95_m"),
}


def load_audit(path, phase, protocol, protocol_hash):
    raw = path.read_bytes()
    audit = json.loads(raw)
    if audit["phase"] != phase or audit["protocolSha256"] != protocol_hash:
        raise ValueError(f"Audit does not match the frozen {phase} phase")
    keys = [(row["plant"], row["policy"], row["dropout"], row["noise"], row["seed"])
            for row in audit["cases"]]
    expected = {
        key
        for entry in protocol["phase_table"][phase]
        for key in itertools.product(entry["plants"], entry["policies"], entry["dropouts"],
                                     [entry["noise"]], protocol["seed_sets"][entry["seeds"]])
    }
    if len(keys) != len(expected) or set(keys) != expected:
        raise ValueError(f"Incomplete or unexpected {phase} cohort")
    return audit["cases"], hashlib.sha256(raw).hexdigest()


def cohorts(cases):
    result = defaultdict(list)
    for case in cases:
        result[case["plant"], case["policy"], case["dropout"]].append(case)
    return result


def recovery_score(rows, original_rows, guarded_rows, recovery):
    seeds = {row["seed"] for row in rows}
    if not rows or any({row["seed"] for row in reference} != seeds or len(reference) != len(rows)
                       for reference in (original_rows, guarded_rows)):
        raise ValueError("Recovery comparisons require the same seed cohort")
    references = {"original": original_rows, "guarded": guarded_rows}
    scores = {}
    for metric, (reference, budget) in RECOVERY_LIMITS.items():
        paired = p95(rows, metric)
        baseline = p95(references[reference], metric)
        if paired["n"] != len(rows) or baseline["n"] != len(rows):
            raise ValueError(f"Missing recovery metric: {metric}")
        allowed = recovery[budget] if budget else 0.0
        delta = paired["m"] - baseline["m"]
        scores[metric] = {"p95": paired["m"], "reference": reference, "referenceP95": baseline["m"],
                          "delta": delta, "maxDelta": allowed, "passes": delta <= allowed}
    return {"n": len(rows), "metrics": scores, "passes": all(score["passes"] for score in scores.values())}


def nominal_score(groups, protocol, policy):
    criteria = protocol["selection"]
    stopping = summarize(groups["nominal", policy, "permanent"], protocol["evaluation"])
    recovery = recovery_score(groups["nominal", policy, "burst"],
                              groups["nominal", criteria["original_baseline"], "burst"],
                              groups["nominal", criteria["guarded_baseline"], "burst"], protocol["recovery"])
    return {"policy": policy, "permanent": stopping, "recovery": recovery,
            "meetsAllTargets": stopping["meetsAllTargets"] and recovery["passes"]}


def rank(score):
    metrics = score["recovery"]["metrics"]
    return (not score["meetsAllTargets"], metrics["recoveryBeforeSpeedMps"]["p95"],
            metrics["recovery200msGoalErrorM"]["p95"], score["policy"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix-audit", type=Path, required=True)
    parser.add_argument("--pressure-audit", type=Path, required=True)
    parser.add_argument("--window-audit", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    protocol_raw = (HERE / "recovery_protocol.json").read_bytes()
    protocol_hash = hashlib.sha256(protocol_raw).hexdigest()
    protocol = json.loads(protocol_raw)
    matrix, matrix_hash = load_audit(args.matrix_audit, "matrix", protocol, protocol_hash)
    pressure, pressure_hash = load_audit(args.pressure_audit, "pressure", protocol, protocol_hash)
    pressure_failures = [
        {"plant": plant, "policy": policy}
        for (plant, policy, _), cases in cohorts(pressure).items()
        if plant != "matched-ratio" and not summarize(cases, protocol["evaluation"])["meetsAllTargets"]
    ]
    if bool(pressure_failures) != bool(args.window_audit):
        raise ValueError("Mismatched-plant pressure failures determine whether to run the 40-sample comparison")
    window, window_hash = (load_audit(args.window_audit, "window", protocol, protocol_hash)
                           if args.window_audit else ([], None))
    groups = cohorts([*matrix, *window])
    criteria = protocol["selection"]
    scores = [nominal_score(groups, protocol, policy)
              for policy in criteria["candidate_policies"] if ("nominal", policy, "permanent") in groups]
    ranking = sorted(scores, key=rank)
    selected = ranking[0]
    selection = {
        "version": 1,
        "protocolSha256": protocol_hash,
        "matrixAuditSha256": matrix_hash,
        "pressureAuditSha256": pressure_hash,
        "windowAuditSha256": window_hash,
        "pressureFailures": pressure_failures,
        "candidate": selected["policy"],
        "candidateParameters": protocol["policies"][selected["policy"]],
        "metDevelopmentTargets": selected["meetsAllTargets"],
        "baselines": [nominal_score(groups, protocol, criteria[key])
                      for key in ("original_baseline", "guarded_baseline")],
        "ranking": ranking,
    }
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(selection, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: selection[key] for key in ("candidate", "metDevelopmentTargets")}))


if __name__ == "__main__":
    main()
