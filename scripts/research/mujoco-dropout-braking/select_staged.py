"""Freeze a staged braking policy from audited development runs before holdout."""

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
    protocol_bytes = (HERE / "staged_protocol.json").read_bytes()
    fingerprint = hashlib.sha256(protocol_bytes).hexdigest()
    protocol = json.loads(protocol_bytes)
    criteria = protocol["selection"]
    audit_bytes = args.matrix_audit.read_bytes()
    audit = json.loads(audit_bytes)
    if audit["phase"] != criteria["phase"] or audit["protocolSha256"] != fingerprint:
        raise ValueError("Selection requires the audited development matrix for this protocol")

    cases = audit["cases"]
    actual = {(row["policy"], row["noise"], row["seed"]) for row in cases}
    expected = set(itertools.product(protocol["policies"], protocol["noise_std_mps"],
                                     protocol["development_seeds"]))
    if len(cases) != len(expected) or actual != expected or any(
        row["dropout"] != criteria["dropout"] for row in cases
    ):
        raise ValueError("The audited matrix does not match the frozen cases")

    scores = [{"policy": name, **summarize(
        [row for row in cases if row["policy"] == name and row["noise"] == criteria["noise"]],
        protocol["evaluation"],
    )} for name in protocol["policies"]]
    ranking = sorted((row for row in scores if row["policy"] in protocol["candidate_policies"]), key=rank)
    selected = ranking[0]["policy"]
    config = protocol["policies"][selected]
    selection = {
        "version": 1,
        "protocolSha256": fingerprint,
        "matrixAuditSha256": hashlib.sha256(audit_bytes).hexdigest(),
        "candidate": selected,
        "candidateParameters": config,
        "coastPolicy": protocol["coast_by_observer"][config["observer"]],
        "metDevelopmentTargets": ranking[0]["meetsAllTargets"],
        "ranking": ranking,
        "developmentResults": scores,
    }
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(selection, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: selection[key] for key in ("candidate", "coastPolicy", "metDevelopmentTargets")}))


if __name__ == "__main__":
    main()
