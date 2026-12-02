"""Run and independently audit the frozen stopping-distance comparisons."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import run_handoff_braking as handoff
from audit import read_trace, require
from audit_handoff_braking import COLUMNS, audit_case
from audit_robustness import sha256


HERE = Path(__file__).resolve().parent
PROTOCOL_NAMES = {"fixed": "distance_protocol.json", "ratio": "ratio_distance_protocol.json"}
PHASES = ("matrix", "holdout")
REPLAY_SOURCES = (*handoff.SOURCE_NAMES, "distance_braking.py", "audit_handoff_braking.py",
                  "audit_recovery.py", "audit.py", "audit_guarded.py", "audit_staged.py",
                  "audit_sustained.py", "audit_robustness.py")


def inputs(study="fixed"):
    baseline, staged, guarded, parent, _, hashes = handoff.load_protocol()
    fixed = (HERE / PROTOCOL_NAMES["fixed"]).read_bytes()
    name = PROTOCOL_NAMES[study]
    raw = fixed if study == "fixed" else (HERE / name).read_bytes()
    raw_protocol = json.loads(raw)
    if study == "ratio":
        require(raw_protocol["parent_distance_protocol_sha256"] == sha256(fixed)
                and raw_protocol["ratio_gate"] == (1 + parent["plant_cases"]["force-down"]["eta"]) / 2,
                "The ratio-conditioned study changed its source or crossover")
        raw_protocol["seed_sets"] = json.loads(fixed)["seed_sets"]
        hashes[PROTOCOL_NAMES["fixed"]] = sha256(fixed)
    old = json.loads((HERE / "recovery_protocol.json").read_bytes())
    old_holdout = set(parent["seed_sets"]["holdout"]) | set(old["seed_sets"]["holdout"])
    holdout = raw_protocol["seed_sets"]["holdout"]
    require(raw_protocol["version"] == 1 and raw_protocol["parent_handoff_protocol_sha256"] ==
            hashes[handoff.PROTOCOL_NAME] and tuple(raw_protocol["phase_table"]) == PHASES
            and raw_protocol["parent_policy"] == "reset-blend-damping" and holdout == list(range(6200, 6260))
            and not set(holdout) & (set(raw_protocol["seed_sets"]["dev"]) | old_holdout),
            "Protocol revision, comparison baseline, or seed separation is invalid")
    variants = raw_protocol["braking_variants"]
    candidates = set(raw_protocol["selection"]["candidate_policies"])
    adaptive = set(raw_protocol.get("adaptive_policies", ()))
    require((not adaptive and set(variants) == candidates if study == "fixed" else
             adaptive == candidates and set(variants) == candidates | {"brake16"}
             and all(variants[policy]["enter_speed_mps"] == staged["stage"]["enter_speed_mps"] for policy in adaptive))
            and not set(variants) & set(parent["policies"])
            and all(set(settings) == {"brake_gain", "enter_speed_mps"}
                    and 10 <= settings["brake_gain"] <= 16 and .06 <= settings["enter_speed_mps"] <= .08
                    for settings in variants.values()), "Unexpected braking variant")
    prototype = parent["policies"][raw_protocol["parent_policy"]]
    protocol = {**parent, **raw_protocol, "policies": {**parent["policies"], **dict.fromkeys(variants, prototype)}}
    return baseline, staged, guarded, protocol, raw, {**hashes, name: sha256(raw)}


def stage_settings(staged, protocol, case, ratio=None):
    variant = protocol["braking_variants"].get(case["policy"])
    if variant is None or (case["policy"] in protocol.get("adaptive_policies", ())
                           and (ratio is None or ratio >= protocol["ratio_gate"])):
        return staged
    brake = {**staged["policies"]["impulse-hold"], "brake_gain": variant["brake_gain"]}
    return {**staged, "policies": {**staged["policies"], "impulse-hold": brake},
            "stage": {**staged["stage"], "enter_speed_mps": variant["enter_speed_mps"]}}


def source_hashes(study):
    sources = REPLAY_SOURCES if study == "fixed" else (*REPLAY_SOURCES, "ratio_braking_episode.py")
    return {name: sha256((HERE / name).read_bytes()) for name in sources}


def run(args):
    baseline, staged, guarded, protocol, raw, protocol_hashes = inputs(args.study)
    name = PROTOCOL_NAMES[args.study]
    companion = args.repo.resolve()
    control, upstream = handoff.recovery.baseline.load_upstream(companion)
    handoff.recovery.baseline.validate_protocol(baseline, companion)
    cases, selection = handoff.recovery.phase_cases(args, protocol, protocol_hashes[name])
    output = args.out
    output.mkdir(parents=True, exist_ok=False)
    (output / name).write_bytes(raw)
    fingerprints = {name: sha256(raw)}
    if selection is not None:
        (output / "selection.json").write_bytes(selection)
        fingerprints["selection.json"] = sha256(selection)
    steps = 0
    adaptive_policies = protocol.get("adaptive_policies", ())
    if adaptive_policies:
        from ratio_braking_episode import episode as adaptive_episode
    for case in cases:
        path = output / case["file"]
        episode = adaptive_episode if case["policy"] in adaptive_policies else handoff.episode
        settings = stage_settings(staged, protocol, case)
        steps += episode(baseline, companion, control, settings, guarded, protocol, case, path)
        fingerprints[path.name] = sha256(path.read_bytes())
    manifest = {
        "phase": args.phase, "study": args.study,
        "protocol_files_sha256": protocol_hashes,
        "source_files_sha256": source_hashes(args.study),
        "upstream_commit": baseline["upstream_commit"],
        "upstream_files_sha256_lf": upstream,
        "physical_steps": steps,
        "trials": cases,
        "files_sha256": fingerprints,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{args.phase}: {len(cases)} trials, {steps} physical steps")


def verify(output, study):
    baseline, staged, guarded, protocol, raw, protocol_hashes = inputs(study)
    protocol_name = PROTOCOL_NAMES[study]
    protocol_hash = protocol_hashes[protocol_name]
    sources = source_hashes(study)
    manifest = json.loads((output / "manifest.json").read_bytes())
    require(manifest["study"] == study and manifest["protocol_files_sha256"] == protocol_hashes
            and manifest["source_files_sha256"] == sources
            and manifest["upstream_commit"] == baseline["upstream_commit"]
            and (output / protocol_name).read_bytes() == raw, "Input fingerprint mismatch")
    phase = manifest["phase"]
    require(phase in PHASES, "Unexpected trial phase")
    snapshot = output / "selection.json" if phase == "holdout" else None
    cases, selection = handoff.recovery.phase_cases(SimpleNamespace(phase=phase, selection=snapshot),
                                                    protocol, protocol_hash)
    metadata = {protocol_name: protocol_hash}
    if selection is not None:
        metadata["selection.json"] = sha256(selection)
    filenames = {*metadata, *(case["file"] for case in cases)}
    files = manifest["files_sha256"]
    require(manifest["trials"] == cases and set(files) == filenames
            and {path.name for path in output.iterdir()} == filenames | {"manifest.json"}
            and all(files[name] == digest for name, digest in metadata.items())
            and manifest["physical_steps"] == len(cases) * round(baseline["duration"] / baseline["timestep"]),
            "Unexpected manifest contents")

    audited = []
    max_residual = 0.0
    for case in cases:
        name = case["file"]
        try:
            rows, csv_hash = read_trace(output / name, COLUMNS, files[name])
            ratio = None
            if case["policy"] in protocol.get("adaptive_policies", ()):
                ratio = next((row["observer_ratio"] for row in rows if row["control_tick"] and row["stale"]), None)
            settings = stage_settings(staged, protocol, case, ratio)
            residual, metrics = audit_case(rows, baseline, settings, guarded, protocol, case)
        except (KeyError, ValueError) as error:
            raise ValueError(f"{name}: {error}") from error
        gain = settings["policies"]["impulse-hold"]["brake_gain"] if metrics["firstStaleControlS"] is not None else None
        audited.append({**case, "csvSha256": csv_hash, "appliedBrakingGain": gain, **metrics})
        max_residual = max(max_residual, residual)
    return {"phase": phase, "protocolSha256": protocol_hash, "sourceFilesSha256": sources,
            "maxForceBalanceResidualN": max_residual, "cases": audited}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("run")
    runner.add_argument("--phase", choices=PHASES, required=True)
    runner.add_argument("--study", choices=PROTOCOL_NAMES, default="fixed")
    runner.add_argument("--repo", type=Path, required=True)
    runner.add_argument("--out", type=Path, required=True)
    runner.add_argument("--selection", type=Path)
    auditor = commands.add_parser("verify")
    auditor.add_argument("--study", choices=PROTOCOL_NAMES, default="fixed")
    auditor.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "run":
        run(args)
    else:
        print(json.dumps(verify(args.run, args.study), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
