"""Independent audit of staged braking and low-speed hold traces."""

import argparse
import itertools
import json
import math
import random
import re
from pathlib import Path

from audit import HERE, check_dynamics, read_trace, require, stable
from audit_robustness import (
    BASE_COLUMNS,
    LOCAL_COLUMNS,
    LOCAL_SAMPLE,
    UPSTREAM_POSITION,
    UPSTREAM_VELOCITY,
    check_upstream,
    clip,
    near_vector,
    sha256,
    vector,
)
from audit_sustained import (
    COLUMNS as SUSTAINED_COLUMNS,
    ENERGY_TOLERANCE_J,
    FILTER_COLUMNS,
    loss_bounds,
    physical_metrics,
    read_snapshot,
    stopping_metrics,
)


PROTOCOL_NAME = "staged_protocol.json"
ANCHOR_COLUMNS = ("hold_x_m", "hold_y_m")
OBSERVATION_COLUMNS = (*LOCAL_COLUMNS, *FILTER_COLUMNS, "stage", *ANCHOR_COLUMNS)
COLUMNS = (*SUSTAINED_COLUMNS, "stage", *ANCHOR_COLUMNS)
FORCE_COLUMNS = ("fx", "fy")
VELOCITY_COLUMNS = ("vx", "vy")
LOW_STAGES = {"staged": 2, "coast": 3, "hold": 4}


def check_physics(rows, baseline, dropout):
    required = (*BASE_COLUMNS, *UPSTREAM_POSITION, *UPSTREAM_VELOCITY)
    require(all(row[key] is not None for row in rows for key in required), "Missing physical or upstream state")
    physics_rows = [{**row, **dict.fromkeys(LOCAL_SAMPLE)} for row in rows]
    residual = check_dynamics(physics_rows, baseline, dropout, "hold", baseline["fresh_limit"])
    check_upstream(rows, baseline)
    return residual


def readout(rows, baseline, dropout, evaluation, start, stop):
    stopping = stopping_metrics(rows, baseline, dropout, start, stop, baseline["hold_duration_s"], evaluation)
    physical = physical_metrics(rows, baseline, start, stop)
    recovered = stop is not None and stop < len(rows)
    return {
        **stopping,
        **physical,
        "hold060": stopping_metrics(rows, baseline, dropout, start, stop, evaluation["alternative_hold_s"], evaluation),
        "recoveryBeforeSpeedMps": stopping["endOfLossSpeedMps"] if recovered else None,
        "pathBeforeResumeM": physical["lossPathM"] if recovered else None,
        "resumeForceN": [stable(rows[stop][key]) for key in ("fx", "fy")] if recovered else None,
    }


def compensated_velocity(samples, impulse):
    """Project each noisy sample to now using integrals of previous applied commands."""
    return tuple(math.fsum(measured[axis] + (impulse[axis] - at_capture[axis])
                           for measured, at_capture in samples) / len(samples)
                 for axis in range(2))


def check_local_controller(rows, baseline, protocol, case):
    """Rebuild observer and controller state using the recorded physical command stream."""
    policy = protocol["policies"][case["policy"]]
    stage_rule = protocol["stage"]
    mode = policy["mode"]
    dt = baseline["timestep"]
    period = baseline["control_period"]
    full_limit = baseline["force_limit"]
    low_limit = stage_rule["low_force_limit_n"]
    alpha = -math.expm1(-period / stage_rule["ema_tau_s"])
    sigma = protocol["noise_std_mps"][case["noise"]]
    rng = random.Random(protocol["local_noise_seed_offset"] + case["seed"])
    samples = []
    impulse = (0.0, 0.0)
    impulse_scale = dt / stage_rule["model_mass_kg"]
    estimate = None
    stage = enter_ticks = exit_ticks = 0
    relative = None
    for index, row in enumerate(rows):
        if index:
            # The force on row i-1 drove the previous physical step and has now taken effect.
            impulse = tuple(total + force * impulse_scale
                            for total, force in zip(impulse, vector(rows[index - 1], FORCE_COLUMNS)))
        if not row["control_tick"]:
            require(all(row[key] is None for key in OBSERVATION_COLUMNS), f"Row {index}: local fields between control updates")
            continue

        time = index * dt
        physical_before = vector(rows[index - 1], VELOCITY_COLUMNS) if index else (0.0, 0.0)
        measured = tuple(speed + sigma * rng.gauss(0, 1) for speed in physical_before)
        require(row["local_sent_delay_ms"] == 0 and near_vector(vector(row, LOCAL_SAMPLE), (time, *measured)),
                f"Row {index}: incorrect local velocity measurement")
        previous_estimate = estimate
        if policy["observer"] == "impulse":
            samples.append((measured, impulse))
            estimate = compensated_velocity(samples, impulse)
        elif estimate is None:
            estimate = measured
        else:
            estimate = tuple(value + alpha * (observation - value) for value, observation in zip(estimate, measured))
        require(near_vector(vector(row, FILTER_COLUMNS), estimate), f"Row {index}: incorrect local observer estimate")

        estimate_speed = math.hypot(*estimate)
        if not row["stale"]:
            stage = enter_ticks = exit_ticks = 0
            relative = None
        elif mode == "constant":
            stage = 1
        elif stage < 2:
            enter_ticks = enter_ticks + 1 if estimate_speed <= stage_rule["enter_speed_mps"] else 0
            if enter_ticks >= stage_rule["enter_ticks"]:
                stage = LOW_STAGES[mode]
                enter_ticks = exit_ticks = 0
                relative = (0.0, 0.0)
            else:
                stage = 1
        else:
            exit_ticks = exit_ticks + 1 if estimate_speed >= stage_rule["exit_speed_mps"] else 0
            if exit_ticks >= stage_rule["exit_ticks"]:
                stage = 1
                enter_ticks = exit_ticks = 0
                relative = None
            else:
                relative = tuple(position + (old + new) * period * 0.5
                                 for position, old, new in zip(relative, previous_estimate, estimate))
        require(row["stage"] == stage, f"Row {index}: incorrect braking or low-speed stage")
        anchor = vector(row, ANCHOR_COLUMNS)
        expected_anchor = anchor == (None, None) if relative is None else near_vector(anchor, relative)
        require(expected_anchor, f"Row {index}: incorrect integration relative to the low-speed anchor")
        require(row["local_used"] == int(stage in (1, 2, 4)), f"Row {index}: incorrect local control selection")
        if stage == 0:
            continue  # The position controller, including recovery, was already checked from its own samples.
        if stage == 1:
            expected_force = tuple(clip(-policy["brake_gain"] * speed, full_limit) for speed in estimate)
        elif stage == 3:
            expected_force = (0.0, 0.0)
        else:
            position_gain = stage_rule["hold_position_gain"] if stage == 4 else 0
            expected_force = tuple(clip(-stage_rule["low_velocity_gain"] * speed - position_gain * position,
                                        low_limit) for speed, position in zip(estimate, relative))
        require(near_vector(vector(row, FORCE_COLUMNS), expected_force), f"Row {index}: incorrect staged force")


def low_speed_metrics(rows, baseline, evaluation, stopping, start, stop):
    dt = baseline["timestep"]
    entries = []
    stage = low_steps = low_ticks = exits = 0
    low_path = []
    initial_window_path = []
    after_confirmation_path = []
    post_entry_path = []
    horizon = round(evaluation["post_window_s"] / dt)
    confirmation = stopping["confirmedAfterTriggerS"]
    confirmed = start + round(confirmation / dt) - 1 if confirmation is not None else None
    complete_post_window = confirmed is not None and confirmed + horizon < stop
    first_entry = None
    if start is not None:
        for index in range(start, stop):
            row = rows[index]
            previous = rows[index - 1] if index else dict.fromkeys(("x", "y", "vx", "vy"), 0.0)
            if row["control_tick"]:
                if stage < 2 <= row["stage"]:
                    if first_entry is None:
                        first_entry = index
                    state_speed = stable(math.hypot(*vector(previous, VELOCITY_COLUMNS)))
                    entries.append({"afterTriggerS": stable((index - start) * dt),
                                    "trueSpeedMps": state_speed,
                                    "estimatedSpeedMps": stable(math.hypot(*vector(row, FILTER_COLUMNS)))})
                exits += stage >= 2 > row["stage"]
                stage = row["stage"]
                low_ticks += stage >= 2
            within_entry_window = first_entry is not None and index < first_entry + horizon
            if within_entry_window or stage >= 2:
                distance = math.hypot(row["x"] - previous["x"], row["y"] - previous["y"])
            if within_entry_window:
                post_entry_path.append(distance)
            if stage >= 2:
                low_steps += 1
                low_path.append(distance)
                if within_entry_window:
                    initial_window_path.append(distance)
                if complete_post_window and confirmed < index <= confirmed + horizon:
                    after_confirmation_path.append(distance)
    return {
        "lowStageEntries": entries,
        "lowStageEntryCount": len(entries),
        "firstLowStageS": stable(first_entry * dt) if entries else None,
        "firstLowStageTrueSpeedMps": entries[0]["trueSpeedMps"] if entries else None,
        "firstLowStageEntryAfterTriggerS": entries[0]["afterTriggerS"] if entries else None,
        "lowStageExitToBrakeCount": exits,
        "lowStageControlTicks": low_ticks,
        "lowStagePhysicalSteps": low_steps,
        "lowStagePathM": stable(math.fsum(low_path)),
        "lowStageFirst2sObservedS": stable(dt * min(horizon, stop - first_entry)) if entries else None,
        "lowStageFirst2sPathM": stable(math.fsum(initial_window_path)) if entries else None,
        "postLowEntry2sTravelM": stable(math.fsum(post_entry_path)) if len(post_entry_path) == horizon else None,
        "postConfirm2sLowStagePathM": stable(math.fsum(after_confirmation_path)) if complete_post_window else None,
    }


def audit_case(rows, baseline, protocol, case):
    dropout = case["dropout"]
    residual = check_physics(rows, baseline, dropout)
    check_local_controller(rows, baseline, protocol, case)
    evaluation = protocol["evaluation"]
    start, stop = loss_bounds(rows)
    stopping = readout(rows, baseline, dropout, evaluation, start, stop)
    return residual, {**stopping, **low_speed_metrics(rows, baseline, evaluation, stopping, start, stop)}


def load_run(output):
    baseline_raw = (HERE / "protocol.json").read_bytes()
    sustained_raw = (HERE / "sustained_protocol.json").read_bytes()
    protocol_raw = (HERE / PROTOCOL_NAME).read_bytes()
    baseline, sustained, protocol = (json.loads(raw) for raw in (baseline_raw, sustained_raw, protocol_raw))
    baseline_hash, sustained_hash, protocol_hash = (sha256(raw) for raw in (baseline_raw, sustained_raw, protocol_raw))
    manifest = json.loads((output / "manifest.json").read_bytes())
    require(protocol["baseline_protocol_sha256"] == baseline_hash == sustained["baseline_protocol_sha256"]
            and protocol["sustained_protocol_sha256"] == sustained_hash
            and protocol["evaluation"] == sustained["evaluation"], "Staged and sustained protocol inputs disagree")
    require((output / PROTOCOL_NAME).read_bytes() == protocol_raw
            and manifest["files_sha256"].get(PROTOCOL_NAME) == protocol_hash, "Staged protocol snapshot mismatch")
    require(manifest["version"] == protocol["version"] == 1
            and manifest["protocol_sha256"] == protocol_hash
            and manifest["baseline_protocol_sha256"] == baseline_hash
            and manifest["sustained_protocol_sha256"] == sustained_hash
            and manifest["runner_sha256"] == sha256((HERE / "run_staged.py").read_bytes())
            and manifest["upstream_commit"] == baseline["upstream_commit"], "Incorrect staged run provenance")
    historical_seeds = set(sustained["development_seeds"]) | set(sustained["holdout_seeds"])
    require(protocol["local_noise_seed_offset"] == sustained["local_noise_seed_offset"]
            and protocol["stage"]["model_mass_kg"] == baseline["mass"]
            and protocol["development_seeds"] == [*sustained["development_seeds"], 1035, 1038, 1059]
            and protocol["holdout_seeds"] == list(range(2000, 2060))
            and not historical_seeds.intersection(protocol["holdout_seeds"]), "Seed sets or observer baseline disagree")
    return baseline, protocol, manifest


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
        coast = selection["coastPolicy"]
        require(selection["protocolSha256"] == manifest["protocol_sha256"]
                and re.fullmatch(r"[0-9a-f]{64}", selection["matrixAuditSha256"])
                and candidate in protocol["candidate_policies"], "Invalid frozen candidate or matrix provenance")
        candidate_policy = protocol["policies"][candidate]
        require(coast == protocol["coast_by_observer"][candidate_policy["observer"]]
                and coast not in (candidate, protocol["baseline_policy"]), "Coast control must use the candidate observer")
        comparison = itertools.product(protocol["holdout_dropouts"], (protocol["holdout_noise"],),
                                      (protocol["baseline_policy"], candidate), protocol["holdout_seeds"])
        coast_controls = itertools.product(("permanent",), (protocol["holdout_noise"],),
                                           (coast,), protocol["holdout_seeds"])
        combinations = itertools.chain(comparison, coast_controls)
    else:
        raise ValueError(f"Unknown staged phase: {phase}")
    expected = {}
    for dropout, noise, policy, seed in combinations:
        name = f"{dropout}__{noise}__{policy}__{seed}.csv.gz"
        expected[name] = {"file": name, "dropout": dropout, "noise": noise, "policy": policy, "seed": seed}
    trials = manifest["trials"]
    require(len(trials) == len(expected) and {case["file"]: case for case in trials} == expected,
            "Recorded trials do not match the frozen phase")
    require(set(files) == set(expected) | snapshots, "Manifest contains missing or extra files")
    require(manifest["physical_steps"] == len(expected) * round(baseline["duration"] / baseline["timestep"]),
            "Wrong manifest physical-step count")
    return expected.values()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="directory containing the recorded phase")
    args = parser.parse_args()
    baseline, protocol, manifest = load_run(args.run)
    cases = []
    max_residual = 0.0
    for case in expected_cases(args.run, baseline, protocol, manifest):
        name = case["file"]
        try:
            rows, fingerprint = read_trace(args.run / name, COLUMNS, manifest["files_sha256"][name])
            residual, metrics = audit_case(rows, baseline, protocol, case)
        except (ValueError, KeyError) as error:
            raise ValueError(f"{name}: {error}") from error
        max_residual = max(max_residual, residual)
        cases.append({**case, "csvSha256": fingerprint, **metrics})
    print(json.dumps({
        "phase": manifest["phase"],
        "protocolSha256": manifest["protocol_sha256"],
        "baselineProtocolSha256": manifest["baseline_protocol_sha256"],
        "sustainedProtocolSha256": manifest["sustained_protocol_sha256"],
        "runnerSha256": manifest["runner_sha256"],
        "maxForceBalanceResidualN": max_residual,
        "energyToleranceJ": ENERGY_TOLERANCE_J,
        "cases": cases,
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
