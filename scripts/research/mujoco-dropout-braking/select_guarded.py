"""Freeze a position-force rule before opening the new holdout."""

import argparse
import hashlib
import itertools
import json
from pathlib import Path

from select_sustained import rank, summarize


HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix-audit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    protocol_bytes = (HERE / "guarded_protocol.json").read_bytes()
    protocol_sha = hashlib.sha256(protocol_bytes).hexdigest()
    protocol = json.loads(protocol_bytes)
    criteria = protocol["selection"]
    audit_bytes = args.matrix_audit.read_bytes()
    audit = json.loads(audit_bytes)
    if audit["phase"] != criteria["phase"] or audit["protocolSha256"] != protocol_sha:
        raise ValueError("Selection needs the audited matrix for the matching guarded protocol")
    cases = audit["cases"]
    expected = set(itertools.product(protocol["policies"], protocol["noise_std_mps"],
                                     protocol["development_seeds"]))
    actual = {(row["policy"], row["noise"], row["seed"]) for row in cases}
    if len(cases) != len(expected) or actual != expected or any(row["dropout"] != criteria["dropout"] for row in cases):
        raise ValueError("The guarded matrix must contain every frozen development case exactly once")

    scores = []
    for policy in protocol["policies"]:
        rows = [row for row in cases if row["policy"] == policy and row["noise"] == criteria["noise"]]
        focus = next(row for row in rows if row["seed"] == criteria["focus_seed"])
        scores.append({
            "policy": policy,
            "focusPass": focus["jointOutcome"] == "passed",
            "focus": {key: focus[key] for key in (
                "seed", "jointOutcome", "confirmedAfterTriggerS", "stopDistanceM", "post2sTravelM",
                "firstReexceedAfterConfirmS", "reexceededHoldSpeedAfterConfirmation",
            )},
            **summarize(rows, protocol["evaluation"]),
        })

    ranking = sorted((row for row in scores if row["policy"] in protocol["candidate_policies"]),
                     key=lambda row: (not row["focusPass"], *rank(row)))
    finalist = ranking[0]
    selection = {
        "version": 1,
        "protocolSha256": protocol_sha,
        "matrixAuditSha256": hashlib.sha256(audit_bytes).hexdigest(),
        "candidate": finalist["policy"],
        "candidateParameters": protocol["policies"][finalist["policy"]],
        "metDevelopmentTargets": finalist["focusPass"] and finalist["meetsAllTargets"],
        "ranking": ranking,
        "developmentResults": scores,
    }
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(selection, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"candidate": selection["candidate"],
                      "metDevelopmentTargets": selection["metDevelopmentTargets"]}))


if __name__ == "__main__":
    main()
