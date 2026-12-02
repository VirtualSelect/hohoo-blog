"""Independently verify recovery commands, delivered force, and physical stopping."""

import argparse
import itertools
import json
import math
import random
import re
from collections import deque
from pathlib import Path

from audit import HERE, check_dynamics, read_trace, require, stable
from audit_guarded import COLUMNS as GUARDED_COLUMNS, GUARD_COLUMNS, guard_position
from audit_robustness import (
    BASE_COLUMNS,
    LOCAL_SAMPLE,
    UPSTREAM_POSITION,
    UPSTREAM_VELOCITY,
    clip,
    near_vector,
    sha256,
    vector,
)
from audit_staged import (
    ANCHOR_COLUMNS,
    FILTER_COLUMNS,
    FORCE_COLUMNS,
    OBSERVATION_COLUMNS,
    VELOCITY_COLUMNS,
    compensated_velocity,
    low_speed_metrics,
    readout,
)
from audit_sustained import loss_bounds, read_snapshot


PROTOCOL_NAME = "recovery_protocol.json"
ACTUAL_FORCE = ("actual_fx_n", "actual_fy_n")
HANDOFF_COLUMN = "recovery_local_damping"
LOCAL_FIELDS = (*OBSERVATION_COLUMNS, *GUARD_COLUMNS, HANDOFF_COLUMN)
COLUMNS = (*GUARDED_COLUMNS, *ACTUAL_FORCE, HANDOFF_COLUMN)


def check_physics(rows, baseline, dropout, plant):
    required = (*BASE_COLUMNS, *UPSTREAM_POSITION, *UPSTREAM_VELOCITY, *ACTUAL_FORCE)
    require(all(row[key] is not None for row in rows for key in required), "Missing state or delivered force")
    recorded = []
    for index, row in enumerate(rows):
        command = vector(row, FORCE_COLUMNS)
        actual = vector(row, ACTUAL_FORCE)
        require(near_vector(actual, tuple(value * plant["eta"] for value in command)),
                f"Row {index}: delivered force differs from the plant's actuator ratio")
        recorded.append({**row, "fx": actual[0], "fy": actual[1], **dict.fromkeys(LOCAL_SAMPLE)})
    physics = {**baseline, "mass": plant["mass"], "force_limit": baseline["force_limit"] * plant["eta"]}
    return check_dynamics(recorded, physics, dropout, "hold", baseline["fresh_limit"])


def position_estimator(capture, observation, previous_capture, previous_observation, previous_velocity, tau):
    if capture == previous_capture:
        require(near_vector(observation, previous_observation), "Position observation changed without a new capture")
        return previous_velocity
    if previous_capture < 0:
        return (0.0, 0.0)
    elapsed = capture - previous_capture
    require(elapsed > 0, "Non-monotonic position capture")
    alpha = -math.expm1(-elapsed / tau)
    return tuple(old_v + alpha * ((new - old) / elapsed - old_v)
                 for new, old, old_v in zip(observation, previous_observation, previous_velocity))


def check_controller(rows, baseline, staged, guarded, protocol, case):
    """Replay independent observers and command computation from the trace."""
    stage = staged["stage"]
    policy = protocol["policies"][case["policy"]]
    plant = protocol["plant_cases"][case["plant"]]
    guard = guarded["policies"]["relative-margin" if policy["guarded"] else "impulse-hold"]
    dt, period, limit = (baseline[key] for key in ("timestep", "control_period", "force_limit"))
    kp, kd, tau = (baseline["parameters"][key] for key in ("kp", "kd", "tau"))
    sigma = protocol["noise_std_mps"][case["noise"]]
    rng = random.Random(protocol["local_noise_seed_offset"] + case["seed"])
    impulse_scale = dt / stage["model_mass_kg"]
    plant_ratio = plant["eta"] * stage["model_mass_kg"] / plant["mass"]
    impulse = (0.0, 0.0)
    samples = deque(maxlen=policy["window"] or None)
    noise_errors = deque(maxlen=policy["window"] or None)
    enter = leave = 0
    relative = previous_estimate = None
    last_capture = -1.0
    upstream_velocity = last_observation = (0.0, 0.0)
    observer_peak = observer_loss_peak = observer_hold_peak = bias_peak = max_bias_residual = 0.0
    local_handoff_count = 0
    recovery_checks = {}
    for index, row in enumerate(rows):
        if index:
            impulse = tuple(before + force * impulse_scale
                            for before, force in zip(impulse, vector(rows[index - 1], FORCE_COLUMNS)))
        capture = row["capture_t"]
        observation = vector(row, UPSTREAM_POSITION)
        if not row["control_tick"]:
            require(all(row[key] is None for key in LOCAL_FIELDS), f"Row {index}: local control fields on a physical-only step")
            require(capture == last_capture and near_vector(observation, last_observation)
                    and near_vector(vector(row, UPSTREAM_VELOCITY), upstream_velocity),
                    f"Row {index}: upstream state changed between control ticks")
            continue

        previous_capture = last_capture
        upstream_velocity = position_estimator(capture, observation, last_capture, last_observation, upstream_velocity, tau)
        require(near_vector(vector(row, UPSTREAM_VELOCITY), upstream_velocity), f"Row {index}: wrong upstream velocity estimate")
        last_capture, last_observation = capture, observation
        prior_velocity = vector(rows[index - 1], VELOCITY_COLUMNS) if index else (0.0, 0.0)
        noise = tuple(sigma * rng.gauss(0, 1) for _ in range(2))
        sample = tuple(velocity + error for velocity, error in zip(prior_velocity, noise))
        require(row["local_sent_delay_ms"] == 0
                and near_vector(vector(row, LOCAL_SAMPLE), (index * dt, *sample)), f"Row {index}: wrong current local sample")
        samples.append((sample, impulse))
        noise_errors.append(noise)
        estimate = compensated_velocity(samples, impulse)
        require(near_vector(vector(row, FILTER_COLUMNS), estimate), f"Row {index}: wrong nominal impulse observer")

        error = tuple(value - truth for value, truth in zip(estimate, prior_velocity))
        bias = tuple((1 - plant_ratio) * math.fsum(impulse[axis] - previous[axis] for _, previous in samples) / len(samples)
                     for axis in range(2))
        predicted_error = tuple(bias[axis] + math.fsum(value[axis] for value in noise_errors) / len(noise_errors)
                                for axis in range(2))
        max_bias_residual = max(max_bias_residual, math.dist(error, predicted_error))
        bias_peak = max(bias_peak, math.hypot(*bias))
        observer_peak = max(observer_peak, math.hypot(*error))
        estimate_speed = math.hypot(*estimate)

        recovery = not row["stale"] and index > 0 and bool(rows[index - 1]["stale"])
        local_handoff = recovery and policy["handoff"] == "local"
        local_handoff_count += local_handoff
        require(row[HANDOFF_COLUMN] == int(local_handoff), f"Row {index}: local damping outside the selected recovery update")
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
                relative = tuple(distance + (older + newer) * period * 0.5
                                 for distance, older, newer in zip(relative, previous_estimate, estimate))
            code = 1 if relative is None else 4
        previous_estimate = estimate

        require(row["stage"] == code and row["local_used"] == int(code != 0),
                f"Row {index}: wrong brake stage or sensor usage")
        anchor = vector(row, ANCHOR_COLUMNS)
        require(anchor == (None, None) if relative is None else near_vector(anchor, relative), f"Row {index}: wrong hold anchor")
        if code == 4:
            # The frozen position cap depends on the old Kd=4, including when the velocity term uses 6.
            _, position = guard_position(estimate, relative, stage, guarded["taper"], guard, sigma, len(samples))
            require(near_vector(vector(row, GUARD_COLUMNS), position), f"Row {index}: wrong position cap or taper")
            effort = tuple(clip(spring - policy["hold_kd"] * speed, stage["low_force_limit_n"])
                           for spring, speed in zip(position[:2], estimate))
            observer_hold_peak = max(observer_hold_peak, math.hypot(*error))
        else:
            require(all(row[key] is None for key in GUARD_COLUMNS), f"Row {index}: guard values outside low-speed hold")
            if code == 1:
                effort = tuple(clip(-staged["policies"]["impulse-hold"]["brake_gain"] * speed, limit) for speed in estimate)
            else:
                damping_velocity = estimate if local_handoff else upstream_velocity
                effort = (0.0, 0.0) if capture < 0 else tuple(
                    clip(kp * (goal - observed) - kd * speed, limit)
                    for goal, observed, speed in zip(baseline["goal"], observation, damping_velocity)
                )
        require(near_vector(vector(row, FORCE_COLUMNS), effort), f"Row {index}: wrong nominal controller command")

        if row["stale"]:
            observer_loss_peak = max(observer_loss_peak, math.hypot(*error))
        if recovery:
            recovery_checks = {
                "lastPositionCaptureBeforeRecoveryS": stable(previous_capture),
                "firstRecoveryCaptureS": stable(capture),
                "recoveryPositionCaptureGapS": stable(capture - previous_capture),
                "recoveryUpstreamEstimateErrorMps": stable(math.dist(upstream_velocity, prior_velocity)),
                "recoveryLocalEstimateErrorMps": stable(math.hypot(*error)),
                "recoveryDampingVelocityMps": [stable(value) for value in damping_velocity],
            }
    require(max_bias_residual < 1e-8, "Nominal-command observer error disagrees with gain mismatch and sensor noise")
    return {
        "nominalObserverPeakErrorMps": stable(observer_peak),
        "nominalObserverLossPeakErrorMps": stable(observer_loss_peak),
        "nominalObserverHoldPeakErrorMps": stable(observer_hold_peak),
        "nominalObserverPeakModelBiasMps": stable(bias_peak),
        "nominalObserverMaxBiasResidualMps": max_bias_residual,
        "localHandoffControlTicks": local_handoff_count,
        **recovery_checks,
    }


def goal_error(row, goal):
    return math.hypot(row["x"] - goal[0], row["y"] - goal[1])


def kinetic_delta(before, after, mass):
    return 0.5 * mass * math.fsum((after[key] - before[key]) * (after[key] + before[key])
                                  for key in VELOCITY_COLUMNS)


def recovery_metrics(rows, baseline, protocol, plant, resume):
    values = {
        "recovery200msPeakSpeedMps": None, "recovery200msGoalErrorM": None,
        "recoveryForceJumpN": None, "recoveryCommandForceJumpN": None, "recovery20msDeltaKJ": None,
        "recovery200msDeltaKJ": None, "lossLastControlActualWorkJ": None,
        "lossLastActualForceN": None, "resumeActualForceN": None,
        "terminalGoalErrorM": stable(goal_error(rows[-1], baseline["goal"])),
        "terminalKineticEnergyJ": kinetic_delta(dict.fromkeys(VELOCITY_COLUMNS, 0.0), rows[-1], plant["mass"]),
    }
    if resume is None or resume == len(rows):
        return values
    dt = baseline["timestep"]
    following_steps = round(protocol["recovery"]["window_s"] / dt)
    first_steps = round(protocol["recovery"]["first_energy_window_s"] / dt)
    previous_control = round(baseline["control_period"] / dt)
    require(resume > previous_control and resume + following_steps <= len(rows), "Incomplete recovery window")
    before = rows[resume - 1]
    first = rows[resume]
    last = rows[resume + following_steps - 1]
    last_loss_control_start = resume - previous_control
    last_loss_rows = zip(rows[last_loss_control_start - 1:resume - 1], rows[last_loss_control_start:resume])
    last_work = dt * math.fsum(
        force * (previous[key] + applied[key]) * 0.5
        for previous, applied in last_loss_rows
        for force, key in zip(vector(applied, ACTUAL_FORCE), VELOCITY_COLUMNS)
    )
    values.update(
        recovery200msPeakSpeedMps=stable(max(math.hypot(*vector(row, VELOCITY_COLUMNS))
                                            for row in rows[resume - 1:resume + following_steps])),
        recovery200msGoalErrorM=stable(goal_error(last, baseline["goal"])),
        recoveryForceJumpN=stable(math.dist(vector(first, ACTUAL_FORCE), vector(before, ACTUAL_FORCE))),
        recoveryCommandForceJumpN=stable(math.dist(vector(first, FORCE_COLUMNS), vector(before, FORCE_COLUMNS))),
        recovery20msDeltaKJ=kinetic_delta(before, rows[resume + first_steps - 1], plant["mass"]),
        recovery200msDeltaKJ=kinetic_delta(before, last, plant["mass"]),
        lossLastControlActualWorkJ=last_work,
        lossLastActualForceN=[stable(value) for value in vector(before, ACTUAL_FORCE)],
        resumeActualForceN=[stable(value) for value in vector(first, ACTUAL_FORCE)],
    )
    return values


def audit_case(rows, baseline, staged, guarded, protocol, case):
    plant = protocol["plant_cases"][case["plant"]]
    dropout = case["dropout"]
    residual = check_physics(rows, baseline, dropout, plant)
    controls = check_controller(rows, baseline, staged, guarded, protocol, case)
    start, resume = loss_bounds(rows)
    actual_baseline = {**baseline, "mass": plant["mass"]}
    evaluation = protocol["evaluation"]
    stopping = readout(rows, actual_baseline, dropout, evaluation, start, resume)
    stages = low_speed_metrics(rows, actual_baseline, evaluation, stopping, start, resume)
    recovery = recovery_metrics(rows, actual_baseline, protocol, plant, resume)
    return residual, {**stopping, **stages, **controls, **recovery}


def load_run(output):
    protocol_files = ("protocol.json", "staged_protocol.json", "guarded_protocol.json", PROTOCOL_NAME)
    raw = [(HERE / name).read_bytes() for name in protocol_files]
    baseline, staged, guarded, protocol = (json.loads(value) for value in raw)
    base_hash, staged_hash, guarded_hash, protocol_hash = (sha256(value) for value in raw)
    manifest = json.loads((output / "manifest.json").read_bytes())
    sources = {"baseline_protocol_sha256": base_hash, "staged_protocol_sha256": staged_hash,
               "guarded_protocol_sha256": guarded_hash}
    require(all(protocol[key] == manifest[key] == value for key, value in sources.items())
            and guarded["baseline_protocol_sha256"] == staged["baseline_protocol_sha256"] == base_hash
            and guarded["staged_protocol_sha256"] == staged_hash
            and protocol["evaluation"] == guarded["evaluation"] == staged["evaluation"], "Historical protocol inputs disagree")
    require((output / PROTOCOL_NAME).read_bytes() == raw[-1]
            and manifest["files_sha256"].get(PROTOCOL_NAME) == manifest["protocol_sha256"] == protocol_hash,
            "Recovery protocol snapshot mismatch")
    require(manifest["runner_sha256"] == sha256((HERE / "run_recovery.py").read_bytes()), "Runner source hash mismatch")
    require(manifest.get("upstream_commit", baseline["upstream_commit"]) == baseline["upstream_commit"], "Companion revision mismatch")
    require(protocol["version"] == 1
            and protocol["seed_sets"]["dev"] == [*guarded["development_seeds"], 3009, 3018, 3031, 3058]
            and protocol["seed_sets"]["equivalence"] == [3009, 3018, 3031, 3058]
            and protocol["seed_sets"]["holdout"] == list(range(4000, 4060))
            and protocol["local_noise_seed_offset"] == guarded["local_noise_seed_offset"], "Seed sets or protocol version disagree")
    require(protocol["plant_cases"]["nominal"] == {"mass": baseline["mass"], "eta": 1}
            and staged["stage"]["model_mass_kg"] == baseline["mass"], "Nominal mass or scaling changed")
    return baseline, staged, guarded, protocol, manifest


def expected_cases(output, baseline, protocol, manifest):
    phase = manifest["phase"]
    require(phase in protocol["phase_table"], f"Unknown recovery phase: {phase}")
    files = manifest["files_sha256"]
    snapshots = {PROTOCOL_NAME}
    candidate = None
    if phase == "holdout":
        snapshots.add("selection.json")
        selection = read_snapshot(output, files, "selection.json")
        candidate = selection["candidate"]
        require(selection["protocolSha256"] == manifest["protocol_sha256"]
                and re.fullmatch(r"[0-9a-f]{64}", selection["matrixAuditSha256"])
                and candidate in protocol["selection"]["candidate_policies"], "Invalid holdout candidate or selection provenance")
    expected = {}
    for entry in protocol["phase_table"][phase]:
        policies = [policy if policy != "@candidate" else candidate for policy in entry["policies"]]
        seeds = protocol["seed_sets"][entry["seeds"]]
        noise = entry["noise"]
        for plant, dropout, policy, seed in itertools.product(entry["plants"], entry["dropouts"], policies, seeds):
            require(policy in protocol["policies"], f"Unknown or unfrozen policy: {policy}")
            filename = f"{plant}__{dropout}__{noise}__{policy}__{seed}.csv.gz"
            require(filename not in expected, f"Duplicate frozen case: {filename}")
            expected[filename] = {"file": filename, "plant": plant, "dropout": dropout, "noise": noise,
                                  "policy": policy, "seed": seed}
    trials = manifest["trials"]
    require(len(trials) == len(expected) and {case["file"]: case for case in trials} == expected,
            "Manifest trials do not match the frozen phase table")
    require(set(files) == set(expected) | snapshots, "Manifest contains missing or extra files")
    require(manifest["physical_steps"] == len(expected) * round(baseline["duration"] / baseline["timestep"]),
            "Wrong manifest physical-step count")
    return expected.values()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="directory containing one recovery phase")
    args = parser.parse_args()
    baseline, staged, guarded, protocol, manifest = load_run(args.run)
    cases = []
    max_residual = 0.0
    for case in expected_cases(args.run, baseline, protocol, manifest):
        filename = case["file"]
        try:
            rows, fingerprint = read_trace(args.run / filename, COLUMNS, manifest["files_sha256"][filename])
            residual, metrics = audit_case(rows, baseline, staged, guarded, protocol, case)
        except (ValueError, KeyError) as error:
            raise ValueError(f"{filename}: {error}") from error
        max_residual = max(max_residual, residual)
        cases.append({**case, "csvSha256": fingerprint, **metrics})
    print(json.dumps({
        "phase": manifest["phase"], "protocolSha256": manifest["protocol_sha256"],
        "baselineProtocolSha256": manifest["baseline_protocol_sha256"],
        "stagedProtocolSha256": manifest["staged_protocol_sha256"],
        "guardedProtocolSha256": manifest["guarded_protocol_sha256"],
        "runnerSha256": manifest["runner_sha256"], "maxForceBalanceResidualN": max_residual,
        "cases": cases,
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
