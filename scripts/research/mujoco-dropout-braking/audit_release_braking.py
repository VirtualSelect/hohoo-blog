"""Audit the gated brake, temporary target ramp, and calibrated impulse blend."""

import math
import random
from collections import deque

from audit import require, stable
from audit_guarded import GUARD_COLUMNS
from audit_handoff_braking import (
    BLENDS,
    CALIBRATION_COLUMNS,
    COLUMNS,
    ZERO,
    estimate_local_velocity,
    expected_ratio,
    fallback_command,
    interpolate,
    transition_metrics,
)
from audit_recovery import HANDOFF_COLUMN, LOCAL_FIELDS, check_physics, position_estimator, recovery_metrics
from audit_robustness import LOCAL_SAMPLE, UPSTREAM_POSITION, UPSTREAM_VELOCITY, clip, near_vector, vector
from audit_staged import ANCHOR_COLUMNS, FILTER_COLUMNS, FORCE_COLUMNS, VELOCITY_COLUMNS, low_speed_metrics, readout
from audit_sustained import loss_bounds


def physical_residual(rows, baseline, dropout, plant, initial_velocity):
    if initial_velocity == ZERO:
        return check_physics(rows, baseline, dropout, plant)
    vx, vy = initial_velocity
    # Subtract uniform motion so the shared dynamics verifier starts from rest.
    # All performance metrics and sensing checks still use the original record.
    normalized = [
        {**row, "x": row["x"] - row["t"] * vx, "y": row["y"] - row["t"] * vy,
         "vx": row["vx"] - vx, "vy": row["vy"] - vy}
        for row in rows
    ]
    return check_physics(normalized, baseline, dropout, plant)


def observer_error_model(history, noise_history, impulse, ratio, physical_ratio, initial_velocity, weight):
    count = len(history)
    bias, error = [], []
    for axis in range(2):
        correction = math.fsum(impulse[axis] - past[axis] for _, past in history) / count
        local_bias = (ratio - physical_ratio) * correction
        prior_bias = (ratio - physical_ratio) * impulse[axis] - initial_velocity[axis]
        combined_bias = (1 - weight) * local_bias + weight * prior_bias
        noise = math.fsum(sample[axis] for sample in noise_history) / count
        bias.append(combined_bias)
        error.append(combined_bias + (1 - weight) * noise)
    return bias, error


def read_controller(rows, baseline, staged, guarded, protocol, case, plant, initial_velocity):
    stage = staged["stage"]
    policy = protocol["policies"][case["policy"]]
    guard = guarded["policies"]["relative-margin" if policy["guarded"] else "impulse-hold"]
    standard_gain = staged["policies"]["impulse-hold"]["brake_gain"]
    boost_gain = policy.get("boost_gain")
    ramp_s = policy.get("ramp_s", 0)
    ramp_fraction = policy.get("ramp_fraction", 1)
    configured_weight = policy.get("impulse_weight", 0)
    ratio_gate = protocol["ratio_gate"] if boost_gain is not None or ramp_s else None
    require(0 <= configured_weight <= 1 and 0 <= ramp_fraction <= 1 and ramp_s >= 0,
            "Invalid release policy")

    dt, period, limit = (baseline[field] for field in ("timestep", "control_period", "force_limit"))
    kp, kd, tau = (baseline["parameters"][field] for field in ("kp", "kd", "tau"))
    goal = baseline["goal"]
    physical_ratio = plant["eta"] * stage["model_mass_kg"] / plant["mass"]
    impulse_scale = dt / stage["model_mass_kg"]
    sigma = protocol["noise_std_mps"][case["noise"]]
    rng = random.Random(protocol["local_noise_seed_offset"] + case["seed"])
    mode = policy["handoff"]
    ratio = 1.0
    impulse = integrated = ZERO
    displacement_history, arrived = [], []
    history = deque(maxlen=policy["window"] or None)
    noise_history = deque(maxlen=policy["window"] or None)
    position_capture, position_value, position_velocity = -1.0, ZERO, ZERO
    brake = (0, 0, None, None)
    frozen = low_ratio = False
    blend_age = 0
    last_fallback = ZERO
    ramp_anchor = ramp_start = None
    local_updates = blend_updates = ramp_ticks = 0
    peak = loss_peak = hold_peak = bias_peak = identity_residual = 0.0
    recovery_checks = {}

    for index, row in enumerate(rows):
        if index:
            impulse = tuple(imp + impulse_scale * command
                            for imp, command in zip(impulse, vector(rows[index - 1], FORCE_COLUMNS)))
            integrated = tuple(position + dt * imp for position, imp in zip(integrated, impulse))
        displacement_history.append(integrated)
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
            arrived.append((capture, displacement_history[round(capture / dt)], observed))
        if stale and not frozen:
            ratio = expected_ratio(arrived, policy["calibration"], protocol["calibration"], physical_ratio)
            low_ratio = ratio_gate is not None and ratio < ratio_gate
            frozen = True
        require(row["observer_ratio"] is not None and abs(row["observer_ratio"] - ratio) < 1e-8,
                f"Row {index}: wrong calibration ratio or freeze time")

        velocity = vector(rows[index - 1], VELOCITY_COLUMNS) if index else initial_velocity
        noise = tuple(sigma * rng.gauss(0, 1) for _ in range(2))
        sample = tuple(value + error for value, error in zip(velocity, noise))
        require(row["local_sent_delay_ms"] == 0
                and near_vector(vector(row, LOCAL_SAMPLE), (index * dt, *sample)), f"Row {index}: wrong local sample")
        history.append((sample, impulse))
        noise_history.append(noise)
        weight = configured_weight if frozen else 0
        measured = estimate_local_velocity(history, impulse, ratio)
        prediction = tuple(ratio * effort for effort in impulse)
        estimate = interpolate(measured, prediction, weight)
        require(near_vector(vector(row, FILTER_COLUMNS), estimate), f"Row {index}: wrong reconstructed speed")
        error = tuple(value - actual for value, actual in zip(estimate, velocity))
        bias, expected_error = observer_error_model(
            history, noise_history, impulse, ratio, physical_ratio, initial_velocity, weight,
        )
        magnitude = math.hypot(*error)
        peak = max(peak, magnitude)
        bias_peak = max(bias_peak, math.hypot(*bias))
        identity_residual = max(identity_residual, math.dist(error, expected_error))
        if stale:
            loss_peak = max(loss_peak, magnitude)

        restored = bool(not stale and index and rows[index - 1]["stale"])
        handoff_step, handoff_weight = 0, None
        damping = position_velocity
        if stale:
            blend_age = 0
            ramp_anchor = ramp_start = None
            gain = boost_gain if low_ratio and boost_gain is not None else standard_gain
            brake, stage_code, command, position = fallback_command(
                brake, estimate, stage, guarded, guard, policy, gain, period, limit, sigma, len(history),
            )
            last_fallback = command
            if stage_code == 4:
                hold_peak = max(hold_peak, magnitude)
        else:
            brake = (0, 0, None, None)
            stage_code, position = 0, (None,) * len(GUARD_COLUMNS)
            if mode == "local" and restored:
                handoff_step, handoff_weight = 1, 0.0
                damping = estimate
                local_updates += 1
            if mode == "pd" and restored:
                handoff_step, handoff_weight = 1, 1.0
            if mode in BLENDS:
                blend_age = 1 if restored else blend_age + 1 if 0 < blend_age < 3 else 0
                if blend_age:
                    handoff_step = blend_age
                    handoff_weight = protocol["handoff"]["weights"][blend_age - 1]
                    if mode == "blend-damping":
                        damping = interpolate(estimate, position_velocity, handoff_weight)
                    blend_updates += 1

            target = goal
            if restored and low_ratio and ramp_s and ramp_fraction:
                ramp_anchor, ramp_start = observed, index
            if ramp_anchor is not None:
                elapsed = (index - ramp_start) * dt + period
                remaining = max(0.0, 1 - elapsed / ramp_s)
                if remaining:
                    target = interpolate(goal, ramp_anchor, ramp_fraction * remaining)
                    ramp_ticks += 1
                else:
                    ramp_anchor = ramp_start = None
            command = tuple(clip(kp * (destination - value) - kd * speed, limit)
                            for destination, value, speed in zip(target, observed, damping)) if capture >= 0 else ZERO
            if mode == "blend-output" and blend_age:
                command = interpolate(last_fallback, command, handoff_weight)

        require(row["stage"] == stage_code and row["local_used"] == int(stale),
                f"Row {index}: wrong brake stage or sensor use")
        recorded_anchor = vector(row, ANCHOR_COLUMNS)
        require(recorded_anchor == (None, None) if brake[2] is None else near_vector(recorded_anchor, brake[2]),
                f"Row {index}: wrong low-speed anchor")
        recorded_position = vector(row, GUARD_COLUMNS)
        require(near_vector(recorded_position, position) if stage_code == 4 else recorded_position == position,
                f"Row {index}: wrong position guard")
        recorded_weight = row["handoff_weight"]
        weight_matches = recorded_weight is None if handoff_weight is None else (
            recorded_weight is not None and abs(recorded_weight - handoff_weight) < 1e-12
        )
        require(row[HANDOFF_COLUMN] == int(mode == "local" and restored)
                and row["handoff_step"] == handoff_step and weight_matches,
                f"Row {index}: wrong handoff clock or damping blend")
        require(near_vector(vector(row, FORCE_COLUMNS), command), f"Row {index}: wrong gated control command")
        if restored:
            recovery_checks = {
                "lastPositionCaptureBeforeRecoveryS": stable(previous_capture),
                "firstRecoveryCaptureS": stable(capture),
                "recoveryPositionCaptureGapS": stable(capture - previous_capture),
                "recoveryUpstreamEstimateErrorMps": stable(math.dist(position_velocity, velocity)),
                "recoveryLocalEstimateErrorMps": stable(magnitude),
                "recoveryDampingVelocityMps": list(map(stable, damping)),
                "firstRecoveryTargetM": list(map(stable, target)),
            }

    require(identity_residual < 1e-8, "Observer error disagrees with calibration, noise, and reset prior")
    return {
        "estimatedActuationRatio": stable(ratio) if frozen else None,
        "absRatioError": stable(abs(ratio - physical_ratio)) if frozen else None,
        "ratioPositionSampleCount": len(arrived) if frozen else None,
        "boostBrakeGain": boost_gain if low_ratio else None,
        "rampApplied": ramp_ticks > 0,
        "rampControlTicks": ramp_ticks,
        "fusedImpulseWeight": configured_weight if frozen else 0,
        "nominalObserverPeakErrorMps": stable(peak),
        "nominalObserverLossPeakErrorMps": stable(loss_peak),
        "nominalObserverHoldPeakErrorMps": stable(hold_peak),
        "nominalObserverPeakModelBiasMps": stable(bias_peak),
        "nominalObserverMaxBiasResidualMps": identity_residual,
        "localHandoffControlTicks": local_updates,
        "blendHandoffControlTicks": blend_updates,
        **recovery_checks,
    }


def audit_case(rows, baseline, staged, guarded, protocol, case):
    plant = protocol["plant_cases"][case["plant"]]
    dropout = case["dropout"]
    initial_velocity = tuple(plant.get("initial_velocity", ZERO))
    residual = physical_residual(rows, baseline, dropout, plant, initial_velocity)
    control = read_controller(rows, baseline, staged, guarded, protocol, case, plant, initial_velocity)
    start, resume = loss_bounds(rows)
    actual_baseline = {**baseline, "mass": plant["mass"]}
    evaluation = protocol["evaluation"]
    stopping = readout(rows, actual_baseline, dropout, evaluation, start, resume)
    stages = low_speed_metrics(rows, actual_baseline, evaluation, stopping, start, resume)
    recovery = recovery_metrics(rows, actual_baseline, protocol, plant, resume)
    transition = transition_metrics(rows, actual_baseline, plant, resume)
    return residual, {**stopping, **stages, **control, **recovery, **transition}
