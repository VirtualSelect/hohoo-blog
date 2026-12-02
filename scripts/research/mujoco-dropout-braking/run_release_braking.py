"""Run and independently audit the frozen braking-release comparisons."""

import argparse
import json
import platform
from pathlib import Path
from types import SimpleNamespace

import distance_braking as distance
import ratio_braking_episode as ratio_episode
import release_braking_episode as release_episode
import run_handoff_braking as handoff
from audit import read_trace, require
from audit_robustness import sha256


HERE = Path(__file__).resolve().parent
PROTOCOL_NAME = "release_braking_protocol.json"
PHASES = ("matrix", "holdout")
GATED_PARENT = "low-ratio-brake16"
HANDOFF_PARENTS = frozenset({"impulse-hold", "old-guard", "base-local", "reset-blend-damping"})
POLICY_FIELDS = {
    "guarded", "hold_kd", "handoff", "window", "calibration",
    "boost_gain", "ramp_s", "ramp_fraction", "impulse_weight",
}


def inputs():
    baseline, staged, guarded, parent, _, hashes = distance.inputs("ratio")
    raw = (HERE / PROTOCOL_NAME).read_bytes()
    local = json.loads(raw)
    parent_name = distance.PROTOCOL_NAMES["ratio"]
    require(local["version"] == 1 and local["parent_ratio_protocol_sha256"] == hashes[parent_name]
            and tuple(local["phase_table"]) == PHASES, "Unexpected release protocol revision or phases")

    seeds = local["seed_sets"]
    prior_seeds = {seed for group in parent["seed_sets"].values() for seed in group}
    require(seeds["holdout"] == list(range(7300, 7360))
            and seeds["sensitivity"] == list(range(7400, 7412))
            and not (set(seeds["holdout"]) | set(seeds["sensitivity"])) & (set(seeds["dev"]) | prior_seeds),
            "The holdout and sensitivity sets must use fresh seeds")
    new_plants = local["new_plant_cases"]
    new_policies = local["new_policies"]
    require(not set(new_plants) & set(parent["plant_cases"])
            and not set(new_policies) & set(parent["policies"])
            and all(set(settings) == POLICY_FIELDS for settings in new_policies.values())
            and set(local["selection"]["candidate_policies"]) <= set(new_policies),
            "Release models and policies must add distinct and complete settings")

    allowed_policies = {GATED_PARENT, *HANDOFF_PARENTS, *new_policies}
    require(all(set(row["policies"]) <= allowed_policies | {"@candidate"}
                for rows in local["phase_table"].values() for row in rows),
            "Release protocol references an unavailable policy")
    protocol = {
        **parent, **local,
        "plant_cases": {**parent["plant_cases"], **new_plants},
        "policies": {**parent["policies"], **new_policies},
    }
    return baseline, staged, guarded, protocol, raw, {**hashes, PROTOCOL_NAME: sha256(raw)}


def source_hashes():
    release = ("run_release_braking.py", "release_braking_episode.py", "audit_release_braking.py")
    return {**distance.source_hashes("ratio"), **{name: sha256((HERE / name).read_bytes()) for name in release}}


def runner_for(policy, protocol):
    if policy in protocol["new_policies"]:
        return release_episode.episode
    if policy == GATED_PARENT:
        return ratio_episode.episode
    if policy in HANDOFF_PARENTS:
        return handoff.episode
    raise ValueError(f"Unexpected release policy: {policy}")


def run(args):
    baseline, staged, guarded, protocol, raw, hashes = inputs()
    companion = args.repo.resolve()
    control, upstream = handoff.recovery.baseline.load_upstream(companion)
    handoff.recovery.baseline.validate_protocol(baseline, companion)
    cases, selection = handoff.recovery.phase_cases(args, protocol, hashes[PROTOCOL_NAME])
    output = args.out
    output.mkdir(parents=True, exist_ok=False)
    (output / PROTOCOL_NAME).write_bytes(raw)
    files = {PROTOCOL_NAME: hashes[PROTOCOL_NAME]}
    if selection is not None:
        (output / "selection.json").write_bytes(selection)
        files["selection.json"] = sha256(selection)
    steps = 0
    for case in cases:
        path = output / case["file"]
        episode = runner_for(case["policy"], protocol)
        steps += episode(baseline, companion, control, staged, guarded, protocol, case, path)
        files[path.name] = sha256(path.read_bytes())
    manifest = {
        "version": protocol["version"], "phase": args.phase, "study": "release",
        "protocol_files_sha256": hashes,
        "source_files_sha256": source_hashes(),
        "upstream_commit": baseline["upstream_commit"],
        "upstream_files_sha256_lf": upstream,
        "physical_steps": steps, "trials": cases, "files_sha256": files,
        "environment": {
            "python": platform.python_version(), "mujoco": handoff.mujoco.__version__,
            "numpy": handoff.np.__version__, "platform": platform.platform(),
        },
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{args.phase}: {len(cases)} trials, {steps} physical steps")


def verify(output):
    from audit_release_braking import audit_case

    baseline, staged, guarded, protocol, raw, hashes = inputs()
    sources = source_hashes()
    protocol_hash = hashes[PROTOCOL_NAME]
    manifest = json.loads((output / "manifest.json").read_bytes())
    require(manifest["study"] == "release" and manifest["protocol_files_sha256"] == hashes
            and manifest["source_files_sha256"] == sources
            and manifest["upstream_commit"] == baseline["upstream_commit"]
            and (output / PROTOCOL_NAME).read_bytes() == raw, "Input fingerprint mismatch")
    phase = manifest["phase"]
    require(phase in PHASES, "Unexpected trial phase")
    snapshot = output / "selection.json" if phase == "holdout" else None
    cases, selection = handoff.recovery.phase_cases(SimpleNamespace(phase=phase, selection=snapshot),
                                                    protocol, protocol_hash)
    metadata = {PROTOCOL_NAME: protocol_hash}
    if selection is not None:
        metadata["selection.json"] = sha256(selection)
    filenames = {*metadata, *(case["file"] for case in cases)}
    files = manifest["files_sha256"]
    require(manifest["trials"] == cases and set(files) == filenames
            and {path.name for path in output.iterdir()} == filenames | {"manifest.json"}
            and all(files[name] == digest for name, digest in metadata.items())
            and manifest["physical_steps"] == len(cases) * round(baseline["duration"] / baseline["timestep"]),
            "Unexpected manifest contents")

    parent_gain = protocol["braking_variants"][GATED_PARENT]["brake_gain"]
    policies = {**protocol["policies"], GATED_PARENT: {**protocol["policies"][GATED_PARENT], "boost_gain": parent_gain}}
    audit_protocol = {**protocol, "policies": policies}
    audited = []
    max_residual = 0.0
    for case in cases:
        name = case["file"]
        try:
            rows, csv_hash = read_trace(output / name, handoff.COLUMNS, files[name])
            residual, metrics = audit_case(rows, baseline, staged, guarded, audit_protocol, case)
        except (KeyError, ValueError) as error:
            raise ValueError(f"{name}: {error}") from error
        audited.append({**case, "csvSha256": csv_hash, **metrics})
        max_residual = max(max_residual, residual)
    return {"phase": phase, "protocolSha256": protocol_hash, "sourceFilesSha256": sources,
            "maxForceBalanceResidualN": max_residual, "cases": audited}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("run")
    runner.add_argument("--phase", choices=PHASES, required=True)
    runner.add_argument("--repo", type=Path, required=True)
    runner.add_argument("--out", type=Path, required=True)
    runner.add_argument("--selection", type=Path)
    auditor = commands.add_parser("verify")
    auditor.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "run":
        run(args)
    else:
        print(json.dumps(verify(args.run), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
