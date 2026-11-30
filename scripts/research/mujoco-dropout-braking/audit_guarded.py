"""Independently check guarded low-speed control and true stopping metrics."""

import argparse
import itertools
import json
import math
import random
import re
from pathlib import Path

from audit import HERE, read_trace, require, stable
from audit_robustness import LOCAL_SAMPLE, POSITIVE_POWER_W, clip, near_vector, sha256, vector
from audit_staged import (
    ANCHOR_COLUMNS,
    COLUMNS as STAGED_COLUMNS,
    FILTER_COLUMNS,
    FORCE_COLUMNS,
    OBSERVATION_COLUMNS,
    VELOCITY_COLUMNS,
    check_physics,
    compensated_velocity,
    low_speed_metrics,
    readout,
)
from audit_sustained import ENERGY_TOLERANCE_J, loss_bounds, read_snapshot


PROTOCOL_NAME = "guarded_protocol.json"
POSITION_COLUMNS = ("position_force_x_n", "position_force_y_n")
GUARD_COLUMNS = (*POSITION_COLUMNS, "position_cap_scale", "position_taper_scale", "guarded_speed_mps")
SENSOR_COLUMNS = (*OBSERVATION_COLUMNS, *GUARD_COLUMNS)
COLUMNS = (*STAGED_COLUMNS, *GUARD_COLUMNS)
SCALE_TOLERANCE = 1e-12


def physical_readout(rows, baseline, protocol, dropout):
    residual = check_physics(rows, baseline, dropout)
    start, stop = loss_bounds(rows)
    evaluation = protocol["evaluation"]
    stopping = readout(rows, baseline, dropout, evaluation, start, stop)
    return residual, {**stopping, **low_speed_metrics(rows, baseline, evaluation, stopping, start, stop)}


def guard_position(estimate, relative, stage, taper, policy, sigma, samples):
    damping = tuple(-stage["low_velocity_gain"] * value for value in estimate)
    position = tuple(-stage["hold_position_gain"] * value for value in relative)
    force_cap = policy["cap_n"] if policy["cap_n"] is not None else math.inf
    if policy["damping_ratio"] is not None:
        force_cap = min(force_cap, policy["damping_ratio"] * math.hypot(*damping))
    untreated_norm = math.hypot(*position)
    cap_scale = min(1.0, force_cap / untreated_norm) if untreated_norm else 1.0
    guarded_speed = math.hypot(*estimate)
    if policy["taper"] == "margin":
        guarded_speed += taper["margin_multiplier"] * sigma / math.sqrt(samples)
    taper_scale = 1.0
    if policy["taper"] != "none":
        fraction = (taper["stop_mps"] - guarded_speed) / (taper["stop_mps"] - taper["start_mps"])
        taper_scale = max(0.0, min(1.0, fraction))
    position = tuple(value * cap_scale * taper_scale for value in position)
    limit = stage["low_force_limit_n"]
    effort = tuple(clip(velocity + spring, limit) for velocity, spring in zip(damping, position))
    return effort, (*position, cap_scale, taper_scale, guarded_speed)


def check_guarded_controller(rows, baseline, staged, protocol, case):
    """Recompute state with stepwise historical commands, leaving the current force out of the observer."""
    stage = staged["stage"]
    policy = protocol["policies"][case["policy"]]
    brake_gain = staged["policies"][protocol["baseline_policy"]]["brake_gain"]
    dt, period, limit = (baseline[key] for key in ("timestep", "control_period", "force_limit"))
    sigma = protocol["noise_std_mps"][case["noise"]]
    rng = random.Random(protocol["local_noise_seed_offset"] + case["seed"])
    impulse_scale = dt / stage["model_mass_kg"]
    impulse = (0.0, 0.0)
    samples = []
    guard_records = {}
    enter = leave = 0
    relative = previous_estimate = None
    for index, row in enumerate(rows):
        if index:
            impulse = tuple(before + force * impulse_scale
                            for before, force in zip(impulse, vector(rows[index - 1], FORCE_COLUMNS)))
        if not row["control_tick"]:
            require(all(row[column] is None for column in SENSOR_COLUMNS), f"Row {index}: local fields between control updates")
            continue

        prior_velocity = vector(rows[index - 1], VELOCITY_COLUMNS) if index else (0.0, 0.0)
        sample = tuple(speed + sigma * rng.gauss(0, 1) for speed in prior_velocity)
        require(row["local_sent_delay_ms"] == 0
                and near_vector(vector(row, LOCAL_SAMPLE), (index * dt, *sample)), f"Row {index}: wrong local sample")
        samples.append((sample, impulse))
        estimate = compensated_velocity(samples, impulse)
        require(near_vector(vector(row, FILTER_COLUMNS), estimate), f"Row {index}: wrong compensated velocity")
        estimate_speed = math.hypot(*estimate)

        if not row["stale"]:
            enter = leave = 0
            relative = None
            code = 0
        elif relative is None:
            enter = enter + 1 if estimate_speed <= stage["enter_speed_mps"] else 0
            if enter == stage["enter_ticks"]:
                enter = leave = 0
                relative = (0.0, 0.0)
            code = 1 if relative is None else 4
        else:
            leave = leave + 1 if estimate_speed >= stage["exit_speed_mps"] else 0
            if leave == stage["exit_ticks"]:
                enter = leave = 0
                relative = None
            else:
                relative = tuple(distance + 0.5 * period * (older + newer)
                                 for distance, older, newer in zip(relative, previous_estimate, estimate))
            code = 1 if relative is None else 4

        require(row["stage"] == code and row["local_used"] == int(code != 0), f"Row {index}: wrong staged state")
        anchor = vector(row, ANCHOR_COLUMNS)
        require(anchor == (None, None) if relative is None else near_vector(anchor, relative),
                f"Row {index}: wrong relative anchor displacement")
        if code == 4:
            effort, expected = guard_position(estimate, relative, stage, protocol["taper"], policy, sigma, len(samples))
            require(near_vector(vector(row, GUARD_COLUMNS), expected), f"Row {index}: wrong position cap or taper")
            guard_records[index] = (estimate, expected)
        else:
            require(all(row[key] is None for key in GUARD_COLUMNS), f"Row {index}: guard fields outside low-speed hold")
            effort = tuple(clip(-brake_gain * speed, limit) for speed in estimate)
        if code:
            require(near_vector(vector(row, FORCE_COLUMNS), effort), f"Row {index}: wrong guarded controller force")
        previous_estimate = estimate
    return guard_records


def guard_activity(rows, baseline, stage, guard_records):
    cap_ticks = taper_ticks = guarded_ticks = hold_ticks = taper_zero_ticks = 0
    guarded_peak_speed = None
    stage_code = 0
    dt = baseline["timestep"]
    names = ("position", "velocity", "clipping", "applied")
    signed = {name: [] for name in names}
    positive = {name: [] for name in names}
    positive_power_controls = {name: 0 for name in names}
    max_work_error = 0.0
    for index, row in enumerate(rows):
        control = bool(row["control_tick"])
        if control:
            stage_code = row["stage"]
            if stage_code == 4:
                hold_ticks += 1
                estimate, expected = guard_records[index]
                px, py, cap_scale, taper_scale, speed = expected
                capped = cap_scale < 1 - SCALE_TOLERANCE
                tapered = taper_scale < 1 - SCALE_TOLERANCE
                cap_ticks += capped
                taper_ticks += tapered
                guarded_ticks += capped or tapered
                taper_zero_ticks += taper_scale <= SCALE_TOLERANCE
                guarded_peak_speed = speed if guarded_peak_speed is None else max(speed, guarded_peak_speed)
                position = (px, py)
                damping = tuple(-stage["low_velocity_gain"] * value for value in estimate)
                applied = vector(row, FORCE_COLUMNS)
                residual = tuple(force - spring - velocity
                                 for force, spring, velocity in zip(applied, position, damping))
                decomposition = dict(zip(names, (position, damping, residual, applied)))
        if stage_code != 4:
            continue

        before = vector(rows[index - 1], VELOCITY_COLUMNS) if index else (0.0, 0.0)
        after = vector(row, VELOCITY_COLUMNS)
        midpoint = tuple((earlier + later) * 0.5 for earlier, later in zip(before, after))
        for name, component in decomposition.items():
            # On this force-only plant the within-step mean velocity gives the exact constant-force work.
            work = dt * math.fsum(force * velocity for force, velocity in zip(component, midpoint))
            signed[name].append(work)
            if work > ENERGY_TOLERANCE_J:
                positive[name].append(work)
            if control:
                power = math.fsum(force * velocity for force, velocity in zip(component, before))
                positive_power_controls[name] += power > POSITIVE_POWER_W
        energy_change = baseline["mass"] * 0.5 * math.fsum(
            (later - earlier) * (later + earlier) for earlier, later in zip(before, after)
        )
        max_work_error = max(max_work_error, abs(signed["applied"][-1] - energy_change))
    require(max_work_error < ENERGY_TOLERANCE_J, "Applied work did not match the change in kinetic energy")
    return {
        "guardHoldControlTicks": hold_ticks,
        "positionCapControlTicks": cap_ticks,
        "positionTaperControlTicks": taper_ticks,
        "positionGuardedControlTicks": guarded_ticks,
        "positionTaperZeroControlTicks": taper_zero_ticks,
        "peakGuardedSpeedMps": stable(guarded_peak_speed),
        "holdWork": {
            name: {"positiveSteps": len(positive[name]), "positiveWorkJ": math.fsum(positive[name]),
                   "signedWorkJ": math.fsum(signed[name]), "positivePowerControlTicks": positive_power_controls[name]}
            for name in names
        },
        "maxHoldWorkBalanceResidualJ": max_work_error,
    }


def audit_case(rows, baseline, staged, protocol, case):
    residual, stats = physical_readout(rows, baseline, protocol, case["dropout"])
    records = check_guarded_controller(rows, baseline, staged, protocol, case)
    return residual, {**stats, **guard_activity(rows, baseline, staged["stage"], records)}


def load_run(output):
    baseline_raw = (HERE / "protocol.json").read_bytes()
    staged_raw = (HERE / "staged_protocol.json").read_bytes()
    protocol_raw = (HERE / PROTOCOL_NAME).read_bytes()
    baseline, staged, protocol = (json.loads(raw) for raw in (baseline_raw, staged_raw, protocol_raw))
    base_hash, stage_hash, protocol_hash = (sha256(raw) for raw in (baseline_raw, staged_raw, protocol_raw))
    manifest = json.loads((output / "manifest.json").read_bytes())
    require(protocol["baseline_protocol_sha256"] == base_hash == staged["baseline_protocol_sha256"]
            and protocol["staged_protocol_sha256"] == stage_hash
            and protocol["evaluation"] == staged["evaluation"], "Guarded and staged protocol inputs disagree")
    require((output / PROTOCOL_NAME).read_bytes() == protocol_raw
            and manifest["files_sha256"].get(PROTOCOL_NAME) == protocol_hash, "Guarded protocol snapshot mismatch")
    require(manifest["version"] == protocol["version"] == 1
            and manifest["protocol_sha256"] == protocol_hash
            and manifest["baseline_protocol_sha256"] == base_hash
            and manifest["staged_protocol_sha256"] == stage_hash
            and manifest["runner_sha256"] == sha256((HERE / "run_guarded.py").read_bytes())
            and manifest["upstream_commit"] == baseline["upstream_commit"], "Incorrect guarded run provenance")
    require(protocol["development_seeds"] == [*staged["development_seeds"], 2017]
            and protocol["holdout_seeds"] == list(range(3000, 3060))
            and protocol["local_noise_seed_offset"] == staged["local_noise_seed_offset"], "Seed sets disagree")
    require(staged["policies"][protocol["baseline_policy"]] == {"observer": "impulse", "mode": "hold", "brake_gain": 10}
            and protocol["policies"][protocol["baseline_policy"]] == {"cap_n": None, "damping_ratio": None, "taper": "none"},
            "Guarded baseline differs from the staged hold policy")
    return baseline, staged, protocol, manifest


def expected_cases(output, baseline, protocol, manifest):
    phase = manifest["phase"]
    snapshots = {PROTOCOL_NAME}
    files = manifest["files_sha256"]
    if phase == "matrix":
        combinations = itertools.product(("permanent",), protocol["noise_std_mps"],
                                         protocol["policies"], protocol["development_seeds"])
    elif phase == "holdout":
        snapshots.add("selection.json")
        selection = read_snapshot(output, files, "selection.json")
        candidate = selection["candidate"]
        require(selection["protocolSha256"] == manifest["protocol_sha256"]
                and re.fullmatch(r"[0-9a-f]{64}", selection["matrixAuditSha256"])
                and candidate in protocol["candidate_policies"], "Invalid frozen candidate or matrix provenance")
        if "candidateParameters" in selection:
            require(selection["candidateParameters"] == protocol["policies"][candidate], "Candidate parameters disagree")
        combinations = itertools.product(protocol["holdout_dropouts"], (protocol["holdout_noise"],),
                                         (protocol["baseline_policy"], candidate), protocol["holdout_seeds"])
    else:
        raise ValueError(f"Unknown guarded phase: {phase}")
    expected = {}
    for dropout, noise, policy, seed in combinations:
        filename = f"{dropout}__{noise}__{policy}__{seed}.csv.gz"
        expected[filename] = {"file": filename, "dropout": dropout, "noise": noise, "policy": policy, "seed": seed}
    trials = manifest["trials"]
    require(len(trials) == len(expected) and {case["file"]: case for case in trials} == expected,
            "Manifest trials do not match the frozen phase")
    require(set(files) == set(expected) | snapshots, "Manifest contains missing or extra files")
    require(manifest["physical_steps"] == len(expected) * round(baseline["duration"] / baseline["timestep"]),
            "Wrong manifest physical-step count")
    return expected.values()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="directory containing the recorded phase")
    args = parser.parse_args()
    baseline, staged, protocol, manifest = load_run(args.run)
    cases = []
    max_residual = 0.0
    for case in expected_cases(args.run, baseline, protocol, manifest):
        filename = case["file"]
        try:
            rows, fingerprint = read_trace(args.run / filename, COLUMNS, manifest["files_sha256"][filename])
            residual, metrics = audit_case(rows, baseline, staged, protocol, case)
        except (ValueError, KeyError) as error:
            raise ValueError(f"{filename}: {error}") from error
        max_residual = max(max_residual, residual)
        cases.append({**case, "csvSha256": fingerprint, **metrics})
    print(json.dumps({
        "phase": manifest["phase"],
        "protocolSha256": manifest["protocol_sha256"],
        "baselineProtocolSha256": manifest["baseline_protocol_sha256"],
        "stagedProtocolSha256": manifest["staged_protocol_sha256"],
        "runnerSha256": manifest["runner_sha256"],
        "maxForceBalanceResidualN": max_residual,
        "energyToleranceJ": ENERGY_TOLERANCE_J,
        "scaleTolerance": SCALE_TOLERANCE,
        "cases": cases,
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
