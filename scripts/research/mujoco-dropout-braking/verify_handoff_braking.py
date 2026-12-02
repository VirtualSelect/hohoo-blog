"""Verify a complete handoff experiment phase from its raw trajectories."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import run_handoff_braking as runner
from audit import read_trace, require
from audit_handoff_braking import COLUMNS, audit_case
from audit_robustness import sha256


def verify(output):
    baseline, staged, guarded, protocol, raw, hashes = runner.load_protocol()
    protocol_hash = hashes[runner.PROTOCOL_NAME]
    manifest = json.loads((output / "manifest.json").read_bytes())
    require(manifest["protocol_files_sha256"] == hashes and manifest["protocol_sha256"] == protocol_hash
            and (output / runner.PROTOCOL_NAME).read_bytes() == raw, "Protocol snapshot mismatch")
    sources = {name: sha256((runner.HERE / name).read_bytes()) for name in runner.SOURCE_NAMES}
    require(manifest["source_files_sha256"] == sources and manifest["upstream_commit"] == baseline["upstream_commit"],
            "Source revision mismatch")
    phase = manifest["phase"]
    require(phase in runner.PHASES, "Unexpected trial phase")
    snapshot = (output / "selection.json") if phase == "holdout" else None
    cases, selection = runner.recovery.phase_cases(SimpleNamespace(phase=phase, selection=snapshot),
                                                   protocol, protocol_hash)
    files = manifest["files_sha256"]
    metadata = {runner.PROTOCOL_NAME: protocol_hash}
    if selection is not None:
        metadata["selection.json"] = sha256(selection)
    expected_names = {*metadata, *(case["file"] for case in cases)}
    require(manifest["physical_steps"] == len(cases) * round(baseline["duration"] / baseline["timestep"])
            and manifest["trials"] == cases and set(files) == expected_names
            and {path.name for path in output.iterdir()} == expected_names | {"manifest.json"}
            and all(files[name] == fingerprint for name, fingerprint in metadata.items()),
            "Incomplete manifest, trials, or snapshot")
    audited = []
    max_residual = 0.0
    for case in cases:
        name = case["file"]
        try:
            rows, raw_hash = read_trace(output / name, COLUMNS, files[name])
            residual, metrics = audit_case(rows, baseline, staged, guarded, protocol, case)
        except (ValueError, KeyError) as error:
            raise ValueError(f"{name}: {error}") from error
        audited.append({**case, "csvSha256": raw_hash, **metrics})
        max_residual = max(max_residual, residual)
    return {"phase": phase, "protocolSha256": protocol_hash, "sourceFilesSha256": sources,
            "maxForceBalanceResidualN": max_residual, "cases": audited}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.run), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
