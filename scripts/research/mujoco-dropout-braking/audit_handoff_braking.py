"""Replay handoff and calibrated braking from issued commands and arrived samples."""

import math
import random
from collections import deque

from audit import require, stable
from audit_guarded import GUARD_COLUMNS, guard_position
from audit_recovery import (
    ACTUAL_FORCE,
    COLUMNS as RECOVERY_COLUMNS,
    HANDOFF_COLUMN,
    LOCAL_FIELDS,
    check_physics,
    kinetic_delta,
    position_estimator,
    recovery_metrics,
)
from audit_robustness import LOCAL_SAMPLE, UPSTREAM_POSITION, UPSTREAM_VELOCITY, clip, near_vector, vector
from audit_staged import ANCHOR_COLUMNS, FILTER_COLUMNS, FORCE_COLUMNS, VELOCITY_COLUMNS, low_speed_metrics, readout
from audit_sustained import loss_bounds


CALIBRATION_COLUMNS = ("handoff_step", "handoff_weight", "observer_ratio")
COLUMNS = (*RECOVERY_COLUMNS, *CALIBRATION_COLUMNS)
BLENDS = ("blend-output", "blend-damping")
ZERO = (0.0, 0.0)


def subtract_mean(values):
    mean = math.fsum(values) / len(values)
    return tuple(value - mean for value in values)


def dot(left, right):
    return math.fsum(a * b for a, b in zip(left, right))


def without_velocity(values, time, time_energy):
    slope = dot(values, time) / time_energy
    return tuple(value - slope * t for value, t in zip(values, time))


def expected_ratio(received, calibration, settings, plant_ratio):
    """Use only arrived observations and command history sampled at capture time."""
    if calibration == "nominal":
        return 1.0
    if calibration == "oracle":
        return plant_ratio
    require(calibration in ("free-fit", "reset-fit"), f"Unknown calibration mode {calibration}")
    if len(received) < settings["minimum_position_samples"]:
        return 1.0
    time = subtract_mean([capture for capture, _, _ in received])
    time_energy = dot(time, time)
    numerator = denominator = 0.0
    for axis in range(2):
        command_position = subtract_mean([integral[axis] for _, integral, _ in received])
        observation = subtract_mean([value[axis] for _, _, value in received])
        if calibration == "free-fit":
            command_position = without_velocity(command_position, time, time_energy)
            observation = without_velocity(observation, time, time_energy)
        numerator += dot(command_position, observation)
        denominator += dot(command_position, command_position)
    if denominator < settings["minimum_command_displacement_energy_m2"]:
        return 1.0
    lower, upper = settings["ratio_bounds"]
    return max(lower, min(upper, numerator / denominator))


def estimate_local_velocity(history, impulse, ratio):
    return tuple(
        math.fsum(sample[axis] + ratio * (impulse[axis] - initial_impulse[axis])
                  for sample, initial_impulse in history) / len(history)
        for axis in range(2)
    )


def interpolate(old, new, weight):
    return tuple((1 - weight) * a + weight * b for a, b in zip(old, new))


def fallback_command(brake, estimate, stage, guarded, guard, policy, brake_gain, period, limit, sigma, n):
    """Read the previous low-speed state and recalculate its next command."""
    enter, leave, relative, previous_estimate = brake
    speed = math.hypot(*estimate)
    if relative is None:
        enter = enter + 1 if speed <= stage["enter_speed_mps"] else 0
        if enter == stage["enter_ticks"]:
            enter, leave, relative = 0, 0, ZERO
    else:
        leave = leave + 1 if speed >= stage["exit_speed_mps"] else 0
        if leave == stage["exit_ticks"]:
            enter, leave, relative = 0, 0, None
        else:
            relative = tuple(distance + (older + newer) * period * 0.5
                             for distance, older, newer in zip(relative, previous_estimate, estimate))
    if relative is None:
        command = tuple(clip(-brake_gain * value, limit) for value in estimate)
        return (enter, leave, relative, estimate), 1, command, (None,) * len(GUARD_COLUMNS)
    _, position = guard_position(estimate, relative, stage, guarded["taper"], guard, sigma, n)
    command = tuple(clip(spring - policy["hold_kd"] * value, stage["low_force_limit_n"])
                    for spring, value in zip(position[:2], estimate))
    return (enter, leave, relative, estimate), 4, command, position


def check_controller(rows, baseline, staged, guarded, protocol, case, plant):
    stage = staged["stage"]
    cfg = protocol["policies"][case["policy"]]
    guard = guarded["policies"]["relative-margin" if cfg["guarded"] else "impulse-hold"]
    brake_gain = staged["policies"]["impulse-hold"]["brake_gain"]
    dt, period, limit = (baseline[field] for field in ("timestep", "control_period", "force_limit"))
    kp, kd, tau = (baseline["parameters"][field] for field in ("kp", "kd", "tau"))
    sigma = protocol["noise_std_mps"][case["noise"]]
    rng = random.Random(protocol["local_noise_seed_offset"] + case["seed"])
    plant_ratio = plant["eta"] * stage["model_mass_kg"] / plant["mass"]
    scale = dt / stage["model_mass_kg"]
    ratio = 1.0
    impulse = integrated = ZERO
    position_integrals = []
    arrived = []
    history = deque(maxlen=cfg["window"] or None)
    sampled_noise = deque(maxlen=cfg["window"] or None)
    position_capture, position_value, position_velocity = -1.0, ZERO, ZERO
    brake = (0, 0, None, None)
    frozen = False
    blend_age = 0
    last_fallback = ZERO
    recovery_checks = {}
    hold_error_peak = loss_error_peak = error_peak = bias_peak = residual_peak = 0.0
    local_updates = blend_updates = 0

    for index, row in enumerate(rows):
        if index:
            impulse = tuple(imp + scale * effort
                            for imp, effort in zip(impulse, vector(rows[index - 1], FORCE_COLUMNS)))
            integrated = tuple(value + dt * imp for value, imp in zip(integrated, impulse))
        position_integrals.append(integrated)
        capture = row["capture_t"]
        observed = vector(row, UPSTREAM_POSITION)
        if not row["control_tick"]:
            require(all(row[field] is None for field in (*LOCAL_FIELDS, *CALIBRATION_COLUMNS)),
                    f"Row {index}: controller fields populated between updates")
            require(capture == position_capture and near_vector(observed, position_value)
                    and near_vector(vector(row, UPSTREAM_VELOCITY), position_velocity),
                    f"Row {index}: upstream state changed between updates")
            continue

        previous_capture = position_capture
        position_velocity = position_estimator(capture, observed, previous_capture, position_value, position_velocity, tau)
        require(near_vector(vector(row, UPSTREAM_VELOCITY), position_velocity), f"Row {index}: wrong upstream EMA")
        position_capture, position_value = capture, observed
        stale = bool(row["stale"])
        if (not frozen and capture >= 0 and previous_capture != capture
                and 0 <= index * dt - capture <= baseline["fresh_limit"] + 1e-9):
            arrived.append((capture, position_integrals[round(capture / dt)], observed))
        if stale and not frozen:
            ratio = expected_ratio(arrived, cfg["calibration"], protocol["calibration"], plant_ratio)
            frozen = True
        require(row["observer_ratio"] is not None and abs(row["observer_ratio"] - ratio) < 1e-8,
                f"Row {index}: calibration ratio is inconsistent with the arrived measurements")

        velocity = vector(rows[index - 1], VELOCITY_COLUMNS) if index else ZERO
        noise = tuple(sigma * rng.gauss(0, 1) for _ in range(2))
        sample = tuple(value + error for value, error in zip(velocity, noise))
        require(row["local_sent_delay_ms"] == 0
                and near_vector(vector(row, LOCAL_SAMPLE), (index * dt, *sample)), f"Row {index}: wrong local sample")
        history.append((sample, impulse))
        sampled_noise.append(noise)
        estimate = estimate_local_velocity(history, impulse, ratio)
        require(near_vector(vector(row, FILTER_COLUMNS), estimate), f"Row {index}: wrong reconstructed local speed")
        error = tuple(value - true for value, true in zip(estimate, velocity))
        bias = tuple(
            (ratio - plant_ratio) * math.fsum(impulse[axis] - previous[axis] for _, previous in history) / len(history)
            for axis in range(2)
        )
        error_model = tuple(bias[axis] + math.fsum(sample[axis] for sample in sampled_noise) / len(history)
                            for axis in range(2))
        observed_error = math.hypot(*error)
        error_peak = max(error_peak, observed_error)
        bias_peak = max(bias_peak, math.hypot(*bias))
        residual_peak = max(residual_peak, math.dist(error_model, error))
        if stale:
            loss_error_peak = max(loss_error_peak, observed_error)

        restored = bool(not stale and index and rows[index - 1]["stale"])
        handoff = cfg["handoff"]
        handoff_step = 0
        handoff_weight = None
        damping = position_velocity
        if stale:
            blend_age = 0
            brake, stage_code, command, position = fallback_command(
                brake, estimate, stage, guarded, guard, cfg, brake_gain, period, limit, sigma, len(history),
            )
            last_fallback = command
            if stage_code == 4:
                hold_error_peak = max(hold_error_peak, observed_error)
        else:
            brake = (0, 0, None, None)
            stage_code, position = 0, (None,) * len(GUARD_COLUMNS)
            if handoff == "local" and restored:
                handoff_step, handoff_weight = 1, 0.0
                damping = estimate
                local_updates += 1
            if handoff == "pd" and restored:
                handoff_step, handoff_weight = 1, 1.0
            if handoff in BLENDS:
                blend_age = 1 if restored else blend_age + 1 if 0 < blend_age < 3 else 0
                if blend_age:
                    handoff_step = blend_age
                    handoff_weight = protocol["handoff"]["weights"][blend_age - 1]
                    blend_updates += 1
                    if handoff == "blend-damping":
                        damping = interpolate(estimate, position_velocity, handoff_weight)
            command = tuple(clip(kp * (goal - measured) - kd * speed, limit)
                            for goal, measured, speed in zip(baseline["goal"], observed, damping)) if capture >= 0 else ZERO
            if handoff == "blend-output" and blend_age:
                command = interpolate(last_fallback, command, handoff_weight)
        require(row["stage"] == stage_code and row["local_used"] == int(stale),
                f"Row {index}: wrong brake stage or local input usage")
        anchor = vector(row, ANCHOR_COLUMNS)
        require(anchor == (None, None) if brake[2] is None else near_vector(anchor, brake[2]),
                f"Row {index}: wrong low-speed anchor")
        observed_position = vector(row, GUARD_COLUMNS)
        require(near_vector(observed_position, position) if stage_code == 4 else observed_position == position,
                f"Row {index}: wrong position force or position taper")
        observed_weight = row["handoff_weight"]
        valid_weight = observed_weight is None if handoff_weight is None else (
            observed_weight is not None and abs(observed_weight - handoff_weight) < 1e-12
        )
        require(row[HANDOFF_COLUMN] == int(handoff == "local" and restored)
                and row["handoff_step"] == handoff_step and valid_weight,
                f"Row {index}: wrong recovery blend timing or weights")
        require(near_vector(vector(row, FORCE_COLUMNS), command), f"Row {index}: wrong command")
        if restored:
            recovery_checks = {
                "lastPositionCaptureBeforeRecoveryS": stable(previous_capture),
                "firstRecoveryCaptureS": stable(capture),
                "recoveryPositionCaptureGapS": stable(capture - previous_capture),
                "recoveryUpstreamEstimateErrorMps": stable(math.dist(position_velocity, velocity)),
                "recoveryLocalEstimateErrorMps": stable(observed_error),
                "recoveryDampingVelocityMps": list(map(stable, damping)),
            }

    require(residual_peak < 1e-8, "Observer error differs from modeled ratio and sample noise")
    return {
        "estimatedActuationRatio": stable(ratio) if frozen else None,
        "absRatioError": stable(abs(ratio - plant_ratio)) if frozen else None,
        "ratioPositionSampleCount": len(arrived) if frozen else None,
        "nominalObserverPeakErrorMps": stable(error_peak),
        "nominalObserverLossPeakErrorMps": stable(loss_error_peak),
        "nominalObserverHoldPeakErrorMps": stable(hold_error_peak),
        "nominalObserverPeakModelBiasMps": stable(bias_peak),
        "nominalObserverMaxBiasResidualMps": residual_peak,
        "localHandoffControlTicks": local_updates,
        "blendHandoffControlTicks": blend_updates,
        **recovery_checks,
    }


def transition_metrics(rows, baseline, plant, resume):
    if resume is None or resume == len(rows):
        return {
            "recovery3StepMaxForceJumpN": None,
            "recovery3StepForceJumpsN": None,
            "recovery60msDeltaKJ": None,
        }
    control_steps = round(baseline["control_period"] / baseline["timestep"])
    end = resume + 3 * control_steps
    require(resume > 0 and end <= len(rows), "The three-step recovery window is incomplete")
    prior = rows[resume - 1]
    force = vector(prior, ACTUAL_FORCE)
    jumps = []
    for index in range(resume, end, control_steps):
        current_force = vector(rows[index], ACTUAL_FORCE)
        jumps.append(stable(math.dist(force, current_force)))
        force = current_force
    return {
        "recovery3StepMaxForceJumpN": max(jumps),
        "recovery3StepForceJumpsN": jumps,
        "recovery60msDeltaKJ": kinetic_delta(prior, rows[end - 1], plant["mass"]),
    }


def audit_case(rows, baseline, staged, guarded, protocol, case):
    plant = protocol["plant_cases"][case["plant"]]
    dropout = case["dropout"]
    residual = check_physics(rows, baseline, dropout, plant)
    control = check_controller(rows, baseline, staged, guarded, protocol, case, plant)
    start, resume = loss_bounds(rows)
    actual_baseline = {**baseline, "mass": plant["mass"]}
    evaluation = protocol["evaluation"]
    stopping = readout(rows, actual_baseline, dropout, evaluation, start, resume)
    stages = low_speed_metrics(rows, actual_baseline, evaluation, stopping, start, resume)
    recovery = recovery_metrics(rows, actual_baseline, protocol, plant, resume)
    transition = transition_metrics(rows, actual_baseline, plant, resume)
    return residual, {**stopping, **stages, **control, **recovery, **transition}
